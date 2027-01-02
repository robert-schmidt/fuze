import json

import pytest

from conftest import call, payload
from fuze.config import DEFAULTS
from fuze.follow import GUARD_AGE_S, compare, decide, guard_plan, lock_bps, migrate, own_levels
from fuze.protocol import clean

CFG = {"risk_per_trade": 1.0, "max_adds": 4, "max_position_usd": None, "max_x": 3.0, "max_balance_usd": None,
       "daily_loss_frac": 0.1, "stale_flat_min": None, "coins": ["BTC", "ETH", "HYPE", "LIT", "SOL", "ZEC"],
       "activity_min": 0, "activity_max": 100, "confidence_min": 0.5, "horizon": 1, "add_at_loss": True, "add_by_confidence": False,
       "add_from_bps": 50.0, "trail": True}
ZERO = {"BTC": 0.0, "ETH": 0.0, "HYPE": 0.0, "LIT": 0.0, "SOL": 0.0, "ZEC": 0.0}
DAY = 86400.0 * 20000  # a UTC midnight
PX = {"BTC": 60000.0, "ETH": 2000.0}
WIDE = {"max_x": 25.0}  # room for several entries of the usual call ($2,143 each) under the exposure cap


def sig(**kw):
    p = clean(payload(ts=DAY + 1000.0, expires=DAY + 1060.0, **kw))
    assert p is not None
    return p


def entry(conf=0.55, sl=60420.0, px=60000.0, bal=1000.0, risk=1.0, at=60000.0):
    """One entry in coin units (unsigned) bought at px: risk% of the balance lost over the call's stop distance (its
    stop loss from its price `at`), times the confidence factor."""
    stop = max(abs(sl / at - 1), 0.005)
    return risk / 100 * bal / stop * min(2.0, max(0.25, min(60 * (conf - 0.5), 1 + 10 * (conf - 0.5)))) / px


U = entry()  # the usual call: $2,142.86 of Bitcoin short, 1.5% of the balance at its stop loss 0.7% away


def placed(d) -> dict:
    """The memory after the agent placed the decided pairs and saw them on the exchange (agent.protect)."""
    return {**d.memory, "prots": {**(d.memory.get("prots") or {}), **d.brackets}}


def run(s, now=DAY + 1010.0, received=DAY + 1005.0, bal=1000.0, pos=None, brackets=None, cfg=None, flags=None,
        memory=None, absent=(), entries=None):
    acct = {"balance": bal, "positions": pos or {}, "brackets": dict(brackets or {}), "absent": list(absent),
            **({"entries": entries} if entries else {})}
    return decide(s, received, now, acct, {**CFG, **(cfg or {})}, flags or {}, memory or {})


def test_a_new_call_opens_one_entry_sized_from_the_risk_per_trade():
    d = run(sig())
    assert d.act
    assert d.targets["BTC"] == pytest.approx(-U) and U * 60000 == pytest.approx(2142.857, abs=0.01)
    assert d.targets["ETH"] == 0.0  # no call on Ether
    assert d.brackets["BTC"] == {"coin": "BTC", "units": pytest.approx(-U), "tp": 59400.0, "sl": 60420.0, "id": 7,
                                 "risk": 1.5}
    assert "revision 1" in d.reason and d.memory["rev"] == 1
    assert "BTC short $2,143 (call 7, 1.5% of the balance at its stop loss)" in d.reason
    assert d.memory["calls"]["BTC"] == {"id": 7, "side": "short", "h": 1, "seen": 1, "adds": 0,
                                        "units": pytest.approx(-U), "risk": 1.5, "be": False, "stop": None}


@pytest.mark.parametrize("conf,risk", [(0.5, 0.25), (0.51, 0.6), (0.52, 1.2), (0.55, 1.5), (0.6, 2.0), (0.9, 2.0)])
def test_the_confidence_scales_the_entry_from_a_quarter_to_2_times(conf, risk):
    d = run(sig(call=call(confidence=conf)))
    assert d.targets["BTC"] == pytest.approx(-entry(conf)) and d.brackets["BTC"]["risk"] == risk


def test_the_entry_is_sized_on_the_balance_and_the_stop():
    d = run(sig(call=call(sl=60300.0)), bal=2000.0, cfg={"risk_per_trade": 0.5})  # 0.5% of $2,000 over a 0.5% stop
    assert d.targets["BTC"] * 60000 == pytest.approx(-0.005 * 2000 / 0.005 * 1.5)
    assert d.brackets["BTC"]["risk"] == pytest.approx(0.75)


def test_a_signal_with_a_size_in_it_does_not_change_what_the_agent_opens():
    assert run(sig(call=call(x=-12.0, usd=13))).targets == run(sig()).targets


def test_same_rev_holds_and_price_moves_alone_do_nothing():
    d = run(sig())
    held = dict(d.targets)
    d2 = run(sig(seq=2), pos=held, brackets={"BTC": 7}, memory=placed(d))
    assert not d2.act
    moved = sig(seq=3, prices={"BTC": 63000.0, "ETH": 1950.0})
    assert not run(moved, pos=held, brackets={"BTC": 7}, memory=placed(d)).act


def test_a_size_is_fixed_when_the_entry_is_taken():
    """A new revision (another call opened on Ether) at another price and balance: what is held stays, under the
    same pair."""
    d = run(sig(), cfg=WIDE)
    held = dict(d.targets)
    eth = call(coin="ETH", id=2, side="long", px=2000.0, tp=2020.0, sl=1990.0)
    s = sig(seq=2, rev=2, prices={"BTC": 60300.0, "ETH": 2000.0}, calls=[call(), eth])
    d2 = run(s, bal=1500.0, pos=held, brackets={"BTC": 7}, memory=placed(d), entries={"BTC": 60000.0}, cfg=WIDE)
    assert d2.act and d2.targets["BTC"] == held["BTC"] and d2.targets["ETH"] > 0
    assert d2.brackets["BTC"]["tp"] == 59400.0 and d2.brackets["BTC"]["sl"] == 60420.0
    assert d2.brackets["BTC"]["units"] == pytest.approx(-U)


def test_the_call_leaving_the_signal_closes_it():
    d = run(sig())
    d2 = run(sig(seq=2, rev=2, call=None), pos=dict(d.targets), brackets={"BTC": 7}, memory=placed(d))
    assert d2.act and d2.targets["BTC"] == 0.0 and d2.brackets == {} and d2.memory["calls"] == {}
    assert d2.parts == {"BTC": ("scalp", 1.5)}  # the report: what the closing position risked
    assert "Bitcoin: call 7 ended; its position is closed." in d2.reason


def test_a_fired_stop_is_not_called_a_resync():
    d = run(sig())
    d2 = run(sig(seq=2), pos={"BTC": 0.0, "ETH": 0.0}, brackets={}, memory=placed(d))  # its stop loss filled
    assert "Resync" not in d2.reason and "already closed at its own stop loss or take profit" in d2.reason


def test_resync_when_position_changed_outside():
    d = run(sig())
    d2 = run(sig(seq=2), pos={"BTC": 0.0, "ETH": 0.0}, brackets={"BTC": 7}, memory=placed(d))
    assert d2.act and "Resync" in d2.reason and d2.targets["BTC"] == pytest.approx(-U)


def test_exposure_cap_scales_all_down():
    s = sig(calls=[call(confidence=0.6, sl=60300.0), call(coin="ETH", id=2, side="long", confidence=0.6, px=2000.0,
                                                         tp=2020.0, sl=1990.0)])
    d = run(s)  # $4,000 of each before the cap
    btc, eth = d.targets["BTC"] * 60000 / 1000, d.targets["ETH"] * 2000 / 1000
    assert btc == pytest.approx(-1.5) and eth == pytest.approx(1.5)
    assert "exposure cap of 3 times" in d.reason
    assert d.brackets["BTC"]["units"] == pytest.approx(d.targets["BTC"])  # the pair rests for what is held


def test_a_held_position_is_not_cut_for_a_new_call_and_never_grows_back():
    """Under the exposure cap: a new call takes only the room left beside what is held (0.16.0: what is held is not
    cut for it; with no room it is not opened); when a call ends, what is left stays the size it was (0.14.0 grew it
    back, an add outside the add rules)."""
    btc, eth = call(confidence=0.6, sl=60300.0), call(coin="ETH", id=2, side="long", confidence=0.6, px=2000.0,
                                                      tp=2020.0, sl=1990.0)
    hype = call(coin="HYPE", id=3, side="long", confidence=0.6, px=50.0, tp=50.5, sl=49.75)
    px = {"BTC": 60000.0, "ETH": 2000.0, "HYPE": 50.0}
    d = run(sig(calls=[btc, eth], prices=px))  # $4,000 of each before the cap: $1,500 each
    d2 = run(sig(seq=2, rev=2, calls=[btc, eth, hype], prices=px), pos=dict(d.targets),
             brackets={"BTC": 7, "ETH": 2}, memory=placed(d))
    assert [d2.targets[c] * px[c] for c in ("BTC", "ETH", "HYPE")] == pytest.approx([-1500.0, 1500.0, 0.0])
    assert "The HYPE call 3 is not opened: less than half of its entry fits under your caps" in d2.reason
    d3 = run(sig(seq=3, rev=3, calls=[btc], prices=px), pos=dict(d2.targets), brackets={"BTC": 7, "ETH": 2},
             memory=placed(d2))  # Ether and HYPE ended: Bitcoin would fit $3,000 now, and stays at $1,500
    assert d3.targets["BTC"] * 60000 == pytest.approx(-1500.0) and d3.targets["ETH"] == d3.targets["HYPE"] == 0.0
    assert d3.brackets["BTC"]["units"] == pytest.approx(d2.targets["BTC"])


def test_small_differences_ignored_unless_target_zero():
    held = {"BTC": -U + 15 / 60000}  # $15 off on BTC: under max($10, 2% of $1,000)
    d = run(sig(), pos=held)
    assert d.targets["BTC"] == held["BTC"]
    assert d.brackets["BTC"]["units"] == held["BTC"]  # the pair covers all of it: no piece left under it
    d = run(sig(call=None), pos={"BTC": -0.00001, "ETH": 0.0})
    assert d.targets["BTC"] == 0.0


def test_flat_closes_everything():
    d = run(sig(state="flat", calls=[]), pos={"BTC": -0.003})
    assert d.act and d.targets == ZERO and "flat" in d.reason


@pytest.mark.parametrize("case", ["offline", "none", "quiet", "expired"])
def test_offline_or_stale_holds(case):
    s = sig(state="offline", calls=[]) if case == "offline" else sig()
    kw = {"offline": {}, "none": {"received": None}, "quiet": {"received": DAY + 940.0},
          "expired": {"now": DAY + 1060.0}}[case]
    d = run(None if case == "none" else s, pos={"BTC": -0.003}, **kw)
    assert not d.act and d.targets == {}


def test_stale_flat_min_closes():
    mem = {"live_at": DAY + 1010.0 - 6 * 60}
    d = run(sig(state="offline", calls=[]), cfg={"stale_flat_min": 5}, memory=mem)
    assert d.act and d.targets["BTC"] == 0.0 and "minutes" in d.reason
    d = run(sig(state="offline", calls=[]), cfg={"stale_flat_min": 10}, memory=mem)
    assert not d.act


def test_daily_loss_stop_until_next_utc_day():
    d = run(sig(), bal=1000.0)
    d = run(sig(seq=2), bal=900.0, pos=dict(d.targets), memory=d.memory)
    assert d.act and d.targets == ZERO and "Daily loss" in d.reason and d.memory["calls"] == {}
    d = run(sig(seq=3), bal=950.0, memory=d.memory)  # recovered, same day: still out
    assert d.act and d.targets["BTC"] == 0.0
    nxt = DAY + 86400
    s = clean(payload(ts=nxt + 1000.0, expires=nxt + 1060.0, seq=4))
    d = run(s, now=nxt + 1010.0, received=nxt + 1005.0, bal=950.0, memory=d.memory)
    assert d.act and d.targets["BTC"] < 0 and d.memory["day_start"] == 950.0


def test_pause_holds_and_flatten_closes():
    d = run(sig(), flags={"pause": True}, pos={"BTC": -0.003})
    assert not d.act and "PAUSE" in d.reason
    d = run(sig(), flags={"pause": True, "flatten": True}, pos={"BTC": -0.003})
    assert d.act and d.targets["BTC"] == 0.0 and "FLATTEN" in d.reason


@pytest.mark.parametrize("k,px,why", [
    (call(sl=61800.0), 60000.0, "2.5%"),
    (call(), 60500.0, "past its stop loss"),  # the price is already past the stop loss
    (call(), 59350.0, "past its take profit"),  # ... or past the take profit
])
def test_a_call_with_bad_levels_is_not_opened(k, px, why):
    d = run(sig(call=k, prices={"BTC": px, "ETH": 2000.0}))
    assert d.brackets == {} and why in d.reason and "The Bitcoin call 7 is not opened" in d.reason
    assert d.targets["BTC"] == 0.0


def test_a_call_with_a_2_percent_stop_is_opened_at_half_the_size():  # 0.21.0: our calls' take profit and stop loss, 2% each
    d = run(sig(call=call(confidence=0.5, tp=58800.0, sl=61200.0)))
    assert -d.targets["BTC"] == pytest.approx(entry(0.5, 61200.0)) == pytest.approx(entry(0.5, 60600.0) / 2) and d.brackets["BTC"]


def test_a_long_call():
    s = sig(call=call(id=3, side="long", confidence=0.5, tp=60600.0, sl=59500.0))
    d = run(s)
    assert d.targets["BTC"] == pytest.approx(entry(0.5, 59500.0)) and d.brackets["BTC"]["units"] > 0
    assert d.targets["ETH"] == 0.0


def test_a_call_closed_by_its_own_pair_is_not_reopened():
    d = run(sig())
    d2 = run(sig(seq=2), pos={}, brackets={}, memory=placed(d))  # the stop loss closed the position
    assert d2.memory["done"] == {"BTC": 7} and d2.brackets == {} and d2.targets["BTC"] == 0.0
    d3 = run(sig(seq=3, rev=2), memory=placed(d2))  # a new revision of the same call: still not reopened
    assert d3.targets["BTC"] == 0.0 and "already closed at its own stop loss or take profit" in d3.reason
    d4 = run(sig(seq=4, rev=3, call=call(id=8)), memory=placed(d3))  # our next call opens
    assert d4.brackets["BTC"]["id"] == 8


# --- adds: one entry when our algorithm repeats the call, by the user's add rule, up to max_adds ---------------------

LOSS, GAIN = {"BTC": 60300.0, "ETH": 2000.0}, {"BTC": 59640.0, "ETH": 2000.0}  # the short 50 bps against, 60 bps for it
AT = {"BTC": 60000.0}  # the agent's own average entry, as the exchange shows it


def again(n=2, prices=LOSS, **kw):
    """The usual call, made n times by our algorithm, at these prices."""
    return sig(seq=n, rev=n, prices=prices, call=call(repeats=n, **kw))


def held_on(cfg=WIDE, **kw):
    """The usual call opened, and what the next step gets: (position, pair shown, memory)."""
    d = run(sig(**kw), cfg=cfg)
    return dict(d.targets), {"BTC": 7}, placed(d)


def test_a_repeat_at_a_loss_adds_one_entry_and_both_levels_move_out_with_the_average():
    pos, br, m = held_on()
    d = run(again(), pos=pos, brackets=br, memory=m, cfg=WIDE, entries=AT)
    more = entry(px=60300.0)  # sized on the call's stop distance, 0.7%, at the price now
    assert d.targets["BTC"] == pytest.approx(-U - more) and d.brackets["BTC"]["units"] == pytest.approx(-U - more)
    assert d.memory["calls"]["BTC"]["adds"] == 1 and d.memory["calls"]["BTC"]["seen"] == 2
    assert "our algorithm repeated call 7; the agent adds one entry (1 of your 4)" in d.reason
    avg = (U * 60000 + more * 60300) / (U + more)  # where the average goes; the agent's step sets it from the real one
    assert d.brackets["BTC"]["tp"] == pytest.approx(avg * 0.99) and d.brackets["BTC"]["sl"] == pytest.approx(avg * 1.007)
    assert d.memory["calls"]["BTC"]["be"] is False


def test_a_repeat_in_profit_adds_from_add_from_bps_and_the_stop_goes_to_at_least_the_new_average():
    pos, br, m = held_on()
    d = run(again(prices=GAIN), pos=pos, brackets=br, memory=m, cfg=WIDE, entries=AT)
    more = entry(px=59640.0)
    avg = (U * 60000 + more * 59640) / (U + more)
    b, cur = d.brackets["BTC"], d.memory["calls"]["BTC"]
    assert d.targets["BTC"] == pytest.approx(-U - more) and cur["adds"] == 1 and cur["be"] is True
    assert b["sl"] == pytest.approx(avg) and b["tp"] == pytest.approx(avg * 0.99)  # break even on the bigger position
    assert cur["stop"] == pytest.approx(60000 * (1 - 0.0025))  # the ladder ran on the entry before the add: +25 kept


@pytest.mark.parametrize("px,cfg,why", [
    ({"BTC": 59880.0, "ETH": 2000.0}, {}, "it is +20 bps from your average entry, and you add at a loss or from +50 bps"),
    ({"BTC": 60000.0, "ETH": 2000.0}, {}, "it is +0 bps from your average entry"),
    (LOSS, {"add_at_loss": False}, "it is -50 bps from your average entry, and you add from +50 bps, never at a loss"),
    (GAIN, {"add_from_bps": 80.0}, "it is +60 bps from your average entry, and you add at a loss or from +80 bps"),
    (LOSS, {"max_adds": 0}, "you allow no adds"),
    (GAIN, {"add_from_bps": 1000.0}, "it is +60 bps from your average entry, and you add only at a loss"),  # 0.15.0's standard
    (LOSS, {"add_from_bps": 1000.0, "add_at_loss": False},
     "it is -50 bps from your average entry, and you add neither at a loss nor in profit"),
])
def test_between_a_loss_and_add_from_bps_nothing_is_added(px, cfg, why):
    pos, br, m = held_on({**WIDE, **cfg})
    d = run(again(prices=px), pos=pos, brackets=br, memory=m, cfg={**WIDE, **cfg}, entries=AT)
    assert d.targets["BTC"] == pytest.approx(-U) and d.memory["calls"]["BTC"]["adds"] == 0
    assert f"our algorithm repeated call 7; the agent does not add ({why}" in d.reason
    assert d.memory["calls"]["BTC"]["seen"] == 2  # this repeat is spent: the next one decides again


def test_the_standard_adds_at_a_loss_only():
    cfg = {**WIDE, "add_from_bps": 1000.0}  # 0.15.0's standard
    pos, br, m = held_on(cfg)
    d = run(again(), pos=pos, brackets=br, memory=m, cfg=cfg, entries=AT)  # at a loss: one entry more
    assert d.memory["calls"]["BTC"]["adds"] == 1 and "the agent adds one entry" in d.reason


SCORED = {**WIDE, "add_from_bps": 1000.0, "add_by_confidence": True}


@pytest.mark.parametrize("px", [60300.0, 60000.0, 59640.0])  # 50 bps against it, at its entry, 60 bps for it
def test_by_confidence_a_likely_repeat_adds_at_its_own_size_and_the_stop_keeps_its_distance(px):
    pos, br, m = held_on(SCORED)
    d = run(again(prices={"BTC": px, "ETH": 2000.0}, repeat_confidence=0.51), pos=pos, brackets=br, memory=m, cfg=SCORED,
            entries=AT)
    more, cur = entry(conf=0.51, px=px), d.memory["calls"]["BTC"]  # 0.6 times the risk per trade, not the call's 1.5
    assert d.targets["BTC"] == pytest.approx(-U - more) and cur["adds"] == 1 and cur["be"] is False
    avg = (U * 60000 + more * px) / (U + more)
    assert d.brackets["BTC"]["tp"] == pytest.approx(avg * 0.99)
    ladder = 60000 * (1 - 0.0025) if px == 59640.0 else None  # the moving stop ran on the entry before the add
    assert d.brackets["BTC"]["sl"] == pytest.approx(ladder or avg * 1.007)


@pytest.mark.parametrize("px,extra,why", [
    (60300.0, {"repeat_confidence": 0.49}, "the repeat was measured at 0.49, and you add from 0.50"),
    (60300.0, {}, "the signal does not say how likely the repeat is to win"),
    (59405.0, {"repeat_confidence": 0.6}, "it is +101 bps from your average entry, and you add under +100 bps"),
])
def test_by_confidence_nothing_else_is_added(px, extra, why):
    cfg = {**SCORED, "trail": False}
    pos, br, m = held_on(cfg)
    at = {"BTC": 60010.0 if px < 60000 else 60000.0}
    d = run(again(prices={"BTC": px, "ETH": 2000.0}, **extra), pos=pos, brackets=br, memory=m, cfg=cfg, entries=at)
    assert d.targets["BTC"] == pytest.approx(-U) and d.memory["calls"]["BTC"]["seen"] == 2
    assert f"the agent does not add ({why}" in d.reason


def test_turning_adds_by_confidence_on_or_updating_to_it_cuts_nothing():
    cfg = {"max_x": 1.5}  # the usual call wants 2.1 times the balance: it is held at the cap
    d = run(sig(), cfg=cfg)
    m = placed(d)
    m["limits"].pop("add_by_confidence")  # as an agent before 0.26.0 left it
    low = {"BTC": 60240.0, "ETH": 2000.0}  # worth a little over the cap now
    for c in (cfg, {**cfg, "add_by_confidence": True}):
        n = run(sig(seq=2, prices=low), pos=dict(d.targets), brackets={"BTC": 7}, memory=m, cfg=c, entries=AT)
        assert n.targets["BTC"] == pytest.approx(d.targets["BTC"])


def test_adds_stop_at_max_adds():
    cfg = {**WIDE, "max_adds": 1}
    pos, br, m = held_on(cfg)
    for n in (2, 3):
        d = run(again(n), pos=pos, brackets=br, memory=m, cfg=cfg, entries=AT)
        pos, m = dict(d.targets), placed(d)
    assert pos["BTC"] == pytest.approx(-U - entry(px=60300.0)) and d.memory["calls"]["BTC"]["adds"] == 1
    assert "the agent does not add (it has your 1 add already)" in d.reason


def test_two_repeats_at_once_take_one_entry():
    pos, br, m = held_on()
    d = run(again(3), pos=pos, brackets=br, memory=m, cfg=WIDE, entries=AT)
    assert d.targets["BTC"] == pytest.approx(-U - entry(px=60300.0)) and d.memory["calls"]["BTC"]["seen"] == 3


def test_a_call_first_seen_made_several_times_opens_one_entry():
    d = run(sig(call=call(repeats=3)), cfg=WIDE)
    assert d.targets["BTC"] == pytest.approx(-U) and d.memory["calls"]["BTC"]["seen"] == 3
    d2 = run(again(4), pos=dict(d.targets), brackets={"BTC": 7}, memory=placed(d), cfg=WIDE, entries=AT)
    assert d2.targets["BTC"] == pytest.approx(-U - entry(px=60300.0))


def test_a_repeat_past_the_calls_own_stop_adds_nothing_and_the_position_is_kept():
    pos, br, m = held_on()
    d = run(again(prices={"BTC": 60500.0, "ETH": 2000.0}), pos=pos, brackets=br, memory=m, cfg=WIDE, entries=AT)
    assert d.targets["BTC"] == pytest.approx(-U) and set(d.brackets) == {"BTC"}
    assert "the agent does not add (the price is past its stop loss)" in d.reason
    assert "done" not in d.memory or "BTC" not in d.memory["done"]  # its own pair and the call's end close it


# --- its own levels: from its own average entry, the moving stop -------------------------------------------------

def test_the_take_profit_and_stop_loss_are_the_calls_distances_from_its_own_average_entry():
    pos, br, m = held_on()
    d = run(sig(seq=2, rev=2), pos=pos, brackets=br, memory=m, entries={"BTC": 60100.0})  # it got a worse price
    b = d.brackets["BTC"]
    assert b["tp"] == pytest.approx(60100 * 0.99) and b["sl"] == pytest.approx(60100 * 1.007)
    d2 = run(sig(seq=3, rev=2), pos=pos, brackets=br, memory=placed(d), entries={"BTC": 60100.0})
    assert not d2.act  # placed at them: nothing to change


def test_the_ladder_matches_our_account():
    assert [lock_bps(g) for g in (49.9, 50, 79.9, 80, 109.9, 110, 141, 170)] == [None, 25.0, 25.0, 50.0, 50.0, 80.0,
                                                                                 110.0, 140.0]
    k = call(side="long", px=100.0, tp=101.5, sl=99.0)
    assert own_levels(k, {}, 100.0) == (101.5, 99.0, None)
    assert own_levels(k, {}, 100.0, 100.6, trail=False) == (101.5, 99.0, None)  # off: no ladder
    tp, sl, stop = own_levels(k, {}, 100.0, 100.6, trail=True)  # +60: the stop keeps 25
    assert (tp, sl, stop) == (101.5, pytest.approx(100.25), pytest.approx(100.25))
    assert own_levels(k, {"stop": 100.25}, 100.0, 99.5, trail=True)[1] == 100.25  # never back
    assert own_levels(k, {"be": True}, 100.2)[1] == 100.2  # after an add in profit: at least the entry
    assert own_levels(k, {}, 100.4)[:2] == (pytest.approx(101.906), pytest.approx(99.396))  # the same distances


def test_the_moving_stop_climbs_with_the_price_on_the_same_revision_and_never_back():
    pos, br, m = held_on()
    d = run(sig(seq=2, prices={"BTC": 59500.0, "ETH": 2000.0}), pos=pos, brackets=br, memory=m, entries=AT)
    assert d.act and d.targets["BTC"] == pos["BTC"]  # 83 bps in profit: the stop keeps 50
    assert d.brackets["BTC"]["sl"] == pytest.approx(59700.0) and d.brackets["BTC"]["tp"] == 59400.0
    assert "Bitcoin: the moving stop sets the stop loss at 59,700." in d.reason
    assert "its stop loss now in profit" in d.reason and "of the balance at its stop loss" not in d.reason
    d2 = run(sig(seq=3, prices={"BTC": 59800.0, "ETH": 2000.0}), pos=pos, brackets=br, memory=placed(d), entries=AT)
    assert not d2.act  # the price came back: the stop stays where it is
    pos, br, m = held_on()
    off = run(sig(seq=2, prices={"BTC": 59500.0, "ETH": 2000.0}), pos=pos, brackets=br, memory=m, entries=AT,
              cfg={"trail": False})
    assert off.brackets["BTC"]["sl"] == 60420.0


UP = {"BTC": 59500.0, "ETH": 2000.0}  # 83 bps in profit for the usual short: the ladder keeps 50


@pytest.mark.parametrize("scores,moved", [
    ({"activity": 50, "speed": 50}, False), ({"activity": 100, "speed": 88}, False),
    ({"activity": 49, "speed": 100}, True), ({"activity": 100, "speed": 49}, True),
    ({"activity": 90}, True), ({"speed": 90}, True), ({}, True), ({"activity": 0, "speed": 0}, True)])
def test_a_call_opened_in_a_busy_fast_market_has_no_moving_stop(scores, moved):
    k = call(**scores)
    d = run(sig(call=k))
    assert d.brackets["BTC"]["sl"] == 60420.0 and d.brackets["BTC"]["tp"] == 59400.0  # the same pair either way
    assert ("No moving stop on the Bitcoin call 7: it opened in a busy, fast market" in d.reason) is not moved
    pos, m = {"BTC": d.targets["BTC"]}, placed(d)
    d = run(sig(seq=2, prices=UP, call=k), pos=pos, brackets={"BTC": 7}, memory=m, entries=AT)
    assert d.act is moved
    if moved:
        assert d.brackets["BTC"]["sl"] == pytest.approx(59700.0)
    d = run(sig(call=k), cfg={"trail": False})
    d = run(sig(seq=2, rev=2, prices=UP, call=k), pos=pos, brackets={"BTC": 7}, memory=placed(d), entries=AT,
            cfg={"trail": False})
    assert d.brackets["BTC"]["sl"] == 60420.0 and "moving stop" not in d.reason.lower()  # off: nothing to explain


def test_a_fast_call_adds_at_a_loss_like_any_other():
    up, res = {"BTC": 60200.0, "ETH": 2000.0}, []
    for k in (call(activity=71, speed=88), call(activity=71, speed=12)):
        d = run(sig(call=k), cfg=WIDE)
        res.append(run(sig(seq=2, rev=2, prices=up, call={**k, "repeats": 2}), pos={"BTC": d.targets["BTC"]},
                       brackets={"BTC": 7}, memory=placed(d), entries=AT, cfg=WIDE))
    assert res[0].memory["calls"]["BTC"]["adds"] == 1 and res[0].targets == res[1].targets
    assert res[0].brackets == res[1].brackets


def test_a_stop_already_moved_stays_when_the_agent_learns_the_call_is_fast():
    """An agent updated while it holds a call: before 0.18.0 it did not read the speed and ran the ladder."""
    pos, br, m = held_on()
    d = run(sig(seq=2, prices=UP), pos=pos, brackets=br, memory=m, entries=AT)
    assert d.memory["calls"]["BTC"]["stop"] == pytest.approx(59700.0)
    k, m = call(activity=71, speed=88), placed(d)
    for i, btc in enumerate((59500.0, 59650.0, 59410.0)):  # at 98 bps in profit too, past nothing: it stays
        d = run(sig(seq=3 + i, prices={"BTC": btc, "ETH": 2000.0}, call=k), pos=pos, brackets=br, memory=m, entries=AT)
        assert not d.act
        m = {**m, **d.memory}
    d = run(sig(seq=9, rev=2, prices={"BTC": 59410.0, "ETH": 2000.0}, call={**k, "repeats": 2}), pos=pos, brackets=br,
            memory=m, entries=AT, cfg={"add_from_bps": 1000.0})
    assert d.act and d.brackets["BTC"]["sl"] == pytest.approx(59700.0)  # never back, no further
    assert "No moving stop on the Bitcoin call 7" in d.reason and "its stop loss now in profit" in d.reason


def test_a_held_call_is_not_closed_by_the_price_passing_the_calls_own_stop():
    """Its own pair rests where the agent placed it; the call's end closes it at horizon 1."""
    pos, br, m = held_on()
    d = run(sig(seq=2, rev=2, prices={"BTC": 60450.0, "ETH": 2000.0}), pos=pos, brackets=br, memory=m,
            entries={"BTC": 60100.0})
    assert d.targets["BTC"] == pos["BTC"] and d.brackets["BTC"]["sl"] == pytest.approx(60100 * 1.007)


def test_a_call_past_its_take_profit_or_stop_is_not_opened():
    for px, why in ((60450.0, "the price is past its stop loss"), (59390.0, "the price is past its take profit")):
        d = run(sig(prices={"BTC": px, "ETH": 2000.0}))
        assert d.brackets == {} and f"The Bitcoin call 7 is not opened: {why}." in d.reason


# --- turning: a call on the other side at horizon 1 ----------------------------------------------------------------

def test_a_call_on_the_other_side_turns_the_position_at_horizon_1():
    d = run(sig())
    long = call(id=8, side="long", confidence=0.6, tp=60600.0, sl=59580.0)
    d2 = run(sig(seq=2, rev=2, call=long), pos=dict(d.targets), brackets={"BTC": 7}, memory=placed(d))
    assert d2.targets["BTC"] == pytest.approx(entry(0.6, 59580.0)) and d2.targets["BTC"] > 0
    assert d2.brackets["BTC"]["id"] == 8 and d2.memory["calls"]["BTC"]["id"] == 8
    assert d2.parts["BTC"][0] == "scalp"


def test_a_new_call_on_the_same_side_replaces_the_old_one():
    d = run(sig(), cfg={"max_adds": 4})
    d2 = run(sig(seq=2, rev=2, call=call(id=9, confidence=0.5)), pos=dict(d.targets), brackets={"BTC": 7},
             memory=placed(d))
    assert d2.targets["BTC"] == pytest.approx(-entry(0.5)) and d2.brackets["BTC"]["id"] == 9


# --- caps and changed limits on the same revision -------------------------------------------------------------------

def usd(d, coin, px):
    return d.targets[coin] * px


def test_cap_per_position_shrinks_that_coin_and_its_pair():
    d = run(sig(), cfg={"max_position_usd": 100.0})
    assert usd(d, "BTC", 60000) == pytest.approx(-100) and usd(d, "ETH", 2000) == 0.0
    assert d.brackets["BTC"]["units"] * 60000 == pytest.approx(-100)
    assert d.brackets["BTC"]["risk"] == pytest.approx(0.07)
    assert "$100 per position" in d.reason


def test_lowered_caps_cut_the_held_position_on_the_same_revision():
    d = run(sig())
    held = dict(d.targets)
    d2 = run(sig(seq=2), now=DAY + 1015.0, pos=held, brackets={"BTC": 7}, memory=placed(d),
             cfg={"max_position_usd": 1000.0})
    assert d2.act and "limits changed: the caps apply now, the rest to the next entry" in d2.reason
    assert usd(d2, "BTC", 60000) == pytest.approx(-1000) and d2.brackets["BTC"]["units"] * 60000 == pytest.approx(-1000)
    d3 = run(sig(seq=3), now=DAY + 1020.0, pos=dict(d2.targets), brackets={"BTC": 7}, memory=d2.memory,
             cfg={"max_position_usd": 1000.0})
    assert not d3.act  # once cut, nothing more to do


def test_caps_lowered_while_the_agent_was_stopped_cut_what_is_held_too():
    """The signal has moved on to a new revision when the agent starts again: the lowered cap still applies at once.
    A new revision alone cuts nothing, also when the price has carried what is held over the cap."""
    d = run(sig())
    held = dict(d.targets)
    d2 = run(sig(seq=2, rev=2), now=DAY + 1015.0, pos=held, brackets={"BTC": 7}, memory=placed(d),
             cfg={"max_position_usd": 1000.0})
    assert d2.act and "limits changed: the caps apply now" in d2.reason
    assert usd(d2, "BTC", 60000) == pytest.approx(-1000) and d2.brackets["BTC"]["units"] * 60000 == pytest.approx(-1000)
    tight = {"max_position_usd": 2150.0}
    d = run(sig(), cfg=tight)  # -$2,143: under the cap now, over it once the price is up
    d3 = run(sig(seq=2, rev=2, prices={"BTC": 60300.0, "ETH": 2000.0}), pos=dict(d.targets), brackets={"BTC": 7},
             memory=placed(d), cfg=tight)
    assert abs(d.targets["BTC"]) * 60300 > 2150 and d3.targets["BTC"] == pytest.approx(d.targets["BTC"])


def test_lowered_caps_shrink_a_coin_even_by_less_than_the_dead_band():
    d = run(sig())  # BTC -$2,143
    d2 = run(sig(seq=2), pos=dict(d.targets), brackets={"BTC": 7}, memory=placed(d), cfg={"max_position_usd": 2130.0})
    assert usd(d2, "BTC", 60000) == pytest.approx(-2130.0)  # a $13 reduction, under the $20 step, still applied


def test_a_new_risk_per_trade_applies_to_the_next_entry_not_to_what_is_held():
    d = run(sig())
    held = dict(d.targets)
    d2 = run(sig(seq=2), pos=held, brackets={"BTC": 7}, memory=placed(d), cfg={"risk_per_trade": 0.5, **WIDE})
    assert d2.targets == held
    d3 = run(sig(seq=3, rev=2, call=call(repeats=2), prices=LOSS), pos=held, brackets={"BTC": 7},
             memory=placed(d2), cfg={"risk_per_trade": 0.5, **WIDE}, entries=AT)
    assert d3.targets["BTC"] == pytest.approx(-U - entry(px=60300.0) / 2)


def test_reason_says_when_a_change_is_too_small_to_trade():
    d = run(sig(), cfg={"max_position_usd": 12.0})
    assert all(abs(v) < 1e-12 for v in d.targets.values())
    assert "the agent aims for BTC none, ETH none" in d.reason and "under $20" in d.reason
    assert d.memory["wanted"]["BTC"] * 60000 == pytest.approx(-12.0) and d.memory["min_change"] == 20.0
    rows = compare(d.memory["wanted"], {}, PX, 20.0)
    assert rows[0] == {"coin": "BTC", "asked_usd": -12.0, "held_usd": 0.0, "difference_usd": -12.0,
                       "under_min_change": True}


def test_cents_of_difference_are_not_reported_as_too_small_to_trade():
    d = run(sig())
    held = {c: v * 1.0001 for c, v in d.targets.items()}  # a few cents off
    d2 = run(sig(seq=2), pos=held, brackets={"BTC": 7}, memory=placed(d), cfg={"max_x": 2.9})
    assert "under $20" not in d2.reason
    assert not any(r["under_min_change"] for r in compare(d.memory["wanted"], held, PX, 20.0))


def test_lighters_highest_leverage_on_lit_bounds_its_position():
    s = sig(prices={"LIT": 2.5}, call=call(coin="LIT", id=4, side="long", confidence=0.6, px=2.5, tp=2.55,
                                          sl=2.49))  # $5,000 of LIT before the cap
    d = run(s, cfg={"risk_per_trade": 10.0, "max_x": 25.0})
    # cut to 5 times the $1,000 balance, then to the margin cap: $5,000 at 5x holds $1,000 of margin, over 90% of it
    assert d.targets["LIT"] * 2.5 == pytest.approx(4500) and "highest leverage Lighter allows" in d.reason
    assert "within 90% of your balance" in d.reason


# --- the emergency stop -------------------------------------------------------------------------------------------

def test_emergency_stop_covers_what_the_pair_does_not():
    plan = lambda held, covered, resting=None, px=60000.0, now=100.0, following=True: guard_plan(
        held, covered, px, resting, now, following, 0.0002)
    assert plan(-0.003, -0.002) == ("place", {"units": pytest.approx(-0.001), "stop": 72000.0, "ref": 60000.0})
    assert plan(0.5, 0.0, px=2000.0) == ("place", {"units": 0.5, "stop": 1600.0, "ref": 2000.0})  # a long: under it
    assert plan(0.0, 0.0) == ("none", None)
    assert plan(-0.002, -0.002) == ("none", None)  # the pair closes all of it
    assert plan(0.0015, 0.002) == ("none", None)  # the pair covers more than is held: nothing is left uncovered
    g = {"units": -0.001, "stop": 72000.0, "ref": 60000.0, "t": 50.0}
    assert plan(0.0, 0.0, g) == ("remove", None) and plan(-0.002, -0.002, g) == ("remove", None)
    assert plan(-0.003, -0.002, g) == ("keep", None)
    assert plan(-0.0031, -0.002, g) == ("keep", None)  # a difference under the smallest change: not replaced
    assert plan(-0.004, -0.002, g)[1]["units"] == pytest.approx(-0.002)  # the uncovered part grew
    assert plan(0.001, 0.0, g) == ("place", {"units": 0.001, "stop": 48000.0, "ref": 60000.0})  # it changed sides


def test_emergency_stop_follows_the_price_only_while_a_live_signal_is_followed():
    g = {"units": -0.001, "stop": 72000.0, "ref": 60000.0, "t": 50.0}
    plan = lambda px, following, now=100.0: guard_plan(-0.001, 0.0, px, g, now, following, 0.0002)
    assert plan(62900.0, True) == ("keep", None)  # under 5% from where it was set
    assert plan(63000.0, True) == ("place", {"units": -0.001, "stop": 75600.0, "ref": 63000.0})  # against: further away
    assert plan(57000.0, True) == ("place", {"units": -0.001, "stop": 68400.0, "ref": 57000.0})  # in favour: closer
    assert plan(71000.0, False) == ("keep", None)  # no live signal: it stays, so it can fill
    # Lighter drops an order after 28 days: placed again after 14, at the same price when no signal is followed
    assert plan(60500.0, False, 50.0 + GUARD_AGE_S) == ("place", {"units": -0.001, "stop": 72000.0, "ref": 60000.0})
    assert plan(60500.0, True, 50.0 + GUARD_AGE_S) == ("place", {"units": -0.001, "stop": 72600.0, "ref": 60500.0})


def test_a_balance_ceiling_sizes_and_stops_as_if_the_account_held_no_more():
    """The wallet holds $50,000, the user said $1,000: same positions as a $1,000 account, and the daily loss stop
    fires after 10% of $1,000, not of $50,000. Below the ceiling the real balance counts."""
    top = {"max_balance_usd": 1000.0}
    small, d = run(sig()), run(sig(), bal=50_000.0, cfg=top)
    assert d.targets == small.targets and d.brackets["BTC"]["units"] == small.brackets["BTC"]["units"]
    assert d.memory["min_change"] == 20.0
    hold = run(sig(seq=2), bal=49_950.0, pos=dict(d.targets), cfg=top, memory=d.memory)
    assert not hold.act  # $50 down: inside the stop
    out = run(sig(seq=2), bal=49_900.0, pos=dict(d.targets), cfg=top, memory=d.memory)
    assert out.act and out.targets == ZERO and "Daily loss" in out.reason
    assert run(sig(), bal=600.0, cfg=top).targets["BTC"] == pytest.approx(-entry(bal=600.0))
    assert run(sig(), bal=50_000.0, cfg={**top, "max_x": 0.5}).targets == run(sig(), cfg={"max_x": 0.5}).targets


# --- coins --------------------------------------------------------------------------------------------------------

FOUR = {"BTC": 60000.0, "ETH": 2000.0, "HYPE": 34.0, "LIT": 2.5}
HYPE_CALL = call(coin="HYPE", id=9, confidence=0.5, px=34.0, tp=33.66, sl=34.24)
LIT_CALL = call(coin="LIT", id=4, side="long", confidence=0.5, px=2.5, tp=2.55, sl=2.47)


def test_a_coin_not_among_yours_is_not_opened_and_what_is_held_of_it_is_closed():
    s = sig(prices=FOUR, calls=[call(), HYPE_CALL, LIT_CALL])
    d = run(s, cfg={"coins": ["BTC", "ETH"]}, pos={"HYPE": -1.0})
    assert d.targets["HYPE"] == 0.0 and d.targets["LIT"] == 0.0 and set(d.brackets) == {"BTC"}
    assert "HYPE is not among your markets: what you hold of it is closed." in d.reason
    assert "LIT is not among your markets: not followed." in d.reason


def test_a_coin_the_exchange_does_not_list_is_wanted_at_0():
    s = sig(prices={"ETH": 2000.0, "HYPE": 34.0}, calls=[HYPE_CALL])
    d = run(s, absent=["HYPE"])
    assert d.targets["HYPE"] == 0.0 and d.brackets == {}
    assert "The exchange lists no HYPE market here: HYPE is not traded." in d.reason


def test_removing_a_coin_closes_it_on_the_same_revision():
    s = sig(prices=FOUR, calls=[call(), HYPE_CALL])
    d = run(s)
    d2 = run(sig(seq=2, prices=FOUR, calls=[call(), HYPE_CALL]), pos=dict(d.targets), brackets={"BTC": 7, "HYPE": 9},
             memory=placed(d), cfg={"coins": ["BTC", "ETH", "LIT"]})
    assert d2.act and "limits changed" in d2.reason and d2.targets["HYPE"] == 0.0 and set(d2.brackets) == {"BTC"}


def test_one_call_per_coin_each_closed_by_its_own_pair_is_not_reopened():
    s = sig(prices=FOUR, calls=[call(), HYPE_CALL])
    d = run(s)
    assert set(d.brackets) == {"BTC", "HYPE"}
    held = dict(d.targets, HYPE=0.0)  # HYPE's stop loss fired
    d2 = run(sig(seq=2, prices=FOUR, calls=[call(), HYPE_CALL]), pos=held, brackets={"BTC": 7}, memory=placed(d))
    assert d2.memory["done"] == {"HYPE": 9}
    assert set(d2.brackets) == {"BTC"} and d2.targets["HYPE"] == 0.0


# --- memory of older agents -----------------------------------------------------------------------------------------

def test_the_memory_of_a_0_5_0_agent_is_migrated():
    prot = {"coin": "BTC", "units": -0.002, "tp": 59400.0, "sl": 60420.0, "id": 7}
    m = migrate({"prot": prot, "scalp": {"id": 7, "coin": "BTC"}, "scalp_done": 5, "rev": 3, "day": "x"})
    assert m["prots"] == {"BTC": prot} and m["done"] == {"BTC": 5} and m["rev"] == 3 and "scalp" not in m
    assert m["calls"] == {"BTC": {"id": 7, "side": "short", "h": 1, "seen": None, "adds": 0, "units": -0.002,
                                  "risk": 0.0}}
    assert migrate({"prot": None, "scalp": None}) == {"calls": {}, "v": 5}
    assert migrate(m) == m  # this version's own memory is left as it is
    d = run(sig(seq=2), pos={"BTC": -0.003, "ETH": -0.02}, brackets={}, memory={"prot": prot, "rev": 1})
    assert d.memory["done"] == {"BTC": 7}  # a pair that fired while the update ran is still seen as closed


def test_a_0_10_agent_keeps_its_position_and_closes_a_slow_part():
    """Agent 0.10 followed sizes: the call it holds under its pair is followed on, at the size it has, without an add
    at the update; anything else it held (a slow part of 0.9.0) is closed."""
    pair = {"coin": "BTC", "units": -0.002, "tp": 59400.0, "sl": 60420.0, "id": 7, "score": 12}
    old = {"rev": 1, "set": {"BTC": -0.003, "ETH": -0.02}, "prots": {"BTC": pair}, "checked": 5.0,
           "parts": {"BTC": {"trend": [-0.6, 10], "scalp": [-1.2, 12]}}}
    d = run(sig(seq=2, rev=2, call=call(repeats=3)), pos={"BTC": -0.003, "ETH": -0.02}, brackets={"BTC": 7},
            memory=old)
    assert d.act and d.targets["ETH"] == 0.0 and d.targets["BTC"] == pytest.approx(-0.002)
    assert d.brackets["BTC"]["id"] == 7 and d.memory["calls"]["BTC"]["seen"] == 3 and "parts" not in d.memory
    d2 = run(sig(seq=3, rev=3, call=call(repeats=4), prices=LOSS), pos=dict(d.targets), brackets={"BTC": 7},
             memory=placed(d), entries=AT)
    assert d2.targets["BTC"] == pytest.approx(-0.002 - entry(px=60300.0))  # the next repeat is the first it adds on


def test_a_v4_agents_memory_migrates_without_an_add_or_an_order():
    """0.13.2 counted our account's entries (`seen` 2); the v5 call's repeats count something else (5 here): the update
    adds nothing and trades nothing, its pair is placed again at its own levels, and the next repeat adds."""
    pair = {"coin": "BTC", "units": -U, "tp": 59400.0, "sl": 60420.0, "id": 7, "risk": 1.5, "t": 900.0}
    old = {"rev": 41, "set": {"BTC": -U}, "prots": {"BTC": pair}, "mode": "simulation", "entries": AT,
           "calls": {"BTC": {"id": 7, "side": "short", "h": 1, "seen": 2, "adds": 1, "units": -U, "risk": 1.5}}}
    d = run(sig(seq=2, rev=2, call=call(repeats=5), prices=LOSS), pos={"BTC": -U}, brackets={"BTC": 7}, memory=old,
            cfg=WIDE, entries={"BTC": 60100.0})
    assert d.targets["BTC"] == -U and d.memory["calls"]["BTC"]["seen"] == 5 and d.memory["calls"]["BTC"]["adds"] == 1
    assert d.brackets["BTC"]["sl"] == pytest.approx(60100 * 1.007) and d.memory["v"] == 5  # its own levels now
    d2 = run(sig(seq=3, rev=3, call=call(repeats=6), prices=LOSS), pos={"BTC": -U}, brackets={"BTC": 7},
             memory=placed(d), cfg=WIDE, entries={"BTC": 60100.0})
    assert d2.targets["BTC"] == pytest.approx(-U - entry(px=60300.0)) and d2.memory["calls"]["BTC"]["adds"] == 2


def test_the_part_and_risk_of_a_change_are_named_for_the_report():
    d = run(sig())
    assert d.parts == {"BTC": ("scalp", 1.5)}
    d2 = run(sig(seq=2, rev=2, call=None), pos=dict(d.targets), brackets={"BTC": 7}, memory=placed(d))
    assert d2.parts == {"BTC": ("scalp", 1.5)}
    assert run(sig(call=None)).parts == {}


# --- activity: when the agent opens ------------------------------------------------------------------------------

def busy(btc=None, eth=None, opened=None, rev=1):
    """The usual signal with activity scores: each coin's now, and the one Bitcoin's call opened at. None leaves the
    field out, as the server does when not known."""
    act = {c: v for c, v in (("BTC", btc), ("ETH", eth)) if v is not None}
    return sig(rev=rev, activity=act, call=call() if opened is None else call(activity=opened))


def test_the_whole_activity_range_changes_nothing_known_or_not():
    plain = run(sig())
    for s in (busy(), busy(0, 100, 0), busy(55, 55, 55)):
        d = run(s)
        assert d.targets == plain.targets and d.brackets == plain.brackets and d.memory["waiting"] == {}
        assert "activity" not in d.reason


def test_a_call_is_followed_by_the_activity_it_opened_at_whole_or_not_at_all():
    s = busy(btc=50, eth=50, opened=12)  # busy enough now; the call opened in a quiet hour
    d = run(s, cfg={"activity_min": 30})
    assert d.brackets == {} and d.targets["BTC"] == 0.0
    assert "The Bitcoin call opened at activity 12, under your lowest of 30: not followed." in d.reason
    d = run(s, cfg={"activity_min": 12})  # at the bound: followed
    assert set(d.brackets) == {"BTC"} and d.targets["BTC"] == pytest.approx(-U)
    d = run(s, cfg={"activity_max": 11})
    assert d.brackets == {} and "opened at activity 12, above your highest of 11: not followed." in d.reason
    d = run(busy(btc=50, eth=50), cfg={"activity_min": 1})  # the signal does not say: not opened on a narrowed range
    assert d.brackets == {} and "opened at activity not known, and you allow only 1 to 100: not followed." in d.reason
    d = run(busy(btc=5, eth=50, opened=80), cfg={"activity_min": 30})  # the activity now does not matter
    assert set(d.brackets) == {"BTC"}


def test_outside_the_range_a_held_call_is_kept_whatever_it_opened_at():
    d = run(busy(50, 50, 50))
    pos, m, kw = {"BTC": d.targets["BTC"]}, placed(d), {"cfg": {"activity_min": 30}, "brackets": {"BTC": 7}}
    d = run(busy(10, 10, 50), pos=pos, memory=m, **kw)  # the range narrowed on the same revision, the hour quiet
    assert d.targets == {**ZERO, **pos} and set(d.brackets) == {"BTC"}  # nothing is closed because of activity
    d = run(busy(10, 10, 5), pos=pos, memory=m, **kw)  # ... not the held call either, whatever it opened at
    assert d.targets == {**ZERO, **pos} and set(d.brackets) == {"BTC"} and "not followed" not in d.reason
    assert d.memory["waiting"] == {}


# --- the lowest confidence ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("conf,least,opens", [
    (0.5, 0.5, True), (0.52, 0.5, True), (0.54, 0.54, True), (0.53, 0.54, False), (0.52, 0.55, False), (0.6, 0.55, True),
    (0.5399999999, 0.54, True), (0.5449, 0.55, False), (0.5451, 0.55, True)])  # compared as shown, to two decimals
def test_a_call_is_opened_from_the_lowest_confidence_up(conf, least, opens):
    d = run(sig(call=call(confidence=conf)), cfg={"confidence_min": least})
    assert set(d.brackets) == ({"BTC"} if opens else set()) and bool(d.targets["BTC"]) == opens
    said = f"The Bitcoin call opened at confidence {conf:.2f}, under your lowest of {least:.2f}: not followed."
    assert (said in d.reason) == (not opens) and d.memory["waiting"] == {}
    if opens:  # its size is the confidence's
        assert d.targets["BTC"] == pytest.approx(-entry(conf))


@pytest.mark.parametrize("conf,least,opens", [(0.50, None, False), (0.51, None, True), (0.50, 0.5, True),
                                              (0.52, 0.5, True)])
def test_the_standard_lowest_confidence_is_052_and_050_opens_every_call(conf, least, opens):
    d = run(sig(call=call(confidence=conf)), cfg={"confidence_min": least or DEFAULTS["confidence_min"]})
    assert bool(d.targets["BTC"]) == opens == ("BTC" in d.brackets)


def test_a_held_call_is_kept_and_added_to_when_the_lowest_confidence_is_raised():
    d = run(sig(), cfg=WIDE)
    pos, high = dict(d.targets), {**WIDE, "confidence_min": 0.6}  # the call carries 0.55
    d2 = run(sig(seq=2), pos=pos, brackets={"BTC": 7}, memory=placed(d), cfg=high, entries=AT)
    assert d2.act and d2.targets == pos and d2.brackets["BTC"]["units"] == pos["BTC"] and "not followed" not in d2.reason
    again = sig(seq=3, rev=2, call=call(repeats=2), prices=LOSS)  # made again, the position at a loss: it adds
    d3 = run(again, pos=pos, brackets={"BTC": 7}, memory=placed(d2), cfg=high, entries=AT)
    assert d3.targets["BTC"] == pytest.approx(-U - entry(px=60300.0)) and d3.memory["calls"]["BTC"]["adds"] == 1
    new = sig(seq=4, rev=3, call=call(id=8))  # the call it holds ended: closed as ever, and the next one is not opened
    d4 = run(new, pos=pos, brackets={"BTC": 7}, memory=placed(d2), cfg=high, entries=AT)
    assert d4.targets["BTC"] == 0.0 and "opened at confidence 0.55, under your lowest of 0.60: not followed." in d4.reason


@pytest.mark.parametrize("change", [{"confidence_min": 0.6}, {"activity_min": 30}])
def test_a_call_just_taken_is_kept_before_the_exchange_shows_its_position_or_its_pair(change):
    """The order is sent, the setting raised, and the exchange shows no position yet, or the position without its pair:
    only the memory knows the call was taken."""
    d = run(sig())
    assert d.memory["set"]["BTC"] and "prots" in d.memory and not d.memory["prots"]
    for s in (sig(seq=2), sig(seq=2, rev=2)):  # on the same revision, and on the next one
        for pos in ({}, dict(d.targets)):
            d2 = run(s, pos=pos, memory=json.loads(json.dumps(d.memory)), cfg=change)
            assert "not followed" not in d2.reason
            if d2.act:
                assert d2.targets["BTC"] == pytest.approx(-U) and d2.brackets["BTC"]["id"] == 7
            assert d2.memory["calls"]["BTC"]["id"] == 7


@pytest.mark.parametrize("change", [{"confidence_min": 0.6}, {"activity_min": 30}])
def test_a_held_call_is_kept_when_the_memory_of_it_is_gone(change):
    """The agent was stopped before it wrote its memory (or the memory was dropped with a change of mode), and the setting
    raised before it started again: the pair resting on the position says which call it is."""
    pos = dict(run(sig()).targets)
    d = run(sig(seq=2), pos=pos, brackets={"BTC": 7}, cfg=change, entries=AT)
    assert d.targets == pos and d.brackets["BTC"]["id"] == 7 and "not followed" not in d.reason
    assert not run(sig(seq=2), brackets={"BTC": 7}, cfg=change).targets["BTC"]  # nothing held: it is not opened


def test_a_call_no_order_was_sent_for_is_not_a_held_one():
    d = run(sig(), cfg={"max_position_usd": 12.0})  # under the smallest change: nothing is opened
    assert d.targets["BTC"] == 0.0 and d.memory["calls"]["BTC"]["id"] == 7
    d2 = run(sig(seq=2), memory=d.memory, cfg={"confidence_min": 0.6})
    assert d2.targets["BTC"] == 0.0 and "under your lowest of 0.60: not followed." in d2.reason


@pytest.mark.parametrize("change", [{"confidence_min": 0.6}, {"activity_min": 30}])
def test_a_setting_that_only_says_which_calls_are_opened_never_cuts_what_is_held(change):
    """The price moved: what is held is a little over the exposure cap now. Only a lowered cap cuts it."""
    cap = {"max_x": 2.0}
    d = run(sig(), cfg=cap)
    pos, up = dict(d.targets), sig(seq=2, prices={"BTC": 60300.0, "ETH": 2000.0})
    assert abs(pos["BTC"]) * 60300 > 2000
    kw = {"pos": pos, "brackets": {"BTC": 7}, "memory": placed(d), "entries": AT}
    assert run(up, cfg={**cap, **change}, **kw).targets == pos
    assert abs(run(up, cfg={**cap, "max_x": 1.9}, **kw).targets["BTC"]) * 60300 == pytest.approx(1900)


def test_scalp_wait_opens_the_short_only_after_the_bounce():
    d = run(sig(), cfg={"scalp_wait": 0.3})  # a short waits for 60,180 (our entry 60,000)
    assert d.brackets == {} and "60,180" in d.reason and "BTC call" in d.memory["waiting"]
    assert d.targets["BTC"] == 0.0
    held = dict(d.targets)
    below = sig(seq=2, prices={"BTC": 60100.0, "ETH": 2000.0})
    d2 = run(below, pos=held, cfg={"scalp_wait": 0.3}, memory=d.memory)
    assert not d2.act  # same revision, not reached: nothing to do
    up = sig(seq=3, prices={"BTC": 60200.0, "ETH": 2000.0})
    d3 = run(up, pos=held, cfg={"scalp_wait": 0.3}, memory=d2.memory)
    assert d3.act and d3.brackets["BTC"]["id"] == 7 and d3.memory["armed"] == {"BTC": 7}
    assert d3.targets["BTC"] == pytest.approx(-entry(px=60200.0))
    assert run(up, cfg={"scalp_wait": 0.4}).brackets == {}  # 60,240 not reached
