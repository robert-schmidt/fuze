"""A fake Hyperliquid: what /info and /exchange answer, in the shapes read from the public API on 1 January 2027, no
network. It takes the place of HyperliquidClient.post, so the real signing runs: every action's signature is recovered
here as the exchange does it, and one from an unknown wallet gets the exchange's own refusal.

The market numbers, size decimals and highest leverages are mainnet's or testnet's (testnet: HYPE takes isolated margin
only, ZEC is delisted). Orders are checked as Hyperliquid's docs give the rules: 5 significant figures and at most 6 -
size decimals after the point, whole size steps, $10 at least, a trigger on the right side of the price, reduce-only.
Knobs:
  fill    the share of a market order that fills (1.0), or "lost": it fills, but the answer never comes back
  refuse  {(coin, "market" | "tp" | "sl"): the error text of that order}
  lev_refuse  the error text of a leverage change
  down    True: every request fails as if the exchange could not be reached
  isolated  coins whose market takes isolated margin only from now on
  lag     the next this many account reads show the state (and time) of before the last order
Every action is kept in `actions`; `orders` rests by order id; `log` is Hyperliquid's own record (orderStatus)."""

from hyperliquid.utils import signing

MARKETS = {"mainnet": {"BTC": (0, 5, 40), "ETH": (1, 4, 25), "SOL": (5, 2, 20), "HYPE": (159, 2, 10), "ZEC": (214, 2, 10),
                       "LIT": (223, 0, 5)},
           "testnet": {"SOL": (0, 2, 10), "BTC": (3, 5, 40), "ETH": (4, 4, 25), "HYPE": (135, 2, 10), "ZEC": (193, 0, 3),
                       "LIT": (201, 0, 5)}}


class FakeHyperliquid:
    def __init__(self, net="testnet", account="0x" + "a1" * 20, agent=None, balance=1000.0, clock=lambda: 1010.0):
        self.net, self.account_, self.clock, self.cash, self.mode = net, account, clock, balance, "default"
        self.px = {"BTC": 60030.0, "ETH": 2001.0, "HYPE": 34.02, "LIT": 2.501, "SOL": 100.05, "ZEC": 819.4}
        self.roles = {account: {"role": "user"}}
        self.pos, self.entry, self.lev, self.orders, self.log = {}, {}, {}, {}, {}
        self.actions, self.nonces, self.valid_until, self.oid = [], set(), 9e12, 700
        self.fill, self.refuse, self.lev_refuse, self.down, self.lag, self.old = 1.0, {}, None, False, 0, None
        self.isolated, self.lasts = set(), []  # lasts: for how many s each action still counts
        if agent:
            self.approve(agent)

    def approve(self, agent, owner=None):
        self.agent = agent.lower()
        self.roles[self.agent] = {"role": "agent", "data": {"user": owner or self.account_}}

    def post(self, path, body):
        if self.down:
            raise OSError("no answer")
        return getattr(self, "i_" + body["type"])(body) if path == "/info" else self.exchange(body)

    # --- /info ------------------------------------------------------------------------------------------------------
    def i_meta(self, b):
        rows = [{"name": f"X{i}", "szDecimals": 1, "maxLeverage": 3, "isDelisted": True} for i in range(230)]
        for c, (i, sd, lev) in MARKETS[self.net].items():
            rows[i] = {"name": c, "szDecimals": sd, "maxLeverage": lev, **({"onlyIsolated": True} if c in self.isolated else {})}
        if self.net == "testnet":
            rows[135].update(onlyIsolated=True, marginMode="strictIsolated")
            rows[193]["isDelisted"] = True
        return {"universe": rows}

    def i_userAbstraction(self, b):
        return self.mode

    def i_userRole(self, b):
        return self.roles.get(b["user"], {"role": "missing"})

    def i_extraAgents(self, b):
        return [{"name": "fuze", "address": self.agent, "validUntil": self.valid_until}]

    def i_allMids(self, b):
        return {c: str(p) for c, p in self.px.items()}

    def upnl(self):
        return sum(u * (self.px[c] - self.entry[c]) for c, u in self.pos.items())

    def state(self):
        rows = [{"type": "oneWay", "position": {
            "coin": c, "szi": str(u), "entryPx": str(self.entry[c]), "positionValue": str(abs(u) * self.px[c]),
            "leverage": dict(zip(("type", "value"), self.lev.get(c, ("cross", 20))))}} for c, u in self.pos.items()]
        perp = 12.5 if self.mode in ("unifiedAccount", "portfolioMargin") else self.cash + self.upnl()  # unified: only the part in use
        return {"assetPositions": rows, "marginSummary": {"accountValue": str(perp)}, "withdrawable": "1.0",
                "time": int(self.clock() * 1000) + len(self.actions)}

    def i_clearinghouseState(self, b):
        assert b["user"] == self.account_, "an API wallet's address shows an empty account"
        if self.lag and self.old:
            self.lag -= 1
            return self.old
        return self.state()

    def i_spotClearinghouseState(self, b):
        return {"balances": [{"coin": "HYPE", "token": 150, "total": "3.0", "hold": "0.0"},
                             {"coin": "USDC", "token": 0, "total": str(self.cash + self.upnl()), "hold": "12.5"}]}

    def i_frontendOpenOrders(self, b):
        return [dict(o) for o in self.orders.values()]

    def i_activeAssetData(self, b):
        return {"coin": b["coin"], "leverage": dict(zip(("type", "value"), self.lev.get(b["coin"], ("cross", 20))))}

    def i_orderStatus(self, b):
        o = self.log.get(b["oid"])
        return {"status": "order", "order": {"order": o, "status": "filled"}} if o else {"status": "unknownOid"}

    # --- /exchange --------------------------------------------------------------------------------------------------
    def exchange(self, b):
        a, n = b["action"], b["nonce"]
        who = signing.recover_agent_or_user_from_l1_action(a, b["signature"], b["vaultAddress"], n, b["expiresAfter"],
                                                           self.net == "mainnet").lower()
        if (self.roles.get(who) or {}).get("role") != "agent":
            return {"status": "err", "response": f"User or API Wallet {who} does not exist."}
        assert n not in self.nonces and b["expiresAfter"] > self.clock() * 1000, "a nonce twice, or an action too late"
        self.nonces.add(n)
        self.old = self.state()
        self.actions.append(a)
        self.lasts.append(round(b["expiresAfter"] / 1000 - self.clock()))
        r = getattr(self, "a_" + a["type"])(a)
        return r if isinstance(r, dict) else {"status": "ok", "response": {"type": a["type"], "data": {"statuses": r}}}

    def coin(self, i):
        return next(c for c, m in MARKETS[self.net].items() if m[0] == i)

    def a_updateLeverage(self, a):
        c = self.coin(a["asset"])
        if self.lev_refuse or a["leverage"] > MARKETS[self.net][c][2]:
            return {"status": "err", "response": self.lev_refuse or "Invalid leverage value"}
        self.lev[c] = ("cross" if a["isCross"] else "isolated", a["leverage"])
        return {"status": "ok", "response": {"type": "default"}}

    def a_cancel(self, a):
        return ["success" if self.orders.pop(x["o"], None) else
                {"error": "Order was never placed, already canceled, or filled."} for x in a["cancels"]]

    def a_order(self, a):
        out = [self.one(o) for o in a["orders"]]
        if self.fill == "lost":
            raise TimeoutError("no answer from the exchange")
        return out

    def one(self, o):
        c, size, px = self.coin(o["a"]), float(o["s"]), float(o["p"])
        sd, sign, trig = MARKETS[self.net][c][1], 1 if o["b"] else -1, o["t"].get("trigger")
        for p in [px] + ([float(trig["triggerPx"])] if trig else []):
            assert p == round(p, 6 - sd) and (p == int(p) or float(f"{p:.5g}") == p), f"{c}: price {p} off the tick"
        assert size > 0 and size == round(size, sd), f"{c}: size {size} off the step"
        kind, held = trig["tpsl"] if trig else "market", self.pos.get(c, 0.0)
        if (c, kind) in self.refuse:
            return {"error": self.refuse[(c, kind)]}
        if o["r"] and held * sign >= 0:
            return {"error": "Reduce only order would increase position. asset=%d" % o["a"]}
        if size * px < 10 and not (o["r"] and size >= abs(held) - 1e-12):
            return {"error": "Order must have minimum value of $10. asset=%d" % o["a"]}
        self.oid += 1
        row = {"coin": c, "side": "B" if o["b"] else "A", "limitPx": o["p"], "sz": o["s"], "oid": self.oid, "cloid": o["c"],
               "timestamp": int(self.clock() * 1000) + self.oid, "isTrigger": bool(trig), "reduceOnly": o["r"],
               "triggerPx": trig["triggerPx"] if trig else "0.0", "isPositionTpsl": False}
        self.log[o["c"]] = row
        if trig:
            up = (kind == "tp") == (not o["b"])  # a long's take profit and a short's stop loss are above the price
            if (float(trig["triggerPx"]) > self.px[c]) != up:
                return {"error": "Invalid TP/SL price. asset=%d" % o["a"]}
            self.orders[self.oid] = row
            return {"resting": {"oid": self.oid, "cloid": o["c"]}}
        share = 1.0 if self.fill == "lost" else self.fill
        if (self.px[c] > px if o["b"] else self.px[c] < px) or not share:
            return {"error": "Order could not immediately match against any resting orders. asset=%d" % o["a"]}
        done = round((min(size, abs(held)) if o["r"] else size) * share, sd)
        self.move(c, done * sign, self.px[c])
        return {"filled": {"totalSz": str(done), "avgPx": str(self.px[c]), "oid": self.oid, "cloid": o["c"]}}

    def move(self, c, units, px):
        held, now = self.pos.get(c, 0.0), round(self.pos.get(c, 0.0) + units, 8)
        if held * units >= 0:
            self.entry[c] = (self.entry.get(c, 0.0) * held + px * units) / (held + units)
        else:
            self.cash += min(abs(units), abs(held)) * (1 if held > 0 else -1) * (px - self.entry[c])
            if now * held < 0:
                self.entry[c] = px
        self.cash -= abs(units) * px * 0.00045
        self.pos[c] = now
        if not now:
            del self.pos[c]
            self.orders = {i: o for i, o in self.orders.items() if o["coin"] != c or not o["reduceOnly"]}

    def hit(self, c, kind):
        """A resting trigger of ours fires and fills: "tp", "sl" or "guard"."""
        from fuze.hyperliquid_venue import GUARD, SL, TP, untag
        o = next(o for o in self.orders.values() if o["coin"] == c and untag(o["cloid"])[0] == {"tp": TP, "sl": SL, "guard": GUARD}[kind])
        del self.orders[o["oid"]]
        self.px[c] = float(o["triggerPx"])
        self.move(c, float(o["sz"]) * (1 if o["side"] == "B" else -1), self.px[c])

    # --- for the tests ----------------------------------------------------------------------------------------------
    def sent(self, kind=None):
        """Every order sent, as (coin, "market" / "tp" / "sl", signed size, worst price, trigger or None, reduce-only)."""
        out = [(self.coin(o["a"]), o["t"]["trigger"]["tpsl"] if "trigger" in o["t"] else "market", float(o["s"]) * (1 if o["b"] else -1),
                float(o["p"]), float(o["t"]["trigger"]["triggerPx"]) if "trigger" in o["t"] else None, o["r"])
               for a in self.actions if a["type"] == "order" for o in a["orders"]]
        return [x for x in out if kind in (None, x[1])]
