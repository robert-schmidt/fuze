"""The simulated account (mode "simulation"). No money, no keys; no network, but for the public list of the exchange it
stands in for when the user follows markets outside COINS (venue.public). The interface is in venue.py.

Fills market orders at the signal's price plus SLIPPAGE, takes the trading fee of the exchange the user chose on every
fill, and checks its take profit / stop loss pairs and its emergency stops on every price it is shown (mark).
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from fuze.config import read_json, write_json
from fuze.follow import apart
from fuze.venue import Venue, public

LIST_S = 300.0  # that list is read again this often ...
LIST_AGAIN_S = 30.0  # ... or after this long, as on Lighter, when it did not answer, or a price in it is no longer near the
#                      signal's: both may have moved
SLIPPAGE = 0.0001  # 0.01% worse than the reference price on every market fill


class DryExchange(Venue):
    def __init__(self, home: Path, start_balance: float, clock=time.time, exchange: str = "lighter", extra=None):
        self.exchange, self.extra, self.m = exchange, dict(extra or {}), {}
        self.fee = self.taker("")  # of each fill's value, on one of COINS
        self.path, self.log, self.clock = Path(home) / "dry.json", Path(home) / "trades.jsonl", clock
        self.s = read_json(self.path) or {"cash": start_balance, "pos": {}, "marks": {}, "brackets": {}}
        self.fills = {}  # (coin, kind) -> the price of its last fill, for the trade report (agent: fill)

    def _save(self) -> None:
        write_json(self.path, self.s)

    def _fill(self, coin: str, units: float, px: float, kind: str) -> None:
        p = self.s["pos"].get(coin, {"units": 0.0, "entry": 0.0})
        u, entry, pnl, orig = p["units"], p["entry"], 0.0, units
        if u and u * units < 0:  # reducing (or flipping): realise profit or loss on the closed part
            closed = min(abs(units), abs(u)) * (1 if u > 0 else -1)
            pnl = closed * (px - entry)
            self.s["cash"] += pnl
            u -= closed
            units += closed
        self.s["cash"] -= self.taker(coin) * abs(orig) * px
        if units:  # adding to (or opening) a position: new average entry
            entry = (entry * u + px * units) / (u + units) if u else px
            u += units
        if abs(u) < 1e-12:
            u, entry = 0.0, 0.0
            self.s["brackets"].pop(coin, None)
            self.s.get("guards", {}).pop(coin, None)
        self.s["pos"][coin] = {"units": u, "entry": entry}
        self.fills[(coin, kind)] = px
        self.s["marks"].setdefault(coin, px)
        with open(self.log, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": self.clock(), "coin": coin, "units": orig,
                                "px": px, "kind": kind, "pnl": round(pnl - self.taker(coin) * abs(orig) * px, 6)}) + "\n")

    def _markets(self) -> None:
        """The exchange's public list, read without a key and only for the markets outside COINS (none followed: no
        request)."""
        self.m = public(self.exchange, {s: c for s, c in self.symbols().items() if c in self.extra}) if self.extra else {}
        self.silent = False

    def account(self, fresh: bool = False) -> dict:
        now = self.s["marks"]
        if self.extra and self.clock() - self.tried > (LIST_AGAIN_S if self.silent or any(
                c in now and apart(f["mark"], now[c]) for c, f in self.m.items()) else LIST_S):
            self.relist()
        upnl = sum(p["units"] * (self.s["marks"].get(c, p["entry"]) - p["entry"]) for c, p in self.s["pos"].items())
        return {"balance": self.s["cash"] + upnl,
                "positions": {c: p["units"] for c, p in self.s["pos"].items() if p["units"]},
                "brackets": {c: b["id"] for c, b in self.s["brackets"].items()},
                "guards": {c: dict(g) for c, g in (self.s.get("guards") or {}).items()},
                **({"leverage": {c: f["lev"] for c, f in self.m.items()}, **self.beside()} if self.extra else {})}

    def fill(self, coin: str, kind: str) -> float | None:
        return self.fills.pop((coin, kind), None)

    def book(self) -> dict:
        return {c: {"entry": p["entry"], "mark": self.s["marks"].get(c)} for c, p in self.s["pos"].items() if p["units"]}

    def price(self, coin: str) -> float | None:
        return self.s["marks"].get(coin)

    def round(self, coin: str, units: float) -> float:
        return units

    def tradable(self, coin: str, units: float, px) -> bool:
        return abs(units) > 1e-12

    def link(self):
        return None

    def market(self, coin: str, units: float, ref_px: float | None, worst: float | None = None,
               reduce_only: bool = False) -> None:
        px = ref_px or self.s["marks"][coin]
        px = px * (1 + SLIPPAGE if units > 0 else 1 - SLIPPAGE)
        if worst is not None and (px > worst if units > 0 else px < worst):
            return  # like an immediate-or-cancel order on an exchange: nothing fills past the worst price
        if reduce_only:  # never opens, adds or flips
            held = self.s["pos"].get(coin, {}).get("units", 0.0)
            units = 0.0 if held * units >= 0 else max(-abs(held), min(abs(held), units))
            if not units:
                return
        self._fill(coin, units, px, "market")
        self._save()

    def protect(self, coin: str, units: float, tp: float, sl: float, id: int) -> None:
        self.s["brackets"][coin] = {"units": units, "tp": tp, "sl": sl, "id": id}
        self._save()

    def cancel(self, coin: str) -> None:
        if self.s["brackets"].pop(coin, None):
            self._save()

    def guard(self, coin: str, units: float, stop: float, ref: float) -> None:
        self.s.setdefault("guards", {})[coin] = {"units": units, "stop": stop, "ref": ref, "t": self.clock()}
        self._save()

    def unguard(self, coin: str) -> bool:
        if self.s.get("guards", {}).pop(coin, None):
            self._save()
            return True
        return False

    def mark(self, prices: dict) -> None:
        for coin, px in prices.items():
            self.s["marks"][coin] = px
            self._pair(coin, px)
            g = (self.s.get("guards") or {}).get(coin)  # after the pair: it is the closer one
            held = self.s["pos"].get(coin, {}).get("units", 0.0)
            if g and held * g["units"] > 0 and (px <= g["stop"] if g["units"] > 0 else px >= g["stop"]):
                long = g["units"] > 0
                self._fill(coin, min(abs(g["units"]), abs(held)) * (-1 if long else 1),
                           px * (1 - SLIPPAGE if long else 1 + SLIPPAGE), "emergency_stop")
                self.s["guards"].pop(coin, None)
        self._save()

    def _pair(self, coin: str, px: float) -> None:
        """The scalp part's take profit / stop loss at this price."""
        b = self.s["brackets"].get(coin)
        if not b:
            return
        long = b["units"] > 0
        held = self.s["pos"].get(coin, {}).get("units", 0.0)
        size = min(abs(b["units"]), abs(held)) * (-1 if long else 1)
        stop = px <= b["sl"] if long else px >= b["sl"]
        take = px >= b["tp"] if long else px <= b["tp"]
        if not size:
            stop = take = False
        if stop:  # checked first: if both are crossed, assume the worse one happened
            self._fill(coin, size, px * (1 - SLIPPAGE if long else 1 + SLIPPAGE), "stop_loss")
        elif take:
            self._fill(coin, size, b["tp"], "take_profit")
        if stop or take:
            self.s["brackets"].pop(coin, None)
