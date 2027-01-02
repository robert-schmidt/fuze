"""Hyperliquid (hyperliquid.xyz), modes "testnet" and "mainnet" when the setting `exchange` is "hyperliquid". The testnet
rehearsal (`fuze rehearse`) runs this order path end to end before mainnet unlocks on a machine.

Two layers, as in lighter_venue:
  HyperliquidClient  the raw calls. Reads and orders go over the standard library to Hyperliquid's public API (/info and
                     /exchange); each action is signed on this machine by the signing code of Hyperliquid's official SDK
                     (package hyperliquid-python-sdk, module `hyperliquid`), imported only here. The key is an API wallet's: it
                     can trade for the account that approved it and cannot withdraw. It never leaves this object.
  HyperliquidVenue   the venue interface (venue.py).
What is different from Lighter:
  - Nothing is kept on disk. Every order of ours carries a tag (its client order id, which Hyperliquid shows with the
    order): what it is (take profit, stop loss, emergency stop) and the call it is for. What rests is read back from the
    exchange alone; an order without our tag is never touched.
  - The two halves of a pair are two reduce-only trigger orders. Hyperliquid does not document that one cancels the
    other, so a pair counts as resting only while BOTH do: with one gone the agent takes the call as over, cancels the
    other and closes what is left. When a position closes, Hyperliquid cancels what reduce-only orders remain on it.
  - The balance: an account in Unified mode (the app's standard) keeps it in the spot state, where USDC's total counts
    the open profit; in Standard mode it is the perps account value. Portfolio margin is refused (it can borrow).
  - Prices are Hyperliquid's own, a little apart from the signal's: account() gives them as "prices" (follow.decide).
  - An API wallet cannot be restricted to markets and lasts at most 180 days (`expires`, said when it is near).
Tests replace HyperliquidClient.post with a fake exchange; nothing in the tests talks to Hyperliquid.
"""

from __future__ import annotations

import json
import logging
import math
import time
import urllib.error
import urllib.request

from fuze import __version__, keys
from fuze.follow import GUARD_FRAC
from fuze.lighter_venue import Pace, _num
from fuze.protocol import COINS, NAMES, label
from fuze.sizing import TAKER_FEE
from fuze.venue import HYPERLIQUID_HOSTS, SLIP_REDUCE, TESTNET_SLIP, LeverageRefused, Venue, account_link, check_book

log = logging.getLogger("fuze")

# Hyperliquid's request limit: 1,200 of weight a minute from one address on the internet; an account read here is 24
# (the state 2, the prices 2, the open orders 20) or 26 (Unified: the spot state 2), one every 5 s. With the mode and the
# market list about 350 a minute; about 440 when markets of a builder exchange are followed (its state and prices 2 each a
# read, its lists 40 a minute), also while one is held, as the open orders of all exchanges are one request (_orders).
READ_EVERY_S = 5.0
MODE_EVERY_S = 60.0  # the account mode and the market list, 20 each: read again this often
WEIGHT = {"clearinghouseState": 2, "spotClearinghouseState": 2, "allMids": 2, "l2Book": 2, "orderStatus": 2, "userRole": 60}  # else 20
WEIGHT_CAP = 1000  # a read waits while this much went out in the last minute, so orders always have the rest
EXPIRES_MS = 15_000  # an action that reaches the exchange later than this is refused there ...
OPEN_MS = 4_000  # ... and an order that can add to a position after this: about when agent.read_back calls it not filled, so
#                  none fills behind our back. A close or a stop may still come late: it only reduces
STOP_SLIP = 0.10  # a triggered stop's worst price, past its trigger: Hyperliquid's own tolerance for market stops
MIN_USD = 10.0  # Hyperliquid's smallest order
# ... and the smallest position opened here: whether the minimum of a trigger order counts at its worst price (an
# emergency stop's is 28% under the price) is not documented, and $15 is over $10 either way
MIN_OPEN_USD = 15.0
EXPIRY_NEAR_S = 14 * 86400.0  # an API wallet that ends within this is said at each start, then once a day
MAX_BODY = 4_000_000
BORROWS = ("your Hyperliquid account is in portfolio margin, which can borrow against what it holds: switch it to Unified or "
           "Standard in Hyperliquid's app (the account mode, at the top right of the order form)")
TAG = 0xF02E  # in front of every client order id of ours
MARKET, TP, SL, GUARD = 0, 1, 2, 3
# The builder exchanges this release trades on, beside Hyperliquid's own list. Each sets its own prices, so a new one comes
# in a release, as a signing key does, never over the network
DEXES = ("xyz",)
DOWN_S = 30.0  # one that does not answer is asked again only this much later: each try can take 10 s from the six coins ...
DOWN_MAX_S = 300.0  # ... and after twice as long each time it still does not, up to this, while all that is held there is known to
#                     rest under its take profit and stop loss (`loose`)
ALL = "ALL_DEXS"  # asks for the open orders of every exchange at once. Not in Hyperliquid's documentation (it answered on
#                   2 January 2027), so an answer without it, or one that misses what is held, is not relied on (_orders)
NO_MATCH = "could not immediately match"  # an order nothing was found for within its worst price: not filled, no refusal
NO_ORDER = "never placed, already canceled, or filled"  # a cancel that came late


def tag(kind: int, call: int, ms: int) -> str:
    """A client order id of ours, 128 bits: TAG (16), the kind (8), the call's id (56), the time in ms (48)."""
    return f"0x{TAG << 112 | kind << 104 | (call & (1 << 56) - 1) << 48 | ms & (1 << 48) - 1:032x}"


def untag(cloid) -> tuple | None:
    """(kind, call id) of a client order id of ours, else None."""
    try:
        n = int(cloid, 16)
    except (TypeError, ValueError):
        return None
    return (n >> 104 & 0xFF, n >> 48 & (1 << 56) - 1) if n >> 112 == TAG else None


class HyperliquidClient:
    """Raw Hyperliquid calls. Every error raised here is in plain words and never contains the key."""

    def __init__(self, net: str, address: str, key: str, opener=None, clock=time.time):
        try:
            from eth_account import Account
            from hyperliquid.utils import signing
        except ImportError:
            from fuze.config import pip_hint
            raise RuntimeError("trading on Hyperliquid needs its SDK: " + pip_hint("mcp,hyperliquid")) from None
        from fuze.agent import opener as tls_opener

        self.net, self.url, self.address, self.signing = net, HYPERLIQUID_HOSTS[net], address.lower(), signing
        self.http, self.clock, self.pace = opener or tls_opener(), clock, Pace(cap=WEIGHT_CAP)
        self.nonce, self.skew_ms, self.vault, self.expires = 0, 0, None, None
        try:
            self.wallet = Account.from_key("0x" + key.removeprefix("0x"))
        except Exception as e:  # never the text: it could quote the key
            raise RuntimeError(f"the stored {net} key is not a private key ({type(e).__name__}): enter it again with "
                               f"`fuze keys {net}`.") from None
        self.key_index = self.wallet.address.lower()  # the API wallet's own address (public), in the place of a key index
        self._check()

    def _check(self) -> None:
        """The account exists, and this key is an API wallet it approved. The account of an API wallet that trades for
        a sub-account is its master: orders then name the sub-account (`vault`)."""
        net = self.net
        if self.key_index == self.address:
            raise RuntimeError("that is the private key of the account itself, which can move all of its money. FUZE takes "
                               "only an API wallet's key, which cannot withdraw: make one on Hyperliquid's API page "
                               "(https://docs.fuze.trade/hyperliquid-setup.html).")
        role = self.info("userRole", user=self.address)
        kind, data = role.get("role"), role.get("data") or {}
        if kind == "agent":
            raise RuntimeError(f"{self.address} is an API wallet's address. Enter the address of the account it trades "
                               f"for: {data.get('user')}.")
        if kind not in ("user", "subAccount"):
            raise RuntimeError(f"Hyperliquid has no account {self.address} on {net} yet: put money on it first "
                               "(https://docs.fuze.trade/hyperliquid-setup.html)." if kind == "missing" else
                               f"{self.address} is a {kind} on Hyperliquid, not an account of your own.")
        owner = self.address
        if kind == "subAccount":
            owner, self.vault = str(data.get("master")).lower(), self.address
        mine = self.info("userRole", user=self.key_index)
        if mine.get("role") != "agent" or str((mine.get("data") or {}).get("user")).lower() != owner:
            raise RuntimeError(f"this key is not an API wallet that {owner} approved on Hyperliquid {net}, or its time ran "
                               f"out. Make one on Hyperliquid's API page, then `fuze keys {net}`.")
        for a in self.info("extraAgents", user=owner) or []:
            if str(a.get("address")).lower() == self.key_index and _num(a.get("validUntil")):
                self.expires = a["validUntil"] / 1000

    def post(self, path: str, body: dict):
        req = urllib.request.Request(self.url + path, json.dumps(body).encode(), {
            "Content-Type": "application/json", "User-Agent": f"fuze-agent/{__version__}"})
        try:
            with self.http.open(req, timeout=10) as r:
                raw = r.read(MAX_BODY + 1)
        except urllib.error.HTTPError as e:  # an OSError: whether an order went through is for the account read to say
            raise OSError(f"Hyperliquid answered HTTP {e.code}" + (" (too many requests)" if e.code == 429 else "")) from None
        if len(raw) > MAX_BODY:
            raise ValueError("Hyperliquid's answer is too large")
        return json.loads(raw)

    def info(self, what: str, **params):
        self.pace.read(WEIGHT.get(what, 20))
        return self.post("/info", {"type": what, **params})

    def act(self, action: dict, what: str) -> list:
        """Sign and send one action. Returns its statuses, one per order or cancel ([] for an action without). Raises
        when Hyperliquid refused the whole of it; one order's refusal is in its status."""
        self.pace.send()
        now = int(self.clock() * 1000 + self.skew_ms)
        self.nonce = max(now, self.nonce + 1)  # never used twice, also for two actions in one millisecond
        until = now + (EXPIRES_MS if all(o["r"] for o in action.get("orders", [])) else OPEN_MS)
        sig = self.signing.sign_l1_action(self.wallet, action, self.vault, self.nonce, until, self.net == "mainnet")
        r = self.post("/exchange", {"action": action, "nonce": self.nonce, "signature": sig, "vaultAddress": self.vault,
                                    "expiresAfter": until})
        if not isinstance(r, dict) or r.get("status") != "ok":
            said = str(r.get("response") if isinstance(r, dict) else r)[:160]
            raise RuntimeError(f"{what} refused by Hyperliquid: {said}" + (
                f" Your API wallet is no longer approved there (one lasts at most 180 days): make a new one on "
                f"Hyperliquid's API page, then `fuze keys {self.net}`." if "does not exist" in said else ""))
        resp = r.get("response")
        return ((resp.get("data") or {}).get("statuses") or []) if isinstance(resp, dict) else []

    def order(self, asset: int, buy: bool, size: float, price: float, kind: dict, reduce_only: bool, cloid: str) -> dict:
        """One order as Hyperliquid takes it."""
        w = self.signing.float_to_wire
        if "trigger" in kind:
            kind = {"trigger": {**kind["trigger"], "triggerPx": w(kind["trigger"]["triggerPx"])}}
        return {"a": asset, "b": buy, "p": w(price), "s": w(size), "r": reduce_only, "t": kind, "c": cloid}

    def orders(self, orders: list, what: str) -> list:
        return self.act({"type": "order", "orders": orders, "grouping": "na"}, what)

    def cancel(self, cancels: list) -> None:
        for s in self.act({"type": "cancel", "cancels": cancels}, "cancel"):
            if isinstance(s, dict) and NO_ORDER not in str(s.get("error")):
                raise RuntimeError(f"cancel refused by Hyperliquid: {str(s.get('error'))[:160]}")

    def leverage(self, asset: int, leverage: int) -> None:
        self.act({"type": "updateLeverage", "asset": asset, "isCross": True, "leverage": leverage}, "leverage")

    def tx(self, cloid: str) -> dict:
        """One order of this account as Hyperliquid's own record shows it (modes.confirm_on_testnet), else RuntimeError."""
        r = self.info("orderStatus", user=self.address, oid=cloid)
        o = ((r.get("order") or {}).get("order") or {}) if r.get("status") == "order" else {}
        if o.get("cloid") != cloid:
            raise RuntimeError(f"Hyperliquid answered: {str(r.get('status'))[:60]}")
        return {"account_index": self.address, "api_key_index": self.key_index, "queued_at": o.get("timestamp")}


def connect(cfg, net: str) -> HyperliquidClient:
    """A client for `net` with the stored key. Raises RuntimeError in plain words when something is missing."""
    address, key = cfg[f"{net}_address"], keys.load(net, "hyperliquid")
    if address is None:
        raise RuntimeError(f"no Hyperliquid {net} account address is set: run `fuze keys {net}` in a terminal")
    if not key:
        raise RuntimeError(f"no Hyperliquid {net} API wallet key is stored: run `fuze keys {net}` in a terminal")
    return HyperliquidClient(net, address, key)


def confirm(net: str, address: str, secret: str) -> None:
    """Raise RuntimeError unless this is the key of an API wallet that this account approved. The key never leaves this
    machine: only the two public addresses are asked about."""
    HyperliquidClient(net, address, secret)


def dex_of(sym: str) -> str:
    """The builder exchange in a market's name there ("xyz:GOLD"), "" for Hyperliquid's own list."""
    return sym.split(":")[0] if ":" in sym else ""


def facts(d: dict, x: dict, number: int, collateral=0) -> dict:
    """One market of Hyperliquid's public lists (its entry and its figures), to judge and trade a market outside COINS. A
    builder's market pays twice the fee at the usual `deployerFeeScale` of 1, and a tenth of that in growth mode
    (Hyperliquid's fee page)."""
    sym, px = d["name"], _num(x.get("markPx"))
    share = _num(d.get("deployerFeeScale"), 1.0)
    scale = (1 + share if share < 1 else 2 * share) if dex_of(sym) else 1
    return {"id": number, "sym": sym, "sd": int(d["szDecimals"]), "lev": int(d["maxLeverage"]),
            "off": ("it is closed for trading there" if d.get("isDelisted") else
                    "it takes isolated margin only" if d.get("onlyIsolated") or d.get("marginMode") else
                    "it is not held in USDC" if collateral else ""),
            "mark": _num(x.get("midPx")) or px, "vol": _num(x.get("dayNtlVlm")),
            "oi": _num(x.get("openInterest")) / 2 * px,  # halved: whether it counts both sides is not documented
            "fee": TAKER_FEE["hyperliquid"] * scale * (0.1 if d.get("growthMode") == "enabled" else 1)}


def lists(info, symbols: dict) -> dict:
    """{our name: facts} of these markets ({Hyperliquid's name: ours}) from its public lists. info: (what, **params)."""
    out, dexes, offset = {}, {dex_of(s) for s in symbols}, {"": 0}
    if dexes - {""}:  # a builder exchange's order numbers start at 100,000 + 10,000 x its place in this list
        offset.update({d["name"]: 100_000 + 10_000 * i for i, d in enumerate(info("perpDexs")) if d and d["name"] in DEXES})
    for dex in sorted(dexes & set(offset)):
        meta, ctxs = info("metaAndAssetCtxs", **({"dex": dex} if dex else {}))
        for i, (d, x) in enumerate(zip(meta["universe"], ctxs)):
            if d["name"] in symbols:
                out[symbols[d["name"]]] = facts(d, x, offset[dex] + i, _num(meta.get("collateralToken")))
    return out


class HyperliquidVenue(Venue):
    exchange = "hyperliquid"
    live, settle_s = True, 1.0  # a block is well under a second; the state read follows it

    def __init__(self, client, clock=time.time, net="testnet", extra=None):
        self.extra = dict(extra or {})
        self.c, self.clock, self.net, self.index = client, clock, net, client.address
        if net == "testnet":
            self.slip = TESTNET_SLIP
        self.m, self.absent, self.unified, self.m_t, self.warned = {}, [], False, 0.0, -math.inf
        self.cache, self.cache_t, self.rows, self.state_ms = None, 0.0, [], {}
        self.px, self.held, self.seen, self.fills, self.levs, self.last_ms = {}, {}, {}, {}, set(), 0
        self.bal = 0.0
        self.was = {}  # the pairs at the last account read, also after an order dropped the cache
        self.last, self.down = {}, {}  # (read, builder exchange) -> its last answer; one that does not answer -> since when
        self.wait, self.did = {}, {}  # builder exchange -> how long it is left alone; market there -> what our orders filled
        #                               since its state was last read, by the exchange's own answers to them [(units, price)]
        self.sure = {}  # market outside COINS -> its order number, once that was seen to act on it (_leverage)
        self._markets()
        if self.absent:
            log.warning("Hyperliquid %s has no %s market the agent can trade in cross margin: it does not trade %s there.",
                        net, " or ".join(self.absent), "it" if len(self.absent) == 1 else "them")

    # --- reading ------------------------------------------------------------------------------------------------
    def _markets(self) -> None:
        """Each coin's market by its name in Hyperliquid's list (the numbers differ per network: Bitcoin is 0 on
        mainnet, 3 on testnet), and the account's mode. A market that is delisted or takes isolated margin only is not
        traded (`absent`)."""
        m = {}
        for i, d in enumerate(self.c.info("meta").get("universe") or []):
            if d.get("name") in COINS and not (d.get("isDelisted") or d.get("onlyIsolated") or d.get("marginMode")):
                m[d["name"]] = {"id": i, "sym": d["name"], "sd": int(d["szDecimals"]), "lev": int(d["maxLeverage"])}
        if not m:
            raise RuntimeError(f"Hyperliquid's market list has none of the markets FUZE trades ({', '.join(COINS)})")
        mode = self.c.info("userAbstraction", user=self.index)
        self.borrows = mode == "portfolioMargin"
        if self.borrows and not self.held:  # with something held it still has to be read, to be closed
            raise RuntimeError(BORROWS)
        # a market once found stays known, so that a position on it never drops out of the account; `absent` opens none
        # ponytail: not across a restart, where it counts among `others`; read flagged markets too if one ever is flagged
        self.absent = [c for c in COINS if c not in m]
        self.unified = self.borrows or mode == "unifiedAccount"  # portfolio margin keeps its balance there as well
        mine = {s: c for s, c in self.symbols().items() if c in self.extra and dex_of(s) in ("", *DEXES)}
        more = {c: f for c, f in self.m.items() if c in self.extra}
        if not any(dex_of(s) in self.down for s in mine):  # one that does not answer is not asked for its list either
            try:
                more = {**{c: {**f, "off": "this exchange no longer lists it"} for c, f in more.items()},
                        **(lists(self.c.info, mine) if mine else {})}
                self.silent = False
            except Exception as e:  # the six coins carry on, and what was known of the others stays
                self.quiet(e)
                for dex in {dex_of(s) for s in mine} - {""}:
                    self._fails(dex)
        elif set(mine.values()) - self.m.keys():
            self.silent = True
        for f in more.values():  # in Standard mode a builder exchange has a balance of its own, which the agent does not count
            if dex_of(f["sym"]) and not self.unified and not f["off"]:
                f["off"] = ("your Hyperliquid account is in Standard mode, where this market has a balance of its own: switch "
                            "it to Unified in Hyperliquid's app")
        self.m = {**{c: f for c, f in self.m.items() if c in COINS}, **m, **more}
        self.names = {**{c: c for c in self.m if c in COINS}, **mine}
        self.dexes = sorted({dex_of(s) for s in self.names} | {""})
        now = self.m_t = self.clock()
        if self.c.expires and self.c.expires - now < EXPIRY_NEAR_S and now - self.warned >= 86400:
            self.warned = now
            log.warning("Your Hyperliquid %s API wallet ends in %.0f days: make a new one on Hyperliquid's API page and "
                        "enter it with `fuze keys %s`. Without it the agent cannot trade, nor close what it holds.",
                        self.net, max(0.0, (self.c.expires - now) / 86400), self.net)

    def _ask(self, what: str, dex: str, good=lambda r: True, **params):
        """One read on this exchange ("": Hyperliquid's own list), asked up to three times for an answer that is `good`. A
        builder exchange that does not answer never stops the six coins: its last answer stands (None without one), and
        account() says so ("unread"), so nothing is opened, added or closed there on old figures."""
        for _ in range(0 if dex in self.down else 3):
            try:
                r = self.c.info(what, **params, **({"dex": dex} if dex else {}))
                if dex and not isinstance(r, list if what == "frontendOpenOrders" else dict):
                    raise ValueError(f"an odd answer to {what}")
                if good(r):
                    self.last[what, dex] = r
                    return r
            except Exception:
                if not dex:
                    raise
                break
        if not dex:
            raise RuntimeError("Hyperliquid answers with an older state of the account than before")
        self._fails(dex)
        return self.last.get((what, dex))

    def _fails(self, dex: str) -> None:
        if dex not in self.down:
            self.wait[dex] = min(DOWN_MAX_S, 2 * self.wait[dex]) if dex in self.wait else DOWN_S
            self.down[dex] = self.clock()

    def _state(self) -> dict:
        """The account's perps state, its positions on every exchange read together, never an older one than was already seen
        (two servers can answer in turn)."""
        rows = []
        for dex in self.dexes:
            st = self._ask("clearinghouseState", dex, lambda r: int(_num(r.get("time"))) >= self.state_ms.get(dex, 0),
                           user=self.index) or {}
            ms = self.state_ms[dex] = int(_num(st.get("time")))
            if not dex:
                out, self.c.skew_ms = st, ms - self.clock() * 1000 if ms else 0
            if dex not in self.down:  # read now: what our orders filled before is in it
                self.did = {s: x for s, x in self.did.items() if dex_of(s) != dex}
            rows += st.get("assetPositions") or []
        return {**out, "assetPositions": rows}

    def _mids(self) -> dict:
        got = {}
        for dex in self.dexes:
            got.update(self._ask("allMids", dex) or {})
        return {c: _num(got.get(s)) for s, c in self.names.items() if _num(got.get(s)) > 0}

    def _dex(self, coin: str) -> str:
        return dex_of(self._market(coin)["sym"])

    def _orders(self, dexes) -> list:
        """What rests on these exchanges, each order with our name of its market (`coin`, None: not one of ours). It is the
        heaviest read, so a builder exchange's is asked for only while something is held there: what rests is reduce-only.
        Several exchanges are asked in one request (ALL); when that fails, or shows no order at all for something that is held,
        each is asked by itself: nothing that is held is taken for unprotected because of that request. So it is while something
        is held with no orders seen to rest for it (`loose`), or one that does not answer would be waited for twice."""
        rows = None
        if len(dexes) > 1 and not self.down.keys() & dexes and not self.loose:
            try:
                rows = self.c.info("frontendOpenOrders", user=self.index, dex=ALL)
                there = {o["coin"] for o in rows}
                if any(c in self.seen and s not in there for s, c in self.names.items()):
                    rows = None
            except Exception:
                rows = None
        if rows is None:
            rows = [o for dex in sorted(dexes) for o in self._ask("frontendOpenOrders", dex, user=self.index) or []]
        else:
            for dex in dexes:
                self.last["frontendOpenOrders", dex] = [o for o in rows if dex_of(o["coin"]) == dex]
            rows = [o for dex in sorted(dexes) for o in self.last["frontendOpenOrders", dex]]
        return [{**o, "coin": self.names.get(o.get("coin"))} for o in rows]

    def _positions(self, st: dict) -> dict:
        pos, self.seen = {}, {}
        for p in (x.get("position") or {} for x in st.get("assetPositions") or []):
            coin, units = self.names.get(p.get("coin")), _num(p.get("szi"))
            if coin and units:
                pos[coin] = units
                self.seen[coin] = {"entry": _num(p.get("entryPx")) or None,
                                   "mark": _num(p.get("positionValue")) / abs(units) or self.px.get(coin)}
                lev = p.get("leverage") or {}
                if (lev.get("type"), lev.get("value")) != ("cross", (self.m.get(coin) or {}).get("lev")):
                    self.levs.discard(coin)  # changed in Hyperliquid's app: set again before the next order that opens
        for sym, fills in self.did.items():
            for units, px in fills if (coin := self.names.get(sym)) else ():
                was, e = pos.pop(coin, 0.0), (self.seen.pop(coin, None) or {}).get("entry")
                if abs(was + units) > 1e-9:
                    pos[coin] = round(was + units, 8)
                    self.seen[coin] = {"entry": (e * was + px * units) / (was + units) if e and was * units > 0 else
                                       e if was * pos[coin] > 0 else px, "mark": px}
        return pos

    def account(self, fresh: bool = False) -> dict:
        now = self.clock()
        if self.cache and not fresh and now - self.cache_t < READ_EVERY_S:
            return self.cache
        soon = {c: dex_of(s) for s, c in self.names.items() if c in self.loose}
        self.down = {d: t for d, t in self.down.items() if t + (DOWN_S if d in soon.values() else self.wait[d]) > now}
        blind = self.silent and not self.down and soon.keys() - self.m.keys()  # no order there before its list was read
        if now - self.m_t > (DOWN_S if blind else MODE_EVERY_S):
            self._markets()
        self.px = self._mids()
        st = self._state()
        pos = self._positions(st)
        self.rows = self._orders({"", *(dex_of(s) for s, c in self.names.items() if c in pos)})
        pairs, guards = self._resting(pos)
        if any(c not in pairs and pos.get(c) and pos.get(c) == self.held.get(c) for c in self.was):
            pos = self._positions(self._state())  # a pair gone while its position did not move: the position was read
            pairs, guards = self._resting(pos)  # a moment before it filled
        if self.unified:  # the perps state then shows only the part that is in use
            spot = self.c.info("spotClearinghouseState", user=self.index).get("balances") or []
            bal = next((_num(b.get("total")) for b in spot if b.get("coin") == "USDC"), 0.0)
        else:
            bal = _num((st.get("marginSummary") or {}).get("accountValue"))
        last, self.bal = self.bal, bal
        if bal < 0.95 * last and self.clock() - self.m_t > 1:  # the account's mode can have changed since it was read: a
            unified = self.unified  # balance taken from the wrong place would set off the daily loss stop
            self._markets()
            if self.unified != unified:
                return self.account(fresh=True)
        others = sum(1 for o in self.rows if not untag(o.get("cloid"))) + sum(
            1 for x in st.get("assetPositions") or [] if (x.get("position") or {}).get("coin") not in self.names)
        for dex in self.wait.keys() - self.down.keys():  # it answered every read
            del self.wait[dex]
        unread = {c: ("clearinghouseState", d) not in self.last
                  for c, d in ((c, dex_of(s)) for s, c in self.names.items())
                  if d in self.down or self.silent and c not in self.m}  # its place in the list, which orders need, is not known
        self.held, self.was = pos, pairs
        self.cache, self.cache_t = {"balance": bal, "positions": pos, "brackets": pairs, "guards": guards,
                                    "absent": list(self.absent), "leverage": {c: d["lev"] for c, d in self.m.items()},
                                    "prices": dict(self.px), "others": others, **self.beside(),
                                    **({"unread": unread} if unread else {})}, now
        return self.cache

    def _resting(self, pos: dict) -> tuple:
        """(pairs, emergency stops) of ours that rest for what is held. A pair with no position on its side is over: the
        orders can be listed a moment longer than the position."""
        halves, guards = {}, {}
        for o in sorted(self.rows, key=lambda o: _num(o.get("timestamp"))):
            t, c = untag(o.get("cloid")), o.get("coin")
            long = o.get("side") == "A"  # a long is closed by selling
            if not t or pos.get(c, 0.0) * (1 if long else -1) <= 0:
                continue
            if t[0] in (TP, SL):
                halves.setdefault(c, {})[t[0]] = t[1]
            elif t[0] == GUARD:
                stop = _num(o.get("triggerPx"))
                guards[c] = {"units": _num(o.get("sz")) * (1 if long else -1), "stop": stop,
                             "ref": stop / (1 - GUARD_FRAC if long else 1 + GUARD_FRAC), "t": _num(o.get("timestamp")) / 1000}
        return {c: h[SL] for c, h in halves.items() if h.get(TP) is not None and h.get(TP) == h.get(SL)}, guards

    def price(self, coin: str, fresh: bool = False) -> float | None:
        if coin in self.m and (fresh or coin not in self.px or self.clock() - self.cache_t > 2 * READ_EVERY_S):
            self.px = self._mids()
        return self.px.get(coin) or (self.m.get(coin) or {}).get("mark")  # outside COINS else the price its list gave

    def link(self):
        return account_link(self.net, self.index)

    def book(self) -> dict:
        return dict(self.seen)

    def fill(self, coin: str, kind: str) -> float | None:
        return self.fills.pop((coin, kind), None)

    # --- sizes --------------------------------------------------------------------------------------------------
    def _market(self, coin: str) -> dict:
        if coin not in self.m:
            raise ValueError(f"Hyperliquid {self.net} has no {coin} market the agent can trade")
        return self.m[coin]

    def _size(self, coin: str, units: float) -> float:
        """Units rounded toward zero to the market's size step, unsigned (1e-6: 0.59999999 is 0.6)."""
        d = self._market(coin)["sd"]
        return math.floor(abs(units) * 10 ** d + 1e-6) / 10 ** d

    def _px(self, coin: str, px: float) -> float:
        """A price Hyperliquid takes: 5 significant figures, at most 6 - size decimals after the point."""
        return round(float(f"{px:.5g}"), 6 - self._market(coin)["sd"])

    def round(self, coin: str, units: float) -> float:
        return math.copysign(self._size(coin, units), units) if coin in self.m else 0.0

    def tradable(self, coin: str, units: float, px) -> bool:
        if coin not in self.m or not self._size(coin, units):
            return False
        held = self.held.get(coin, 0.0)
        if units * held < 0 and self._size(coin, units) >= abs(held) - 1e-12:
            return True  # closes all of it, however little: the exchange decides
        return self._size(coin, units) * (px or self.px.get(coin) or 0) >= (MIN_USD if held else MIN_OPEN_USD)

    def smallest(self, coin: str, px: float) -> float:
        """The smallest position opened on this coin at this price, in units."""
        step = 10 ** -self._market(coin)["sd"]
        return math.ceil(MIN_OPEN_USD * 1.05 / px / step - 1e-9) * step

    # --- orders -------------------------------------------------------------------------------------------------
    def _tag(self, kind: int, call: int = 0) -> str:
        self.last_ms = max(int(self.clock() * 1000), self.last_ms + 1)
        return tag(kind, call, self.last_ms)

    def _leverage(self, coin: str) -> None:
        """Before an order that opens or adds: the market at the highest leverage Hyperliquid allows, cross margin, read
        first and sent only when it is not. Read at each opening, and when a position shows another setting. A refusal
        raises LeverageRefused, so the order is never sent."""
        mk = self._market(coin)
        if coin in self.levs and self.held.get(coin):  # while flat, a change in the app shows nowhere else
            return
        try:
            now = self.c.info("activeAssetData", user=self.index, coin=mk["sym"]).get("leverage") or {}
            right = (now.get("type"), now.get("value")) == ("cross", mk["lev"])
            # outside COINS the order number is worked out from a list: before the first opening of a run, and when the number
            # changed, it is seen to act on the market it is meant for (one that stands right already is set one lower first)
            check = coin in self.extra and self.sure.get(coin) != mk["id"]
            for lev in ([max(1, mk["lev"] - 1)] if check and right else []) + ([mk["lev"]] if check or not right else []):
                self.c.leverage(mk["id"], lev)
                if coin in self.extra:
                    now = self.c.info("activeAssetData", user=self.index, coin=mk["sym"]).get("leverage") or {}
                    if (now.get("type"), now.get("value")) != ("cross", lev):
                        raise RuntimeError(f"the change does not show on {mk['sym']}")
            if coin in self.extra:
                self.sure[coin] = mk["id"]
            if not right:
                log.info("Hyperliquid %s: the %s market is set to %d times leverage, cross margin, the highest Hyperliquid "
                         "allows there.", self.net, label(coin), mk["lev"])
        except Exception as e:  # refused, or no answer: either way no order on this market until it is set
            raise LeverageRefused(
                f"Hyperliquid did not set the {NAMES[coin]} market to {mk['lev']} times leverage in cross margin "
                f"({str(e)[:330]}), so no {coin} position is opened." + ("" if "does not exist" in str(e) else
                " A market cannot be switched to cross margin while an isolated position is open on it: close that one "
                "first.")) from None
        self.levs.add(coin)

    def market(self, coin: str, units: float, ref_px, worst=None, reduce_only: bool = False) -> str:
        size = self._size(coin, units)
        if not size:
            raise ValueError(f"{coin} order of {units} is smaller than Hyperliquid's size step")
        if not reduce_only:
            if self.borrows:
                raise RuntimeError(BORROWS)
            if coin in self.extra:
                book = self.c.info("l2Book", coin=self.m[coin]["sym"]).get("levels") or [[], []]
                check_book(coin, *(_num((side or [{}])[0].get("px")) for side in book))
            self._leverage(coin)
        if worst is None:
            worst = self.worst(ref_px or self.price(coin, fresh=True), units, reduce_only)
        cloid, self.cache = self._tag(MARKET), None
        s = self._sent([self.c.order(self.m[coin]["id"], units > 0, size, self._px(coin, worst),
                                     {"limit": {"tif": "Ioc"}}, bool(reduce_only), cloid)], "market order")[0]
        if px := _num((s.get("filled") or {}).get("avgPx")):
            self.fills[(coin, "market")] = px
            if self._dex(coin):  # the next read there can fail: what the exchange says now is not lost with it
                done = _num(s["filled"].get("totalSz"))
                self.did.setdefault(self.m[coin]["sym"], []).append((done if units > 0 else -done, px))
        return cloid

    def _sent(self, orders: list, what: str) -> list:
        """Send orders and check each one's status: an error is raised in plain words, except that nothing matched."""
        out = [s if isinstance(s, dict) else {} for s in self.c.orders(orders, what)]
        for s in out:
            if s.get("error") and NO_MATCH not in s["error"]:
                raise RuntimeError(f"{what} refused by Hyperliquid: {str(s['error'])[:160]}")
        return out or [{}]

    def _stop(self, coin: str, units: float, trigger: float, kind: str, slip: float, cloid: str) -> dict:
        """One reduce-only order for `units` held: at market once the mark price reaches `trigger`, never worse than
        `slip` past it."""
        size = self._size(coin, units)
        if not size:
            raise ValueError(f"{coin} {kind} of {units} is smaller than Hyperliquid's size step")
        return self.c.order(self.m[coin]["id"], units < 0, size, self._px(coin, trigger * (1 - slip if units > 0 else 1 + slip)),
                            {"trigger": {"isMarket": True, "triggerPx": self._px(coin, trigger), "tpsl": kind}}, True, cloid)

    def protect(self, coin: str, units: float, tp: float, sl: float, id) -> str:
        ids = self._tag(TP, id), self._tag(SL, id)
        pair = [self._stop(coin, units, tp, "tp", SLIP_REDUCE, ids[0]), self._stop(coin, units, sl, "sl", STOP_SLIP, ids[1])]
        self.cache = None
        try:
            self._sent(pair, "take profit and stop loss")
        except RuntimeError:
            self._drop(coin, (TP, SL))  # one half can rest although the other was refused
            raise
        self._drop(coin, (TP, SL), keep=ids)  # a half left over from before
        return ids[1]

    def _drop(self, coin: str, kinds: tuple, keep: tuple = ()) -> bool:
        """Cancel our resting orders of these kinds on this coin, but never `keep`. True when one rested. The orders of the
        last account read are used while nothing was sent since."""
        rows = self.rows if self.cache else self._orders({self._dex(coin)})
        mine = [o for o in rows if o.get("coin") == coin and o.get("cloid") not in keep
                and (untag(o.get("cloid")) or (None,))[0] in kinds]
        if mine:
            self.cache = None
            self.c.cancel([{"a": self._market(coin)["id"], "o": int(o["oid"])} for o in mine])
        return bool(mine)

    def cancel(self, coin: str) -> None:
        self._drop(coin, (TP, SL))

    def guard(self, coin: str, units: float, stop: float, ref: float) -> str:
        cloid = self._tag(GUARD)
        order = self._stop(coin, units, stop, "sl", STOP_SLIP, cloid)
        self.cache = None
        self._sent([order], "emergency stop")
        self._drop(coin, (GUARD,), keep=(cloid,))  # the older one last: there is never a moment without
        return cloid

    def unguard(self, coin: str) -> bool:
        return self._drop(coin, (GUARD,))

    def clear(self, coin: str) -> None:
        if coin in self.m:
            self._drop(coin, (TP, SL, GUARD))

    def mark(self, prices: dict) -> None:
        pass
