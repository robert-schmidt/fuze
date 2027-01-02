"""Where the agent trades: one small interface, three implementations (the simulated account, Lighter and Hyperliquid).

Every venue has:
  exchange                "lighter" or "hyperliquid" (config.EXCHANGES); the simulated account: the one it stands in for
  live, settle_s          True for a real exchange; seconds to wait after an order before reading the account back
  account(fresh=False)    {"balance", "positions": {coin: units}, "brackets": {coin: id of the scalp part whose take
                          profit / stop loss still rests}, "guards": {coin: {"units", "stop", "ref", "t"}} for each
                          emergency stop still resting, "absent": [coins this exchange has no market for that the agent
                          can trade]; on an exchange also "leverage": {coin: the highest leverage it allows on its
                          market, from its market list}, which the margin cap (sizing.fit) uses; without it
                          sizing.LEVERAGE; on Hyperliquid also "prices": {coin: its own price}, which differ a little
                          from the signal's (follow.decide), and "others": how many orders and positions there are not ours}
                          With markets outside COINS also what beside() says of them, and "unread": {market: True when
                          what is held of it was never read since the start} for those whose builder exchange on
                          Hyperliquid, or whose open orders on Lighter, cannot be read now: what is given for them is what
                          was read last, and what our own orders filled since
                          fresh=True: read now, never a cached reading (always after an order); the open orders of a
                          coin with an order of ours since its last read, or whose position moved, are read with it
  price(coin)             the venue's own last price, or None (also for a coin it has no market for)
  round(coin, units)      units rounded toward zero to the size step the exchange accepts
  tradable(coin, units, px)   at least the exchange's smallest order
  market(coin, units, ref_px, worst=None, reduce_only=False)   buy (units > 0) or sell at market, never at a price
                          worse than `worst`; returns the transaction hash (Hyperliquid: our client order id) on a real
                          exchange. There an order that opens or adds first sets its market to the highest leverage
                          the exchange allows, cross margin; when that is refused, it raises LeverageRefused and sends no order
  protect(coin, units, tp, sl, id)   rest a reduce-only take profit and stop loss, one cancels the other, for `units`
  cancel(coin)            remove that coin's take profit / stop loss (never its emergency stop); one pair per coin
  guard(coin, units, stop, ref)   rest ONE reduce-only stop order, the emergency stop (follow.guard_plan), for `units`
                          of the position (units > 0: a long, sold when the price falls to `stop`); `ref` is the price
                          it was set from. It replaces the one resting on that coin
  unguard(coin)           remove that coin's emergency stop; False when none was resting
  flatten()               cancel everything and close every position, reduce-only, market by market, COINS first
  mark(prices)            prices seen in the signal (the simulator uses them; a real exchange ignores them)
  link()                  the account's page on the exchange's public explorer, or None
  fill(coin, kind)        the price of the last fill of that kind on the coin ("market", "stop_loss", "take_profit",
                          "emergency_stop") since the last ask, when the venue knows it (the simulator), else None
  book()                  {coin: {"entry", "mark"}} for held coins, from the last account read (no extra request);
                          the entry is the average entry the agent's own take profit and stop loss are measured from
                          at horizon 1 (follow.own_levels); the mark is for display only (`fuze ui`)
"""

from __future__ import annotations

import logging
from pathlib import Path

from fuze.config import EXCHANGES, read_json
from fuze.protocol import COINS, label
from fuze.sizing import TAKER_FEE

log = logging.getLogger("fuze")
SLIP_ADD = 0.005  # worst price of an order that opens or adds: 0.5% past the reference price
SLIP_REDUCE = 0.02  # ... and of one that reduces or closes: 2% (a close must fill)
# Lighter testnet's order book is thin: on 2026-11-25 its best Bitcoin offer stood 1.4% above its best bid, and an order
# bound to 0.5% of the last trade did not fill. Test money only, so the bound is wider there; it stays under the 5%
# from the mark price past which Lighter refuses a new limit order's price (trigger orders are checked against their
# trigger price instead, with a threshold Lighter does not publish).
TESTNET_SLIP = (0.03, 0.04)
HOSTS = {"mainnet": "https://mainnet.zklighter.elliot.ai", "testnet": "https://api.testnet.lighter.xyz"}
CHAIN_ID = {"mainnet": 304, "testnet": 300}  # passed explicitly: the SDK guesses 304 (mainnet) for the testnet host
EXPLORER = {"mainnet": "https://app.lighter.xyz/explorer", "testnet": "https://testnet.app.lighter.xyz/explorer"}
HYPERLIQUID_HOSTS = {"mainnet": "https://api.hyperliquid.xyz", "testnet": "https://api.hyperliquid-testnet.xyz"}
HYPERLIQUID_EXPLORER = {"mainnet": "https://app.hyperliquid.xyz/explorer",
                        "testnet": "https://app.hyperliquid-testnet.xyz/explorer"}

# What the user's own exchange must say of a market outside COINS before anything is opened on it, whatever the signal
# says. Every floor of the agent is here (and the price must agree with the signal's: follow.APART_MAX)
MIN_VOL_USD, MIN_OI_USD = 1e6, 1e6  # traded in the last 24 hours, and open on one side
MAX_FEE = 0.001  # what a market order pays, each way: 10 bps
MAX_SPREAD = 0.002  # between the best bid and the best offer, read just before the order
SILENT = "its exchange does not answer"


def unfit(f: dict | None) -> str:
    """Empty when a market outside COINS may be opened, from the facts its exchange publishes; else why not."""
    if not f:
        return "this exchange does not list it"
    if f["off"]:
        return f["off"]
    if f["vol"] < MIN_VOL_USD:
        return f"only ${f['vol']:,.0f} traded there in 24 hours, under ${MIN_VOL_USD:,.0f}"
    if f["oi"] < MIN_OI_USD:
        return f"only ${f['oi']:,.0f} is open there, under ${MIN_OI_USD:,.0f}"
    return f"a market order pays {f['fee']:.2%} there, over {MAX_FEE:.2%}" if f["fee"] > MAX_FEE else ""


class LeverageRefused(RuntimeError):
    """The exchange refused to set a market's leverage, so no order was sent on it. The message says why in plain
    words."""


def account_link(net: str, index) -> str | None:
    """The account's public page: a Hyperliquid account is an address, a Lighter one a number."""
    if isinstance(index, str):
        return f"{HYPERLIQUID_EXPLORER[net]}/address/{index}" if net in HYPERLIQUID_EXPLORER else None
    return f"{EXPLORER[net]}/accounts/{index}" if net in EXPLORER and index is not None else None


def tx_link(net: str, tx) -> str | None:
    """A Lighter transaction's public page (a Hyperliquid order has none by our id: its account's page shows it)."""
    return f"{EXPLORER[net]}/logs/{tx}" if net in EXPLORER and isinstance(tx, str) and tx else None


def worst_price(ref: float, units: float, reduce_only: bool, slip=(SLIP_ADD, SLIP_REDUCE)) -> float:
    s = slip[1] if reduce_only else slip[0]
    return ref * (1 + s) if units > 0 else ref * (1 - s)


def check_book(coin: str, bid: float, ask: float) -> None:
    """A market outside COINS is opened only into a book that is not wide open. As when its leverage is refused: no order was
    sent, and only this market waits."""
    if not 0 < bid <= ask or ask / bid - 1 > MAX_SPREAD:
        raise LeverageRefused(f"The best bid and offer on {coin} are {bid:g} and {ask:g}, more than {MAX_SPREAD:.1%} apart, so "
                              "no position is opened there now.")


class Venue:
    exchange = "lighter"
    live, settle_s, slip, net, index = False, 0.0, (SLIP_ADD, SLIP_REDUCE), None, None
    extra, m = {}, {}  # the markets outside COINS, as Agent.learn keeps them; what the exchange says of each market
    silent, tried = False, 0.0  # its list did not answer for them the last time; when that was
    loose = frozenset()  # of those, the ones held with no take profit and stop loss seen (Agent.loose, before every read)

    @property
    def coins(self) -> tuple:
        return (*COINS, *self.extra)

    def learn(self, extra: dict) -> None:
        """The markets outside COINS from now on."""
        if extra != self.extra:
            self.extra = dict(extra)
            self.relist()

    def relist(self) -> None:
        """Read the exchange's list again for the markets outside COINS. When it does not answer, what was known of them
        stays, none of them is opened, and the six coins carry on."""
        self.tried = self.clock()
        try:
            self._markets()
        except Exception as e:
            self.quiet(e)

    def quiet(self, e: Exception) -> None:
        if not self.silent:  # once, not at every try
            log.warning("%s's list of markets could not be read (%s): no market outside the six coins is opened until it "
                        "can.", EXCHANGES[self.exchange], type(e).__name__)
        self.silent = True

    def symbols(self) -> dict:
        """{the exchange's own name: our name} of every coin and market."""
        return {**{c: c for c in COINS}, **{d[self.exchange]: c for c, d in self.extra.items() if d.get(self.exchange)}}

    def beside(self) -> dict:
        """What an account read adds for the markets outside COINS: "blocked", {market: why it is not opened here now}
        (what is held of it is kept), and "marks", the exchange's own price of each, which must agree with the signal's."""
        return {"blocked": {c: why for c in self.extra if (why := SILENT if self.silent else unfit(self.m.get(c)))},
                "marks": {c: self.m[c]["mark"] for c in self.extra if c in self.m}} if self.extra else {}

    def taker(self, coin: str) -> float:
        """What a market order pays here, as a share of its value."""
        return (self.m.get(coin) or {}).get("fee", TAKER_FEE[self.exchange]) if coin in self.extra else TAKER_FEE[self.exchange]

    def worst(self, ref: float, units: float, reduce_only: bool) -> float:
        """The worst price a market order may fill at, with this venue's bound."""
        return worst_price(ref, units, reduce_only, self.slip)

    def book(self) -> dict:
        return {}

    def fill(self, coin: str, kind: str) -> float | None:
        return None

    def tx_link(self, tx) -> str | None:
        """Where anyone can look this order of ours up."""
        return self.link() if self.exchange == "hyperliquid" else tx_link(self.net, tx)

    def clear(self, coin: str) -> None:
        """Cancel this coin's take profit, stop loss and emergency stop."""
        self.cancel(coin)
        self.unguard(coin)

    def flatten(self) -> list:
        """Market by market, COINS first: cancel its take profit / stop loss and emergency stop, then one reduce-only
        market order for what is held of it. One that fails never keeps the next one open; the first error is raised at
        the end. Returns the transaction hashes. Does not wait: the caller reads the account back."""
        out, bad, a = [], None, self.account(fresh=True)
        held, never = a["positions"], [c for c, v in (a.get("unread") or {}).items() if v]
        for coin in self.coins:
            try:
                self.clear(coin)
                units = held.get(coin)
                px = self.price(coin) if units else None
                if px:
                    out.append(self.market(coin, -units, px, self.worst(px, -units, True), True))
            except Exception as e:
                bad = bad or e
        if bad or never:
            raise bad or RuntimeError(f"{' and '.join(map(label, never))}: the exchange does not answer, so what you hold of it was not closed")
        return out


def public(exchange: str, symbols: dict) -> dict:
    """{our name: facts} of these markets from the exchange's public mainnet list: no key, no account, for the simulation."""
    import json
    import urllib.request

    from fuze import __version__
    from fuze.agent import opener

    def ask(url, body=None):
        req = urllib.request.Request(url, body and json.dumps(body).encode(), {
            "Content-Type": "application/json", "User-Agent": f"fuze-agent/{__version__}"})
        with opener().open(req, timeout=10) as r:
            return json.loads(r.read(4_000_000))

    if exchange == "hyperliquid":
        from fuze.hyperliquid_venue import lists
        return lists(lambda what, **kw: ask(HYPERLIQUID_HOSTS["mainnet"] + "/info", {"type": what, **kw}), symbols)
    from fuze.lighter_venue import pick
    got = pick(ask(HOSTS["mainnet"] + "/api/v1/orderBookDetails")["order_book_details"], symbols)
    return {c: {**f, "lev": 10_000 // f["imf"] if f["imf"] else 1} for c, f in got.items()}


def open_venue(cfg, home: Path, clock=None, client=None):
    """The venue for cfg["mode"] on cfg["exchange"]. Live modes need the exchange's SDK, the account and the stored key."""
    import time

    clock, extra = clock or time.time, read_json(Path(home) / "markets.json", {}) or {}
    mode = cfg["mode"]
    if mode == "simulation":
        from fuze.dry import DryExchange
        return DryExchange(home, cfg["dry_balance"], clock, cfg["exchange"], extra)
    if cfg["exchange"] == "hyperliquid":
        from fuze import hyperliquid_venue as hl
        return hl.HyperliquidVenue(client or hl.connect(cfg, mode), clock, net=mode, extra=extra)
    from fuze.lighter_venue import LighterVenue, connect
    return LighterVenue(client or connect(cfg, mode), Path(home) / f"lighter-{mode}.json", clock, net=mode,
                        index=cfg[f"{mode}_account"], extra=extra)
