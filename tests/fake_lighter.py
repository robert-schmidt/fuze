"""A fake Lighter client: the raw calls of fuze.lighter_venue.LighterClient, in Lighter's integer units, no network.

Market ids, decimals and minimums as Lighter's orderBookDetails showed them (ETH 0, BTC 1), HYPE 24 (size step 0.01,
smallest 0.07 HYPE and $10), LIT 120 (smallest 1 LIT and $10), SOL 2 (size and price 3 decimals, smallest 0.055 SOL
and $10) and ZEC 90 (size and price 3 decimals, smallest 0.004 ZEC and $10); XMR 77 is listed too, a market the agent
does not trade (FUZE no longer calls it since 0.13.0). Knobs:
  fill   "full", "half", "none", or "lost" (fills, but the answer never comes back: the call raises)
  pair   "ok", "hidden" (accepted but never shown on the account), "refused" (raises)
  stop   the same three, for the emergency stop
  down   True: reading a transaction back fails as if testnet could not be reached
  listed the symbols the market list shows (a testnet may not list every coin)
  refuse  market id -> the exception its market orders raise, nothing filled (an API key that may not trade it)
  lev_refuse  market id -> the exception its leverage transaction raises (a market in isolated margin with a position)
  top    market id -> min_initial_margin_fraction, in ten-thousandths, as the market list shows it (MIN_IMF)
Every transaction it returns a hash for is kept in `txs`, as Lighter's /api/v1/tx shows it, for tx(). Orders and
cancels are kept in `sent`; leverage transactions in `levs`, as ("leverage", market id, leverage, n), n being how many
entries `sent` had when it came, so a test sees it came before a market's first order. Each market's leverage setting
shows on the account read as Lighter shows it: initial_margin_fraction in percent ("2.00" is 50 times; DEF_IMF until
one is set) and margin_mode (0 cross); `imf` and `mode` hold it per market id, to change it as Lighter's app would.
"""

import time

COINS = {0: "ETH", 1: "BTC", 24: "HYPE", 120: "LIT", 2: "SOL", 90: "ZEC"}
# market id -> (size decimals, price decimals)
DEC = {0: (4, 2), 1: (5, 1), 24: (2, 4), 120: (1, 5), 2: (3, 3), 90: (3, 3)}
MIN_BASE = {0: "0.0050", 1: "0.00020", 24: "0.07", 120: "1.0", 2: "0.055", 90: "0.004"}
# min_initial_margin_fraction and default_initial_margin_fraction, as Lighter's mainnet market list showed them on
# 25 December 2026: highest leverage 50, 50, 20, 5, 25 and 20 (and 10 on XMR); a market nobody set runs at 20, 20,
# 15, 5, 15 and 15
MIN_IMF = {0: 200, 1: 200, 24: 500, 120: 2000, 2: 400, 90: 500, 77: 1000}
DEF_IMF = {0: 500, 1: 500, 24: 666, 120: 2000, 2: 666, 90: 666, 77: 1000}


class FakeLighter:
    def __init__(self, balance=1000.0, account=77, key_index=4):
        self.px = {"BTC": 60000.0, "ETH": 2000.0, "HYPE": 34.0, "LIT": 2.5, "SOL": 100.0, "ZEC": 819.0}
        self.bal, self.pos, self.orders, self.sent = balance, {0: 0.0, 1: 0.0}, {}, []
        self.listed = {"BTC", "ETH", "HYPE", "LIT", "XMR", "SOL", "ZEC"}
        self.fill, self.pair, self.stop, self.next = "full", "ok", "ok", 100
        self.account_index, self.key_index, self.txs, self.down = account, key_index, {}, False
        self.refuse, self.lev_refuse, self.top, self.levs, self.imf, self.mode = {}, {}, dict(MIN_IMF), [], {}, {}

    def _tx(self, h):
        self.txs[h] = {"code": 200, "hash": h, "account_index": self.account_index, "api_key_index": self.key_index,
                       "queued_at": int(time.time() * 1000), "executed_at": int(time.time() * 1000)}
        return h

    def tx(self, h):
        if self.down:
            raise OSError("testnet is not answering")
        if h not in self.txs:
            raise RuntimeError("Lighter answered: transaction not found")
        return self.txs[h]

    def markets(self):
        out = [{"symbol": c, "market_id": m, "size_decimals": DEC[m][0], "price_decimals": DEC[m][1],
                "min_base_amount": MIN_BASE[m], "min_quote_amount": "10.000000", "last_trade_price": self.px[c],
                "min_initial_margin_fraction": self.top[m], "default_initial_margin_fraction": DEF_IMF[m]}
               for m, c in COINS.items()]
        out.append({"symbol": "XMR", "market_id": 77, "size_decimals": 3, "price_decimals": 3,
                    "min_base_amount": "0.010", "min_quote_amount": "10.000000", "last_trade_price": 416.0,
                    "min_initial_margin_fraction": self.top[77], "default_initial_margin_fraction": DEF_IMF[77]})
        return [d for d in out if d["symbol"] in self.listed]

    def account(self):
        held = {**{m: 0.0 for m in self.imf}, **self.pos}  # Lighter lists a market once its leverage is set
        waits = sum(1 for o in self.orders.values() if o["type"] != "limit")  # for their trigger price
        return {"total_asset_value": f"{self.bal:.6f}", "total_order_count": len(self.orders) - waits, "pending_order_count": waits,
                "positions": [{"market_id": m, "position": f"{abs(u):.8f}", "sign": -1 if u < 0 else 1,
                               "initial_margin_fraction": f"{self.imf.get(m, DEF_IMF.get(m, 500)) / 100:.2f}",
                               "margin_mode": self.mode.get(m, 0)}
                              for m, u in held.items()]}

    def leverage(self, market_id, lev):
        self.levs.append(("leverage", market_id, lev, len(self.sent)))
        if market_id in self.lev_refuse:
            raise self.lev_refuse[market_id]
        if 10_000 // lev < self.top[market_id]:
            raise RuntimeError("leverage refused by Lighter: invalid initial margin fraction")
        self.imf[market_id], self.mode[market_id] = 10_000 // lev, 0
        return self._tx("1e" * 32)

    def levs_for(self, market_id):
        return [x for x in self.levs if x[1] == market_id]

    def active_orders(self, market_id):
        return [o for o in self.orders.values() if o["market_index"] == market_id]

    def market_order(self, market_id, client_index, base, price, is_ask, reduce_only):
        self.sent.append(("market", market_id, base, price, is_ask, reduce_only))
        if market_id in self.refuse:
            raise self.refuse[market_id]
        sd, pd = DEC[market_id]
        units, held = base / 10 ** sd * (-1 if is_ask else 1), self.pos.get(market_id, 0.0)
        if reduce_only:
            assert held * units < 0, "reduce-only order that would open or add"
            units = max(-abs(held), min(abs(held), units))
        mid = self.px[COINS[market_id]]
        if (mid < price / 10 ** pd) if is_ask else (mid > price / 10 ** pd):
            return self._tx("ee" * 32)  # past the worst price: nothing fills
        part = {"full": 1.0, "half": 0.5, "none": 0.0, "lost": 1.0}[self.fill]
        self.pos[market_id] = round(held + units * part, 10)
        if self.fill == "lost":
            raise TimeoutError("no answer from Lighter")
        return self._tx("ab" * 32 if not reduce_only else "ba" * 32)

    def tp_sl(self, market_id, base, is_ask, tp_trigger, tp_price, sl_trigger, sl_price):
        self.sent.append(("tp_sl", market_id, base, is_ask, tp_trigger, tp_price, sl_trigger, sl_price))
        if self.pair == "refused":
            raise RuntimeError("take profit and stop loss refused by Lighter: invalid order")
        if self.pair == "ok":
            pd = DEC[market_id][1]
            for kind, trig in (("take-profit-limit", tp_trigger), ("stop-loss-limit", sl_trigger)):
                self.next += 1
                self.orders[self.next] = {"order_index": self.next, "market_index": market_id, "reduce_only": True,
                                          "trigger_price": f"{trig / 10 ** pd}", "is_ask": is_ask, "base": base,
                                          "type": kind, "client_order_index": 0}
        return self._tx("cd" * 32)

    def stop_order(self, market_id, client_index, base, is_ask, trigger, price):
        self.sent.append(("stop", market_id, base, is_ask, trigger, price))
        if self.stop == "refused":
            raise RuntimeError("emergency stop refused by Lighter: invalid order")
        if self.stop == "ok":
            self.next += 1
            self.orders[self.next] = {"order_index": self.next, "market_index": market_id, "reduce_only": True,
                                      "trigger_price": f"{trigger / 10 ** DEC[market_id][1]}", "is_ask": is_ask,
                                      "base": base, "type": "stop-loss", "client_order_index": client_index}
        return self._tx("5a" * 32)

    def cancel_order(self, market_id, order_index):
        self.sent.append(("cancel", market_id, order_index))
        self.orders.pop(order_index)
        return self._tx("ef" * 32)

    def stops_sent(self):
        return [s for s in self.sent if s[0] == "stop"]

    def stop_out(self, market_id, kind="pair"):
        """The exchange's stop loss fills: the position shrinks by the pair's size and both orders go. kind "guard":
        the emergency stop fills instead."""
        mine = [o for o in self.active_orders(market_id) if (o["type"] == "stop-loss") == (kind == "guard")]
        sd = DEC[market_id][0]
        self.pos[market_id] = round(self.pos[market_id] + mine[0]["base"] / 10 ** sd * (-1 if mine[0]["is_ask"] else 1),
                                    10)
        for o in mine:
            self.orders.pop(o["order_index"])

    def markets_sent(self):
        return [s for s in self.sent if s[0] == "market"]
