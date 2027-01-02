"""The Lighter adapter and the agent's order step against a fake client. No network, no real orders."""

import json

import pytest

from conftest import call, payload
from fake_lighter import FakeLighter
from fuze import config
from fuze.agent import INFLIGHT_WAIT_S, MISS_WAIT_S, PAIR_AGE_S, Agent
from fuze.lighter_venue import LighterVenue
from fuze.venue import TESTNET_SLIP, Venue, account_link, tx_link, worst_price


class Clock:
    def __init__(self, t=1010.0):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture
def fake():
    return FakeLighter()


def venue(fake, clock=None, home=None):
    home = home or config.ensure_home()
    v = LighterVenue(fake, home / "lighter-testnet.json", clock or Clock(), net="testnet", index=77)
    v.slip = Venue.slip  # the numbers below are mainnet's price bound; testnet's wider one has its own test
    return v


CAP = {"max_position_usd": 120.0}  # every entry below is cut to $120: 0.002 BTC, 0.06 ETH, 3.52 HYPE, 48 LIT, 1.2 SOL,
#                                    0.146 ZEC


def agent(fake, signer, clock, cfg=None):
    cfg = config.validate({"mode": "testnet", "testnet_account": 77, **CAP, **(cfg or {})})
    return Agent(cfg, home=config.ensure_home(), keys=signer.keys, clock=clock, exchange=venue(fake, clock),
                 sleep=lambda s: None)


BTC_CALL = call()  # a Bitcoin short, take profit 59,400, stop loss 60,420
ETH_CALL = call(coin="ETH", id=8, px=2000.0, tp=1980.0, sl=2014.0)
SOL_CALL = call(coin="SOL", id=5, px=100.0, tp=99.0, sl=101.0)
ZEC_CALL = call(coin="ZEC", id=6, side="long", px=819.0, tp=827.19, sl=813.267)


def send(a, signer, clock, **kw):
    """Feed one signed signal, valid at the clock's time. Without calls: a short call on Bitcoin and one on Ether, so
    both coins are traded, each under its own pair."""
    t = clock.t - 5
    if not {"call", "calls"} & set(kw):
        kw["calls"] = [BTC_CALL, ETH_CALL]
    a.handle(json.dumps(signer.envelope(payload(ts=t, expires=t + 60, **kw))))


BTC_SELL = ("market", 1, 200, 597000, True, False)  # 0.002 BTC short at a worst price 0.5% under $60,000
ETH_SELL = ("market", 0, 600, 199000, True, False)  # 0.06 ETH short at a worst price 0.5% under $2,000
PAIR = ("tp_sl", 1, 200, False, 594000, 596970, 604200, 616284)  # 0.002 BTC: buy back at 59,400 / 60,420
ETH_PAIR = ("tp_sl", 0, 600, False, 198000, 198990, 201400, 205428)  # 0.06 ETH: buy back at 1,980 / 2,014
HAND = -0.0003  # a piece added by hand beside the agent's 0.002 BTC short: no pair covers it
BTC_GUARD = ("stop", 1, 30, False, 720000, 748800)  # ... so it rests under an emergency stop at $72,000, 20% away,
#                                                     never over 4% past it


# --- the adapter: units, prices, minimums, read-back ----------------------------------------------------------------

def test_markets_decimals_and_minimums_come_from_the_exchange(fake):
    v = venue(fake)
    assert v.m["BTC"].items() >= {"id": 1, "sd": 5, "pd": 1, "min_base": 0.0002, "min_quote": 10.0, "imf": 200, "px": 60000.0}.items()
    assert v.round("BTC", -1.8 * 0.1 * 1000 / 60000) == -0.003 and v.round("BTC", -0.0012345) == -0.00123
    assert v.round("ETH", 0.12349) == 0.1234
    assert v.tradable("BTC", 0.0002, 60000.0) and not v.tradable("BTC", 0.00019, 60000.0)
    assert not v.tradable("ETH", 0.005, 1000.0)  # $5: under the $10 smallest order
    assert v.smallest("BTC", 60000.0) == pytest.approx(0.0002)
    assert v.smallest("ETH", 2000.0) == pytest.approx(0.0053)  # $10 x 1.05 / $2,000, up to the size step


def test_testnet_gets_a_wider_price_bound_than_mainnet(fake):
    """Lighter testnet's book is thin (best offer 1.4% over best bid on 2026-11-25): 0.5% did not fill there."""
    home = config.ensure_home()
    test, main = (LighterVenue(fake, home / f"lighter-{n}.json", Clock(), net=n, index=77) for n in ("testnet", "mainnet"))
    assert test.slip == TESTNET_SLIP and max(TESTNET_SLIP) < 0.05  # under Lighter's own 5% price check
    assert test.worst(60000.0, 0.001, False) == pytest.approx(61800.0) and test.worst(60000.0, -0.001, True) == pytest.approx(57600.0)
    assert main.worst(60000.0, 0.001, False) == pytest.approx(60300.0) and main.worst(60000.0, -0.001, True) == pytest.approx(58800.0)
    test.market("BTC", 0.001, 60000.0)  # no worst price given: the venue's own bound
    assert fake.sent[-1] == ("market", 1, 100, 618000, False, False)


def test_market_order_in_integer_units_with_a_worst_price(fake):
    v = venue(fake)
    v.market("BTC", -0.003, 60000.0, worst_price(60000.0, -0.003, False), False)
    v.market("BTC", 0.001, 60000.0, worst_price(60000.0, 0.001, True), True)
    assert fake.sent == [("market", 1, 300, 597000, True, False), ("market", 1, 100, 612000, False, True)]
    with pytest.raises(ValueError, match="size step"):
        v.market("BTC", 0.000001, 60000.0)


def test_account_reading(fake):
    fake.pos, fake.bal = {0: 0.5, 1: -0.01}, 1234.5
    a = venue(fake).account(fresh=True)
    assert a == {"balance": 1234.5, "positions": {"ETH": 0.5, "BTC": -0.01}, "brackets": {}, "guards": {},
                 "absent": [], "leverage": {"ETH": 50, "BTC": 50, "HYPE": 20, "LIT": 5, "SOL": 25, "ZEC": 20}}


def test_markets_resolve_by_symbol_on_either_network(fake):
    """Market numbers differ between mainnet and testnet (Bitcoin 1 and 4096): each is found by its symbol."""
    v = venue(fake)
    assert {c: m["id"] for c, m in v.m.items()} == {"ETH": 0, "BTC": 1, "HYPE": 24, "LIT": 120, "SOL": 2, "ZEC": 90}
    assert v.m["HYPE"]["sd"] == 2 and v.m["HYPE"]["min_base"] == 0.07 and v.m["LIT"]["min_base"] == 1.0
    assert not v.tradable("HYPE", 0.06, 34.0) and not v.tradable("HYPE", 0.07, 100.0) and v.tradable("HYPE", 0.3, 34.0)
    assert not v.tradable("LIT", 0.9, 20.0) and v.tradable("LIT", 4.0, 2.5)
    real = fake.markets
    fake.markets = lambda: [dict(m, market_id=4096) if m["symbol"] == "BTC" else m for m in real()]
    assert venue(fake).m["BTC"]["id"] == 4096


def test_a_coin_the_network_does_not_list_is_not_traded_there(fake, signer, capsys):
    fake.listed -= {"LIT"}
    v = venue(fake)
    assert v.absent == ["LIT"] and v.price("LIT") is None and v.round("LIT", 5.0) == 0.0
    assert not v.tradable("LIT", 5.0, 2.5) and v.unguard("LIT") is False and v.cancel("LIT") is None
    with pytest.raises(ValueError, match="lists no LIT market"):
        v.market("LIT", 5.0, 2.5)
    assert v.account(fresh=True)["absent"] == ["LIT"]
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, prices={"BTC": 60000.0, "LIT": 2.5},
         calls=[BTC_CALL, call(coin="LIT", id=9, side="long", px=2.5, tp=2.53, sl=2.47)])
    assert [s[1] for s in fake.markets_sent()] == [1]  # Bitcoin only
    assert "The exchange lists no LIT market here: LIT is not traded." in a.last_reason


def test_markets_all_missing_are_refused(fake):
    fake.listed = {"XMR"}  # listed, but not a coin FUZE trades
    with pytest.raises(RuntimeError, match="none of the markets FUZE trades"):
        venue(fake)


def test_links():
    assert account_link("testnet", 77) == "https://testnet.app.lighter.xyz/explorer/accounts/77"
    assert account_link("mainnet", 5) == "https://app.lighter.xyz/explorer/accounts/5"
    assert tx_link("mainnet", "ab12") == "https://app.lighter.xyz/explorer/logs/ab12"
    assert account_link("simulation", 1) is None and account_link("testnet", None) is None


# --- following on Lighter: the same agent code path as the simulation ----------------------------------------------

def test_follows_and_protects_each_call(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c)
    # each coin, then its pair right after it; every position rests under its own pair, so no emergency stop
    assert fake.sent == [BTC_SELL, PAIR, ETH_SELL, ETH_PAIR]
    st = config.read_json(config.home() / "status.json")
    assert st["account"]["positions"] == {"BTC": -0.002, "ETH": -0.06}
    assert st["account"]["brackets"] == {"BTC": 7, "ETH": 8} and st["account"]["guards"] == {}
    assert st["mode"] == "testnet" and st["account_link"].endswith("/accounts/77")
    rows = [json.loads(x) for x in (config.home() / "trades.jsonl").read_text().splitlines()]
    assert [r["result"] for r in rows] == ["filled", "filled"] and rows[0]["link"].endswith("/logs/" + "ab" * 32)
    c.t += 5
    send(a, signer, c, seq=2)  # a heartbeat, same revision
    assert len(fake.sent) == 4


def test_partial_fill_stops_the_step_and_protects_what_is_held(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    fake.fill = "half"
    send(a, signer, c)
    assert fake.markets_sent() == [BTC_SELL]  # no ETH order, no second BTC order
    assert fake.pos[1] == -0.001 and fake.sent[-1][:3] == ("tp_sl", 1, 100)  # the held part of the scalp
    assert "filled in part" in config.read_json(config.home() / "status.json")["reason"]
    fake.fill = "full"
    c.t += 5
    send(a, signer, c, seq=2)
    assert len(fake.markets_sent()) == 1  # waiting MISS_WAIT_S before the next try
    c.t += MISS_WAIT_S
    n = len(fake.sent)
    send(a, signer, c, seq=3)
    # the next try: from a new account read, only the rest; the pair is re-placed at the scalp part's full size
    assert [s[0] for s in fake.sent[n:]] == ["cancel", "cancel", "market", "tp_sl", "market", "tp_sl"]
    assert fake.sent[n + 2][2] == 100 and fake.sent[n + 3] == PAIR and fake.sent[n + 4:] == [ETH_SELL, ETH_PAIR]
    assert fake.pos == {0: -0.06, 1: -0.002}


def test_missing_fill_sends_nothing_else(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    fake.fill = "none"
    send(a, signer, c)
    assert fake.sent == [BTC_SELL]
    row = json.loads((config.home() / "trades.jsonl").read_text().splitlines()[-1])
    assert row["result"] == "did not fill" and row["units"] == 0
    assert a.memory["retry_at"] == pytest.approx(c.t + MISS_WAIT_S)


def test_a_lost_answer_is_not_sent_twice(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    fake.fill = "lost"  # the order fills but the call raises
    send(a, signer, c)
    assert [s[2] for s in fake.markets_sent()] == [200, 600]  # BTC once, then ETH once
    assert fake.pos == {0: -0.06, 1: -0.002}


def test_restart_mid_order_reads_the_account_and_never_resends(fake, signer):
    c = Clock()
    fake.pos[1] = -0.002  # the order sent before the stop did fill
    config.write_json(config.ensure_home() / "pending.json", {"t": c.t - 2, "coin": "BTC", "units": -0.002,
                                                             "before": 0.0, "worst": 59700.0, "reduce_only": False})
    a = agent(fake, signer, c)
    send(a, signer, c)
    assert fake.sent == [] and "may still be settling" in a.last_reason
    c.t += INFLIGHT_WAIT_S
    send(a, signer, c, seq=2)
    assert fake.markets_sent() == [ETH_SELL] and fake.sent[-3:] == [PAIR, ETH_SELL, ETH_PAIR]  # no 2nd BTC
    assert not (config.home() / "pending.json").exists()
    rows = [json.loads(x) for x in (config.home() / "trades.jsonl").read_text().splitlines()]
    assert rows[0]["coin"] == "BTC" and rows[0]["result"] == "filled"


@pytest.mark.parametrize("trouble", ["hidden", "refused"])
def test_an_unprotected_position_is_closed(fake, signer, trouble):
    c = Clock()
    a = agent(fake, signer, c)
    fake.pair = trouble
    send(a, signer, c)
    assert fake.markets_sent()[1] == ("market", 1, 200, 612000, False, True)  # reduce-only, worst price 2% over
    assert fake.markets_sent()[2] == ETH_SELL  # closed before anything else is traded
    assert fake.pos[1] == 0.0 and a.memory["done"]["BTC"] == 7
    fake.pair = "ok"
    c.t += 5
    n = len(fake.sent)
    send(a, signer, c, seq=2)
    assert len(fake.sent) == n  # that call is not opened again


def beats(a, signer, c, seqs, **kw):
    """The same revision again every 5 seconds, as the signal's stream sends it."""
    for seq in seqs:
        c.t += 5
        send(a, signer, c, seq=seq, rev=5, **kw)


def test_a_stop_loss_and_a_close_both_refused_once_do_not_leave_the_position_open(fake, signer):
    """Lighter answers the pair's request 429, and the closing order after it with 'invalid nonce' (the SDK counted the
    refused one): the same revision closes the position after the wait, not the next revision hours later."""
    c = Clock()
    a = agent(fake, signer, c)
    fake.pair = "refused"
    real, orders = fake.market_order, []

    def once(*args):
        orders.append(args)
        if len(orders) == 2:
            raise RuntimeError("market order refused by Lighter: invalid nonce")
        return real(*args)

    fake.market_order = once
    send(a, signer, c, rev=5, call=BTC_CALL)
    assert fake.pos[1] == pytest.approx(-0.002) and "BTC" not in a.acct["brackets"]
    assert "the order that closes the position did not go through yet: it is tried again" in a.last_reason
    fake.pair = "ok"
    beats(a, signer, c, range(2, 16), call=BTC_CALL)
    assert fake.pos[1] == 0.0 and len(orders) == 3 and a.acct["guards"] == {}  # one more order, and nothing after it


def test_a_position_under_the_smallest_change_is_closed_too(fake, signer):
    """$100 on a $20,000 balance is under the agent's smallest change (2%): the refused close is still tried again."""
    fake.bal = 20000.0
    c = Clock()
    a = agent(fake, signer, c)
    fake.pair, fake.pos[1] = "refused", 0.0
    real, orders = fake.market_order, []

    def once(*args):
        orders.append(args)
        if len(orders) == 2:
            raise RuntimeError("market order refused by Lighter: invalid nonce")
        return real(*args)

    fake.market_order = once
    a.cfg["max_position_usd"] = 420.0
    send(a, signer, c, rev=5, call=BTC_CALL)
    fake.pos[1] = round(fake.pos[1] / 4, 5)  # most of it left the exchange some other way: about $105 is held
    fake.pair = "ok"
    beats(a, signer, c, range(2, 20), call=BTC_CALL)
    assert fake.pos[1] == 0.0 and len(orders) == 3 and "bare" not in a.memory and "bare_at" not in a.memory


def test_one_empty_order_list_does_not_close_a_protected_position(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, rev=5, call=BTC_CALL)
    real, asked, n = fake.active_orders, [], len(fake.sent)

    def once_empty(market_id):
        asked.append(market_id)
        return [] if len(asked) == 1 else real(market_id)

    fake.active_orders = once_empty
    beats(a, signer, c, range(2, 14), call=BTC_CALL)
    assert len(asked) >= 2 and len(fake.sent) == n and fake.pos[1] == pytest.approx(-0.002)
    assert a.acct["brackets"] == {"BTC": 7} and "BTC" not in a.memory["done"]


def test_an_account_read_lost_after_an_opening_order_still_gets_its_stop_loss(fake, signer):
    """The order filled, the read after it timed out: the pair is placed on the same revision."""
    c = Clock()
    a = agent(fake, signer, c)
    real, reads = fake.account, []

    def lost():
        reads.append(1)
        if len(reads) == 2:
            raise OSError("timed out")
        return real()

    fake.account = lost
    send(a, signer, c, rev=5, call=BTC_CALL)
    assert fake.pos[1] == pytest.approx(-0.002) and fake.sent.count(PAIR) == 0
    beats(a, signer, c, range(2, 8), call=BTC_CALL)
    assert fake.pos[1] == pytest.approx(-0.002) and fake.sent.count(PAIR) == 1 and len(fake.markets_sent()) == 1
    assert a.acct["brackets"] == {"BTC": 7}


def test_a_pair_cancelled_on_the_exchange_closes_its_position_on_the_same_revision(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, rev=5, call=BTC_CALL)
    fake.orders = {i: o for i, o in fake.orders.items() if o["type"] == "stop-loss"}  # the pair cancelled by hand
    beats(a, signer, c, range(2, 12), call=BTC_CALL)
    assert fake.pos[1] == 0.0 and a.memory["done"]["BTC"] == 7 and "bare_at" not in a.memory


def test_pair_replaced_when_levels_change_and_cancelled_when_the_call_closes(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c)
    c.t += 5
    n = len(fake.sent)
    send(a, signer, c, seq=2, rev=2, calls=[call(tp=59300.0, sl=60300.0), ETH_CALL])
    assert [s[0] for s in fake.sent[n:]] == ["cancel", "cancel", "tp_sl"] and fake.sent[-1][4] == 593000
    c.t += 5
    n = len(fake.sent)
    send(a, signer, c, seq=3, rev=3, calls=[ETH_CALL])
    assert [s[0] for s in fake.sent[n:]] == ["cancel", "cancel", "market"]  # cancelled before the close
    assert fake.sent[-1] == ("market", 1, 200, 612000, False, True)
    assert fake.pos[1] == 0.0 and {o["market_index"] for o in fake.orders.values()} == {0}  # Ether's pair stays


def test_the_exchange_firing_the_stop_ends_that_call(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c)
    fake.stop_out(1)
    c.t += 6
    n = len(fake.sent)
    send(a, signer, c, seq=2)
    assert len(fake.sent) == n and a.memory["done"]["BTC"] == 7 and fake.pos[1] == 0.0


def by_hand(a, signer, c, fake, seq=2):
    """The agent's 0.002 BTC short under its pair, then 0.0003 BTC more added by hand ($18, under the $20 smallest
    change, so the agent keeps it): the next step rests an emergency stop for that piece."""
    send(a, signer, c, call=BTC_CALL)
    fake.pos[1] = round(fake.pos[1] + HAND, 10)
    c.t += 6
    send(a, signer, c, seq=seq, call=BTC_CALL)


def test_the_pair_firing_is_seen_beside_a_resting_emergency_stop(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    by_hand(a, signer, c, fake)
    assert fake.stops_sent() == [BTC_GUARD] and len(fake.orders) == 3  # the pair, and the emergency stop beside it
    fake.stop_out(1)
    c.t += 6
    send(a, signer, c, seq=3, call=BTC_CALL)
    st = config.read_json(config.home() / "status.json")["account"]
    assert st["brackets"] == {} and a.memory["done"]["BTC"] == 7  # the emergency stop is not taken for the pair
    assert fake.stops_sent() == [BTC_GUARD]  # ... nor placed again
    assert fake.markets_sent()[-1] == ("market", 1, 30, 612000, False, True)  # the piece is closed: nothing wants it
    assert fake.pos[1] == 0.0 and fake.orders == {} and a.memory["guards"] == {}


def test_emergency_stop_moves_with_the_price_only_while_the_signal_is_live(fake, signer):
    c = Clock()
    a = agent(fake, signer, c, {"daily_loss_frac": 0.5})
    by_hand(a, signer, c, fake)
    assert fake.stops_sent() == [BTC_GUARD]
    fake.px["BTC"] = 63600.0  # 6% against the short
    c.t += 31  # the exchange's price is read every 30 seconds: the emergency stop is 20% away, it can wait
    send(a, signer, c, seq=3, call=BTC_CALL)
    assert fake.sent[-2:] == [("cancel", 1, 103), ("stop", 1, 30, False, 763200, 793728)]  # 20% over $63,600
    fake.px["BTC"] = 70000.0  # the signal goes quiet and the price runs on
    c.t += 300
    a.tick()
    assert "No fresh signal" in a.last_reason and len(fake.stops_sent()) == 2  # it stays where it is ...
    fake.stop_out(1, "guard")  # ... so the exchange can fill it
    assert fake.pos[1] == pytest.approx(-0.002)
    c.t += 6
    a.tick()
    assert "emergency stop at 76,320.00 is no longer on the exchange" in a.last_reason
    assert fake.markets_sent() == [BTC_SELL]  # nothing is traded without a live signal


def test_a_filled_emergency_stop_is_said(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    by_hand(a, signer, c, fake)
    fake.stop_out(1, "guard")  # a wick to $72,000 between two steps
    assert fake.pos[1] == pytest.approx(-0.002)
    c.t += 6
    send(a, signer, c, seq=3, call=BTC_CALL)
    assert "BTC emergency stop at 72,000.00 is no longer on the exchange" in a.last_reason
    assert fake.pos[1] == pytest.approx(-0.002) and fake.markets_sent() == [BTC_SELL]  # the trade is as it was
    assert config.read_json(config.home() / "status.json")["account"]["guards"] == {}


@pytest.mark.parametrize("trouble,why", [("refused", "could not be set"), ("hidden", "not on the exchange after")])
def test_an_emergency_stop_that_cannot_rest_is_tried_again_and_stops_nothing_else(fake, signer, trouble, why):
    c = Clock()
    a = agent(fake, signer, c)
    fake.stop = trouble
    by_hand(a, signer, c, fake)
    assert fake.sent[:2] == [BTC_SELL, PAIR] and why in a.last_reason  # the position and the pair are there
    fake.stop = "ok"
    c.t += 5
    n = len(fake.stops_sent())
    send(a, signer, c, seq=3, call=BTC_CALL)
    assert len(fake.stops_sent()) == n  # not on every step
    c.t += MISS_WAIT_S
    send(a, signer, c, seq=4, call=BTC_CALL)
    assert fake.stops_sent()[-1] == BTC_GUARD


def test_flatten_removes_the_emergency_stops(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    by_hand(a, signer, c, fake)
    a.ex.flatten()
    assert fake.orders == {} and fake.pos == {0: 0.0, 1: 0.0}
    assert a.ex.account(fresh=True)["guards"] == {}


def test_an_emergency_stop_left_without_its_record_is_found_and_removed(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    by_hand(a, signer, c, fake)
    (config.home() / "lighter-testnet-guards.json").unlink()
    c.t += 6
    b = agent(fake, signer, c)  # a restart without the record
    send(b, signer, c, seq=3, call=BTC_CALL)
    assert [o["type"] for o in fake.orders.values()].count("stop-loss") == 1 and len(fake.stops_sent()) == 1  # kept
    c.t += 6  # the restart's pair covers the piece too (0.14.1): the emergency stop is found and removed, not doubled
    send(b, signer, c, seq=4, call=BTC_CALL)
    assert [o["type"] for o in fake.orders.values()].count("stop-loss") == 0 and len(fake.stops_sent()) == 1


def test_daily_loss_stop_closes_everything_reduce_only(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c)
    fake.bal = 880.0
    c.t += 6
    n = len(fake.sent)
    send(a, signer, c, seq=2)
    new = fake.sent[n:]
    # each coin's pair first, then its close
    assert [s[0] for s in new] == ["cancel", "cancel", "market", "cancel", "cancel", "market"]
    assert all(s[5] for s in new if s[0] == "market") and fake.pos == {0: 0.0, 1: 0.0} and fake.orders == {}
    assert "Daily loss stop" in a.last_reason


def test_flip_closes_reduce_only_then_opens(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, call=BTC_CALL)
    c.t += 5
    n = len(fake.sent)
    send(a, signer, c, seq=2, rev=2, call=call(id=8, side="long", tp=60600.0, sl=59580.0))
    # the short's pair goes, the short is closed reduce-only, the long opens, and its pair sells: $60,600 / $59,580
    assert [s[0] for s in fake.sent[n:]] == ["cancel", "cancel", "market", "market", "tp_sl"]
    assert fake.sent[n + 2:n + 4] == [("market", 1, 200, 612000, False, True), ("market", 1, 200, 603000, False, False)]
    assert fake.sent[-1][:5] == ("tp_sl", 1, 200, True, 606000) and fake.pos[1] == pytest.approx(0.002)


def test_a_call_under_the_smallest_order_is_not_opened(fake, signer):
    c = Clock()
    fake.bal = 80.0
    a = agent(fake, signer, c, {"max_position_usd": 10.8})
    small = {"call": BTC_CALL}
    send(a, signer, c, **small)
    # BTC: the call is cut to $10.80, 0.00018 BTC, under Lighter's smallest 0.0002 BTC: it is left out
    assert fake.sent == []
    assert "under the exchange's smallest order" in a.last_reason
    c.t += 5
    send(a, signer, c, seq=2, **small)
    assert fake.sent == []


def test_an_unreadable_account_sends_nothing(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)

    def down():
        raise OSError("connection refused")

    fake.account = down
    send(a, signer, c)
    assert fake.sent == [] and "Could not read the account" in a.last_reason


FOUR = {"BTC": 60000.0, "ETH": 2000.0, "HYPE": 34.0, "LIT": 2.5}
FOUR_CALLS = [BTC_CALL, ETH_CALL, call(coin="HYPE", id=9, px=34.0, tp=33.66, sl=34.24),
              call(coin="LIT", id=10, side="long", px=2.5, tp=2.525, sl=2.482)]


SIX = {**FOUR, "SOL": 100.0, "ZEC": 819.0}
SIX_CALLS = [*FOUR_CALLS, SOL_CALL, ZEC_CALL]


def quiet_minute(fake, signer, monkeypatch, held=None, **kw) -> dict:
    """Requests in a minute of nothing to do (one step a second, a fresh signal each time), by kind. held: positions
    beside the calls (market id -> units), kept under PAUSE, each under an emergency stop."""
    reads = []
    for name in ("markets", "account", "active_orders"):
        monkeypatch.setattr(fake, name, lambda *a, _f=getattr(fake, name), _n=name: (reads.append(_n), _f(*a))[1])
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, **kw)
    if held:
        (config.home() / "PAUSE").touch()
        fake.pos.update(held)
        c.t += 6
        send(a, signer, c, **kw)
    del reads[:]
    n = len(fake.sent)
    for _ in range(60):
        c.t += 1
        send(a, signer, c, **kw)
    assert len(fake.sent) == n  # nothing was sent: a quiet minute
    return {k: reads.count(k) for k in ("account", "active_orders", "markets")}


def test_a_quiet_minute_leaves_half_of_lighters_request_limit_for_orders(fake, signer, monkeypatch):
    """A standard Lighter account gets 60 requests a rolling minute, orders included. With two coins each under its
    pair, a minute of nothing to do must stay at half of that, and no worse than 0.5.0's 27."""
    got = quiet_minute(fake, signer, monkeypatch)  # a short under its pair on BTC and on ETH
    assert got["account"] == 12 and got["active_orders"] == 12 and got["markets"] <= 2 and sum(got.values()) <= 27


def test_a_quiet_minute_with_four_calls_still_leaves_half_for_orders(fake, signer, monkeypatch):
    """Four coins, each with its own take profit and stop loss: each coin's orders are read every 4 x 5 s, so the total
    stays where one scalp was."""
    got = quiet_minute(fake, signer, monkeypatch, prices=FOUR, calls=FOUR_CALLS)
    assert len([o for o in fake.orders.values() if o["type"] != "stop-loss"]) == 8  # four pairs
    assert len([o for o in fake.orders.values() if o["type"] == "stop-loss"]) == 0  # nothing left uncovered
    assert got["account"] == 12 and got["active_orders"] == 12 and got["markets"] <= 2 and sum(got.values()) <= 30


@pytest.mark.parametrize("held,resting,orders,most", [
    (None, 12, 12, 26),  # a pair on every coin
    ({0: -0.06, 24: -3.5, 120: 48.0, 2: -1.2, 90: 0.146}, 7, 17, 31)])  # one pair, an emergency stop on the other five
def test_a_quiet_minute_with_six_coins(fake, signer, monkeypatch, held, resting, orders, most):
    """The numbers lighter_venue's request budget counts on, with all six coins."""
    got = quiet_minute(fake, signer, monkeypatch, held, prices=SIX, calls=[BTC_CALL] if held else SIX_CALLS)
    assert len(fake.orders) == resting and len(fake.stops_sent()) == len(held or {})
    assert got["account"] == 12 and got["active_orders"] == orders and got["markets"] <= 2 and sum(got.values()) <= most


def test_a_filled_pair_is_seen_at_the_next_account_read_with_four_calls(fake, signer):
    """The slower check of four pairs (each every 20 s) does not slow down seeing a fill: the position moves."""
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, prices=FOUR, calls=FOUR_CALLS)
    assert a.acct["brackets"] == {"BTC": 7, "ETH": 8, "HYPE": 9, "LIT": 10}
    c.t += 6
    send(a, signer, c, seq=2, prices=FOUR, calls=FOUR_CALLS)  # the orders of every coin were read just now
    fake.stop_out(24)  # the HYPE stop loss fills
    c.t += 5
    send(a, signer, c, seq=3, prices=FOUR, calls=FOUR_CALLS)
    assert a.acct["brackets"] == {"BTC": 7, "ETH": 8, "LIT": 10} and a.memory["done"]["HYPE"] == 9


def test_four_calls_each_under_its_own_pair_never_larger_than_the_position(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, prices=FOUR, calls=FOUR_CALLS)
    pairs = {s[1]: s for s in fake.sent if s[0] == "tp_sl"}
    assert set(pairs) == {0, 1, 24, 120}
    for m, p in pairs.items():
        held = fake.pos[m]
        assert p[3] == (held > 0)  # is_ask: a long is closed by selling, a short by buying, never the other way
        sd = {0: 4, 1: 5, 24: 2, 120: 1}[m]
        assert 0 < p[2] / 10 ** sd <= abs(held) + 1e-12  # never larger than the position
    kinds = [s[0] for s in fake.sent]
    assert kinds[:8] == ["market", "tp_sl"] * 4  # each coin's pair right after its own trade
    assert fake.stops_sent() == []  # every position rests whole under its own pair: no emergency stop


def test_removing_a_coin_closes_it_and_keeps_the_others(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, prices=FOUR, calls=FOUR_CALLS)
    config.save({**a.cfg, "coins": ["ETH", "HYPE", "LIT"]})
    a.fixed_cfg = False
    c.t += 6
    n = len(fake.sent)
    send(a, signer, c, seq=2, prices=FOUR, calls=FOUR_CALLS)
    assert fake.sent[n:n + 3] == [("cancel", 1, 101), ("cancel", 1, 102), ("market", 1, 200, 612000, False, True)]
    assert fake.pos[1] == 0.0 and "Bitcoin is not among your markets: what you hold of it is closed." in a.last_reason
    assert set(a.acct["brackets"]) == {"ETH", "HYPE", "LIT"}


def test_the_request_pace_holds_reads_and_never_orders():
    from fuze.lighter_venue import Pace
    t, slept = [0.0], []
    p = Pace(clock=lambda: t[0], sleep=lambda s: (slept.append(s), t.__setitem__(0, t[0] + s)), cap=3)
    p.send()
    p.read()
    p.read()
    assert slept == []
    p.send()  # an order never waits, it is only counted
    assert slept == []
    p.read()  # four went out in the last minute: the read waits until the oldest is a minute old
    assert slept == [pytest.approx(60.0)] and len(p.t) == 1  # the four are a minute old now


def test_a_running_0_5_0_agents_memory_keeps_its_open_pair(fake, signer):
    """0.5.0 remembered one protected scalp part as `prot`. After the update the pair resting on Lighter is still
    known: not placed twice, and not taken for a closed trade. (0.5.0 traded Bitcoin's short-term trades only.)"""
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, call=BTC_CALL)
    path = config.home() / "state.json"
    m = config.read_json(path)
    prot = {k: v for k, v in m.pop("prots")["BTC"].items() if k != "risk"}
    m.pop("done", None)
    m.pop("calls", None)
    config.write_json(path, {**m, "prot": prot, "scalp": {"id": 7, "coin": "BTC"}, "scalp_done": 5})
    c.t += 6
    n = len(fake.sent)
    b = agent(fake, signer, c)  # the restart after the update
    assert b.memory["prots"] == {"BTC": prot} and b.memory["done"] == {"BTC": 5} and "prot" not in b.memory
    send(b, signer, c, seq=2, call=BTC_CALL)
    assert fake.sent[n:] == []  # the same position, the same pair
    assert b.memory["prots"]["BTC"]["id"] == 7 and b.acct["brackets"] == {"BTC": 7}
    fake.stop_out(1)  # and when it fills, that trade is closed for good
    c.t += 6
    send(b, signer, c, seq=3, call=BTC_CALL)
    assert b.memory["done"]["BTC"] == 7 and fake.markets_sent() == [BTC_SELL] and fake.pos[1] == 0.0


def test_an_unprotected_position_is_closed_on_its_own_coin_only(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    real = fake.tp_sl

    def refuse_hype(market_id, *rest):
        if market_id == 24:
            raise RuntimeError("take profit and stop loss refused by Lighter: invalid order")
        return real(market_id, *rest)

    fake.tp_sl = refuse_hype
    send(a, signer, c, prices=FOUR, calls=FOUR_CALLS)
    hype = [s for s in fake.markets_sent() if s[1] == 24]
    assert hype[0][:3] == ("market", 24, 352) and hype[1] == ("market", 24, 352, 346800, False, True)  # opened, closed
    assert fake.pos[24] == 0.0 and a.memory["done"] == {"HYPE": 9}
    assert set(a.acct["brackets"]) == {"BTC", "ETH", "LIT"}  # the other coins keep their pairs
    assert "The HYPE take profit and stop loss could not be placed, so the position was closed." in a.last_reason
    assert fake.stops_sent() == []


# --- Solana (SOL): market 2 on mainnet, listed on testnet too ------------------------------------------------------

def test_sol_is_found_by_its_symbol_and_sized_on_lighters_grid(fake):
    """On mainnet Lighter lists SOL as market 2: 3 size and 3 price decimals, smallest 0.055 SOL and $10, 25 times."""
    v = LighterVenue(fake, config.ensure_home() / "lighter-mainnet.json", Clock(), net="mainnet", index=77)
    assert v.absent == [] and v.m["SOL"].items() >= {"id": 2, "sd": 3, "pd": 3, "min_base": 0.055, "min_quote": 10.0,
                                             "imf": 400, "px": 100.0}.items()
    assert v.top("SOL") == 25 and "XMR" not in v.m  # Monero is listed, but no longer a coin FUZE trades
    assert v.round("SOL", 0.123456) == 0.123 and v.round("SOL", -0.0999999999) == -0.1 and v.round("SOL", 0.0009) == 0
    assert not v.tradable("SOL", 0.054, 2000.0)  # under the smallest size, whatever the price
    assert not v.tradable("SOL", 0.099, 100.0) and v.tradable("SOL", 0.101, 100.0)  # $9.90 and $10.10
    assert v.smallest("SOL", 100.0) == pytest.approx(0.105)  # $10 x 1.05 / $100, up to the size step
    v.market("SOL", -0.5, 100.0, worst_price(100.0, -0.5, False), False)
    assert fake.sent[-1] == ("market", 2, 500, 99500, True, False)  # 0.500 SOL, worst price 99.500
    v.protect("SOL", -0.5, 99.0, 101.0, 5)
    assert fake.sent[-1] == ("tp_sl", 2, 500, False, 99000, 99495, 101000, 103020)


def test_the_agent_trades_sol_with_its_own_pair(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, prices={"SOL": 100.0}, call=SOL_CALL)
    assert fake.markets_sent() == [("market", 2, 1200, 99500, True, False)]  # $120 at $100: 1.2 SOL
    assert [s[:3] for s in fake.sent if s[0] == "tp_sl"] == [("tp_sl", 2, 1200)]  # all of it under its pair
    assert fake.stops_sent() == []
    assert fake.pos[2] == pytest.approx(-1.2) and a.acct["brackets"] == {"SOL": 5}
    assert fake.levs == [("leverage", 2, 25, 0)]  # 25 times, Lighter's highest on Solana, before its first order


# --- Zcash (ZEC): market 90 on mainnet, not listed on testnet ------------------------------------------------------

def test_zec_is_found_by_its_symbol_and_sized_on_lighters_grid(fake):
    """On mainnet Lighter lists ZEC as market 90: 3 size and 3 price decimals, smallest 0.004 ZEC and $10, 20 times."""
    v = LighterVenue(fake, config.ensure_home() / "lighter-mainnet.json", Clock(), net="mainnet", index=77)
    assert v.absent == [] and v.m["ZEC"].items() >= {"id": 90, "sd": 3, "pd": 3, "min_base": 0.004, "min_quote": 10.0,
                                             "imf": 500, "px": 819.0}.items()
    assert v.top("ZEC") == 20
    assert v.round("ZEC", 0.123456) == 0.123 and v.round("ZEC", -0.0999999999) == -0.1 and v.round("ZEC", 0.0009) == 0
    assert not v.tradable("ZEC", 0.003, 9000.0)  # under the smallest size, whatever the price
    assert not v.tradable("ZEC", 0.012, 819.0) and v.tradable("ZEC", 0.013, 819.0)  # $9.83 and $10.65
    assert v.smallest("ZEC", 819.0) == pytest.approx(0.013)  # $10 x 1.05 / $819, up to the size step
    v.market("ZEC", 0.5, 819.0, worst_price(819.0, 0.5, False), False)
    assert fake.sent[-1] == ("market", 90, 500, 823095, False, False)  # 0.500 ZEC, worst price 823.095
    v.protect("ZEC", 0.5, 827.19, 813.267, 6)
    assert fake.sent[-1] == ("tp_sl", 90, 500, True, 827190, 823054, 813267, 797002)


def test_the_agent_trades_zec_with_its_own_pair(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, prices={"ZEC": 819.0}, call=ZEC_CALL)
    assert fake.levs == [("leverage", 90, 20, 0)]  # 20 times, Lighter's highest on Zcash, before its first order
    assert fake.sent == [("market", 90, 146, 823095, False, False),  # $120 at $819: 0.146 ZEC
                         ("tp_sl", 90, 146, True, 827190, 823054, 813267, 797002)]  # all of it under its pair
    assert fake.pos[90] == pytest.approx(0.146) and a.acct["brackets"] == {"ZEC": 6}


def test_six_calls_open_at_once_each_under_its_own_pair(fake, signer):
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, prices=SIX, calls=SIX_CALLS)
    assert [s[0] for s in fake.sent] == ["market", "tp_sl"] * 6
    assert [s[1] for s in fake.markets_sent()] == [1, 0, 24, 120, 2, 90]
    assert a.acct["brackets"] == {"BTC": 7, "ETH": 8, "HYPE": 9, "LIT": 10, "SOL": 5, "ZEC": 6}


def test_a_testnet_without_hype_lit_and_zec_skips_them_with_one_clear_line(fake, signer, caplog):
    """Lighter testnet lists only BTC, ETH and SOL of these (25 December 2026): the agent says so once and trades the
    coins it can, never crashing on the others."""
    fake.listed = {"BTC", "ETH", "SOL"}
    caplog.set_level("INFO", logger="fuze")
    c = Clock()
    a = agent(fake, signer, c)
    assert a.ex.absent == ["HYPE", "LIT", "ZEC"]
    said = [r.getMessage() for r in caplog.records if "lists no" in r.getMessage()]
    assert said == ["Lighter testnet lists no HYPE or LIT or ZEC market: the agent does not trade them there."]
    lit = call(coin="LIT", id=9, side="long", px=2.5, tp=2.53, sl=2.47)
    send(a, signer, c, prices={"BTC": 60000.0, "LIT": 2.5, "SOL": 100.0}, calls=[BTC_CALL, lit, SOL_CALL])
    assert sorted(s[1] for s in fake.markets_sent()) == [1, 2] and sorted(s[1] for s in fake.sent if s[0] == "tp_sl") == [1, 2]
    assert "The exchange lists no LIT market here: LIT is not traded." in a.last_reason
    assert a.acct["absent"] == ["HYPE", "LIT", "ZEC"] and 120 not in fake.pos and fake.pos[2] == pytest.approx(-1.2)


def test_a_coin_the_agent_does_not_know_is_said_once_and_never_traded(fake, signer, caplog):
    caplog.set_level("INFO", logger="fuze")
    c = Clock()
    a = agent(fake, signer, c)
    doge = {"coin": "DOGE", "id": 8, "side": "long", "confidence": 0.6, "repeats": 1, "px": 0.18, "tp": 0.182,
            "sl": 0.178, "opened": 990.0}
    for seq in (1, 2):
        c.t += 6
        p = payload(seq=seq, ts=c.t - 5, expires=c.t + 55)
        p["prices"]["DOGE"], p["calls"] = 0.18, p["calls"] + [doge]
        a.handle(json.dumps(signer.envelope(p)))
        assert a.signal["ignored"] == ["DOGE"] and "DOGE" not in a.signal["prices"]
    said = [r.getMessage() for r in caplog.records if "DOGE" in r.getMessage()]
    assert said == ["The signal names DOGE, which this agent does not know; it is ignored. A newer agent may trade it."]
    assert {s[1] for s in fake.markets_sent()} == {1}  # Bitcoin's call only


# --- a refused market: only that coin waits ------------------------------------------------------------------------

SOL_REFUSED = RuntimeError("market order refused by Lighter: api key cannot trade this market")


def test_a_refused_coin_waits_and_the_others_reach_their_target(fake, signer, caplog):
    """Lighter refuses every SOL order (an API key restricted to other markets): Bitcoin still reaches its target in
    the same step (closing what an older agent held of it), SOL waits MISS_WAIT_S and is tried again, and the market is
    explained once."""
    caplog.set_level("INFO", logger="fuze")
    fake.refuse = {2: SOL_REFUSED}
    fake.pos[1] = -0.003  # an older agent's slow part: nothing wants it now
    c = Clock()
    a = agent(fake, signer, c)
    sol = {"prices": {"BTC": 60000.0, "SOL": 100.0}, "calls": [SOL_CALL]}  # SOL's call goes first
    send(a, signer, c, **sol)
    assert [s[1] for s in fake.markets_sent()] == [2, 1]
    assert fake.pos[1] == 0.0 and fake.pos.get(2, 0.0) == 0.0
    assert "retry_at" not in a.memory and a.aside["SOL"] == pytest.approx(c.t + MISS_WAIT_S)
    assert "Lighter refused the Solana order" in a.last_reason
    c.t += 10
    send(a, signer, c, seq=2, **sol)
    assert len(fake.markets_sent()) == 2  # SOL waits, Bitcoin is where it should be
    c.t += MISS_WAIT_S
    send(a, signer, c, seq=3, **sol)
    assert [s[1] for s in fake.markets_sent()] == [2, 1, 2]  # tried again, still refused
    said = [r.getMessage() for r in caplog.records if "API key may trade" in r.getMessage()]
    assert len(said) == 1 and said[0].startswith("Lighter refused the SOL order")
    fake.refuse = {}
    c.t += MISS_WAIT_S
    send(a, signer, c, seq=4, **sol)
    assert fake.pos[2] == pytest.approx(-1.2) and fake.pos[1] == 0.0


def test_a_refused_close_is_tried_again_and_reported_every_time(fake, signer, caplog):
    caplog.set_level("INFO", logger="fuze")
    fake.pos[2], fake.refuse = -0.24, {2: SOL_REFUSED}
    c = Clock()
    a = agent(fake, signer, c)
    for seq in (1, 2):
        send(a, signer, c, seq=seq, call=BTC_CALL)  # the signal has no SOL call: close it
        c.t += MISS_WAIT_S
    closes = [s for s in fake.markets_sent() if s[1] == 2]
    assert closes == [("market", 2, 240, closes[0][3], False, True)] * 2  # tried again after the wait
    said = [r.getMessage() for r in caplog.records if "reduces or closes the SOL position" in r.getMessage()]
    assert len(said) == 2 and fake.pos[1] == pytest.approx(-0.002)  # reported each time; Bitcoin was not held up
    fake.refuse = {}
    send(a, signer, c, seq=3, call=BTC_CALL)
    assert fake.pos[2] == 0.0


def test_without_a_refusal_an_order_that_did_not_fill_still_stops_the_step(fake, signer):
    """No refused order: nothing set aside. An order that did not fill, or a connection lost with nothing filled,
    still ends the step for every coin (the fill state is not known)."""
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, prices={"BTC": 60000.0, "SOL": 100.0}, calls=[BTC_CALL, SOL_CALL])
    assert fake.pos[1] == pytest.approx(-0.002) and fake.pos[2] == pytest.approx(-1.2) and a.aside == {}
    for knob in ("none", OSError("connection reset")):
        fake.pos, a.memory = {0: 0.0, 1: 0.0}, {"rev": None, "mode": a.mode}
        fake.fill, fake.refuse = ("none", {}) if knob == "none" else ("full", {1: knob})
        n = len(fake.markets_sent())
        c.t += MISS_WAIT_S
        send(a, signer, c, seq=2 if knob == "none" else 3)
        assert [s[1] for s in fake.markets_sent()[n:]] == [1]  # Bitcoin only: the step stopped there
        assert a.aside == {} and a.memory["retry_at"] == pytest.approx(c.t + MISS_WAIT_S)


# --- leverage and margin: each market at the highest leverage Lighter allows, the margin of all of them in the balance

BTC_LONG = call(id=9, side="long", tp=60600.0, sl=59580.0)  # a turn on Bitcoin: close the short, open a long

def leverage_record():
    return {c: (r["market"], r["leverage"], r["account"])
            for c, r in config.read_json(config.home() / "lighter-testnet-leverage.json", {}).items()}


def test_each_market_is_set_to_its_highest_leverage_once_before_its_first_order(fake, signer):
    """Lighter runs a market nobody set at its default (Bitcoin and Ether 20 times, where 50 is allowed): before the
    first order that opens on a market, the agent sets it to the highest Lighter allows there, from Lighter's market
    list, and records it. A close needs none, and nothing is sent twice, also across a restart."""
    fake.pos[2] = -0.24  # an older agent's Solana position, with no call now: closed reduce-only
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c)
    # Bitcoin's before any order; Ether's after Bitcoin's order and pair, before its own order; none for the close
    assert fake.levs == [("leverage", 1, 50, 0), ("leverage", 0, 50, 2)]
    assert fake.sent[:4] == [BTC_SELL, PAIR, ETH_SELL, ETH_PAIR] and fake.pos[2] == 0.0
    assert leverage_record() == {"BTC": (1, 50, 77), "ETH": (0, 50, 77)}
    assert a.acct["leverage"] == {"ETH": 50, "BTC": 50, "HYPE": 20, "LIT": 5, "SOL": 25, "ZEC": 20}  # what the sizes count
    c.t += 6
    send(a, signer, c, seq=2, rev=2, calls=[BTC_LONG, ETH_CALL])
    assert fake.pos[1] == pytest.approx(0.002) and len(fake.levs) == 2  # opened again on Bitcoin: already set
    c.t += 6
    b = agent(fake, signer, c)  # a restart: the record on disk says both are set
    send(b, signer, c, seq=3, rev=3, calls=[call(id=10), ETH_CALL])
    assert fake.pos[1] == pytest.approx(-0.002) and len(fake.levs) == 2


def test_the_leverage_is_set_again_when_lighters_highest_or_the_app_changes_it(fake, signer, caplog):
    caplog.set_level("INFO", logger="fuze")
    c = Clock()
    a = agent(fake, signer, c, {"coins": ["BTC"]})
    send(a, signer, c, call=BTC_CALL)
    fake.top[1] = 250  # Lighter lowers Bitcoin's highest leverage to 40 times
    a.ex.price("BTC", fresh=True)  # the market list, read again
    c.t += 6
    send(a, signer, c, seq=2, rev=2, call=BTC_LONG)
    assert [x[2] for x in fake.levs_for(1)] == [50, 40] and leverage_record()["BTC"] == (1, 40, 77)
    assert a.acct["leverage"]["BTC"] == 40 and fake.imf[1] == 250
    fake.imf[1], fake.mode[1] = 1000, 1  # someone sets it to 10 times, isolated, in Lighter's app
    c.t += 6
    send(a, signer, c, seq=3, rev=3, call=BTC_LONG)  # the account read shows it: the record goes
    assert "BTC" not in leverage_record() and len(fake.levs_for(1)) == 2  # nothing opens now: nothing sent
    said = [r.getMessage() for r in caplog.records if "another leverage or margin mode" in r.getMessage()]
    assert len(said) == 1 and said[0].startswith("Lighter shows the BTC market")
    c.t += 6
    send(a, signer, c, seq=4, rev=4, call=call(id=11))  # the next order that opens sets it again first
    assert [x[2] for x in fake.levs_for(1)] == [50, 40, 40] and fake.levs_for(1)[-1][3] == len(fake.sent) - 2
    assert fake.mode[1] == 0 and fake.pos[1] == pytest.approx(-0.002)


def test_a_refused_leverage_opens_nothing_on_that_market_and_the_others_carry_on(fake, signer, caplog):
    """Lighter refuses to set Solana's leverage (its market is in isolated margin with a position, say): no Solana
    order is sent at all, nothing is left in flight, Bitcoin opens, and Solana is tried again after MISS_WAIT_S."""
    caplog.set_level("INFO", logger="fuze")
    fake.lev_refuse = {2: RuntimeError("leverage refused by Lighter: invalid margin mode")}
    c = Clock()
    a = agent(fake, signer, c)
    both = {"prices": {"BTC": 60000.0, "SOL": 100.0}, "calls": [BTC_CALL, SOL_CALL]}
    send(a, signer, c, **both)
    assert fake.levs == [("leverage", 1, 50, 0), ("leverage", 2, 25, 2)]
    assert [s[1] for s in fake.markets_sent()] == [1] and fake.pos.get(2, 0.0) == 0.0  # no Solana order sent
    assert fake.pos[1] == pytest.approx(-0.002) and a.acct["brackets"] == {"BTC": 7}
    assert a.aside["SOL"] == pytest.approx(c.t + MISS_WAIT_S) and "retry_at" not in a.memory
    assert not (config.home() / "pending.json").exists() and leverage_record() == {"BTC": (1, 50, 77)}
    rows = [json.loads(x) for x in (config.home() / "trades.jsonl").read_text().splitlines()]
    assert [r["coin"] for r in rows] == ["BTC"]  # nothing was sent on Solana, so nothing to record
    assert ("Lighter did not set the Solana market to 25 times leverage in cross margin (leverage refused by Lighter: "
            "invalid margin mode), so no SOL position is opened.") in a.last_reason
    assert "must be in cross margin" in a.last_reason and "The other markets carry on." in a.last_reason
    c.t += 10
    send(a, signer, c, seq=2, **both)
    assert len(fake.levs) == 2  # Solana waits
    fake.lev_refuse = {}
    c.t += MISS_WAIT_S
    send(a, signer, c, seq=3, **both)
    assert fake.levs[-1] == ("leverage", 2, 25, len(fake.sent) - 2)  # then its order, then its pair
    assert fake.pos[2] == pytest.approx(-1.2) and a.acct["brackets"] == {"BTC": 7, "SOL": 5}
    said = [r.getMessage() for r in caplog.records if r.levelname == "ERROR" and "did not set" in r.getMessage()]
    assert len(said) == 1 and said[0].endswith("The other markets carry on; SOL is tried again every 60 s.")  # once


def test_the_margin_of_all_positions_stays_inside_a_small_balance(signer):
    """$100, risk per trade 10%, exposure cap 25: LIT is cut to 5 times the balance, then both coins are scaled down
    until their margin (each one's value over its market's highest leverage) is 90% of the balance. Without that cap
    LIT $473 and Bitcoin $2,027 would ask $135 of margin of a $100 account, and Lighter would refuse the second."""
    fake = FakeLighter(balance=100.0)
    c = Clock()
    a = agent(fake, signer, c, {"max_position_usd": None, "risk_per_trade": 10.0, "max_x": 25.0})
    send(a, signer, c, prices={"BTC": 60000.0, "LIT": 2.5},
         calls=[BTC_CALL, call(coin="LIT", id=10, side="long", px=2.5, tp=2.55, sl=2.47)])
    assert fake.levs == [("leverage", 1, 50, 0), ("leverage", 120, 5, 2)]
    lit, btc = fake.pos[120] * 2.5, -fake.pos[1] * 60000.0
    assert lit == pytest.approx(315.0) and btc == pytest.approx(1350.0)
    assert lit / 5 + btc / 50 <= 90.0 + 1e-9
    assert "Cut LIT to 5 times your balance" in a.last_reason and "within 90% of your balance" in a.last_reason


def test_the_client_sets_leverage_in_cross_margin_and_says_a_refusal(monkeypatch):
    """LighterClient with a stand-in SDK: the leverage goes out as the SDK's update_leverage, cross margin."""
    import sys
    import types

    from fuze import lighter_venue

    seen, answer = [], {"err": None}

    class Resp:
        code, tx_hash, message = 200, "1e" * 32, "ok"

    class Client:
        CROSS_MARGIN_MODE = 0

        def __init__(self, **kw):
            pass

        def check_client(self):
            return None

        async def update_leverage(self, **kw):
            seen.append(kw)
            return (None, None, answer["err"]) if answer["err"] else (None, Resp(), None)

        async def close(self):
            pass

    sdk, sc = types.ModuleType("lighter"), types.ModuleType("lighter.signer_client")
    sdk.SignerClient, sc.CreateOrderTxReq = Client, object
    monkeypatch.setitem(sys.modules, "lighter", sdk)
    monkeypatch.setitem(sys.modules, "lighter.signer_client", sc)
    client = lighter_venue.LighterClient("testnet", 77, 4, "5e" * 40)
    assert client.leverage(4096, 50) == "1e" * 32
    assert seen == [{"market_index": 4096, "margin_mode": 0, "leverage": 50}]
    answer["err"] = "invalid margin mode"
    with pytest.raises(RuntimeError, match="leverage refused by Lighter: invalid margin mode"):
        client.leverage(4096, 50)


def test_a_pair_is_placed_again_before_lighter_lets_it_expire(fake, signer):
    """Lighter lets a resting order live 28 days (the SDK's default): a pair is placed again once it is 14 days old,
    so a slow position never loses it and is never taken for one that closed at its take profit or stop loss."""
    c = Clock()
    a = agent(fake, signer, c)
    send(a, signer, c, call=BTC_CALL)
    assert a.memory["prots"]["BTC"]["t"] == c.t
    n = len(fake.sent)
    c.t += PAIR_AGE_S - 60
    send(a, signer, c, seq=2, rev=2, call=BTC_CALL)  # a new revision, the pair a minute short of 14 days: kept
    assert fake.sent[n:] == []
    c.t += 60
    send(a, signer, c, seq=3, rev=3, call=BTC_CALL)
    assert [s[0] for s in fake.sent[n:]] == ["cancel", "cancel", "tp_sl"] and fake.sent[-1] == PAIR
    assert a.memory["prots"]["BTC"]["t"] == c.t and a.acct["brackets"] == {"BTC": 7}
    assert fake.markets_sent() == [BTC_SELL]

