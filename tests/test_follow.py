import pytest

from conftest import call, payload
from fuze.follow import GUARD_AGE_S, compare, decide, guard_plan, migrate, widen
from fuze.protocol import clean

CFG = {"risk_per_trade": 1.0, "max_adds": 4, "max_position_usd": None, "max_x": 3.0, "max_balance_usd": None,
       "daily_loss_frac": 0.1, "stale_flat_min": None, "coins": ["BTC", "ETH", "HYPE", "LIT", "SOL"],
       "activity_min": 0, "activity_max": 100, "horizon": 1}
ZERO = {"BTC": 0.0, "ETH": 0.0, "HYPE": 0.0, "LIT": 0.0, "SOL": 0.0}
DAY = 86400.0 * 20000  # a UTC midnight
PX = {"BTC": 60000.0, "ETH": 2000.0}


def sig(**kw):
    p = clean(payload(ts=DAY + 1000.0, expires=DAY + 1060.0, **kw))
    assert p is not None
    return p


def entry(conf=0.55, sl=60420.0, px=60000.0, bal=1000.0, risk=1.0, h=1):
    """One entry in coin units (unsigned): risk% of the balance lost over the stop, times the confidence factor."""
    stop = max(abs(px - sl) / px, 0.005)
    return risk / 100 * bal / stop * (1 + min(1.0, max(0.0, (conf - 0.5) / 0.1))) * widen(h)[1] / px


U = entry()  # the usual call: $2,142.86 of Bitcoin short, 1.5% of the balance at its stop loss 0.7% away


def placed(d) -> dict:
    """The memory after the agent placed the decided pairs and saw them on the exchange (agent.protect)."""
    return {**d.memory, "prots": {**(d.memory.get("prots") or {}), **d.brackets}}


def run(s, now=DAY + 1010.0, received=DAY + 1005.0, bal=1000.0, pos=None, brackets=None, cfg=None, flags=None,
        memory=None, absent=()):
    acct = {"balance": bal, "positions": pos or {}, "brackets": dict(brackets or {}), "absent": list(absent)}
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
                                        "units": pytest.approx(-U), "risk": 1.5}


@pytest.mark.parametrize("conf,risk", [(0.5, 1.0), (0.55, 1.5), (0.6, 2.0), (0.9, 2.0)])
def test_the_confidence_scales_the_entry_from_1_to_2_times(conf, risk):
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
    """A new revision of the same call (its levels moved) at another price and balance: what is held stays."""
    d = run(sig())
    held = dict(d.targets)
    s = sig(seq=2, rev=2, prices={"BTC": 59000.0, "ETH": 2000.0}, call=call(tp=58500.0, sl=59400.0))
    d2 = run(s, bal=1500.0, pos=held, brackets={"BTC": 7}, memory=placed(d))
    assert d2.act and d2.targets == held
    assert d2.brackets["BTC"]["tp"] == 58500.0 and d2.brackets["BTC"]["sl"] == 59400.0
    assert d2.brackets["BTC"]["units"] == pytest.approx(-U)


def test_the_call_leaving_the_signal_closes_it():
    d = run(sig())
    d2 = run(sig(seq=2, rev=2, call=None), pos=dict(d.targets), brackets={"BTC": 7}, memory=placed(d))
    assert d2.act and d2.targets["BTC"] == 0.0 and d2.brackets == {} and d2.memory["calls"] == {}
    assert d2.parts == {"BTC": ("scalp", 1.5)}  # the report: what the closing position risked


def test_resync_when_position_changed_outside():
    d = run(sig())
    d2 = run(sig(seq=2), pos={"BTC": 0.0, "ETH": 0.0}, brackets={"BTC": 7}, memory=placed(d))
    assert d2.act and "Resync" in d2.reason and d2.targets["BTC"] == pytest.approx(-U)


def test_exposure_cap_scales_all_down():
    s = sig(calls=[call(confidence=0.6, sl=60300.0), call(coin="ETH", id=2, side="long", confidence=0.6, entry=2000.0,
                                                         tp=2020.0, sl=1990.0)])
    d = run(s)  # $4,000 of each before the cap
    btc, eth = d.targets["BTC"] * 60000 / 1000, d.targets["ETH"] * 2000 / 1000
    assert btc == pytest.approx(-1.5) and eth == pytest.approx(1.5)
    assert "exposure cap of 3 times" in d.reason
    assert d.brackets["BTC"]["units"] == pytest.approx(d.targets["BTC"])  # the pair rests for what is held


def test_small_differences_ignored_unless_target_zero():
    held = {"BTC": -U + 15 / 60000}  # $15 off on BTC: under max($10, 2% of $1,000)
    d = run(sig(), pos=held)
    assert d.targets["BTC"] == held["BTC"]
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
    (call(sl=61000.0), 60000.0, "1.5%"),
    (call(), 60500.0, "losing side"),  # the price is already past the stop loss
    (call(sl=59700.0), 59350.0, "winning side"),  # ... or past the take profit
])
def test_a_call_with_bad_levels_is_not_opened(k, px, why):
    d = run(sig(call=k, prices={"BTC": px, "ETH": 2000.0}))
    assert d.brackets == {} and why in d.reason and "The Bitcoin call 7 is not opened" in d.reason
    assert d.targets["BTC"] == 0.0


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
    assert d3.targets["BTC"] == 0.0 and "already closed at its stop loss or take profit" in d3.reason
    d4 = run(sig(seq=4, rev=3, call=call(id=8)), memory=placed(d3))  # our next call opens
    assert d4.brackets["BTC"]["id"] == 8


# --- adds: one entry when our account adds, up to max_adds ----------------------------------------------------------

WIDE = {"max_x": 25.0}  # room for several entries of the usual call ($2,143 each) under the exposure cap

def test_an_add_takes_one_more_entry_at_the_price_then():
    d = run(sig(), cfg=WIDE)
    s = sig(seq=2, rev=2, prices={"BTC": 60200.0, "ETH": 2000.0}, call=call(entries=2, entry=60100.0))
    d2 = run(s, pos=dict(d.targets), brackets={"BTC": 7}, memory=placed(d), cfg=WIDE)
    more = entry(px=60200.0)
    assert d2.targets["BTC"] == pytest.approx(-U - more)
    assert d2.brackets["BTC"]["units"] == pytest.approx(-U - more)  # the pair is re-placed for the whole position
    assert d2.memory["calls"]["BTC"]["adds"] == 1 and d2.memory["calls"]["BTC"]["seen"] == 2
    assert "our account added to call 7; the agent adds one entry (1 of your 4)" in d2.reason


def test_adds_stop_at_max_adds_and_none_at_0():
    d = run(sig(), cfg={**WIDE, "max_adds": 1})
    m, pos = placed(d), dict(d.targets)
    for n in (2, 3):
        d = run(sig(seq=n, rev=n, call=call(entries=n)), pos=pos, brackets={"BTC": 7}, memory=m,
                cfg={**WIDE, "max_adds": 1})
        m, pos = placed(d), dict(d.targets)
    assert pos["BTC"] == pytest.approx(-2 * U) and d.memory["calls"]["BTC"]["adds"] == 1
    assert "the agent does not add (it has your 1 add already)" in d.reason
    d = run(sig(), cfg={"max_adds": 0})
    d2 = run(sig(seq=2, rev=2, call=call(entries=2)), pos=dict(d.targets), brackets={"BTC": 7}, memory=placed(d),
             cfg={"max_adds": 0})
    assert d2.targets["BTC"] == pytest.approx(-U) and "the agent does not add (you allow no adds)" in d2.reason


def test_two_adds_at_once_take_one_entry():
    d = run(sig(), cfg=WIDE)
    d2 = run(sig(seq=2, rev=2, call=call(entries=3)), pos=dict(d.targets), brackets={"BTC": 7}, memory=placed(d),
             cfg=WIDE)
    assert d2.targets["BTC"] == pytest.approx(-2 * U) and d2.memory["calls"]["BTC"]["seen"] == 3


def test_a_call_first_seen_with_several_entries_opens_one():
    d = run(sig(call=call(entries=3)), cfg=WIDE)
    assert d.targets["BTC"] == pytest.approx(-U) and d.memory["calls"]["BTC"]["seen"] == 3
    d2 = run(sig(seq=2, rev=2, call=call(entries=4)), pos=dict(d.targets), brackets={"BTC": 7}, memory=placed(d),
             cfg=WIDE)
    assert d2.targets["BTC"] == pytest.approx(-2 * U)


def test_an_add_whose_stop_is_too_far_is_skipped_and_the_position_kept():
    d = run(sig())
    s = sig(seq=2, rev=2, prices={"BTC": 59000.0, "ETH": 2000.0}, call=call(entries=2))  # sl 60,420: 2.4% away now
    d2 = run(s, pos=dict(d.targets), brackets={"BTC": 7}, memory=placed(d))
    assert d2.targets["BTC"] == pytest.approx(-U)
    assert "the agent does not add (its stop loss is more than 1.5% away from the price)" in d2.reason


def test_a_stop_moved_into_profit_is_followed():
    """The new stop is on the winning side of the entry and still on the losing side of the price: the agent keeps the
    position and replaces the pair."""
    d = run(sig())
    held = dict(d.targets)
    s = sig(seq=2, rev=2, prices={"BTC": 59640.0, "ETH": 2000.0}, call=call(tp=59100.0, sl=59850.0))
    d2 = run(s, pos=held, brackets={"BTC": 7}, memory=placed(d))
    assert d2.act and d2.targets == held and "not opened" not in d2.reason
    b = d2.brackets["BTC"]
    assert (b["units"], b["tp"], b["sl"], b["id"]) == (pytest.approx(-U), 59100.0, 59850.0, 7)
    assert b["risk"] == pytest.approx(U * 59640 * 210 / 59640 / 1000 * 100, abs=0.01)  # what is lost at the new stop


def test_a_held_call_whose_stop_the_price_crossed_is_closed():
    d = run(sig())
    s = sig(seq=2, rev=2, prices={"BTC": 59900.0, "ETH": 2000.0}, call=call(tp=59100.0, sl=59850.0))
    d2 = run(s, pos=dict(d.targets), brackets={"BTC": 7}, memory=placed(d))
    assert d2.brackets == {} and d2.targets["BTC"] == 0.0 and "past its stop loss" in d2.reason
    assert d2.memory["done"]["BTC"] == 7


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


def test_lowered_caps_shrink_a_coin_even_by_less_than_the_dead_band():
    d = run(sig())  # BTC -$2,143
    d2 = run(sig(seq=2), pos=dict(d.targets), brackets={"BTC": 7}, memory=placed(d), cfg={"max_position_usd": 2130.0})
    assert usd(d2, "BTC", 60000) == pytest.approx(-2130.0)  # a $13 reduction, under the $20 step, still applied


def test_a_new_risk_per_trade_applies_to_the_next_entry_not_to_what_is_held():
    d = run(sig())
    held = dict(d.targets)
    d2 = run(sig(seq=2), pos=held, brackets={"BTC": 7}, memory=placed(d), cfg={"risk_per_trade": 0.5, **WIDE})
    assert d2.targets == held
    d3 = run(sig(seq=3, rev=2, call=call(entries=2)), pos=held, brackets={"BTC": 7}, memory=placed(d2),
             cfg={"risk_per_trade": 0.5, **WIDE})
    assert d3.targets["BTC"] == pytest.approx(-U - U / 2)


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
    s = sig(prices={"LIT": 2.5}, call=call(coin="LIT", id=4, side="long", confidence=0.6, entry=2.5, tp=2.55,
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
HYPE_CALL = call(coin="HYPE", id=9, confidence=0.5, entry=34.0, tp=33.66, sl=34.24)
LIT_CALL = call(coin="LIT", id=4, side="long", confidence=0.5, entry=2.5, tp=2.55, sl=2.47)


def test_a_coin_not_among_yours_is_not_opened_and_what_is_held_of_it_is_closed():
    s = sig(prices=FOUR, calls=[call(), HYPE_CALL, LIT_CALL])
    d = run(s, cfg={"coins": ["BTC", "ETH"]}, pos={"HYPE": -1.0})
    assert d.targets["HYPE"] == 0.0 and d.targets["LIT"] == 0.0 and set(d.brackets) == {"BTC"}
    assert "HYPE is not among your coins: what you hold of it is closed." in d.reason
    assert "LIT is not among your coins: not followed." in d.reason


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
    assert migrate({"prot": None, "scalp": None}) == {"calls": {}}
    assert migrate(m) == m  # this version's own memory is left as it is
    d = run(sig(seq=2), pos={"BTC": -0.003, "ETH": -0.02}, brackets={}, memory={"prot": prot, "rev": 1})
    assert d.memory["done"] == {"BTC": 7}  # a pair that fired while the update ran is still seen as closed


def test_a_0_10_agent_keeps_its_position_and_closes_a_slow_part():
    """Agent 0.10 followed sizes: the call it holds under its pair is followed on, at the size it has, without an add
    at the update; anything else it held (a slow part of 0.9.0) is closed."""
    pair = {"coin": "BTC", "units": -0.002, "tp": 59400.0, "sl": 60420.0, "id": 7, "score": 12}
    old = {"rev": 1, "set": {"BTC": -0.003, "ETH": -0.02}, "prots": {"BTC": pair}, "checked": 5.0,
           "parts": {"BTC": {"trend": [-0.6, 10], "scalp": [-1.2, 12]}}}
    d = run(sig(seq=2, rev=2, call=call(entries=3)), pos={"BTC": -0.003, "ETH": -0.02}, brackets={"BTC": 7},
            memory=old)
    assert d.act and d.targets["ETH"] == 0.0 and d.targets["BTC"] == pytest.approx(-0.002)
    assert d.brackets["BTC"]["id"] == 7 and d.memory["calls"]["BTC"]["seen"] == 3 and "parts" not in d.memory
    d2 = run(sig(seq=3, rev=3, call=call(entries=4)), pos=dict(d.targets), brackets={"BTC": 7}, memory=placed(d))
    assert d2.targets["BTC"] == pytest.approx(-0.002 - U)  # our next add is the first one it takes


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
