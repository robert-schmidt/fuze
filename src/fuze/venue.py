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
  flatten()               cancel everything and close every position, reduce-only
  mark(prices)            prices seen in the signal (the simulator uses them; a real exchange ignores them)
  link()                  the account's page on the exchange's public explorer, or None
  fill(coin, kind)        the price of the last fill of that kind on the coin ("market", "stop_loss", "take_profit",
                          "emergency_stop") since the last ask, when the venue knows it (the simulator), else None
  book()                  {coin: {"entry", "mark"}} for held coins, from the last account read (no extra request);
                          the entry is the average entry the agent's own take profit and stop loss are measured from
                          at horizon 1 (follow.own_levels); the mark is for display only (`fuze ui`)
"""

from __future__ import annotations

from pathlib import Path

from fuze.protocol import COINS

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


class Venue:
    exchange = "lighter"
    live, settle_s, slip, net, index = False, 0.0, (SLIP_ADD, SLIP_REDUCE), None, None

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

    def clear(self) -> None:
        """Cancel every take profit, stop loss and emergency stop of ours."""
        for coin in COINS:
            self.cancel(coin)
            self.unguard(coin)

    def flatten(self) -> list:
        """Cancel every take profit / stop loss and emergency stop, then one reduce-only market order per open
        position. Returns the transaction hashes. Does not wait: the caller reads the account back."""
        out = []
        self.clear()
        for coin, units in self.account(fresh=True)["positions"].items():
            px = self.price(coin)
            if units and px:
                out.append(self.market(coin, -units, px, self.worst(px, -units, True), True))
        return out


def open_venue(cfg, home: Path, clock=None, client=None):
    """The venue for cfg["mode"] on cfg["exchange"]. Live modes need the exchange's SDK, the account and the stored key."""
    import time

    clock = clock or time.time
    mode = cfg["mode"]
    if mode == "simulation":
        from fuze.dry import DryExchange
        return DryExchange(home, cfg["dry_balance"], clock, cfg["exchange"])
    if cfg["exchange"] == "hyperliquid":
        from fuze import hyperliquid_venue as hl
        return hl.HyperliquidVenue(client or hl.connect(cfg, mode), clock, net=mode)
    from fuze.lighter_venue import LighterVenue, connect
    return LighterVenue(client or connect(cfg, mode), Path(home) / f"lighter-{mode}.json", clock, net=mode,
                        index=cfg[f"{mode}_account"])
