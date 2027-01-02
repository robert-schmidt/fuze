"""Markets outside the six coins, which a message describes (`markets`): on Lighter, on Hyperliquid's builder exchange xyz and
in simulation; what a wrong or hostile description can make an agent do; and that no fault of such a market, its exchange or
its entry in the message ever stops the six coins. Fake exchanges, no network."""

import json

import pytest

from conftest import call, payload
from fake_lighter import COINS as IDS, DEC, MIN_BASE, MIN_IMF, DEF_IMF, FakeLighter
from fuze import config, sizing, venue as venues
from fuze.agent import Agent
from fuze.follow import decide
from fuze.lighter_venue import LighterVenue
from fuze.protocol import COINS, clean
from fuze.venue import Venue

GOLD = {"type": "commodity", "lighter": "XAU", "hyperliquid": "xyz:GOLD"}
OIL = {"type": "commodity", "lighter": "WTI", "hyperliquid": "xyz:CL"}
NDX = {"type": "index", "lighter": "US100", "hyperliquid": "xyz:XYZ100"}
PX = {"BTC": 60000.0, "XAU": 3570.0, "WTI": 85.0, "US100": 26900.0}


def k(coin, id=50, side="long", d=0.02, **kw):
    s = 1 if side == "long" else -1
    return call(coin=coin, id=id, side=side, px=PX[coin], tp=PX[coin] * (1 + d * s), sl=PX[coin] * (1 - d * s), confidence=0.52, **kw)


def msg(*calls, markets=None, **kw):
    return payload(**{"prices": dict(PX), "calls": list(calls), "markets": {"XAU": GOLD, "WTI": OIL, "US100": NDX} if markets is None else markets, **kw})


class Clock:
    t = 1010.0

    def __call__(self):
        return self.t


# --- the message ------------------------------------------------------------------------------------------------------

def test_a_described_market_is_known_and_another_still_ignored():
    m = clean(msg(k("XAU")) | {"prices": {**PX, "DOGE": 0.2}})
    assert m["markets"]["XAU"] == GOLD and [c["coin"] for c in m["calls"]] == ["XAU"] and m["ignored"] == ["DOGE"]
    assert clean(msg(k("XAU"), markets={}))["ignored"] == ["XAU", "WTI", "US100"]
    assert clean(msg(k("XAU"), markets={}), known=("XAU",))["calls"]  # described before: one message without it changes nothing


@pytest.mark.parametrize("bad", [
    {"DOGE": GOLD},                                      # no price beside it
    {"XAU": None}, {"XAU": {"type": "commodity"}}, {"XAU": {**GOLD, "hyperliquid": "xyz:GO LD"}},
    {"XAU": {**GOLD, "lighter": "../x"}}, {"XAU": {**GOLD, "hyperliquid": 7}}, {"XAU": {**GOLD, "type": None}},
    {"XAU": {**GOLD, "type": "a\nb"}}, {"XAU": GOLD, "WTI": GOLD},  # two names, one market: twice the position
    {"XAU": {**GOLD, "lighter": "BTC"}},                 # Bitcoin under another name: past the cap on Bitcoin
    {"XAU": {**GOLD, "hyperliquid": "BTC"}}, {"BTC": GOLD}])
def test_an_entry_that_cannot_be_used_is_left_out_and_the_message_stays_good(bad):
    got = clean(msg(k("BTC", id=9), k("XAU"), markets={"US100": NDX, **bad}))
    assert got["markets"] == {"US100": NDX} and [c["coin"] for c in got["calls"]] == ["BTC"] and "XAU" in got["ignored"]


@pytest.mark.parametrize("field", [[], None, "x", 7, {}])
def test_a_field_of_another_shape_describes_nothing(field):
    got = clean(msg(k("BTC", id=9)) | {"markets": field})
    assert got["markets"] == {} and got["calls"]


@pytest.mark.parametrize("bad", [
    {"prices": {**PX, "XAU": 0.0}}, {"prices": {**PX, "XAU": None}}, {"prices": {**PX, "XA U": 1.0}},
    {"prices": {c: v for c, v in PX.items() if c != "XAU"}},                       # a call without its price
    {"prices": {**PX, **{f"C{i}": 1.0 for i in range(40)}}},                       # too many names
    {"calls": [k("BTC", id=9), {**k("XAU"), "tp": 1.0}]}, {"calls": [k("BTC", id=9), k("XAU"), k("XAU", id=51)]},
    {"activity": {"BTC": 50, "XAU": 101}}, {"slow": [{"coin": "XAU", "id": 1}]}])
def test_a_malformed_price_or_call_of_another_market_never_stops_the_six(bad):
    good = clean(msg(k("BTC", id=9)))
    got = clean({**msg(k("BTC", id=9), k("XAU")), **bad})
    assert got["calls"] == good["calls"] and got["prices"]["BTC"] == 60000.0
    assert "XAU" not in got["prices"] and got["markets"] == {}
    without = {**msg(k("BTC", id=9), k("XAU")), **bad}
    del without["markets"]
    assert clean(without) is None  # without the field: refused whole, as by every agent before


def test_the_rules_of_the_six_still_refuse_the_whole_message():
    assert clean(msg({**k("BTC", id=9), "tp": 1.0})) is None and clean(msg() | {"prices": {**PX, "BTC": 0.0}}) is None
    assert clean(msg() | {"calls": [{"coin": ["BTC"]}]}) is None and clean(msg() | {"prices": {"XAU": 0.0}}) is None


def test_an_offline_message_with_no_price_is_good():  # A5, A5b
    assert clean(msg() | {"prices": {c: v for c, v in PX.items() if c != "XAU"}})["markets"] == {"WTI": OIL, "US100": NDX}
    got = clean(msg() | {"prices": {}, "state": "offline", "calls": []})
    assert got["state"] == "offline" and got["markets"] == {}


def test_hold_is_kept_and_anything_but_false_is_a_hold():
    for v, want in ((True, True), ("no", True), (1, True), (False, None), (None, None)):
        assert clean(msg(markets={"XAU": {**GOLD, "hold": v}}))["markets"]["XAU"].get("hold") is want


def test_the_field_is_in_what_clean_returns_only_when_the_message_has_it():
    assert "markets" not in clean(payload()) and "markets" in clean(payload(markets={}))


@pytest.mark.parametrize("kind", ["commodities", "FX", "BTC", "weather"])
def test_a_type_this_agent_does_not_know_opens_nothing_and_is_said_once(fake, signer, caplog, kind):  # A4
    import logging
    c = Clock()
    a = agent(fake, signer, c, coins=["BTC", "commodity", "fx"])
    with caplog.at_level(logging.INFO, "fuze"):
        for _ in range(2):
            send(a, signer, c, k("XAU"), k("BTC", id=9), markets={"XAU": {**GOLD, "type": kind}})
    assert [s[1] for s in fake.markets_sent()] == [1]
    assert sum(f"describes XAU as a market of the type {kind}, which this agent does not know" in r.getMessage() for r in caplog.records) == 1


# --- settings -----------------------------------------------------------------------------------------------------------

def test_an_upgrade_follows_nothing_new_and_a_type_is_a_raise(fuze_home):
    config.ensure_home()
    config.write_json(fuze_home / "config.json", {"coins": ["BTC", "ETH"]})
    old = config.load()
    assert old["coins"] == ["BTC", "ETH"] and not config.follows(old, "XAU", {"XAU": GOLD})
    new = config.validate({**old, "coins": ["commodity", "BTC"]})
    assert new["coins"] == ["BTC", "commodity"] and config.follows(new, "XAU", {"XAU": GOLD}) and not config.follows(new, "US100", {"US100": NDX})
    assert not config.follows(new, "XAU", {}) and not config.follows(new, "commodity", {"commodity": NDX})
    assert sizing.raised(old, new, 1000.0) == ["coins"] and sizing.raised(new, {**new, "coins": ["BTC"]}, 1000.0) == []
    from fuze.cli import _coins
    assert _coins("all, Commodity") == [*COINS, "commodity"] and _coins("ALL") == list(COINS) == config.DEFAULTS["coins"]
    for bad in (["metal"], ["BTC", "COMMODITY"]):
        with pytest.raises(ValueError, match="or the types of other markets, crypto, commodity, index, stock, fx"):
            config.coins(bad)


def test_switching_a_type_on_says_what_it_includes_and_needs_raise(fuze_home, capsys):
    from fuze.cli import main
    config.ensure_home()
    config.save(config.validate({}))
    assert main(["limits", "--coins", "all,commodity,index"]) == 2  # no terminal, no word: nothing changed
    assert config.load()["coins"] == list(COINS)
    capsys.readouterr()
    assert main(["limits", "--coins", "all,commodity,index", "--confirm", "RAISE"]) == 0
    out = capsys.readouterr().out
    assert "every market of those types our signal carries, also one it starts to carry later, without asking you again" in out
    assert "at most 1 times your balance" in out and "add these to it" in out  # a Lighter key may be restricted to markets
    assert config.load()["coins"] == [*COINS, "commodity", "index"]


# --- Lighter -----------------------------------------------------------------------------------------------------------

ROWS = {92: ("XAU", 4, 2, "0.0015", 400), 145: ("WTI", 3, 3, "0.060", 500), 181: ("US100", 6, 0, "0.000200", 333)}


class Fake(FakeLighter):
    """Lighter with three more markets, in the fields its public list showed on 1 January 2027."""

    def __init__(self):
        super().__init__()
        self.px.update({c: p for c, p in PX.items() if c != "BTC"})
        self.more, self.book, self.listed = {i: {} for i in ROWS}, {}, self.listed | {"XAU", "WTI", "US100"}

    def markets(self):
        out = [d for d in super().markets() if d["market_id"] not in ROWS]
        for i, (c, sd, pd, least, imf) in ROWS.items():
            out.append({"symbol": c, "market_id": i, "size_decimals": sd, "price_decimals": pd, "min_base_amount": least,
                        "min_quote_amount": "10.0", "last_trade_price": self.px[c], "mark_price": str(self.px[c]), "min_initial_margin_fraction": imf,
                        "status": "active", "is_frozen": False, "taker_fee": "0.0000", "open_interest": 5e6 / self.px[c],
                        "daily_quote_token_volume": 5e6, "market_config": {"market_margin_mode": 0, "force_reduce_only": False}, **self.more[i]})
        return out

    def best(self, i):
        c = ROWS[i][0]
        return self.book.get(c, (self.px[c] * 0.9999, self.px[c] * 1.0001))


@pytest.fixture
def fake(monkeypatch):
    for i, (c, sd, pd, least, imf) in ROWS.items():
        for d, v in ((IDS, c), (DEC, (sd, pd)), (MIN_BASE, least), (MIN_IMF, imf), (DEF_IMF, 500)):
            monkeypatch.setitem(d, i, v)
    return Fake()


def agent(fake, signer, clock, **cfg):
    home = config.ensure_home()
    v = LighterVenue(fake, home / "lighter-mainnet.json", clock, net="mainnet", index=77, extra=config.read_json(home / "markets.json", {}))
    return Agent(config.validate({"coins": ["BTC", "commodity", "index"], **cfg}), home=home, keys=signer.keys, clock=clock, exchange=v, sleep=lambda s: None)


def send(a, signer, clock, *calls, **kw):
    clock.t += 40  # past the market list's 30 s
    a.handle(json.dumps(signer.envelope(msg(*calls, ts=clock.t, expires=clock.t + 60, **kw))))
    return a.last_reason or ""


def test_gold_opens_under_its_pair_and_closes_when_the_call_ends(fake, signer):
    a, c = None, Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    assert fake.pos[92] == pytest.approx(1000 * sizing.NEW_ALL / 3570, rel=1e-3) and fake.levs[-1][1:3] == (92, 25)  # 1.2x asked, 1x taken
    assert [o["type"] for o in fake.active_orders(92)] == ["take-profit-limit", "stop-loss-limit"] and "Gold (XAU) long" in a.last_reason
    send(a, signer, c, rev=2)
    assert not fake.pos[92] and not fake.active_orders(92)


def test_who_does_not_follow_the_type_opens_nothing_and_reads_nothing_new(fake, signer):
    c = Clock()
    a = agent(fake, signer, c, coins=["BTC"])
    said = send(a, signer, c, k("XAU"))
    assert not fake.markets_sent() and "XAU" not in said and a.ex.extra == {} and not (a.home / "markets.json").exists()


@pytest.mark.parametrize("facts,why", [
    ({"status": "inactive"}, "closed for trading"), ({"market_config": {"force_reduce_only": True}}, "only closing orders"),
    ({"market_config": {"market_margin_mode": 1}}, "isolated margin only"), ({"daily_quote_token_volume": 9e5}, "traded there in 24 hours"),
    ({"open_interest": 100.0}, "is open there"), ({"taker_fee": "0.2000"}, "a market order pays"),
    ({"mark_price": "3.57", "open_interest": 5e6}, "more than 1% from the signal's"),      # priced per thousandth, or per thousand: another unit
    ({"mark_price": "3620.0"}, "more than 1% from the signal's"),    # another thing under the same name
    ({"symbol": "GOLDX"}, "does not list it")])
def test_the_agents_own_exchange_decides_whether_a_market_is_opened(fake, signer, facts, why):
    c = Clock()
    fake.more[92] = facts
    a = agent(fake, signer, c)
    assert why in send(a, signer, c, k("XAU"), k("BTC", id=9)) and [s[1] for s in fake.markets_sent()] == [1]  # Bitcoin trades on


def test_a_wide_book_sends_no_order_and_is_tried_again(fake, signer):
    c = Clock()
    fake.book["XAU"] = (3560.0, 3580.0)
    a = agent(fake, signer, c)
    assert "more than 0.2% apart" in send(a, signer, c, k("XAU"), k("BTC", id=9)) and [s[1] for s in fake.markets_sent()] == [1]
    del fake.book["XAU"]
    c.t += 30
    send(a, signer, c, k("XAU"), k("BTC", id=9))
    assert fake.pos[92] > 0


def test_a_market_that_turns_thin_while_held_is_kept_and_not_added_to(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    was = fake.pos[92]
    fake.more[92] = {"daily_quote_token_volume": 1000.0}
    fake.px["XAU"] = 3540.0  # at a loss: the add rule would add
    assert "does not add (only $1,000 traded" in send(a, signer, c, k("XAU", repeats=2), rev=2, prices={**PX, "XAU": 3540.0}) and fake.pos[92] == was


def test_what_a_name_stands_for_never_changes_while_it_is_held(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    oil = {"XAU": {**GOLD, "lighter": "WTI"}}
    send(a, signer, c, k("XAU"), markets=oil)
    assert a.ex.extra["XAU"] == GOLD and fake.pos[92] > 0 and not fake.pos.get(145)
    send(a, signer, c, markets=oil, rev=2)  # the call ends: the gold is closed, as gold
    assert not fake.pos[92] and not fake.pos.get(145)
    send(a, signer, c, markets=oil, rev=3)
    assert a.ex.extra["XAU"]["lighter"] == "WTI"  # flat: the new description counts from now on
    assert "more than 1% from the signal's" in send(a, signer, c, k("XAU", id=51), markets=oil, rev=4)


def test_after_a_restart_a_position_is_known_before_the_first_message(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    n = len(fake.sent)
    b = agent(fake, signer, c)
    b.tick()  # no signal yet
    assert b.acct["positions"]["XAU"] > 0 and b.acct["brackets"] == {"XAU": 50} and not b.memory["done"]
    send(b, signer, c, k("XAU"))
    assert len(fake.sent) == n
    assert b.ex.flatten() and not fake.pos[92]


def test_switching_the_type_off_closes_what_is_held_of_it(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    a.cfg = {**a.cfg, "coins": ["BTC"]}
    send(a, signer, c, k("XAU"))
    assert not fake.pos[92]
    send(a, signer, c, k("XAU"))
    assert a.ex.extra == {}


def test_a_market_settled_and_listed_again_under_a_new_number(fake, signer, monkeypatch):
    """A split on Lighter: the position is settled, the orders go, the name comes back with another number and price."""
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    fake.pos.pop(92), fake.orders.clear()
    monkeypatch.setitem(ROWS, 11649, ROWS[92]), monkeypatch.delitem(ROWS, 92), monkeypatch.delitem(IDS, 92)
    for d, v in ((IDS, "XAU"), (DEC, (4, 2)), (MIN_BASE, "0.0015"), (MIN_IMF, 400), (DEF_IMF, 500)):
        monkeypatch.setitem(d, 11649, v)
    fake.more[11649], fake.px["XAU"], fake.top[11649] = {}, 357.0, 400  # ten for one
    n = len(fake.markets_sent())
    send(a, signer, c, k("XAU"))
    assert a.ex.m["XAU"]["id"] == 11649 and len(fake.markets_sent()) == n and a.memory["done"]["XAU"] == 50  # over, not opened again
    assert "more than 1% from the signal's" in send(a, signer, c, k("XAU", id=51), rev=2)


def test_all_of_them_together_hold_at_most_one_balance(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    said = send(a, signer, c, k("XAU"), k("WTI", id=51), k("US100", id=52), k("BTC", id=9))
    worth = {x: fake.pos.get(i, 0.0) * PX[x] for x, i in (("XAU", 92), ("WTI", 145), ("US100", 181), ("BTC", 1))}
    assert sum(v for x, v in worth.items() if x != "BTC") == pytest.approx(1000 * sizing.NEW_ALL, rel=3e-3) and min(worth.values()) > 300
    assert worth["BTC"] == pytest.approx(1200, rel=1e-3) and "Cut to 1 times your balance, the most held of all markets outside" in said


def test_the_room_they_take_is_inside_the_exposure_cap(fake, signer):
    c = Clock()
    a = agent(fake, signer, c, max_x=1.5)
    send(a, signer, c, k("XAU"), k("BTC", id=9))
    assert fake.pos[92] * 3570 + fake.pos[1] * 60000 <= 1500 * 1.003


# --- the decision, pure -------------------------------------------------------------------------------------------------

def test_the_six_coins_decide_exactly_as_before_beside_new_markets():
    cfg, acct = config.validate({}), {"balance": 1000.0, "positions": {}, "brackets": {}}
    a = clean(payload(prices={"BTC": 60000.0}, calls=[k("BTC", id=9)]))
    b = clean(msg(k("BTC", id=9), k("XAU")))
    da, db = (decide(s, 1000.0, 1001.0, acct, cfg, {}, {}) for s in (a, b))
    assert {c: u for c, u in db.targets.items() if u} == {c: u for c, u in da.targets.items() if u} and db.reason == da.reason


# --- simulation: the public list decides there too -----------------------------------------------------------------------

def test_simulation_pays_each_markets_own_fee_and_needs_the_list(signer, monkeypatch, fuze_home):
    f = {"lev": 25, "off": "", "vol": 5e6, "oi": 5e6, "fee": 0.0009, "mark": 3570.0}
    monkeypatch.setattr(venues, "public", lambda ex, names: {"XAU": f}), monkeypatch.setattr("fuze.dry.public", lambda ex, names: {"XAU": dict(f)})
    c = Clock()
    a = Agent(config.validate({"coins": ["BTC", "commodity"], "exchange": "hyperliquid"}), home=config.ensure_home(), keys=signer.keys, clock=c, sleep=lambda s: None)
    send(a, signer, c, k("XAU"))
    assert a.acct["positions"]["XAU"] * 3570 == pytest.approx(1000, rel=1e-3) and a.ex.s["cash"] == pytest.approx(1000 - 0.9, abs=0.01)
    assert a._fees("XAU", 1.0, 100.0) == pytest.approx(0.18) and a._fees("BTC", 1.0, 100.0) == pytest.approx(0.09)
    def down(ex, names):
        raise OSError("no answer")
    monkeypatch.setattr("fuze.dry.public", down)
    c.t += 400
    assert "WTI oil call 51 is not opened: its exchange does not answer" in send(a, signer, c, k("XAU"), k("WTI", id=51), rev=2)
    assert a.acct["positions"]["XAU"] > 0 and "WTI" not in a.acct["positions"]


# --- Hyperliquid's builder exchange ---------------------------------------------------------------------------------------

hl = pytest.importorskip("hyperliquid", reason="the hyperliquid extra is not installed")


@pytest.fixture
def hyper(monkeypatch):
    import fake_hyperliquid as fh
    from eth_account import Account
    from fuze.hyperliquid_venue import HyperliquidClient, HyperliquidVenue
    monkeypatch.setitem(fh.MARKETS, "mainnet", {**fh.MARKETS["mainnet"], "xyz:GOLD": (110003, 4, 25), "xyz:CL": (110029, 3, 20), "xyz:XYZ100": (110000, 4, 30)})
    wallet, clock = Account.create(), Clock()

    class Two(fh.FakeHyperliquid):
        """Hyperliquid with xyz beside its own list: a state, orders and prices per exchange (`dex`)."""
        flags, book, seen = {}, {}, []

        def rows(self, dex):
            out = [{"name": f"{dex + ':' if dex else ''}X{i}", "szDecimals": 1, "maxLeverage": 3, "isDelisted": True} for i in range(230)]
            for c, (i, sd, lev) in fh.MARKETS["mainnet"].items():
                if (":" in c) == bool(dex):
                    out[i % 10_000 if dex else i] = {"name": c.replace("xyz:", dex + ":"), "szDecimals": sd, "maxLeverage": lev, **({"deployerFeeScale": "1.0", "growthMode": "enabled"} if dex else {}), **self.flags.get(c, {})}
            return out

        def post(self, path, body):
            self.seen.append((body.get("type"), body.get("dex", "")))
            return super().post(path, body)

        def i_meta(self, b):
            return {"universe": self.rows(b.get("dex", "")), "collateralToken": 0}

        def i_perpDexs(self, b):
            return [None, {"name": "xyz"}, {"name": "flx"}]

        def i_metaAndAssetCtxs(self, b):
            rows = self.rows(b.get("dex", ""))
            return [self.i_meta(b), [{"markPx": str(self.px.get(r["name"], 1.0)), "midPx": None, "dayNtlVlm": "6e6", "openInterest": str(2e7 / self.px.get(r["name"], 1.0))} for r in rows]]

        def i_allMids(self, b):
            return {c: str(p) for c, p in self.px.items() if (":" in c) == bool(b.get("dex"))}

        def i_clearinghouseState(self, b):
            st = super().i_clearinghouseState(b)
            return {**st, "assetPositions": [p for p in st["assetPositions"] if (":" in p["position"]["coin"]) == bool(b.get("dex"))]}

        def i_frontendOpenOrders(self, b):
            return [o for o in super().i_frontendOpenOrders(b) if b.get("dex") == "ALL_DEXS" or (":" in o["coin"]) == bool(b.get("dex"))]

        def i_l2Book(self, b):
            p = self.px[b["coin"]]
            return {"levels": [[{"px": str(x)}] for x in self.book.get(b["coin"], (p * 0.9999, p * 1.0001))]}

    f = Two(net="mainnet", account="0x" + "a1" * 20, agent=wallet.address, clock=clock)
    f.flags, f.book, f.seen, f.mode = {}, {}, [], "unifiedAccount"
    f.px.update({"BTC": 60000.0, "xyz:GOLD": 3570.0, "xyz:CL": 85.0, "xyz:XYZ100": 26900.0})
    monkeypatch.setattr(HyperliquidClient, "post", lambda self, path, body: f.post(path, json.loads(json.dumps(body))))
    f.clock_ = clock

    def make(signer, **cfg):
        home = config.ensure_home()
        v = HyperliquidVenue(HyperliquidClient("mainnet", "0x" + "a1" * 20, wallet.key.hex(), clock=clock), clock, net="mainnet", extra=config.read_json(home / "markets.json", {}))
        v.c.pace.cap = 10 ** 9
        return Agent(config.validate({"exchange": "hyperliquid", "coins": ["BTC", "commodity", "index"], **cfg}), home=home, keys=signer.keys, clock=clock, exchange=v, sleep=lambda s: None)
    f.make = make
    return f


def test_on_hyperliquid_gold_trades_by_its_builder_number_under_its_pair(hyper, signer):
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c, k("XAU"), k("BTC", id=9))
    assert set(hyper.pos) == {"xyz:GOLD", "BTC"} and hyper.pos["xyz:GOLD"] == pytest.approx(1000 / 3570, rel=1e-3) and hyper.lev["xyz:GOLD"] == ("cross", 25)
    assert {o["a"] for x in hyper.actions if x["type"] == "order" for o in x["orders"]} == {110003, 0}
    assert a.acct["positions"].keys() == {"XAU", "BTC"} and a.acct["brackets"] == {"XAU": 50, "BTC": 9} and a.acct["others"] == 0
    assert a.ex.taker("XAU") == pytest.approx(0.00009)
    send(a, signer, c, k("BTC", id=9), rev=2)
    assert set(hyper.pos) == {"BTC"} and {o["coin"] for o in hyper.orders.values()} == {"BTC"}


def test_an_agent_on_the_six_coins_never_asks_about_the_builder_exchange(hyper, signer):
    c = hyper.clock_
    a = hyper.make(signer, coins=["BTC"])
    send(a, signer, c, k("XAU"), k("BTC", id=9))
    assert set(hyper.pos) == {"BTC"} and not [x for x in hyper.seen if x[1] or x[0] in ("perpDexs", "metaAndAssetCtxs")]


@pytest.mark.parametrize("change,why", [
    (lambda f: f.flags.update({"xyz:GOLD": {"isDelisted": True}}), "closed for trading"),
    (lambda f: f.flags.update({"xyz:GOLD": {"onlyIsolated": True, "marginMode": "noCross"}}), "isolated margin only"),
    (lambda f: setattr(f, "mode", "disabled"), "Standard mode"),
    (lambda f: f.px.update({"xyz:GOLD": 3650.0}), "more than 1% from the signal's"),
    (lambda f: f.book.update({"xyz:GOLD": (3500.0, 3640.0)}), "more than 0.2% apart")])
def test_what_keeps_a_builder_market_shut_on_hyperliquid(hyper, signer, change, why):
    c = hyper.clock_
    change(hyper)
    a = hyper.make(signer)
    assert why in send(a, signer, c, k("XAU"), k("BTC", id=9)) and set(hyper.pos) == {"BTC"}


def test_another_builder_exchange_is_never_traded(hyper, signer):
    c = hyper.clock_
    a = hyper.make(signer)
    assert "does not list it" in send(a, signer, c, k("XAU"), markets={"XAU": {**GOLD, "hyperliquid": "flx:GOLD"}}) and not hyper.pos


def test_an_order_number_that_acts_on_another_market_sends_no_order(hyper, signer, monkeypatch):
    c = hyper.clock_
    a = hyper.make(signer)
    hyper.i_perpDexs = lambda b: [None, {"name": "flx"}, {"name": "xyz"}]  # the list in another order than the numbers
    hyper.coin = lambda i: "xyz:XYZ100"  # what 120003 would be on the exchange
    assert "does not show on xyz:GOLD" in send(a, signer, c, k("XAU")) and not hyper.pos


def test_what_a_minute_of_reading_weighs_on_hyperliquid(hyper, signer):
    """1,200 a minute is the limit for one address, WEIGHT_CAP what the agent uses of it."""
    from fuze.hyperliquid_venue import WEIGHT, WEIGHT_CAP
    c, out = hyper.clock_, {}
    for name, coins, calls in (("six", ["BTC"], ()), ("flat", ["BTC", "commodity"], ()), ("held", ["BTC", "commodity"], (k("XAU"),))):
        a = hyper.make(signer, coins=coins)
        send(a, signer, c, *calls)
        n = len(hyper.seen)
        for _ in range(12):  # a minute at one read every 5 s
            c.t += 5.0
            a.ex.account()
        out[name] = sum(WEIGHT.get(t, 20) for t, _ in hyper.seen[n:])
    print(out)
    assert out["six"] < out["flat"] < 450 and out["held"] < 450 < WEIGHT_CAP  # one request for the orders of both exchanges


@pytest.mark.parametrize("left", [(), ("BTC",), ("xyz:GOLD",)])
def test_orders_are_read_exchange_by_exchange_when_one_request_does_not_give_them_all(hyper, signer, left):
    c = hyper.clock_
    a = hyper.make(signer)
    real = hyper.i_frontendOpenOrders
    hyper.i_frontendOpenOrders = lambda b: [o for o in real(b) if b.get("dex") != "ALL_DEXS" or o["coin"] in left]
    send(a, signer, c, k("XAU"))
    for _ in range(3):
        send(a, signer, c, k("XAU"), k("BTC", id=9), rev=2)
    assert set(hyper.pos) == {"BTC", "xyz:GOLD"} and a.acct["brackets"] == {"XAU": 50, "BTC": 9}


# --- an upgrade, leftovers, the page, the AI tools ------------------------------------------------------------------------

@pytest.mark.parametrize("where", ["simulation", "lighter", "hyperliquid"])
def test_without_the_field_the_agent_does_byte_for_byte_what_0_28_0_did(where, monkeypatch):
    """Orders, state.json, status.json, the log and every sentence, with three saved configs (upgrade.py). Since 0.30.0 one
    sentence says markets where it said coins: with that word put back, every byte is the same."""
    import hashlib

    import upgrade
    from pathlib import Path
    monkeypatch.setenv("FUZE_HOME", "")  # the run sets its own
    was = json.loads((Path(__file__).parent / "upgrade.json").read_text())
    for i, saved in enumerate(upgrade.SAVED):
        for n, (got, want) in enumerate(zip(upgrade.run(where, saved), was[f"{where} {i}"], strict=True)):
            said, whole = (got[x].replace("is not among your markets", "is not among your coins") for x in ("said", "_"))
            assert said == want["said"] and hashlib.sha256(whole.encode()).hexdigest() == want["sha"], f"step {n} of {saved}: {whole}"



def test_the_first_step_after_an_upgrade_cuts_nothing_that_is_held():
    """What is held above max_x is kept with the memory of 0.28.0, and so is a type switched on beside it."""
    cfg, px = config.validate({}), 60000.0
    s = clean(payload(prices={"BTC": px}, calls=[k("BTC", id=9)]))
    m = decide(s, 1000.0, 1001.0, {"balance": 1000.0, "positions": {}, "brackets": {}}, cfg, {}, {}).memory
    units = m["set"]["BTC"]
    cfg["max_x"] = 1.0  # 1.2 times the balance is held: over the cap, as after a fall of the balance
    m["limits"] = {**m["limits"], "max_x": 1.0}
    acct = {"balance": 1000.0, "positions": {"BTC": units}, "brackets": {"BTC": 9}, "entries": {"BTC": px}}
    m = json.loads(json.dumps({**m, "rev": None}))  # as at every start
    assert decide(s, 1000.0, 1002.0, acct, cfg, {}, m).targets["BTC"] == units


def test_a_builder_order_left_over_is_cleared_when_the_market_is_opened_again(hyper, signer):
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c, k("XAU"))
    left = {i: dict(o) for i, o in hyper.orders.items()}
    send(a, signer, c, rev=2)
    hyper.orders.update(left)  # as if the exchange had kept the old pair
    send(a, signer, c, k("XAU", id=51, d=0.018), rev=3)
    send(a, signer, c, k("XAU", id=51, d=0.018), rev=3)
    assert hyper.pos["xyz:GOLD"] > 0 and len(hyper.orders) == 2 and not set(left) & set(hyper.orders) and a.acct["brackets"] == {"XAU": 51}


def test_the_page_shows_a_new_market(fake, signer):
    from fuze import ui
    c = Clock()
    a = agent(fake, signer, c)
    config.save(a.cfg)
    send(a, signer, c, k("XAU"))
    d = ui.snapshot(now=c.t)
    assert [p["coin"] for p in d["positions"]] == ["XAU"] and d["positions"][0]["lev"] == 25 and d["signal"]["calls"][0]["agent"]["do"] == "held"
    assert d["positions"][0]["name"] == d["signal"]["calls"][0]["name"] == d["trades"][0]["name"] == "Gold"
    assert d["limits"]["labels"]["coins"] == "markets" and d["limits"]["types_words"].startswith("Following commodity and index means")
    config.save({**a.cfg, "coins": ["BTC"]})
    st = config.read_json(a.home / "status.json")
    config.write_json(a.home / "status.json", {**st, "account": {**st["account"], "positions": {}, "brackets": {}}})  # not held
    d = ui.snapshot(now=c.t)
    assert d["signal"]["calls"] == []  # as in `fuze status`: only counted
    assert (d["signal"]["left"], d["signal"]["left_types"], d["signal"]["left_flag"]) == (1, ["commodity", "index"], "BTC,commodity,index")


def test_the_page_says_when_a_position_is_not_simply_held_until_its_call_ends(fake, signer):
    """It said "adds when the call repeats, and closes when the call ends" also when neither happens."""
    from fuze import ui
    c = Clock()
    a = agent(fake, signer, c)
    config.save(a.cfg)

    def page():
        d = ui.snapshot(now=c.t)
        return d["positions"][0]["unusual"], d["signal"]["calls"][0]["agent"]["why"] if d["signal"]["calls"] else "", d
    send(a, signer, c, k("XAU"))
    said, why, _ = page()
    assert said == "" and "as far as the limit of 1 times your balance for all markets outside the six coins together leaves room" in why
    send(a, signer, c, k("XAU"), markets={"XAU": {**GOLD, "hold": True}})
    said, why, _ = page()
    assert said.startswith("Our signal has it on hold") and why == f"holds it. {said}"
    (a.home / "PAUSE").touch()
    send(a, signer, c, k("XAU"))
    assert page()[0].startswith("PAUSE is on") and "closes when" not in page()[1]
    (a.home / "PAUSE").unlink()
    c.t += 70  # no message for over a minute
    a.tick()
    assert page()[0].startswith("No fresh signal") and "closes when" not in page()[1]
    send(a, signer, c, k("XAU"), markets={}, prices={"BTC": 60000.0})  # read for the six coins alone
    assert page()[0] == "Our last message gives no price of it: it is kept as it is."
    stuck(fake, 92)
    send(a, signer, c, rev=2)  # the call is over and nobody takes the close
    assert page()[0] == "Your agent is closing it: the order has not gone through yet."
    c.t += 600
    said, _, d = page()
    assert d["agent"]["state"] == "stopped" and said.startswith("Until your agent runs again, nothing is added")


def test_what_is_over_here_and_still_held_is_not_called_closed(fake, signer):
    from fuze import ui
    c = Clock()
    a = agent(fake, signer, c)
    config.save(a.cfg)
    send(a, signer, c, k("XAU"))
    st = config.read_json(a.home / "state.json")
    config.write_json(a.home / "status.json", {**config.read_json(a.home / "status.json"), "protected": {}})
    assert "are not in place now" in ui.snapshot(now=c.t)["signal"]["calls"][0]["agent"]["why"]
    config.write_json(a.home / "state.json", {**st, "calls": {}, "done": {"XAU": 50}})  # as after a close that did not fill
    assert ui.snapshot(now=c.t)["signal"]["calls"][0]["agent"]["why"].startswith("is closing what is left of it")


def test_the_page_and_the_status_say_why_a_market_is_not_opened_at_every_step(fake, signer, capsys, monkeypatch):
    """The agent's own sentence says it at the first step only; both said nothing after that."""
    from fuze import ui
    from fuze.cli import main
    c = Clock()
    fake.more[92] = {"daily_quote_token_volume": 1000.0}
    a = agent(fake, signer, c)
    config.save(a.cfg)

    def both():
        monkeypatch.setattr("fuze.cli.time.time", c)
        capsys.readouterr()
        main(["status"])
        return ui.snapshot(now=c.t)["signal"]["calls"][0]["agent"]["why"], capsys.readouterr().out
    for _ in range(3):
        send(a, signer, c, k("XAU"))
    why, out = both()
    assert why.startswith("does not open it: only $1,000") and "Not opened: Gold (XAU): only $1,000" in out
    fake.more[92] = {}
    send(a, signer, c, k("XAU"), markets={"XAU": {**GOLD, "hold": True}})
    why, out = both()
    assert why == "does not open it: our signal has it on hold." and "Not opened: Gold (XAU): our signal has it on hold." in out
    c.t += 300  # an old signal explains nothing
    assert "Not opened" not in both()[1]
    a = agent(fake, signer, c, max_x=1.0)
    config.save(a.cfg)
    for calls in ([k("XAU")], *[[k("XAU"), k("BTC", id=9)]] * 3):
        send(a, signer, c, *calls, rev=1 + len(calls))
    assert "Not opened: BTC: less than half of its entry fit" in both()[1]


def test_an_agent_that_follows_none_of_the_six_coins_does_not_list_them(fake, signer):
    c = Clock()
    a = agent(fake, signer, c, coins=["commodity"])
    said = send(a, signer, c, k("BTC", id=9))
    assert "the agent aims for nothing." in said and "BTC" not in said and "Bitcoin" not in said
    said = send(a, signer, c, k("XAU"), k("BTC", id=9), rev=2)
    assert "the agent aims for Gold (XAU) long" in said and "BTC" not in said and "Bitcoin" not in said


def test_markets_have_names_for_people_and_any_other_is_called_by_its_symbol():
    from fuze.protocol import NAMES, label
    assert [NAMES[c] for c in ("XAU", "XAG", "WTI", "US100", "NEW")] == ["Gold", "Silver", "WTI oil", "Nasdaq 100", "NEW"]
    assert [label(c) for c in ("BTC", "XAU", "WTI", "US100", "NEW")] == ["BTC", "Gold (XAU)", "WTI oil", "Nasdaq 100 (US100)", "NEW"]


@pytest.mark.parametrize("cmd", [["init"], ["limits", "--confirm", "RAISE"]])
def test_markets_and_coins_are_two_names_of_one_setting(fuze_home, capsys, cmd):
    from fuze.cli import main
    saved = []
    for flag in ("--coins", "--markets"):
        config.ensure_home()
        (fuze_home / "config.json").unlink(missing_ok=True)
        if cmd[0] == "limits":
            config.save(config.validate({"coins": ["BTC"]}))
        capsys.readouterr()
        assert main([*cmd, flag, "all, Commodity"]) == 0
        saved.append(((fuze_home / "config.json").read_text(), capsys.readouterr().out))
    assert saved[0] == saved[1] and config.load()["coins"] == [*COINS, "commodity"]  # the file keeps its key
    for both in (["--coins", "BTC", "--markets", "BTC"], ["--markets", "BTC", "--coins", "ETH"]):
        with pytest.raises(SystemExit) as e:
            main([*cmd, *both])
        assert e.value.code == 2 and "not allowed with argument" in capsys.readouterr().err
    assert (fuze_home / "config.json").read_text() == saved[1][0]


def test_adding_a_type_with_markets_needs_raise_too(fuze_home, monkeypatch, capsys):
    from fuze.cli import main
    config.ensure_home()
    config.save(config.validate({}))
    assert main(["limits", "--markets", "all,index"]) == 2 and config.load()["coins"] == list(COINS)
    assert "You are RAISING: markets BTC, ETH, HYPE, LIT, SOL, ZEC -> BTC, ETH, HYPE, LIT, SOL, ZEC, index" in capsys.readouterr().out
    assert main(["limits", "--markets", "gold"]) == 2
    assert "not GOLD. Markets outside the six coins are followed by their type: gold, silver and oil by commodity" in capsys.readouterr().out


def test_an_ai_tool_can_take_a_type_away_and_not_add_one(fuze_home):
    import asyncio
    pytest.importorskip("mcp")
    from fuze import mcp_server
    config.ensure_home()
    config.save(config.validate({"coins": ["BTC", "commodity", "index"]}))
    from test_mcp import call as tool
    from mcp.server.mcpserver.exceptions import ToolError
    with pytest.raises(ToolError, match="markets and coins are the same setting: give one of them. Nothing was changed"):
        tool("lower_limits", coins=["BTC"], markets=["BTC"])
    assert config.load()["coins"] == ["BTC", "commodity", "index"]
    assert tool("lower_limits", markets=["btc", "Commodity", "index"])["markets"] == ["BTC", "commodity", "index"]
    assert tool("lower_limits", coins=["btc", "Commodity"])["coins"] == ["BTC", "commodity"] == config.load()["coins"]
    assert tool("status")["markets"] == tool("status")["coins"] == ["BTC", "commodity"]


def test_a_slow_call_on_a_builder_market_rests_under_the_emergency_stop_and_flatten_closes_it(hyper, signer):
    one = {"coin": "XAU", "id": 1700000000, "side": "long", "confidence": 0.5, "px": 3570.0, "stop": 0.15, "opened": 900.0}
    c = hyper.clock_
    a = hyper.make(signer, horizon=10)
    send(a, signer, c, slow=[one])
    send(a, signer, c, slow=[one])
    stop, = hyper.orders.values()
    assert hyper.pos["xyz:GOLD"] > 0 and stop["coin"] == "xyz:GOLD" and stop["reduceOnly"] and a.acct["guards"]["XAU"]["units"] == pytest.approx(hyper.pos["xyz:GOLD"])
    assert a.ex.flatten() and not hyper.pos and not hyper.orders


# --- faults: whatever goes wrong with such a market or its exchange, the six coins trade on, and nothing that is held is given
# --- up because of it -----------------------------------------------------------------------------------------------------

READS = ("i_clearinghouseState", "i_allMids", "i_frontendOpenOrders", "i_metaAndAssetCtxs")


def silence(hyper, *names):
    """The builder exchange stops answering `names`; the main list answers on. Returns what brings it back."""
    was = {n: getattr(hyper, n) for n in names or READS}
    for n, real in was.items():
        def down(b, real=real):
            if b.get("dex"):
                raise OSError("xyz does not answer")
            return real(b)
        setattr(hyper, n, down)
    return lambda: [setattr(hyper, n, f) for n, f in was.items()]


@pytest.mark.parametrize("names", [(n,) for n in READS] + [READS])
def test_a_silent_builder_exchange_never_stops_the_six(hyper, signer, names):  # A1
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c)
    silence(hyper, *names)
    c.t += 61
    send(a, signer, c, k("XAU"), k("BTC", id=9), rev=2)
    assert "BTC" in hyper.pos and a.acct["brackets"]["BTC"] == 9


def test_a_list_of_builder_exchanges_that_cannot_be_read_never_stops_the_six(hyper, signer):  # A1b
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c)

    def down(b):
        raise OSError("list down")
    hyper.i_perpDexs = down
    c.t += 61
    send(a, signer, c, k("BTC", id=9), rev=2)
    assert "BTC" in hyper.pos


def test_gold_is_kept_while_its_exchange_is_silent_and_followed_again_after(hyper, signer):
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c, k("XAU"), k("BTC", id=9))
    gold = hyper.pos["xyz:GOLD"]
    back = silence(hyper)
    said = send(a, signer, c, k("BTC", id=9), rev=2)  # the gold call ended meanwhile
    assert hyper.pos["xyz:GOLD"] == gold and "Gold: its exchange does not answer; what you hold of it is kept as it is" in said
    back()
    send(a, signer, c, k("BTC", id=9), rev=2)
    assert set(hyper.pos) == {"BTC"} and not [o for o in hyper.orders.values() if o["coin"] == "xyz:GOLD"]


def test_a_start_while_the_builder_exchange_is_silent_takes_nothing_for_closed(hyper, signer):
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c, k("XAU"), k("BTC", id=9))
    gold, back = hyper.pos["xyz:GOLD"], silence(hyper)
    c.t += 61
    b = hyper.make(signer)
    b.tick()
    send(b, signer, c, k("XAU"), k("BTC", id=9))
    assert hyper.pos["xyz:GOLD"] == gold and "XAU" not in b.memory["done"] and b.acct["positions"]["XAU"] == pytest.approx(gold, rel=1e-3)
    back()
    c.t += 61
    n = len([x for x in hyper.actions if x["type"] == "order"])
    send(b, signer, c, k("XAU"), k("BTC", id=9))
    assert hyper.pos["xyz:GOLD"] == gold and "XAU" not in b.memory["done"] and len([x for x in hyper.actions if x["type"] == "order"]) == n


def test_a_close_that_does_not_fill_never_holds_up_the_six(hyper, signer, monkeypatch):  # A2
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c, k("XAU"))
    real = type(a.ex).market

    def market(self, coin, units, *x, **y):
        if coin == "XAU":  # the exchange took the order, and nothing matched: a market shut for the night
            self.cache = None
            return "0x0"
        return real(self, coin, units, *x, **y)
    monkeypatch.setattr(type(a.ex), "market", market)
    send(a, signer, c, rev=2)
    send(a, signer, c, k("BTC", id=9), rev=3)
    assert set(hyper.pos) == {"BTC", "xyz:GOLD"} and a.acct["brackets"]["BTC"] == 9 and not a.memory.get("retry_at")
    monkeypatch.setattr(type(a.ex), "market", real)
    send(a, signer, c, k("BTC", id=9), rev=3)
    assert set(hyper.pos) == {"BTC"}


def test_a_list_of_markets_that_cannot_be_read_never_stops_the_six(fake, signer):  # A3
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c)

    def down():
        raise OSError("list down")
    fake.markets = down
    send(a, signer, c, k("BTC", id=9), rev=2)
    assert fake.pos[1] > 0


def test_a_market_the_message_leaves_out_is_kept_for_a_day_and_then_closed(fake, signer):  # A6
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    gold = fake.pos[92]
    said = send(a, signer, c, rev=2, markets={}, prices={"BTC": 60000.0})
    assert fake.pos[92] == gold and "Gold: this message gives no price of it; what you hold of it is kept as it is" in said
    assert [o["type"] for o in fake.active_orders(92)] == ["take-profit-limit", "stop-loss-limit"]
    c.t += 86400
    send(a, signer, c, rev=2, markets={}, prices={"BTC": 60000.0})
    assert not fake.pos[92] and not fake.active_orders(92)


def test_a_market_back_in_the_message_is_followed_again(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    gold, n = fake.pos[92], len(fake.sent)
    send(a, signer, c, rev=2, markets={}, prices={"BTC": 60000.0})
    send(a, signer, c, k("XAU"))
    assert fake.pos[92] == gold and len(fake.sent) == n and "gone" not in a.memory and "still" not in a.memory
    send(a, signer, c, rev=3)  # named, and no call on it: that one ended
    assert not fake.pos[92]


def test_hold_keeps_what_is_held_and_opens_nothing(fake, signer):
    c, hold = Clock(), {"XAU": {**GOLD, "hold": True}, "WTI": {**OIL, "hold": True}, "US100": NDX}
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    gold, n = fake.pos[92], len(fake.sent)
    fake.px["XAU"] = 3540.0  # at a loss, and the call repeated: it would add
    said = send(a, signer, c, k("XAU", repeats=2), k("WTI", id=51), markets=hold, prices={**PX, "XAU": 3540.0})
    assert "Gold: our signal has it on hold; what you hold of it is kept as it is" in said
    assert "The WTI oil call 51 is not opened: our signal has it on hold" in said and len(fake.sent) == n
    send(a, signer, c, markets=hold)  # the call ends: still kept
    assert fake.pos[92] == gold and len(fake.sent) == n
    send(a, signer, c, k("WTI", id=51))  # the hold is lifted at the same revision
    assert not fake.pos[92] and not fake.pos.get(145) and "The WTI oil call 51 waits until what is held of Gold" in a.last_reason
    send(a, signer, c, k("WTI", id=51))  # gold is seen closed: its room is free
    assert fake.pos[145] > 0


def test_everything_is_closed_on_flatten_also_what_is_on_hold_or_left_out(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"), k("WTI", id=51), k("BTC", id=9))
    send(a, signer, c, k("BTC", id=9), markets={"XAU": {**GOLD, "hold": True}}, prices={"BTC": 60000.0, "XAU": 3570.0})
    assert fake.pos[92] and fake.pos[145]
    (a.home / "FLATTEN").touch()
    send(a, signer, c, k("BTC", id=9))
    assert not any(fake.pos.values())


def both(hyper, signer):
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c, k("XAU"), k("BTC", id=9))
    assert set(hyper.pos) == {"BTC", "xyz:GOLD"}
    silence(hyper)
    return a, c


@pytest.mark.parametrize("fails,left", [("XAU", "xyz:GOLD"), ("BTC", "BTC")])
def test_closing_everything_beside_a_silent_exchange(hyper, signer, monkeypatch, fails, left):  # A8
    a, c = both(hyper, signer)
    real = type(a.ex).market

    def market(self, coin, *x, **y):
        if coin == fails:
            raise RuntimeError("no order taken")
        return real(self, coin, *x, **y)
    monkeypatch.setattr(type(a.ex), "market", market)
    with pytest.raises(RuntimeError, match="no order taken"):  # the other one is closed, and the caller hears of this one
        a.ex.flatten()
    assert set(hyper.pos) == {left}
    monkeypatch.setattr(type(a.ex), "market", real)
    a.ex.flatten()  # the reads of xyz are still down: what the exchange answered to the close before is not closed again
    assert not hyper.pos


def test_the_flatten_file_closes_the_six_beside_a_silent_exchange(hyper, signer):  # A8
    a, c = both(hyper, signer)
    (a.home / "FLATTEN").touch()
    for _ in range(3):
        send(a, signer, c, k("BTC", id=9))
    assert "BTC" not in hyper.pos


def test_the_daily_loss_stop_closes_the_six_beside_a_silent_exchange(hyper, signer):  # A9
    a, c = both(hyper, signer)
    hyper.px["BTC"] = 53000.0
    for _ in range(3):
        send(a, signer, c, k("BTC", id=9))
    assert "BTC" not in hyper.pos


def test_a_market_that_costs_more_than_a_tenth_of_a_percent_is_said_once(hyper, signer, caplog):
    import logging
    c = hyper.clock_
    hyper.flags["xyz:GOLD"] = {"growthMode": "disabled"}
    a = hyper.make(signer)
    line = "Opening and closing Gold (XAU) costs 0.18% of the position's value on Hyperliquid."
    with caplog.at_level(logging.INFO, "fuze"):
        for _ in range(3):
            send(a, signer, c, k("XAU"))
    assert sum(line == r.getMessage() for r in caplog.records) == 1 and hyper.pos["xyz:GOLD"] > 0
    assert line in config.read_json(a.home / "status.json")["note"] and "WTI" not in config.read_json(a.home / "status.json")["note"]


def test_the_rehearsal_steps_pass_on_a_builder_market_of_the_test_exchange(monkeypatch):
    """On the test exchange a builder market has a number of its own (xyz is the 65th there: 750000 and up)."""
    import fake_hyperliquid as fh
    from eth_account import Account
    from fuze import modes
    from fuze.hyperliquid_venue import HyperliquidClient, HyperliquidVenue
    wallet, main = Account.create(), fh.FakeHyperliquid(net="testnet").i_meta({})
    monkeypatch.setitem(fh.MARKETS, "testnet", {**fh.MARKETS["testnet"], "xyz:META": (750008, 3, 10)})

    class Test(fh.FakeHyperliquid):
        def i_meta(self, b):
            return main

        def i_perpDexs(self, b):
            return [None, *({"name": f"d{i}"} for i in range(1, 65)), {"name": "xyz"}]

        def i_metaAndAssetCtxs(self, b):
            rows = [{"name": f"xyz:X{i}", "szDecimals": 1, "maxLeverage": 3, "isDelisted": True} for i in range(8)]
            rows.append({"name": "xyz:META", "szDecimals": 3, "maxLeverage": 10, "deployerFeeScale": "1.0", "growthMode": "enabled"})
            return [{"universe": rows, "collateralToken": 0}, [{"markPx": "623.0", "dayNtlVlm": "9000", "openInterest": "1"} for _ in rows]]

        def i_userAbstraction(self, b):
            return "unifiedAccount"

        def part(self, rows, name, b):
            return [r for r in rows if (":" in name(r)) == bool(b.get("dex"))]

        def i_clearinghouseState(self, b):
            st = super().i_clearinghouseState(b)
            return {**st, "assetPositions": self.part(st["assetPositions"], lambda p: p["position"]["coin"], b)}

        def i_frontendOpenOrders(self, b):
            return self.part(super().i_frontendOpenOrders(b), lambda o: o["coin"], b)

        def i_allMids(self, b):
            return {c: str(p) for c, p in self.px.items() if (":" in c) == bool(b.get("dex"))}

        def i_l2Book(self, b):
            return {"levels": [[{"px": "622.57"}], [{"px": "623.43"}]]}

    clock = Clock()
    f = Test(net="testnet", account="0x" + "a1" * 20, agent=wallet.address, clock=clock)
    f.px["xyz:META"] = 623.0
    monkeypatch.setattr(HyperliquidClient, "post", lambda self, path, body: f.post(path, json.loads(json.dumps(body))))
    v = HyperliquidVenue(HyperliquidClient("testnet", "0x" + "a1" * 20, wallet.key.hex(), clock=clock), clock, net="testnet",
                         extra={"META": {"type": "stock", "hyperliquid": "xyz:META"}})
    v.c.pace.cap = 10 ** 9
    lines = []
    rec = modes.rehearse(v, sleep=lambda s: None, say=lines.append, coin="META")
    assert rec["ok"], lines
    assert {o["a"] for x in f.actions if x["type"] == "order" for o in x["orders"]} == {750008} and not f.pos and not f.orders


def test_a_mode_change_waits_while_a_part_of_the_exchange_is_not_seen(hyper, signer):
    from fuze.cli import _held
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c)
    assert not _held(a.ex.account(fresh=True))
    silence(hyper)
    b = hyper.make(signer)
    assert _held(b.ex.account(fresh=True)) and not _held(a.ex.account(fresh=True))  # a saw it empty a moment ago


@pytest.mark.parametrize("flag", [True, False])
def test_a_coin_that_cannot_be_closed_keeps_no_other_open_when_everything_is_closed(fake, signer, monkeypatch, flag):
    """Bitcoin's order finds nobody: FLATTEN closes the others in the same step. A call that ends waits, as before 0.29.0."""
    monkeypatch.setitem(PX, "ETH", 2000.0)
    c = Clock()
    a = agent(fake, signer, c, coins=["BTC", "ETH", "commodity"])
    send(a, signer, c, k("BTC", id=9), k("ETH", id=10), k("XAU"))
    assert fake.pos[1] and fake.pos[0] and fake.pos[92]
    real = a.ex.market
    a.ex.market = lambda coin, *x, **y: "0x0" if coin == "BTC" else real(coin, *x, **y)
    if flag:
        (a.home / "FLATTEN").touch()
    send(a, signer, c, rev=2)
    assert fake.pos[1] and bool(fake.pos[0]) is bool(fake.pos[92]) is not flag


# --- one market that fails, and the limits beside it ------------------------------------------------------------------------

def step(a, signer, c, dt, *calls, **kw):
    """One message after dt seconds (send() waits 40)."""
    c.t += dt - 40
    return send(a, signer, c, *calls, **kw)


def stuck(fake, *ids):
    """Orders on these markets are taken and find nobody, like in a market that is shut for the weekend."""
    real = fake.market_order
    fake.market_order = lambda i, *x, **y: "0x0" if i in ids else real(i, *x, **y)


def others(fake):  # what is held of the added markets, in dollars
    return sum(fake.pos.get(i, 0.0) * PX[c] for c, i in (("XAU", 92), ("WTI", 145), ("US100", 181)))


def stops(fake, i=92):
    return [float(o["trigger_price"]) for o in fake.active_orders(i) if o["type"] == "stop-loss-limit"]


def rests(hyper, coin="xyz:GOLD"):
    return [o for o in hyper.orders.values() if o["coin"] == coin]


def once(hyper, name, after):
    """The builder exchange fails to answer `name` once, at the first ask after `after()` is true."""
    real, done = getattr(hyper, name), []

    def f(b):
        if b.get("dex") and not done and after():
            done.append(1)
            raise OSError("one lost answer")
        return real(b)
    setattr(hyper, name, f)
    return done


@pytest.mark.parametrize("why", ["a new call", "FLATTEN", "daily loss"])
def test_orders_of_one_market_that_cannot_be_read_never_stop_the_six_on_lighter(fake, signer, why):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"), *([k("BTC", id=9)] if why != "a new call" else []))
    gold, real = fake.pos[92], fake.active_orders

    def down(i):
        if i == 92:
            raise OSError("no answer")
        return real(i)
    fake.active_orders = down
    if why == "FLATTEN":
        (a.home / "FLATTEN").touch()
    if why == "daily loss":
        fake.bal = 850.0
    for _ in range(3):
        send(a, signer, c, k("XAU"), k("BTC", id=9), rev=2)
    assert bool(fake.pos[1]) is (why == "a new call") and fake.pos[92] in (gold, 0.0)


@pytest.mark.parametrize("lost", ["i_clearinghouseState", "i_allMids"])
@pytest.mark.parametrize("minutes", [0, 10])
def test_gold_bought_when_its_exchange_stops_answering_rests_under_its_pair_at_once(hyper, signer, lost, minutes):
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c)
    if minutes:
        real = getattr(hyper, lost)

        def down(b):
            if b.get("dex") and "xyz:GOLD" in hyper.pos:
                raise OSError("no answer")
            return real(b)
        setattr(hyper, lost, down)
    else:
        once(hyper, lost, lambda: "xyz:GOLD" in hyper.pos)
    step(a, signer, c, 2, k("XAU"), rev=2)
    step(a, signer, c, 5, k("XAU"), rev=2)
    assert hyper.pos["xyz:GOLD"] and len(rests(hyper)) == 2
    for _ in range(int(minutes * 12)):
        step(a, signer, c, 5, k("XAU"), rev=2)
    assert hyper.pos["xyz:GOLD"] and len(rests(hyper)) == 2


def test_the_limits_hold_while_gold_cannot_be_closed(fake, signer):
    c = Clock()
    a = agent(fake, signer, c, max_x=1.5)
    send(a, signer, c, k("XAU"))
    stuck(fake, 92)
    send(a, signer, c, rev=2)  # the gold call ended, and its close finds nobody
    assert "The WTI oil call 51 waits until what is held of Gold and not wanted any more is closed" in send(a, signer, c, k("WTI", id=51), rev=3)
    for _ in range(4):
        send(a, signer, c, k("WTI", id=51), k("BTC", id=9), rev=4)
    assert others(fake) <= 1010 and others(fake) + fake.pos[1] * PX["BTC"] <= 1515 and fake.pos[1]


def test_a_new_call_opens_only_once_the_ended_one_is_gone(fake, signer):
    c, top = Clock(), [0.0]
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    real = fake.market_order

    def order(*x):
        r = real(*x)
        top[0] = max(top[0], others(fake))
        return r
    fake.market_order = order
    for _ in range(2):
        send(a, signer, c, k("WTI", id=51), rev=2)
    assert top[0] <= 1010 and fake.pos[145] * PX["WTI"] == pytest.approx(1000, rel=0.01)


def test_the_rest_of_an_entry_that_filled_in_part_never_goes_past_the_limit(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("US100", id=52))
    fake.pos[181] = round(fake.pos[181] * 0.6, 6)  # filled in part, and a gold opening that a crash left no note of
    fake.pos[92] = 0.16
    for _ in range(3):
        send(a, signer, c, k("US100", id=52), k("XAU"), rev=2)
    assert others(fake) <= 1200 and fake.pos[181] > 0  # what is held stays, and nothing is bought on top of it


@pytest.mark.parametrize("wrong", [3690.0, 35700.0])
def test_a_wrong_price_in_a_message_never_moves_the_stop_loss(fake, signer, wrong):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    send(a, signer, c, k("XAU"), prices={**PX, "XAU": wrong})  # the exchange still says 3570
    send(a, signer, c, k("XAU"))
    assert fake.pos[92] > 0 and stops(fake) == [pytest.approx(3498.6)]


@pytest.mark.parametrize("kw", [{"markets": {"XAU": {**GOLD, "hold": True}}, "prices": {**PX, "XAU": 3391.5}},
                                {"markets": {}, "prices": {"BTC": 60000.0}}], ids=["hold", "left out"])
def test_a_gap_past_the_stop_loss_is_closed_also_on_hold(fake, signer, kw):
    """Lighter's stop loss is a limit order 2% past its trigger: a market that opens again 5% lower leaves it unfilled."""
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    fake.px["XAU"] = 3391.5
    said = send(a, signer, c, **kw)
    assert not fake.pos[92] and "Gold: the price there is far past its stop loss, which could not fill" in said


def test_an_add_that_was_not_seen_to_fill_gets_the_pair_for_all_of_it_also_on_hold(hyper, signer):
    c, low = hyper.clock_, {**k("XAU"), "confidence": 0.51}
    a = hyper.make(signer)
    send(a, signer, c, low)
    first, px = hyper.pos["xyz:GOLD"], {**PX, "XAU": 3550.0}
    hyper.px["xyz:GOLD"] = 3550.0
    done = once(hyper, "i_clearinghouseState", lambda: hyper.pos["xyz:GOLD"] > first)
    send(a, signer, c, {**low, "repeats": 2}, prices=px, rev=2)
    assert done
    for _ in range(3):
        send(a, signer, c, {**low, "repeats": 2}, prices=px, rev=2, markets={"XAU": {**GOLD, "hold": True}})
    assert hyper.pos["xyz:GOLD"] > first and {float(o["sz"]) for o in rests(hyper)} == {hyper.pos["xyz:GOLD"]}


@pytest.mark.parametrize("wrong", [357.0, 35700.0])
def test_a_wrong_price_of_what_is_held_never_decides_the_room_of_the_rest(fake, signer, wrong):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    send(a, signer, c, k("XAU"), k("WTI", id=51), k("BTC", id=9), prices={**PX, "XAU": wrong}, rev=2)
    assert fake.pos[1] > 0 and others(fake) <= 1010


@pytest.mark.parametrize("facts", [{"daily_quote_token_volume": 1000.0}, {"taker_fee": "0.5000"}, {"mark_price": "3750.0"}], ids=["thin", "fee", "5% apart"])
def test_the_second_try_of_an_opening_passes_every_check_again(fake, signer, facts):
    c = Clock()
    fake.book["XAU"] = (3560.0, 3580.0)  # wide at the first try: no order
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    fake.book.clear()
    fake.more[92] = facts
    for _ in range(3):
        send(a, signer, c, k("XAU"))
    assert not fake.markets_sent()
    fake.more[92] = {}
    for _ in range(2):
        send(a, signer, c, k("XAU"), rev=2)
    assert fake.pos[92] > 0


def test_one_lost_read_of_the_open_orders_never_closes_gold(hyper, signer):
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c)
    done = [once(hyper, "i_frontendOpenOrders", lambda: len(rests(hyper)) == 2)]
    for _ in range(30):
        step(a, signer, c, 5, k("XAU"), rev=2)
    assert done[0] and hyper.pos["xyz:GOLD"] and len(rests(hyper)) == 2


def test_closing_everything_after_a_restart_never_calls_closed_what_is_not_seen(hyper, signer):
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c, k("XAU"), k("BTC", id=9))
    silence(hyper, "i_clearinghouseState", "i_allMids", "i_frontendOpenOrders")
    b = hyper.make(signer)
    with pytest.raises(RuntimeError, match=r"Gold \(XAU\): the exchange does not answer, so what you hold of it was not closed"):
        b.ex.flatten()  # `fuze flatten`, in a process of its own
    assert "BTC" not in hyper.pos
    b = hyper.make(signer)
    (b.home / "FLATTEN").touch()
    real, hyper.post = hyper.post, lambda path, body: (_ for _ in ()).throw(OSError("no order taken")) if path == "/exchange" else real(path, body)
    assert "Gold (XAU): its exchange does not answer; what you hold of it could not be closed yet" in send(b, signer, c)
    hyper.post = real
    for _ in range(3):
        send(b, signer, c)  # orders are taken again, the reads still fail
    assert not hyper.pos


def test_a_close_that_finds_nobody_puts_the_stop_loss_back(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    stuck(fake, 92)
    send(a, signer, c, rev=2)
    assert fake.pos[92] > 0 and stops(fake) == [pytest.approx(3498.6)]
    (a.home / "FLATTEN").touch()
    for _ in range(3):
        send(a, signer, c, rev=2)
    assert fake.pos[92] > 0 and stops(fake) == [pytest.approx(3498.6)]


def test_orders_that_stop_halfway_leave_what_is_held_under_its_stop_loss(fake, signer):
    """The pair is cancelled for a close, and the answer to that is lost: it is placed again before the next try."""
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    real, lost = a.ex.cancel, []

    def cancel(coin):
        real(coin)
        if not lost:
            lost.append(1)
            raise OSError("no answer")
    a.ex.cancel = cancel
    send(a, signer, c, rev=2)
    assert lost and fake.pos[92] > 0 and not stops(fake)
    step(a, signer, c, 5, rev=2)
    assert stops(fake) == [pytest.approx(3498.6)]
    for _ in range(2):
        send(a, signer, c, rev=2)
    assert not fake.pos[92]


def test_a_cancelled_pair_is_placed_again_also_while_the_exchange_does_not_say_what_is_held(hyper, signer):
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c, k("XAU"))
    real, lost = a.ex.cancel, []

    def cancel(coin):
        real(coin)
        if not lost:
            lost.append(1)
            silence(hyper)  # the cancel went through, its answer and every later read did not; orders are still taken
            raise OSError("no answer")
    a.ex.cancel = cancel
    send(a, signer, c, rev=2)
    assert lost and hyper.pos["xyz:GOLD"] and not rests(hyper)
    for _ in range(3):
        send(a, signer, c, rev=2)
    assert hyper.pos["xyz:GOLD"] and len(rests(hyper)) == 2


@pytest.mark.parametrize("coins", [["BTC"], ["BTC", "commodity"]])
def test_closing_everything_while_lighters_market_list_does_not_answer(fake, signer, coins):
    c = Clock()
    a = agent(fake, signer, c, coins=coins)
    send(a, signer, c, k("XAU"), k("BTC", id=9))

    def down():
        raise OSError("list down")
    fake.markets = down
    (a.home / "FLATTEN").touch()
    for _ in range(3):
        send(a, signer, c, k("XAU"), k("BTC", id=9))
    assert not any(fake.pos.values())


def test_an_order_number_is_checked_before_the_first_opening_also_when_the_leverage_is_right(hyper, signer, monkeypatch):
    import fake_hyperliquid as fh
    monkeypatch.setitem(fh.MARKETS["mainnet"], "xyz:OTHER", (110099, 4, 25))
    hyper.px["xyz:OTHER"] = 3000.0
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c, k("XAU"))
    send(a, signer, c, rev=2)
    assert not hyper.pos and hyper.lev["xyz:GOLD"] == ("cross", 25)
    real, hyper.coin = hyper.coin, lambda i: "xyz:OTHER" if i >= 120000 else real(i)  # another market under the new number
    hyper.i_perpDexs = lambda b: [None, {"name": "flx"}, {"name": "xyz"}]
    for ex in (a, hyper.make(signer)):  # the number changed, and a new start
        c.t += 61
        assert "does not show on xyz:GOLD" in send(ex, signer, c, k("XAU", id=51), rev=3) and not hyper.pos


def test_an_exchange_that_hangs_takes_little_of_the_six_coins_time(hyper, signer):
    c, spent = hyper.clock_, [0.0]
    a = hyper.make(signer)
    send(a, signer, c)
    for n in READS:
        def f(b, real=getattr(hyper, n)):
            if b.get("dex"):
                c.t += 10  # the time limit of one request
                spent[0] += 10
                raise OSError("timed out")
            return real(b)
        setattr(hyper, n, f)
    t0 = c.t
    while c.t - t0 < 900:
        step(a, signer, c, 5)
    assert 0 < spent[0] < 0.1 * (c.t - t0)


def test_the_simulation_reads_its_list_again_before_it_calls_a_price_strange(signer, monkeypatch, fuze_home):
    now = {"XAU": 3570.0}
    monkeypatch.setattr("fuze.dry.public", lambda ex, names: {"XAU": {"lev": 25, "off": "", "vol": 5e6, "oi": 5e6, "fee": 0.0, "mark": now["XAU"]}})
    c = Clock()
    a = Agent(config.validate({"coins": ["BTC", "commodity"]}), home=config.ensure_home(), keys=signer.keys, clock=c, sleep=lambda s: None)
    send(a, signer, c)
    now["XAU"] = 3612.84  # the exchange and the signal both move 1.2%, inside the 300 s the list is kept
    said = send(a, signer, c, {**k("XAU"), "px": 3612.84, "tp": 3685.1, "sl": 3540.58}, prices={**PX, "XAU": 3612.84}, rev=2)
    assert a.acct["positions"].get("XAU", 0) > 0, said


def test_a_market_at_its_price_limit_is_never_called_a_wrong_key(hyper, signer, monkeypatch, caplog):
    c = hyper.clock_
    a = hyper.make(signer)

    def refused(*x, **y):
        raise RuntimeError("Hyperliquid refused the market order: Order price too far from oracle")
    monkeypatch.setattr(a.ex, "market", refused)
    said = send(a, signer, c, k("XAU"))
    assert "Gold (XAU): Hyperliquid refused the order because its price is past the market's price limit" in said and "key" not in said + caplog.text


def test_a_message_read_in_part_is_said_and_a_signer_checks_strictly(fake, signer, caplog):
    from fuze.protocol import strict
    c, bad = Clock(), {"calls": [k("BTC", id=9), {**k("XAU"), "tp": 1.0}]}
    assert strict({**msg(), **bad}) is None and strict(msg(k("XAU"))) == clean(msg(k("XAU")))
    a = agent(fake, signer, c)
    for _ in range(2):
        c.t += 40
        a.handle(json.dumps(signer.envelope({**msg(ts=c.t, expires=c.t + 60), **bad})))
    note = "Our last message had a mistake on a market outside the six coins"
    assert caplog.text.count(note) == 1 and note in config.read_json(a.home / "status.json")["note"] and fake.pos[1] > 0
    send(a, signer, c, k("BTC", id=9))
    assert note not in config.read_json(a.home / "status.json")["note"]


def test_switching_a_type_on_warns_of_what_the_user_holds_there():
    assert "What you hold yourself in such a market on this account is taken for the agent's and is closed" in sizing.types_words(["commodity"])
    assert sizing.types_words([]) == ""


def test_the_status_of_a_user_of_the_six_coins_shows_nothing_of_the_others(fake, signer, capsys):
    from fuze.cli import main
    c = Clock()
    a = agent(fake, signer, c, coins=list(COINS))
    config.save(config.validate({}))
    send(a, signer, c, k("XAU"), k("BTC", id=9), activity={"BTC": 50, "XAU": 60})
    capsys.readouterr()
    assert main(["status"]) == 0
    out = capsys.readouterr().out
    assert "XAU" not in out and "US100" not in out and "Our calls: BTC long" in out
    assert "Our calls on types of market you do not follow: 1, left out here (`fuze limits --markets` adds a type)." in out
    pytest.importorskip("mcp")
    from test_mcp import call as tool
    got = tool("status")
    assert [x["coin"] for x in got["calls"]] == ["BTC"] and got["activity"] == {"BTC": 50} and got["calls_not_followed"] == 1
    assert "XAU" not in str(got["positions_usd"])


def test_a_type_our_signal_does_not_carry_is_said_once(fake, signer, caplog):
    import logging
    c, line = Clock(), "You follow commodity and index; our signal carries no such market now."
    a = agent(fake, signer, c)
    with caplog.at_level(logging.INFO, "fuze"):
        for _ in range(3):
            send(a, signer, c, k("BTC", id=9), markets={}, prices={"BTC": 60000.0})
    assert caplog.text.count(line) == 1 and line in config.read_json(a.home / "status.json")["note"]


# --- what the last check before the release found -------------------------------------------------------------------------

def shut(hyper, *ids):
    """Nobody takes an order at market on these markets; a take profit and a stop loss still rest."""
    real = hyper.one
    hyper.one = lambda o: {"error": f"Order could not immediately match against any resting orders. asset={o['a']}"} \
        if o["a"] in (ids or (110003,)) and "limit" in o["t"] else real(o)
    return lambda: setattr(hyper, "one", real)


@pytest.mark.parametrize("where", ["lighter", "hyperliquid"])
def test_a_step_that_sends_nothing_reads_the_account_once(request, signer, where):
    """A market that cannot be closed is acted on at every step: that took a second read each time, and the limit with it."""
    c, n = Clock(), []
    if where == "lighter":
        x = request.getfixturevalue("fake")
        a, name = agent(x, signer, c), "account"
    else:
        x = request.getfixturevalue("hyper")
        a, c, name = x.make(signer), x.clock_, "i_spotClearinghouseState"
    real = getattr(x, name)
    setattr(x, name, lambda *b: n.append(c.t) or real(*b))
    send(a, signer, c, k("XAU"))
    stuck(x, 92) if where == "lighter" else shut(x)
    step(a, signer, c, 5, rev=2)
    assert a.acct["positions"]["XAU"] and "XAU" in a.acct["brackets"]
    n.clear()
    for i in range(11):
        assert "Gold orders wait" in step(a, signer, c, 5, rev=2) and len(n) == i + 1
    step(a, signer, c, 5, rev=2)  # the next try: an order was sent, so the account is read after it
    assert len(n) > 13


@pytest.mark.parametrize("lost", [("i_allMids",), ("i_frontendOpenOrders",), ("i_clearinghouseState",), ("i_metaAndAssetCtxs",), READS])
def test_gold_without_its_stop_loss_gets_it_soon_after_its_exchange_answers_again(hyper, signer, lost):
    """Bought, and the agent is stopped before it reads that; it starts again while the exchange does not answer for 6 minutes."""
    class Kill(BaseException):
        pass
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c)
    real = hyper.exchange

    def killed(b):
        real(b)
        if b["action"]["type"] == "order":
            hyper.exchange = real
            raise Kill
        return {"status": "ok", "response": {"type": "default"}}
    hyper.exchange = killed
    with pytest.raises(Kill):
        step(a, signer, c, 5, k("XAU"), rev=2)
    assert hyper.pos["xyz:GOLD"] and not rests(hyper)
    back, t0 = silence(hyper, *lost), c.t
    a = hyper.make(signer)
    while c.t - t0 < 360:
        step(a, signer, c, 5, k("XAU"), rev=2)
    back()
    while not rests(hyper) and c.t - t0 < 900:
        step(a, signer, c, 5, k("XAU"), rev=2)
    assert len(rests(hyper)) == 2 and c.t - t0 <= 360 + 30 + 10


def test_an_exchange_that_hangs_is_left_alone_longer_while_gold_rests_under_its_pair(hyper, signer):
    c, asked = hyper.clock_, []
    a = hyper.make(signer)
    send(a, signer, c, k("XAU"))
    for n in READS:
        def f(b, real=getattr(hyper, n)):
            if b.get("dex"):
                asked.append(c.t)
                raise OSError("timed out")
            return real(b)
        setattr(hyper, n, f)
    for _ in range(360):
        step(a, signer, c, 5, k("XAU"))
    assert 290 <= asked[-1] - asked[-2] <= 310 and hyper.pos["xyz:GOLD"] and len(rests(hyper)) == 2


def thin(fake, on):
    fake.more[92] = {"daily_quote_token_volume": 5e5} if on else {}


def no_list(fake, on, real=[]):
    def down():
        raise OSError("list down")
    if on:
        real.append(fake.markets)
    fake.markets = down if on else real.pop()


@pytest.mark.parametrize("fault", [thin, no_list])
def test_a_call_refused_for_a_passing_reason_is_opened_once_it_has_passed(fake, signer, fault):
    """At the same revision: the signal raises it only when a call opens, repeats or ends."""
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c)
    fault(fake, True)
    for _ in range(3):
        send(a, signer, c, k("XAU"), rev=2)
    assert not fake.pos.get(92) and "nothing to change" in a.last_reason
    fault(fake, False)
    send(a, signer, c, k("XAU"), rev=2)
    assert fake.pos[92] > 0 and "strange" not in a.memory
    n = len(fake.sent)
    for _ in range(3):
        send(a, signer, c, k("XAU"), rev=2)
    assert len(fake.sent) == n


def test_a_price_that_was_apart_for_one_read_keeps_no_call_shut(hyper, signer):
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c)
    hyper.px["xyz:GOLD"] = 3570 * 1.012
    assert "more than 1% from the signal's" in step(a, signer, c, 5, k("XAU"), rev=2) and not hyper.pos
    hyper.px["xyz:GOLD"] = 3570.0
    step(a, signer, c, 5, k("XAU"), rev=2)
    assert hyper.pos["xyz:GOLD"] > 0


@pytest.mark.parametrize("calls,px,why", [((), 3570.0, ""), ((k("XAU"),), 3497.0, "the price is past its stop loss"),
                                          ((k("XAU"),), 3645.0, "the price is past its take profit")])
def test_a_refused_call_is_not_opened_late_when_it_ended_or_its_price_is_gone(fake, signer, calls, px, why):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c)
    thin(fake, True)
    send(a, signer, c, k("XAU"), rev=2)
    thin(fake, False)
    fake.px["XAU"] = px
    said = ""
    for _ in range(3):
        said += send(a, signer, c, *calls, rev=2, prices={**PX, "XAU": px})
    assert why in said and not fake.markets_sent()


def closes(hyper):
    """Keeps (time, orders resting on gold) of every order that closes gold."""
    out, real = [], hyper.one

    def one(o):
        if o["a"] == 110003 and "limit" in o["t"] and o["r"]:
            out.append((hyper.clock_.t, len(rests(hyper))))
        return real(o)
    hyper.one = one
    return out


def test_a_market_that_stays_shut_is_tried_less_and_less_often_under_its_pair(hyper, signer, caplog):
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c, k("XAU"))
    back = shut(hyper)
    tried = closes(hyper)
    while c.t < 1050 + 7200:
        said = step(a, signer, c, 10, rev=2)
        assert hyper.pos["xyz:GOLD"] and len(rests(hyper)) == 2  # at the end of every step, and so until the next try
    gaps = [round(y[0] - x[0]) for x, y in zip(tried, tried[1:])]
    assert gaps[:2] == [60, 60] and gaps[2:5] == [120, 240, 480] and set(gaps[5:]) == {900} and len(tried) < 14
    assert caplog.text.count("Gold (XAU): 3 orders in a row to close it did not go through. The tries now come further apart, up to 15 minutes") == 1
    assert "orders to close it did not go through; the next try is at " in said
    back()
    for _ in range(91):
        step(a, signer, c, 10, rev=2)
    assert not hyper.pos and not hyper.orders and not a.shut  # open again: closed at the next try, and the count starts anew


def test_a_pair_that_was_lost_while_the_market_is_shut_is_placed_again(fake, signer):
    """One request without an answer, at the moment the pair is put back: it stood under the emergency stop alone until somebody
    took the close."""
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    stuck(fake, 92)
    real = fake.tp_sl

    def once_down(*x):
        fake.tp_sl = real
        raise OSError("no answer")
    fake.tp_sl = once_down
    step(a, signer, c, 5, rev=2)
    assert fake.pos[92] > 0 and not stops(fake) and fake.tp_sl is real
    for _ in range(12):
        step(a, signer, c, 5, rev=2)
    assert fake.pos[92] > 0 and stops(fake) == [pytest.approx(3498.6)] and not a.memory["lost"]


def test_a_slow_position_in_a_shut_market_waits_under_its_emergency_stop(hyper, signer):
    one = {"coin": "XAU", "id": 1700000000, "side": "long", "confidence": 0.5, "px": 3570.0, "stop": 0.15, "opened": 900.0}
    c = hyper.clock_
    a = hyper.make(signer, horizon=10)
    send(a, signer, c, slow=[one])
    shut(hyper)
    tried = closes(hyper)
    while c.t < 1050 + 3600:
        step(a, signer, c, 10, slow=[], rev=2)
        assert len(rests(hyper)) == 1
    assert [round(y[0] - x[0]) for x, y in zip(tried, tried[1:])] == [60, 60, 120, 240, 480, 900, 900]


@pytest.mark.parametrize("why", ["FLATTEN", "daily loss", "flat", "a gap past the stop loss", "no pair"])
def test_what_has_to_be_closed_now_is_tried_every_minute_as_before(hyper, signer, why):
    c = hyper.clock_
    a = hyper.make(signer)
    send(a, signer, c, k("XAU"))
    shut(hyper)
    tried, kw = closes(hyper), {"rev": 2}
    while len(tried) < 6:  # the next try is now 900 s away
        step(a, signer, c, 10, **kw)
    for _ in range(7):
        step(a, signer, c, 10, **kw)
    n = len(tried)
    assert n == 6
    if why == "FLATTEN":
        (a.home / "FLATTEN").touch()
    elif why == "daily loss":
        hyper.cash -= 150
    elif why == "flat":
        kw["state"] = "flat"
    elif why == "no pair":  # cancelled on the exchange, and a new one is refused
        hyper.orders.clear()
        hyper.refuse[("xyz:GOLD", "sl")] = "no"
    else:
        hyper.px["xyz:GOLD"] = 3390.0
        kw["prices"] = {**PX, "XAU": 3390.0}
    for _ in range(20):
        step(a, signer, c, 10, **kw)
    times = sorted({t for t, _ in tried[n:]})
    assert len(times) == 4 and [y - x for x, y in zip(times, times[1:])] == [60, 60, 60]


def test_a_market_that_cannot_be_closed_never_keeps_the_next_call_on_it_shut(fake, signer):
    """Shut for hours; then a new call on the same side takes what is held for its own, and what is missing is bought at once."""
    c, low = Clock(), {**k("XAU"), "confidence": 0.51}
    a = agent(fake, signer, c)
    send(a, signer, c, low)
    was, real = fake.pos[92], fake.market_order
    stuck(fake, 92)
    for _ in range(40):
        send(a, signer, c, rev=2)
    fake.market_order = real
    for _ in range(3):
        step(a, signer, c, 30, k("XAU", id=51), rev=3)
    assert fake.pos[92] > was and a.acct["brackets"] == {"XAU": 51} and not a.shut


@pytest.mark.parametrize("first", [True, False])
def test_the_simulation_asks_again_soon_for_a_list_that_did_not_answer(signer, monkeypatch, fuze_home, first):
    now = {"down": first}

    def public(ex, names):
        if now["down"]:
            raise OSError("no answer")
        return {"XAU": {"lev": 25, "off": "", "vol": 5e6, "oi": 5e6, "fee": 0.0, "mark": 3570.0}}
    monkeypatch.setattr("fuze.dry.public", public)
    c = Clock()
    a = Agent(config.validate({"coins": ["BTC", "commodity"]}), home=config.ensure_home(), keys=signer.keys, clock=c, sleep=lambda s: None)
    send(a, signer, c)
    now["down"] = True
    c.t += 0 if first else 300
    assert "Gold call 50 is not opened: its exchange does not answer" in step(a, signer, c, 5, k("XAU"), rev=2)
    now["down"] = False
    for _ in range(7):
        step(a, signer, c, 5, k("XAU"), rev=2)
    assert a.acct["positions"]["XAU"] > 0


# --- what the check of those fixes found ------------------------------------------------------------------------------------

BOTH = pytest.mark.parametrize("where", ["lighter", "hyperliquid"])


class World:
    """One exchange with the agent on it: what a test does to it in the same words on both."""

    def __init__(self, request, signer, where, **cfg):
        self.li = where == "lighter"
        self.x = request.getfixturevalue("fake" if self.li else "hyper")
        self.signer, self.cfg, self.c = signer, cfg, Clock() if self.li else self.x.clock_
        self.start()

    def start(self):  # also a restart
        self.a = agent(self.x, self.signer, self.c, **self.cfg) if self.li else self.x.make(self.signer, **self.cfg)

    def step(self, dt, *calls, **kw):
        return step(self.a, self.signer, self.c, dt, *calls, **kw)

    def held(self, coin="XAU"):
        return self.x.pos.get({"XAU": (92, "xyz:GOLD"), "WTI": (145, "xyz:CL"), "BTC": (1, "BTC")}[coin][not self.li], 0.0)

    def price(self, px):
        self.x.px["XAU" if self.li else "xyz:GOLD"] = px

    def shut(self):
        """Nobody takes an order at market on gold. Returns what opens it again."""
        real = None if self.li else shut(self.x)
        if not self.li:
            return real
        real = self.x.market_order
        stuck(self.x, 92)
        return lambda: setattr(self.x, "market_order", real)


@BOTH
@pytest.mark.parametrize("who", ["a turn", "Bitcoin", "oil"])
def test_a_call_that_waits_for_a_shut_market_is_opened_soon_after_it_trades_again(request, signer, where, who):
    """Gold's call ended and nobody took the close for two hours: the tries were 15 minutes apart, also while a call waited."""
    w = World(request, signer, where, **({"max_x": 1.5} if who == "Bitcoin" else {}))
    w.step(5, k("XAU"))
    back = w.shut()
    for _ in range(733):
        w.step(10, rev=2)
    assert w.a.shut["XAU"][0] > 5 and w.held() > 0
    coin, one = {"a turn": ("XAU", k("XAU", id=60, side="short")), "Bitcoin": ("BTC", k("BTC", id=9)), "oil": ("WTI", k("WTI", id=51))}[who]
    assert "waits until what is held of Gold and not wanted any more is closed" in w.step(10, one, rev=3)
    for _ in range(12):
        w.step(10, one, rev=3)
        assert w.held() > 0 and "XAU" in w.a.acct["brackets"]  # shut: it rests under its pair between these tries too
    back()
    t0, want = w.c.t, -1 if who == "a turn" else 1
    while w.held(coin) * want <= 0 and w.c.t - t0 < 1000:
        w.step(10, one, rev=3)
    assert w.c.t - t0 <= 70


@BOTH
def test_a_smaller_call_on_the_same_side_waits_for_nothing(request, signer, where):
    """What is held over it is closed like a position whose call ended: each try leaves a part of it without its pair for a step."""
    w = World(request, signer, where)
    w.step(5, k("XAU"))
    w.shut()
    for _ in range(360):
        w.step(5, {**k("XAU", id=51), "confidence": 0.505}, rev=2)
    assert w.a.shut["XAU"][0] == 6


@BOTH
def test_a_close_that_got_no_answer_is_not_counted_as_finding_nobody(request, signer, where):
    w = World(request, signer, where)
    w.step(5, k("XAU"))
    name = "market_order" if w.li else "exchange"
    real = getattr(w.x, name)

    def down(b, *x):
        o = {} if w.li else (b["action"].get("orders") or [{}])[0]
        if b == 92 if w.li else o.get("a") == 110003 and "limit" in o["t"]:
            raise OSError("timed out")
        return real(b, *x)
    setattr(w.x, name, down)
    for _ in range(100):
        said = w.step(10, rev=2)
    assert w.held() and "to close it" not in said and not w.a.shut
    setattr(w.x, name, real)
    for _ in range(7):
        w.step(10, rev=2)
    assert not w.held()


@BOTH
def test_a_call_refused_at_the_users_point_waits_for_that_point_again(request, signer, where):
    """scalp_wait 0.5%: the point was reached while gold was not fit; the call was opened later at any price, 1.5% above it."""
    w, fit = World(request, signer, where, scalp_wait=0.5), [True]
    if not w.li:
        real = w.x.i_metaAndAssetCtxs
        w.x.i_metaAndAssetCtxs = lambda b: [(m := real(b))[0], [{**r, "dayNtlVlm": "6e6" if fit[0] else "5e5"} for r in m[1]]]

    def thinner(on):
        fit[0] = not on
        if w.li:
            thin(w.x, on)

    def go(px, n=20):
        w.price(px)
        for _ in range(n):
            w.step(5, k("XAU"), rev=2, prices={**PX, "XAU": px})
        return w.held()
    w.step(5)
    thinner(True)
    w.step(65), w.step(5)
    applied, real_apply = [], w.a.apply
    w.a.apply = lambda *x: applied.append(1) or real_apply(*x)
    assert not go(3548.0) and len(applied) == 1  # refused at the point; no other step is acted on while it stays there
    assert not go(3606.0)
    thinner(False)
    assert not go(3606.0)
    assert go(3548.0, 2) > 0


def test_an_exchange_that_hangs_on_the_open_orders_is_waited_for_once_at_each_try(hyper, signer):
    """Gold is held with no pair seen: each try asked for all exchanges together, then for xyz alone, 10 s each."""
    class Kill(BaseException):
        pass
    c, real, hung = hyper.clock_, hyper.exchange, []
    a = hyper.make(signer)
    step(a, signer, c, 5)

    def killed(b):
        real(b)
        if b["action"]["type"] == "order":
            hyper.exchange = real
            raise Kill
        return {"status": "ok", "response": {"type": "default"}}
    hyper.exchange = killed
    with pytest.raises(Kill):
        step(a, signer, c, 5, k("XAU"), rev=2)
    orders = hyper.i_frontendOpenOrders

    def hang(b):
        if b.get("dex"):
            c.t += 10
            hung.append(c.t)
            raise OSError("timed out")
        return orders(b)
    hyper.i_frontendOpenOrders = hang
    a, longest, t0 = hyper.make(signer), 0.0, c.t
    while c.t - t0 < 1200:
        t = c.t
        step(a, signer, c, 5, k("XAU"), rev=2)
        longest = max(longest, c.t - t - 5)
    assert longest == 10 and 20 <= len(hung) <= 30 and not rests(hyper)


@BOTH
@pytest.mark.parametrize("when", ["it is placed first", "its stop moves"])
@pytest.mark.parametrize("silent", [0, 300])
def test_a_stop_loss_that_fills_before_its_pair_was_seen_ends_the_call(request, signer, where, when, silent):
    """The answer to placing the pair is lost, and that exchange's reads with it; the stop fills. The call was opened again."""
    w, st = World(request, signer, where), {"lose": False, "down": 0.0}
    w.step(5)
    name = "tp_sl" if w.li else "exchange"

    def lost(*b, real=getattr(w.x, name)):
        r = real(*b)
        o = {} if w.li else (b[0]["action"].get("orders") or [{}])[0]
        if st["lose"] and (w.li or o.get("a") == 110003 and "trigger" in o["t"]):
            st.update(lose=False, down=w.c.t + silent + 1)
            raise OSError("no answer, done")
        return r
    setattr(w.x, name, lost)
    for n in ("active_orders",) if w.li else READS:
        def read(b, real=getattr(w.x, n)):
            if (b == 92 if w.li else b.get("dex")) and w.c.t < st["down"]:
                raise OSError("no answer")
            return real(b)
        setattr(w.x, n, read)
    st["lose"], px = when == "it is placed first", 3570.0
    w.step(5, k("XAU"), rev=2)
    if when == "its stop moves":
        st["lose"], px = True, 3591.5
        w.price(px)
        w.step(5, k("XAU"), rev=2, prices={**PX, "XAU": px})
    assert w.held() and not st["lose"]
    down, st["down"] = st["down"], 0.0
    w.x.stop_out(92) if w.li else w.x.hit("xyz:GOLD", "sl")
    st["down"], px = down, 3570 * 0.981 if when == "it is placed first" else 3578.5  # inside the call's own levels
    w.price(px)
    for _ in range(90):
        assert not w.held()
        said = w.step(5, k("XAU"), rev=2, prices={**PX, "XAU": px})
    assert "nothing to change" in said and w.a.memory["done"]["XAU"] == 50


@BOTH
def test_a_position_we_closed_or_never_had_does_not_end_its_call(request, signer, where):
    """Closed by the agent under caps you lowered, and a first order that nobody took: the call is opened again, as on Bitcoin."""
    w = World(request, signer, where)
    w.step(5)
    back = w.shut()
    w.step(5, k("XAU"), rev=2)
    answers = (lambda: None) if w.li else silence(w.x)  # then only the memory tells of a position, and it is wrong
    w.start()
    w.step(5, k("XAU"), rev=2)
    assert not w.held()
    answers(), back()
    for _ in range(13):
        w.step(5, k("XAU"), rev=2)
    assert w.held()
    w.a.cfg = {**w.a.cfg, "max_x": 0.1, "max_position_usd": 10.0}
    w.step(5, k("XAU"), rev=2)
    assert not w.held()
    w.a.cfg = {**w.a.cfg, "max_x": 3.0, "max_position_usd": None}
    w.step(5, k("XAU"), rev=2)
    assert w.held()


def test_a_market_whose_exchange_has_not_answered_is_not_forgotten(hyper, signer, monkeypatch):
    """Oil is bought, the agent is stopped before it writes that, and it starts again while xyz does not answer and the message
    leaves oil out. Gold was then opened beside it: twice the balance in the two."""
    class Kill(BaseException):
        pass
    c = hyper.clock_
    a = hyper.make(signer)
    step(a, signer, c, 5)

    def killed(*x):
        raise Kill
    monkeypatch.setattr(a, "keep_guards", killed)
    with pytest.raises(Kill):
        step(a, signer, c, 5, k("WTI", id=51), rev=2)
    assert hyper.pos["xyz:CL"] and len(rests(hyper, "xyz:CL")) == 2
    back = silence(hyper)
    a, kw = hyper.make(signer), {"markets": {"XAU": GOLD, "US100": NDX}, "prices": {c: p for c, p in PX.items() if c != "WTI"}}
    for _ in range(4):
        step(a, signer, c, 5, rev=3, **kw)
    back()
    for _ in range(20):
        step(a, signer, c, 5, rev=3, **kw)
    for _ in range(4):
        step(a, signer, c, 5, k("XAU"), rev=4, **kw)
    assert set(hyper.pos) == {"xyz:CL"} and a.acct["positions"].keys() == {"WTI"}


@pytest.mark.parametrize("silent", [20, 60])
def test_the_pair_of_a_shut_market_is_not_forgotten_over_a_restart(hyper, signer, silent):
    """Nobody takes gold's close, the read after its pair was put back fails, and the agent is started again while xyz does not
    say what is held there: the pair was cancelled and never placed again."""
    c = hyper.clock_
    a = hyper.make(signer)
    step(a, signer, c, 5, k("XAU"))
    shut(hyper)
    real, spot = hyper.exchange, hyper.i_spotClearinghouseState

    def once_down(b):
        hyper.i_spotClearinghouseState = spot
        raise OSError("no answer")

    def then_down(b):
        r = real(b)
        if "trigger" in (b["action"].get("orders") or [{"t": {}}])[0]["t"]:
            hyper.exchange, hyper.i_spotClearinghouseState = real, once_down
        return r
    hyper.exchange = then_down
    step(a, signer, c, 5, rev=2)
    assert hyper.exchange is real and hyper.i_spotClearinghouseState is spot and a.memory["back"]
    back, t0 = silence(hyper, "i_clearinghouseState"), c.t
    a = hyper.make(signer)
    for _ in range(120):
        if c.t - t0 >= silent:
            back()
        step(a, signer, c, 5, rev=2)
        assert hyper.pos["xyz:GOLD"] and len([o for o in rests(hyper) if o["triggerPx"] in ("3641.4", "3498.6")]) == 2


def test_a_close_the_exchange_refuses_is_not_said_to_have_found_nobody(fake, signer, caplog):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, k("XAU"))
    fake.refuse[92] = RuntimeError("market order refused by Lighter: API key may not trade this market")
    for _ in range(60):
        said = step(a, signer, c, 5, rev=2)
    assert "Gold (XAU): the last 4 orders to close it did not go through; the next try is at " in said
    assert "API key may not trade this market" in caplog.text and "nobody" not in caplog.text


# --- what the check of the last fixes found ---------------------------------------------------------------------------------

@BOTH
@pytest.mark.parametrize("fault", ["one lost answer", "left out of one message", "on hold for a minute"])
def test_a_call_that_waits_for_room_is_still_waiting_after_gold_was_not_seen_for_a_moment(request, signer, where, fault):
    """Gold then counted as held for good, and the Bitcoin call was dropped: it was not opened after gold was closed either."""
    w = World(request, signer, where, max_x=1.5)
    w.step(5, k("XAU"))
    back, one, kw = w.shut(), k("BTC", id=9), [{}]
    for _ in range(40):
        w.step(5, rev=2)
    for _ in range(3):
        assert "waits until what is held of Gold and not wanted any more is closed" in w.step(5, one, rev=3)
    if fault == "one lost answer":
        name = "active_orders" if w.li else "i_clearinghouseState"
        real, lost = getattr(w.x, name), []

        def once_down(b):
            if not lost and (b == 92 if w.li else b.get("dex")):
                lost.append(1)
                raise OSError("no answer")
            return real(b)
        setattr(w.x, name, once_down)
        kw = [{}] * 8
    elif fault == "on hold for a minute":
        kw = [{"markets": {"XAU": {**GOLD, "hold": True}, "WTI": OIL, "US100": NDX}}] * 12
    else:
        kw = [{"markets": {"WTI": OIL}, "prices": {c: p for c, p in PX.items() if c not in ("XAU", "US100")}}]
    for x in kw:
        assert "waits until what is held of Gold and not wanted any more is closed" in w.step(5, one, rev=4, **x)
    assert w.held() and not w.held("BTC") and (fault != "one lost answer" or lost)
    for _ in range(5):
        w.step(5, one, rev=5)
    back()
    t0 = w.c.t
    while not w.held("BTC") and w.c.t - t0 < 1000:
        w.step(5, one, rev=5)
    assert w.c.t - t0 <= 70 and not w.held()


@pytest.mark.parametrize("names", [(), ("i_clearinghouseState",)])
def test_what_is_being_closed_still_counts_after_a_restart_beside_a_silent_exchange(hyper, signer, names):
    """Its order to close had already written it down as gone: after the start Bitcoin was opened beside it, past the cap."""
    c, cfg = hyper.clock_, {"max_x": 1.5}
    a = hyper.make(signer, **cfg)
    step(a, signer, c, 5, k("XAU"))
    shut(hyper)
    for _ in range(40):
        step(a, signer, c, 5, rev=2)
    assert a.memory["set"]["XAU"] == 0 and hyper.pos["xyz:GOLD"]
    step(a, signer, c, 5, k("BTC", id=9), rev=3)
    back = silence(hyper, *names)
    a, t0 = hyper.make(signer, **cfg), c.t
    for _ in range(60):
        if c.t - t0 == 20:
            back()
        step(a, signer, c, 5, k("BTC", id=9), rev=3)
        assert sum(u * hyper.px[m] for m, u in hyper.pos.items()) <= 1501 and len(rests(hyper)) >= 2
    assert a.acct["positions"]["XAU"]


@BOTH
@pytest.mark.parametrize("quiet", [20, 120])
def test_a_pair_that_was_never_placed_is_placed_when_the_exchange_answers_also_if_the_call_is_over(request, signer, where, quiet):
    """Gold is bought, the request for its pair is lost, its exchange goes silent and the call ends meanwhile; then nobody takes
    the close: it stayed without a stop loss of its own."""
    w = World(request, signer, where)
    w.step(5)
    until, name = [0.0], "tp_sl" if w.li else "exchange"
    real = getattr(w.x, name)

    def lose(*b):
        o = {} if w.li else (b[0]["action"].get("orders") or [{}])[0]
        if (w.li or o.get("a") == 110003 and "trigger" in o["t"]) and (not until[0] or w.c.t < until[0]):
            until[0] = until[0] or w.c.t + quiet
            raise OSError("no answer")
        return real(*b)
    setattr(w.x, name, lose)
    for n in ("active_orders",) if w.li else READS:
        def read(b, r=getattr(w.x, n)):
            if (b == 92 if w.li else b.get("dex")) and w.c.t < until[0]:
                raise OSError("no answer")
            return r(b)
        setattr(w.x, n, read)
    w.step(5, k("XAU"), rev=2)
    assert until[0] and w.held()
    w.shut()
    while w.c.t < until[0] + 30:
        w.step(5, rev=3)
    for _ in range(120):
        w.step(5, rev=3)
        assert w.held() and (stops(w.x) if w.li else [o for o in rests(w.x) if o["triggerPx"] == "3498.6"])
