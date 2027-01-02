"""Lighter (lighter.xyz), modes "testnet" and "mainnet". The testnet rehearsal (`fuze rehearse`) runs this order path
end to end before mainnet unlocks on a machine.

Two layers:
  LighterClient  the raw calls, in the exchange's integer units. Reads use Lighter's REST API over the standard library;
                 orders are signed on this machine by the official SDK (package lighter-sdk, module `lighter`), which is
                 imported only here, so simulation needs nothing extra. The API key never leaves this object.
  LighterVenue   the venue interface (venue.py): units and prices rounded to the decimals Lighter publishes for each
                 market, its smallest order, reduce-only closes, the protective pair and its record on disk, and the
                 emergency stop. The two kinds of resting order are told apart by Lighter's own order type: the pair is
                 a take-profit-limit and a stop-loss-limit, the emergency stop a stop-loss (a market order once
                 triggered), so neither is ever mistaken for the other, also when a record on disk is lost.
                 Leverage: Lighter keeps one leverage setting per market for the whole account, and a market nobody set
                 runs at Lighter's default (Bitcoin and Ether 20 times where 50 is allowed, HYPE 15 where 20 is, read on
                 6 December 2026; Zcash 15 where 20 is, 25 December). Before the first order that opens or adds on a market, the venue sets that
                 market to the highest leverage Lighter allows there (10,000 over its min_initial_margin_fraction, from
                 the market list), in cross margin, and records it in lighter-<mode>-leverage.json; it sets it again
                 when that highest changes, when the account index changes, or when the account read shows the market
                 at less (changed in Lighter's app). The sizes (sizing.fit) count each position's margin at that
                 leverage. If Lighter refuses the setting, no order is sent on that market (LeverageRefused).
Tests replace LighterClient with a fake; nothing in the tests talks to Lighter.
"""

from __future__ import annotations

import asyncio
import atexit
import json
import logging
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from fuze import keys
from fuze.config import read_json, write_json
from fuze.protocol import COINS, NAMES, label
from fuze.sizing import MAX_LEVERAGE
from fuze.venue import CHAIN_ID, HOSTS, SLIP_ADD, SLIP_REDUCE, TESTNET_SLIP, LeverageRefused, Venue, account_link, check_book

log = logging.getLogger("fuze")

# Lighter's request limit: a standard account gets 60 requests in a rolling minute, orders included. In a quiet minute
# the reads must leave about half of it for orders. Each coin's open orders are one request (Lighter's
# accountActiveOrders, per market), so they are read only as often as the budget allows:
#   the account                         every READ_EVERY_S (5 s)                          12 a minute
#   prices (the market list)            every PRICE_EVERY_S (30 s)                         2
#   coins under a take profit and stop loss (n of them): each every n x 5 s               12 in all, for any n
#   a coin with only an emergency stop: every GUARD_READ_S (60 s)                         1 each
# One short-term trade and emergency stops on the other five coins: 12 + 2 + 12 + 5 = 31; six short-term trades:
# 12 + 2 + 12 = 26 (their emergency stops are in the same read). Besides that, a coin's orders are read at once when
# the account read shows its position moved (a take profit, stop loss or emergency stop that fills moves it) and after
# every order of ours on it.
# What the slower check costs, with six pairs (each read every 30 s): a pair that FILLS is still seen at the next
# account read, at most 5 s later, because the position moves. What can go unseen for up to 30 s is an order that went
# WITHOUT a fill (cancelled on the exchange, or expired). Lighter cancels the other half of a filled pair itself (the
# two are grouped, one cancels the other); if it ever left the stop order of a filled take profit resting, that order
# is reduce-only, so it can only close part of what is held, never open or add, and it is found and cancelled when
# that coin's orders are next read (at most 5 s later, as the position moved).
READ_EVERY_S = 5.0  # the account
PRICE_EVERY_S = 30.0  # the market list's price: it places the emergency stop (20% away) and is read fresh for an order
TOKEN_LIFE_S, TOKEN_S = 600, 480.0  # the read token for open orders is asked for 10 minutes and renewed after 8
GUARD_READ_S = 60.0  # a coin with only an emergency stop resting: its open orders are read this often
READ_CAP = 45  # a busy step (six short-term trades opening at once is 39 requests, 47 on a first start, and all six
#                turning at once about 77) must not run into the limit: a read waits while 45 requests went out in the
#                last minute, so orders always have the last 15 of 60 (at most 49 went out in any minute, measured)
GUARD_SLIP = 0.04  # the emergency stop's worst price, past its trigger: it must fill in a fast market (Lighter checks
#                    a trigger order's price against its trigger, with a threshold it does not publish; its 5% bound
#                    from the mark price is for limit orders)
GUARD_TYPE = "stop-loss"  # how Lighter's order list names the emergency stop's order type
MAX_BODY = 4_000_000
CROSS = 0  # Lighter's margin mode "cross" (1 is isolated), as the account read shows a market's `margin_mode`


class Pace:
    """Lighter's request limit, kept on this side. A read (account, open orders, the market list, a transaction) waits
    while READ_CAP requests went out in the last minute; an order, a cancel or a take profit / stop loss never waits, it
    is only counted. So a step that sends many orders slows down instead of having one refused: a refused take profit /
    stop loss would close the short-term part it was for."""

    def __init__(self, clock=time.monotonic, sleep=time.sleep, cap=READ_CAP, window=60.0):
        self.clock, self.sleep, self.cap, self.window, self.t = clock, sleep, cap, window, []

    def _count(self) -> int:
        now = self.clock()
        self.t = [x for x in self.t if now - x < self.window]
        return len(self.t)

    def read(self, weight: int = 1) -> None:  # weight: what the request counts for (Hyperliquid's differ)
        while self._count() + weight > self.cap:
            self.sleep(max(0.05, self.t[0] + self.window - self.clock()))
        self.t += [self.clock()] * weight

    def send(self) -> None:
        self._count()
        self.t.append(self.clock())


class LighterClient:
    """Raw Lighter calls. Every error raised here is in plain words and never contains the key."""

    def __init__(self, net: str, account: int, key_index: int, key: str, opener=None):
        try:
            import lighter
            from lighter.signer_client import CreateOrderTxReq
        except ImportError:
            from fuze.config import pip_hint
            raise RuntimeError("trading on Lighter needs its SDK: " + pip_hint("mcp,lighter")) from None
        from fuze.agent import opener as tls_opener

        self.url, self.account_index, self.key_index = HOSTS[net], account, key_index
        self.http, self.Req = opener or tls_opener(), CreateOrderTxReq
        self.loop, self.token, self.token_t = asyncio.new_event_loop(), None, 0.0
        self.pace = Pace()

        async def make():  # the SDK's HTTP session wants a running event loop
            return lighter.SignerClient(url=self.url, account_index=account, api_private_keys={key_index: key},
                                        chain_id=CHAIN_ID[net])
        try:
            self.c = self.loop.run_until_complete(make())
            err = self.c.check_client()
        except Exception as e:  # never the text: it could quote the key
            self._close_partial(e)
            raise RuntimeError(f"the Lighter SDK could not use the stored {net} API key ({type(e).__name__}). A Lighter "
                               f"API private key is 64 hexadecimal characters (80 for an older one); enter it again with `fuze keys {net}`, "
                               "or register a new key on Lighter (https://docs.fuze.trade/lighter-setup.html).") from None
        atexit.register(self.close)  # a command that ends with the SDK's session open prints "unclosed client session"
        if err:
            self.close()
            raise RuntimeError(f"Lighter does not accept this API key for account {account} at key index {key_index}. "
                               f"Check both with `fuze keys {net}`.")

    def close(self) -> None:
        try:
            self.loop.run_until_complete(self.c.close())
        except Exception:
            pass

    def _close_partial(self, e: Exception) -> None:
        """The SDK opens its HTTP session before it checks the key; when its constructor fails, close that session
        (found on the failed constructor's frame) so no "unclosed client session" warning is left behind."""
        tb = e.__traceback__
        while tb:
            obj = tb.tb_frame.f_locals.get("self")
            api = getattr(obj, "api_client", None)
            if api is not None and hasattr(api, "close"):
                try:
                    self.loop.run_until_complete(api.close())
                except Exception:
                    pass
                return
            tb = tb.tb_next

    def tx(self, tx_hash: str) -> dict:
        """One transaction as Lighter shows it (public: no key, no order), or RuntimeError in plain words."""
        try:
            r = self.get("tx", by="hash", value=tx_hash)
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read(4096)).get("message") or f"HTTP {e.code}"
            except Exception:
                msg = f"HTTP {e.code}"
            raise RuntimeError(f"Lighter answered: {str(msg)[:120]}") from None
        if r.get("code") != 200:
            raise RuntimeError(f"Lighter answered: {str(r.get('message') or r.get('code'))[:120]}")
        return r

    def get(self, path: str, headers=None, **params) -> dict:
        self.pace.read()
        url = f"{self.url}/api/v1/{path}?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"Accept": "application/json", **(headers or {})})
        with self.http.open(req, timeout=10) as r:
            body = r.read(MAX_BODY + 1)
        if len(body) > MAX_BODY:
            raise ValueError("Lighter's answer is too large")
        return json.loads(body)

    def markets(self) -> list:
        return self.get("orderBookDetails").get("order_book_details") or []

    def best(self, market_id: int) -> tuple:
        """(best bid, best offer) now; 0 for a side with none."""
        b = self.get("orderBookOrders", market_id=market_id, limit=1)
        return tuple(_num((b.get(side) or [{}])[0].get("price")) for side in ("bids", "asks"))

    def account(self) -> dict:
        accounts = self.get("account", by="index", value=self.account_index).get("accounts") or []
        if not accounts:
            raise RuntimeError(f"Lighter has no account {self.account_index}")
        return accounts[0]

    def active_orders(self, market_id: int) -> list:
        if not self.token or time.time() - self.token_t > TOKEN_S:
            token, err = self.c.create_auth_token_with_expiry(TOKEN_LIFE_S, api_key_index=self.key_index)
            if err or not token:
                raise RuntimeError("could not make a read token for open orders")
            self.token, self.token_t = token, time.time()
        r = self.get("accountActiveOrders", headers={"authorization": self.token},
                     account_index=self.account_index, market_id=market_id)
        if r.get("code", 200) != 200:  # an error in an HTTP 200 is not "no orders": the pair would be taken for filled
            raise RuntimeError(f"Lighter answered: {r.get('message') or r.get('code')}")
        return r.get("orders") or []

    def _send(self, coro, what: str):
        """Sign and send one transaction. A 200 means accepted, not filled: the account read decides."""
        self.pace.send()
        _, resp, err = self.loop.run_until_complete(asyncio.wait_for(coro, 15))
        if err or resp is None or getattr(resp, "code", None) != 200:
            raise RuntimeError(f"{what} refused by Lighter: {str(err or getattr(resp, 'message', resp))[:160]}")
        return getattr(resp, "tx_hash", None)

    def market_order(self, market_id, client_index, base, price, is_ask, reduce_only):
        return self._send(self.c.create_market_order(market_index=market_id, client_order_index=client_index,
                                                     base_amount=base, avg_execution_price=price, is_ask=is_ask,
                                                     reduce_only=reduce_only), "market order")

    def tp_sl(self, market_id, base, is_ask, tp_trigger, tp_price, sl_trigger, sl_price):
        """A take profit and a stop loss, reduce-only, of this size, one cancels the other."""
        c = self.c

        def req(kind, trigger, price):
            return self.Req(MarketIndex=market_id, ClientOrderIndex=0, BaseAmount=base, Price=price, IsAsk=int(is_ask),
                            Type=kind, TimeInForce=c.ORDER_TIME_IN_FORCE_GOOD_TILL_TIME, ReduceOnly=1,
                            TriggerPrice=trigger, OrderExpiry=c.DEFAULT_28_DAY_ORDER_EXPIRY)
        return self._send(c.create_grouped_orders(grouping_type=c.GROUPING_TYPE_ONE_CANCELS_THE_OTHER, orders=[
            req(c.ORDER_TYPE_TAKE_PROFIT_LIMIT, tp_trigger, tp_price),
            req(c.ORDER_TYPE_STOP_LOSS_LIMIT, sl_trigger, sl_price)]), "take profit and stop loss")

    def stop_order(self, market_id, client_index, base, is_ask, trigger, price):
        """One stop loss, reduce-only, of this size: a market order, never worse than `price`, once the mark price
        reaches `trigger`."""
        return self._send(self.c.create_sl_order(market_index=market_id, client_order_index=client_index,
                                                 base_amount=base, trigger_price=trigger, price=price, is_ask=is_ask,
                                                 reduce_only=True), "emergency stop")

    def cancel_order(self, market_id, order_index):
        return self._send(self.c.cancel_order(market_index=market_id, order_index=order_index), "cancel")

    def leverage(self, market_id, leverage: int):
        """Set one market to `leverage` times in cross margin, for the whole account (Lighter keeps one setting per
        market). The SDK sends it as the initial margin fraction 10,000 / leverage, in ten-thousandths."""
        return self._send(self.c.update_leverage(market_index=market_id, margin_mode=self.c.CROSS_MARGIN_MODE,
                                                 leverage=leverage), "leverage")


def connect(cfg, net: str) -> LighterClient:
    """A client for `net` with the stored key. Raises RuntimeError in plain words when something is missing."""
    acct = cfg[f"{net}_account"]
    if acct is None:
        raise RuntimeError(f"no Lighter {net} account index is set: run `fuze keys {net}` in a terminal")
    key = keys.load(net)
    if not key:
        raise RuntimeError(f"no Lighter {net} API key is stored: run `fuze keys {net}` in a terminal")
    try:
        key = keys.clean(key)  # a key stored by an older version may have the wrong length: say so before the SDK
    except ValueError:
        raise RuntimeError(f"the stored {net} API key is not a Lighter API private key (those are 64 hexadecimal "
                           f"characters, or 80 for an older one): enter it again with `fuze keys {net}` in a terminal") from None
    if keys.old(key):
        log.warning(keys.OLD_NOTE.format(net=net))
    return LighterClient(net, acct, cfg[f"{net}_key_index"], key)


def confirm(net: str, account: int, key_index: int, secret: str) -> None:
    """Raise RuntimeError unless Lighter knows this key as the API key at this index of this account. The SDK compares the
    key's public half with the one Lighter shows; the key itself never leaves this machine."""
    LighterClient(net, account, key_index, secret).close()


def _num(v, default=0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    return x if math.isfinite(x) else default


def facts(d: dict) -> dict:
    """One market of Lighter's public list: what the agent needs to trade it, and to judge a market outside COINS."""
    cfg, px = d.get("market_config") or {}, _num(d.get("mark_price")) or _num(d.get("last_trade_price"))
    return {"id": int(d["market_id"]), "sd": int(d["size_decimals"]), "pd": int(d["price_decimals"]),
            "min_base": _num(d.get("min_base_amount")), "min_quote": _num(d.get("min_quote_amount")),
            "imf": int(_num(d.get("min_initial_margin_fraction"))),
            "px": _num(d.get("last_trade_price")) or _num(d.get("mark_price")) or None, "mark": px,
            "off": ("it is closed for trading there" if d.get("status", "active") != "active" or d.get("is_frozen") else
                    "only closing orders are taken there" if cfg.get("force_reduce_only") else
                    "it takes isolated margin only" if cfg.get("market_margin_mode") else ""),
            "vol": _num(d.get("daily_quote_token_volume")), "oi": _num(d.get("open_interest")) * px,  # one side
            "fee": _num(d.get("taker_fee")) / 100}


def pick(rows: list, names: dict) -> dict:
    """{our name: facts} of these markets ({Lighter's name: ours}). Of one listed twice, as after a market was closed and
    listed again under a new number, the one that trades."""
    m = {}
    for d in rows:
        c = names.get(d.get("symbol"))
        if c and (c not in m or m[c]["off"]):
            try:
                m[c] = facts(d)
            except (AttributeError, KeyError, TypeError, ValueError):  # an odd entry of another market: not listed
                if c in COINS:
                    raise
    return m


class LighterVenue(Venue):
    live, settle_s = True, 1.5  # a standard Lighter account's market order waits about 300 ms

    def __init__(self, client, store: Path, clock=time.time, net="testnet", index=None, extra=None):
        self.extra = dict(extra or {})
        self.c, self.path, self.clock, self.net, self.index = client, Path(store), clock, net, index
        if net == "testnet":
            self.slip = TESTNET_SLIP
        self.pairs = read_json(self.path, {}) or {}  # coin -> the protective pair we placed {"id", "units", "tp", "sl"}
        self.gpath = self.path.with_name(self.path.stem + "-guards.json")
        self.guards = read_json(self.gpath, {}) or {}  # coin -> the emergency stop we placed {"units", "stop", "ref", "t"}
        self.lpath = self.path.with_name(self.path.stem + "-leverage.json")
        self.levs = {c: r for c, r in (read_json(self.lpath, {}) or {}).items()  # coin -> the leverage we set
                     if isinstance(r, dict)}  # {"market", "leverage", "account", "t", "tx"}
        self.lev_said = set()  # coins whose leverage the account read showed changed, said once a run
        self.o_seen = {}  # coin -> when its open orders were last read
        self.dirty = set()  # coins with an order of ours sent since their orders were last read
        self.held = {}  # the positions at the last account read: a coin whose position moved has its orders read
        self.failed = -math.inf  # when the market list last did not answer for a price
        self.shut = {}  # market outside COINS whose open orders could not be read -> when they are asked for again
        self.m, self.m_t, self.cache, self.cache_t, self.seen, self.absent = {}, 0.0, None, 0.0, {}, []
        self._markets()
        if self.absent:
            log.warning("Lighter %s lists no %s market: the agent does not trade %s there.", net,
                        " or ".join(self.absent), "it" if len(self.absent) == 1 else "them")
        self.client_index = int(clock() * 1000)  # unique per order, also across restarts

    # --- reading ------------------------------------------------------------------------------------------------
    def _markets(self) -> None:
        """Each coin's market, found by its symbol in Lighter's own market list, on mainnet and testnet alike (their
        market numbers differ: Bitcoin is 1 on mainnet, 4096 on testnet). A coin the list does not have is not traded
        on this network (`absent`); a market once found is kept, so a position on it never drops out of the account."""
        m = pick(self.c.markets(), self.symbols())
        gone = {c: {**f, "off": "this exchange no longer lists it"} for c, f in self.m.items() if c in self.extra}
        m = {**{c: f for c, f in self.m.items() if c in COINS}, **gone, **m}
        if not m:
            raise RuntimeError(f"Lighter's market list has none of the markets FUZE trades ({', '.join(COINS)})")
        self.m, self.m_t, self.absent, self.silent = m, self.clock(), [c for c in COINS if c not in m], False

    def price(self, coin: str, fresh: bool = False) -> float | None:
        if fresh or self.clock() - self.m_t > PRICE_EVERY_S:
            mark = (self.seen.get(coin) or {}).get("mark")  # of what is held, from the last account read
            try:
                if mark and self.clock() - self.failed < PRICE_EVERY_S:
                    return mark
                self._markets()
            except Exception:  # without the list what is held can still be closed, at the price of its own value
                if not mark:
                    raise
                self.failed = self.clock()
                return mark
        return self.m[coin]["px"] if coin in self.m else None

    def _market(self, coin: str) -> dict:
        if coin not in self.m:
            raise ValueError(f"Lighter {self.net} lists no {coin} market: FUZE does not trade {coin} there")
        return self.m[coin]

    def top(self, coin: str) -> int:
        """The highest leverage Lighter allows on this coin's market, in whole times: 10,000 over the market's
        min_initial_margin_fraction (in ten-thousandths), or sizing.MAX_LEVERAGE when the market list gives none."""
        imf = self._market(coin)["imf"]
        return max(1, 10_000 // imf if imf > 0 else int(MAX_LEVERAGE.get(coin, 1)))

    def _leverage(self, coin: str) -> None:
        """Before an order that opens or adds on this coin: its market at the highest leverage Lighter allows, cross
        margin. Sent once and recorded; sent again when that highest, the market or the account changed, or when the
        account read dropped the record. A refusal raises LeverageRefused, so the order is never sent."""
        mk, lev = self._market(coin), self.top(coin)
        want = {"market": mk["id"], "leverage": lev, "account": self.index}
        if all((self.levs.get(coin) or {}).get(k) == v for k, v in want.items()):
            return
        try:
            tx = self.c.leverage(mk["id"], lev)
        except Exception as e:  # refused, or no answer: either way no order on this market until it is set
            raise LeverageRefused(
                f"Lighter did not set the {NAMES[coin]} market to {lev} times leverage in cross margin "
                f"({str(e)[:160]}), so no {coin} position is opened. On Lighter the {coin} market must be in cross "
                f"margin (it cannot be switched while a position or order rests on it), and your API key must be "
                f"allowed to trade {coin}.") from None
        self.levs[coin] = {**want, "t": self.clock(), "tx": tx}
        write_json(self.lpath, self.levs)
        log.info("Lighter %s: the %s market is set to %d times leverage, cross margin, the highest Lighter allows "
                 "there.", self.net, label(coin), lev)

    def flatten(self) -> list:
        self.m_t = -math.inf  # a close is priced from a price read now, not one up to PRICE_EVERY_S old
        return super().flatten()

    def _ours(self, coin: str) -> tuple:
        """Our orders resting on this coin (reduce-only with a trigger price): (the scalp part's take profit and stop
        loss, the emergency stop). One request."""
        mine = [o for o in self.c.active_orders(self._market(coin)["id"])
                if o.get("reduce_only") and _num(o.get("trigger_price")) > 0]
        self.o_seen[coin] = self.clock()
        self.dirty.discard(coin)
        self.shut.pop(coin, None)
        return ([o for o in mine if o.get("type") != GUARD_TYPE], [o for o in mine if o.get("type") == GUARD_TYPE])

    def account(self, fresh: bool = False) -> dict:
        now = self.clock()
        if self.cache and not fresh and now - self.cache_t < READ_EVERY_S:
            return self.cache
        if self.extra and now - (self.tried if self.silent else self.m_t) > PRICE_EVERY_S:
            self.relist()  # what decides whether a market outside COINS is opened
        a = self.c.account()
        ids = {v["id"]: c for c, v in self.m.items()}
        pos, self.seen = {}, {}
        for p in a.get("positions") or []:
            coin = ids.get(p.get("market_id"))
            units = _num(p.get("position")) * (-1 if int(p.get("sign") or 1) < 0 else 1)
            if coin:
                self._lev_check(coin, p)
            if coin and units:
                pos[coin] = units
                value = _num(p.get("position_value"))  # the mark for display; the average entry sets the agent's own
                # take profit and stop loss at horizon 1 (follow.own_levels). Fields as Lighter's docs name them
                self.seen[coin] = {"entry": _num(p.get("avg_entry_price")) or None,
                                   "mark": value / abs(units) if value > 0 else self.m[coin]["px"]}
        brackets, guards, unread = {}, {}, {}
        every = READ_EVERY_S * max(1, sum(1 for c in self.m if c in self.pairs))  # see the request limit, at the top
        for coin in self.m:
            pair, g = self.pairs.get(coin), self.guards.get(coin)
            if not pair and not g:
                continue
            due = (coin in self.dirty or pos.get(coin, 0.0) != self.held.get(coin, 0.0)
                   or now - self.o_seen.get(coin, -1e18) >= (every if pair else GUARD_READ_S))
            if not due:  # read within its interval, nothing of ours sent on it since, its position unchanged
                if pair:
                    brackets[coin] = pair["id"]
                if g:
                    guards[coin] = dict(g)
                continue
            try:
                if now < self.shut.get(coin, 0):
                    raise OSError("asked a moment ago")
                self.shut.pop(coin, None)
                shown, stop = self._ours(coin)
                if pair and not shown and pos.get(coin) and pos[coin] == self.held.get(coin):  # gone, yet the position did
                    shown, stop = self._ours(coin)  # not move: asked once more before the position is closed for it
            except Exception:
                if coin not in self.extra:
                    raise
                # each market's orders are a request of their own: one that fails outside COINS never stops the rest. What
                # was known of them stands, decide() leaves the market as it is, and it is asked again PRICE_EVERY_S later
                unread[coin], shown, stop = False, pair, g
                self.shut.setdefault(coin, now + PRICE_EVERY_S)
            if pair:
                if shown:
                    brackets[coin] = pair["id"]
                else:  # gone: one of the pair filled (the other is cancelled with it), or it was cancelled
                    self.pairs.pop(coin)
                    write_json(self.path, self.pairs)
            if g and stop:
                guards[coin] = dict(g)
            elif g:  # gone: it filled, Lighter let it expire, or it was cancelled on the exchange
                self.guards.pop(coin)
                write_json(self.gpath, self.guards)
            elif stop:  # ours without its record (the file was lost): shown as an old one of no size, so the agent
                # removes it or places its own in its stead (unguard cancels every stop of ours on the coin)
                guards[coin] = {"units": 0.0, "stop": _num(stop[0].get("trigger_price")), "ref": 0.0, "t": 0.0}
        self.held = pos
        # what is there that is not ours, for a mode change (cli.switch_mode): positions in markets the agent does not know and,
        # while none of our own rest, any order. Lighter does not document what each count holds, so any of them above 0 counts
        rows = a.get("positions") or []
        others = sum(1 for p in rows if _num(p.get("position")) and p.get("market_id") not in ids)
        if not brackets and not guards:
            others += int(sum(_num(x.get(f)) for x in (a, *rows) for f in ("total_order_count", "pending_order_count",
                                                                           "open_order_count", "position_tied_order_count")))
        self.cache, self.cache_t = {"balance": _num(a.get("total_asset_value")), "positions": pos,
                                    "brackets": brackets, "guards": guards, "absent": list(self.absent),
                                    "leverage": {c: self.top(c) for c in self.m}, **self.beside(),
                                    **({"others": others} if others else {}),
                                    **({"unread": unread} if unread else {})}, now
        return self.cache

    def _lev_check(self, coin: str, p: dict) -> None:
        """The account read lists each market the account has settings for, with its initial margin fraction (in
        percent: "2.00" is 200 ten-thousandths, 50 times) and margin mode. A market we set that now shows less leverage
        or isolated margin (changed in Lighter's app) loses its record, so it is set again before the next order that
        opens or adds there."""
        rec = self.levs.get(coin)
        if not rec:
            return
        lev = rec.get("leverage")
        shown = round(_num(p.get("initial_margin_fraction")) * 100)  # a field Lighter leaves out reads as 0: no change
        if isinstance(lev, int) and lev > 0 and int(_num(p.get("margin_mode"))) == CROSS and shown <= 10_000 // lev:
            return
        self.levs.pop(coin)
        write_json(self.lpath, self.levs)
        if coin not in self.lev_said:
            self.lev_said.add(coin)
            log.warning("Lighter shows the %s market at another leverage or margin mode than the agent set (%s%%, "
                        "margin mode %s): it is set to the highest Lighter allows, cross margin, again before the "
                        "next order that opens or adds there.", label(coin), p.get("initial_margin_fraction"),
                        p.get("margin_mode"))

    def link(self):
        return account_link(self.net, self.index)

    def book(self) -> dict:
        return dict(self.seen)

    # --- sizes --------------------------------------------------------------------------------------------------
    def _base(self, coin: str, units: float) -> int:
        """Units in Lighter's integer size units, rounded toward zero (1e-6: 0.59999999 is 0.6)."""
        return int(math.floor(abs(units) * 10 ** self._market(coin)["sd"] + 1e-6))

    def _px(self, coin: str, px: float) -> int:
        return int(round(px * 10 ** self._market(coin)["pd"]))

    def round(self, coin: str, units: float) -> float:
        if coin not in self.m:  # no market here: nothing of it can be traded
            return 0.0
        return math.copysign(self._base(coin, units) / 10 ** self.m[coin]["sd"], units)

    def tradable(self, coin: str, units: float, px) -> bool:
        if coin not in self.m:
            return False
        m, units = self.m[coin], abs(self.round(coin, units))
        return units > 0 and units >= m["min_base"] - 1e-12 and units * (px or m["px"] or 0) >= m["min_quote"] - 1e-9

    def smallest(self, coin: str, px: float) -> float:
        """The smallest order Lighter takes on this coin at this price, in units."""
        m = self.m[coin]
        step = 10 ** -m["sd"]
        return math.ceil(max(m["min_base"], m["min_quote"] * 1.05 / px) / step - 1e-9) * step

    # --- orders -------------------------------------------------------------------------------------------------
    def market(self, coin: str, units: float, ref_px, worst=None, reduce_only: bool = False):
        base = self._base(coin, units)
        if base <= 0:
            raise ValueError(f"{coin} order of {units} is smaller than Lighter's size step")
        if not reduce_only:  # opens or adds: its market at the highest leverage first (a close needs none)
            if coin in self.extra:
                check_book(coin, *self.c.best(self.m[coin]["id"]))
            self._leverage(coin)
        if worst is None:
            worst = self.worst(ref_px or self.price(coin, fresh=True), units, reduce_only)
        self.client_index += 1
        self.cache = None
        self.dirty.add(coin)
        return self.c.market_order(self.m[coin]["id"], self.client_index, base, self._px(coin, worst),
                                   units < 0, bool(reduce_only))

    def protect(self, coin: str, units: float, tp: float, sl: float, id) -> str | None:
        base = self._base(coin, units)
        if base <= 0:
            raise ValueError(f"{coin} take profit / stop loss of {units} is smaller than Lighter's size step")
        away = -1 if units > 0 else 1  # a long is closed by selling: its limit prices sit under the triggers
        self.pairs[coin] = {"id": id, "units": units, "tp": tp, "sl": sl}
        write_json(self.path, self.pairs)  # first: a pair that was sent but not recorded would be left behind
        self.cache = None
        self.dirty.add(coin)
        return self.c.tp_sl(self.m[coin]["id"], base, units > 0, self._px(coin, tp),
                            self._px(coin, tp * (1 + away * SLIP_ADD)), self._px(coin, sl),
                            self._px(coin, sl * (1 + away * SLIP_REDUCE)))

    def cancel(self, coin: str) -> None:
        if coin not in self.m:
            return
        for o in self._ours(coin)[0]:
            self.c.cancel_order(self.m[coin]["id"], int(o["order_index"]))
        if self.pairs.pop(coin, None) is not None:
            write_json(self.path, self.pairs)
        self.cache = None
        self.dirty.add(coin)

    def guard(self, coin: str, units: float, stop: float, ref: float) -> str | None:
        base = self._base(coin, units)
        if base <= 0:
            raise ValueError(f"{coin} emergency stop of {units} is smaller than Lighter's size step")
        self.unguard(coin)  # ponytail: cancelled, then placed, so for about a second none rests; placing first would
        #                     leave two reduce-only stops for more than the position, which Lighter may refuse
        pd = 10 ** self._market(coin)["pd"]
        stop = self._px(coin, stop) / pd
        away = -1 if units > 0 else 1  # a long is closed by selling: its worst price sits under the trigger
        self.client_index += 1
        self.guards[coin] = {"units": units, "stop": stop, "ref": ref, "t": self.clock()}
        write_json(self.gpath, self.guards)  # first: a stop that was sent but not recorded would not be shown
        self.cache = None
        self.dirty.add(coin)
        return self.c.stop_order(self.m[coin]["id"], self.client_index, base, units > 0, self._px(coin, stop),
                                 self._px(coin, stop * (1 + away * GUARD_SLIP)))

    def unguard(self, coin: str) -> bool:
        if coin not in self.m:
            return False
        resting = self._ours(coin)[1]  # every stop-loss order of ours on this coin, recorded or not
        for o in resting:
            self.c.cancel_order(self.m[coin]["id"], int(o["order_index"]))
        if self.guards.pop(coin, None) is not None:
            write_json(self.gpath, self.guards)
        self.cache = None
        self.dirty.add(coin)
        return bool(resting)

    def mark(self, prices: dict) -> None:
        pass