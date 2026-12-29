"""The caps bound what the agent opens and adds, never what it holds (0.16.0): a new call or an add takes the room
left beside what is held, and only when at least half of it fits; lowering a cap is what cuts a held position."""

from copy import deepcopy

import pytest

from conftest import call, payload
from fuze import config
from fuze.follow import decide
from fuze.protocol import clean
from fuze.sizing import fit

DAY = 86400.0 * 20000
ONE = 0.01 * 1000 / 0.007 * 1.5  # one entry of the usual call (confidence 0.55, stop 0.7%) on $1,000: $2,142.86
ETH = dict(coin="ETH", id=9, side="long", px=2000.0, tp=2020.0, sl=1986.0)  # the same stop distance, on Ether


def sig(**kw):
    return clean(payload(ts=DAY + 1000.0, expires=DAY + 1060.0, **kw))


def run(s, pos=None, memory=None, entries=None, **cfg):
    m = memory or {}
    acct = {"balance": 1000.0, "positions": pos or {}, "absent": [], "entries": entries or {},
            "brackets": {c: p["id"] for c, p in (m.get("prots") or {}).items()}}
    d = decide(s, DAY + 1005.0, DAY + 1010.0, acct, {**config.DEFAULTS, "risk_per_trade": 1.0, **cfg}, {}, m)
    d.memory["prots"] = {**(d.memory.get("prots") or {}), **d.brackets}  # the pair as the agent would place it
    return d


def usd(d):
    return {c: round(abs(v) * {"BTC": 60000.0, "ETH": 2000.0}.get(c, 0.0), 2) for c, v in d.targets.items() if v}


def test_what_is_held_is_not_cut_for_a_new_call_and_under_half_is_not_opened():
    d = run(sig())
    held = {"BTC": d.targets["BTC"]}
    assert usd(d) == {"BTC": round(ONE, 2)}
    d2 = run(sig(seq=2, rev=2, calls=[call(), ETH]), pos=held, memory=d.memory)  # $857 of room for $2,143: 40%
    assert usd(d2) == {"BTC": round(ONE, 2)} and d2.memory["passed"] == {"ETH": 9}
    assert "The Ether call 9 is not opened: less than half of its entry fits under your caps" in d2.reason
    d3 = run(sig(seq=3, rev=3, calls=[ETH], prices={"BTC": 59400.0, "ETH": 2000.0}), memory=d2.memory)
    assert usd(d3) == {} and "less than half of its entry fit under your caps when it was called" in d3.reason
    roomy = run(sig(seq=2, rev=2, calls=[call(), ETH]), pos=held, memory=d.memory, max_x=3.3)  # $1,157: 54%
    assert usd(roomy) == {"BTC": round(ONE, 2), "ETH": 1157.14}
    assert roomy.brackets["ETH"]["units"] == roomy.targets["ETH"]


def test_two_calls_at_once_share_the_room():
    d = run(sig(calls=[call(), ETH]))  # $4,286 asked, $3,000 allowed: 70% of each
    assert usd(d) == {"BTC": 1500.0, "ETH": 1500.0} and "Scaled down to your exposure cap" in d.reason


def test_an_add_takes_the_room_left_or_is_not_made():
    d = run(sig(), max_x=3.3)
    held, at = {"BTC": d.targets["BTC"]}, {"BTC": 60000.0}
    lost = dict(prices={"BTC": 60120.0, "ETH": 2000.0})  # the short is 20 bps at a loss: an add is allowed
    d2 = run(sig(seq=2, rev=2, call=call(repeats=2), **lost), pos=held, memory=deepcopy(d.memory), entries=at,
             max_x=3.3)  # a copy: decide() changes the memory it is given
    more = abs(d2.targets["BTC"] - held["BTC"]) * 60120
    assert more == pytest.approx(3300 - ONE * 60120 / 60000, abs=0.01) and d2.memory["calls"]["BTC"]["adds"] == 1
    d3 = run(sig(seq=2, rev=2, call=call(repeats=2), **lost), pos=held, memory=d.memory, entries=at)  # 40% fits
    assert d3.targets["BTC"] == held["BTC"] and d3.memory["calls"]["BTC"]["adds"] == 0
    assert d3.memory["calls"]["BTC"]["seen"] == 2 and "the agent does not add (less than half" in d3.reason
    assert "adds one entry" not in d3.reason


def test_lowering_a_cap_cuts_what_is_held():
    d = run(sig())
    held = {"BTC": d.targets["BTC"]}
    d2 = run(sig(seq=2), pos=held, memory=d.memory, max_x=1.0)
    assert usd(d2) == {"BTC": 1000.0} and "Your limits changed" in d2.reason
    d3 = run(sig(seq=3), pos={"BTC": d2.targets["BTC"]}, memory=d2.memory, max_x=3.0)  # raised again: it never grows
    assert not d3.act or usd(d3) == {"BTC": 1000.0}


def test_fit_counts_what_is_held_of_the_same_coin_in_that_coins_caps():
    cfg = {**config.DEFAULTS, "max_position_usd": 1000.0, "max_x": 10.0}
    assert fit({"BTC": 500.0}, cfg, 1000.0, {"BTC": 800.0})[0]["BTC"] == pytest.approx(0.4)
    assert fit({"BTC": 500.0}, cfg, 1000.0, {"ETH": 800.0})[0]["BTC"] == 1.0
    assert fit({"LIT": 3000.0}, {**cfg, "max_position_usd": None}, 1000.0, {"LIT": 4500.0})[0]["LIT"] == \
        pytest.approx(0.0)  # LIT's market allows 5 times the balance, and the margin cap 4.5: nothing more fits
