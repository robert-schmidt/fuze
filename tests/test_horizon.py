"""The horizon (0.16.0): 1 follows our short-term calls; above 1 our slow calls: one entry at the market sized on the
call's trailing stop distance, no pair of its own (the emergency stop rests for it), closed when the call ends."""

import json

import pytest

from conftest import payload
from fuze import config
from fuze.agent import Agent
from fuze.follow import GUARD_FRAC, decide
from fuze.protocol import clean
from fuze.sizing import describe, raised

CFG = {**config.DEFAULTS, "horizon": 10}
DAY = 86400.0 * 20000
SLOW = {"coin": "BTC", "id": 1700000000, "side": "short", "confidence": 0.5, "px": 61000.0, "stop": 0.15,
        "opened": 900.0}
ETH = {**SLOW, "coin": "ETH", "id": 1700000500, "side": "long", "px": 1990.0}
ONE = 0.02 * 1000 / 0.15 / 60000  # one slow entry in BTC: 2% of $1,000 over the 15% its stop trails, $133.33


def sig(**kw):
    return clean(payload(ts=DAY + 1000.0, expires=DAY + 1060.0, **kw))


def run(s, pos=None, brackets=None, memory=None, **cfg):
    acct = {"balance": 1000.0, "positions": pos or {}, "brackets": dict(brackets or {}), "absent": []}
    return decide(s, DAY + 1005.0, DAY + 1010.0, acct, {**CFG, **cfg}, {}, memory or {})


def test_above_1_the_agent_follows_the_slow_call_and_not_the_short_term_one():
    d = run(sig(slow=[SLOW]))  # the message also carries the usual short-term Bitcoin call 7
    assert d.targets["BTC"] == pytest.approx(-ONE) and d.targets["ETH"] == 0.0
    assert d.brackets == {} and d.parts["BTC"] == ("trend", 2.0)  # no pair; it loses 2% if the call ends 15% away
    assert d.memory["calls"]["BTC"]["id"] == SLOW["id"] and d.memory["calls"]["BTC"]["slow"]
    one = run(sig(slow=[SLOW]), horizon=1)  # horizon 1: the short-term call under its pair, the slow one unread
    assert one.brackets["BTC"]["id"] == 7 and "slow" not in one.memory["calls"]["BTC"]


def test_a_message_without_slow_calls_says_nothing_of_them():
    d = run(sig(slow=[SLOW]))
    held = {"BTC": d.targets["BTC"]}
    d2 = run(sig(seq=2, rev=2), pos=held, memory=d.memory)  # no `slow` in it: held, nothing new
    assert not d2.act and "no slow calls" in d2.reason
    d3 = run(sig(seq=3, rev=3, slow=[]), pos=held, memory=d2.memory)  # an empty list: the call ended
    assert d3.targets["BTC"] == 0.0 and "BTC" not in d3.memory["calls"] and d3.parts["BTC"][0] == "trend"


def test_the_other_side_turns_the_position_and_repeats_or_levels_never_move_it():
    d = run(sig(slow=[SLOW]))
    held = {"BTC": d.targets["BTC"]}
    same = run(sig(seq=2, rev=2, slow=[SLOW], prices={"BTC": 50000.0, "ETH": 2000.0}), pos=held, memory=d.memory)
    assert same.targets["BTC"] == held["BTC"] and same.brackets == {}  # sized once: the price does not resize it
    turn = run(sig(seq=3, rev=3, slow=[{**SLOW, "id": SLOW["id"] + 9, "side": "long"}]), pos=held, memory=same.memory)
    assert turn.targets["BTC"] == pytest.approx(ONE) and turn.memory["calls"]["BTC"]["side"] == "long"


def test_a_slow_position_gone_from_the_exchange_is_not_opened_again_on_that_call():
    d = run(sig(slow=[SLOW]))
    never = run(sig(seq=2, slow=[SLOW]), memory=d.memory)  # the opening order never filled: tried again
    assert never.targets["BTC"] == pytest.approx(-ONE)
    held = {"BTC": d.targets["BTC"]}
    seen = run(sig(seq=2, slow=[SLOW]), pos=held, memory=d.memory)  # nothing to change, but it was seen held
    assert not seen.act and seen.memory["calls"]["BTC"]["on"]
    gone = run(sig(seq=3, slow=[SLOW]), memory=seen.memory)  # its emergency stop filled
    assert gone.targets["BTC"] == 0.0 and gone.memory["done"]["BTC"] == SLOW["id"]
    assert "not opened again" in gone.reason
    later = run(sig(seq=4, rev=2, slow=[SLOW, ETH]), memory=gone.memory)
    assert later.targets["BTC"] == 0.0 and later.targets["ETH"] > 0  # that call stays closed; the next one opens
    new = run(sig(seq=5, rev=3, slow=[{**SLOW, "id": SLOW["id"] + 1}]), memory=later.memory)
    assert new.targets["BTC"] == pytest.approx(-ONE)


def test_a_slow_call_opens_once_at_least_half_of_it_fits():
    big = {"risk_per_trade": 10.0, "max_x": 0.9}  # an entry is $666.67, the cap $900
    d = run(sig(slow=[SLOW]), **big)
    held = {"BTC": d.targets["BTC"]}
    assert held["BTC"] * 60000 == pytest.approx(-666.67, abs=0.01)
    d2 = run(sig(seq=2, rev=2, slow=[SLOW, ETH]), pos=held, memory=d.memory, **big)  # $233 of room: under half
    assert d2.targets == {**d2.targets, "BTC": held["BTC"], "ETH": 0.0} and "not opened yet" in d2.reason
    d3 = run(sig(seq=3, rev=3, slow=[ETH]), pos=held, memory=d2.memory, **big)  # Bitcoin's ended: the room is there
    assert d3.targets["BTC"] == 0.0 and d3.targets["ETH"] * 2000 == pytest.approx(666.67, abs=0.01)


def test_a_position_from_before_0_16_keeps_its_own_pair_until_it_fills():
    pair = {"coin": "BTC", "units": -0.0089, "tp": 54000.0, "sl": 64200.0, "id": 7, "risk": 6.23, "h": 10}
    old = {"prots": {"BTC": pair}, "rev": 1, "set": {"BTC": -0.0089}, "done": {},
           "calls": {"BTC": {"id": 7, "side": "short", "h": 10, "seen": 1, "adds": 0, "units": -0.0089, "be": False,
                             "stop": None}}}
    d = run(sig(seq=2, rev=2, slow=[{**SLOW, "side": "long"}]), pos={"BTC": -0.0089}, brackets={"BTC": 7}, memory=old)
    assert d.targets["BTC"] == -0.0089 and d.brackets["BTC"] == pair  # held as it was, the slow call not followed
    assert "held until its own take profit or stop loss" in d.reason
    d2 = run(sig(seq=3, rev=3, slow=[{**SLOW, "side": "long"}]), memory={**d.memory, "prots": {"BTC": pair}})
    assert d2.memory["done"]["BTC"] == 7 and d2.targets["BTC"] == pytest.approx(ONE)  # its pair filled: now the slow call


def test_the_setting():
    assert config.validate({})["horizon"] == 1 and config.validate({"horizon": 10.0})["horizon"] == 10
    assert config.validate({"horizon": 5})["horizon"] == 10  # the in-between of agents before 0.16.0
    for bad in (0, 11, 2.5, "5", True):
        with pytest.raises(ValueError, match="horizon"):
            config.validate({"horizon": bad})
    cur = config.validate({})
    assert raised(cur, {**cur, "horizon": 10}, 1000.0) == ["horizon"] and raised({**cur, "horizon": 10}, cur, 1000.0) == []
    words = " ".join(describe({**cur, "horizon": 10}, 1000.0))
    assert "follows our slow calls" in words and f"{GUARD_FRAC:.0%} from the price" in words
    assert "opens $133 of Bitcoin; if the call ends that far from your entry it loses $20.00, 2.00%" in words


def test_the_lowest_confidence_is_not_asked_of_a_slow_call():
    d = run(sig(slow=[SLOW]), confidence_min=0.6)  # it carries 0.50: not measured
    assert d.targets["BTC"] == pytest.approx(-ONE) and "not followed" not in d.reason


def test_the_message():
    assert sig()["slow"] is None and sig(slow=[])["slow"] == []
    assert sig(slow=[SLOW])["slow"] == [{**SLOW, "repeats": 1}]
    assert sig(slow=[SLOW], prices={"BTC": 60000.0, "ETH": 2000.0, "NEW": 5.0})["slow"][0]["coin"] == "BTC"
    assert sig(slow=[{**SLOW, "coin": "NEW"}], prices={"BTC": 60000.0, "NEW": 5.0}, call=None)["slow"] == []
    for bad in ({**SLOW, "stop": 0.0}, {**SLOW, "stop": 0.6}, {**SLOW, "side": "up"}, {**SLOW, "coin": "SOL"},
                {**SLOW, "id": -1}, {k: v for k, v in SLOW.items() if k != "px"}, "BTC"):
        assert sig(slow=[bad]) is None
    assert sig(slow=[SLOW, SLOW]) is None and sig(slow={"BTC": SLOW}) is None  # one per coin, in a list
    assert sig(slow=[SLOW], state="flat", call=None) is None  # flat and offline carry no call


def test_the_simulated_agent_opens_guards_and_closes_with_the_slow_call(signer):
    config.save({**config.DEFAULTS, "horizon": 10, "risk_per_trade": 10.0, "dry_balance": 1000.0})
    t, trades = [1000.0], []

    class Rec:
        def trade(self, coin, side, why, x, px, **kw):
            trades.append((why, kw.get("part")))

        def __getattr__(self, name):
            return lambda *a, **k: None

    a = Agent(home=config.ensure_home(), keys=signer.keys, clock=lambda: t[0], sleep=lambda s: None, reporter=Rec())
    for n, slow in enumerate(([SLOW], [SLOW], []), 1):
        t[0] += 300
        a.handle(json.dumps(signer.envelope(payload(seq=n, rev=n, ts=t[0], expires=t[0] + 60, slow=slow))))
        if slow:
            assert a.acct["positions"]["BTC"] * 60000 == pytest.approx(-666.67, abs=0.5)
            assert a.acct["guards"]["BTC"]["stop"] == pytest.approx(60000 * (1 + GUARD_FRAC), rel=1e-3)
            assert not a.acct.get("brackets")
    assert trades == [("open", "trend"), ("close", "trend")] and not a.acct["positions"].get("BTC")
    assert not a.acct.get("guards")


def test_a_slow_position_is_named_and_reported_as_the_trend_part_even_when_everything_closes():
    d = run(sig(slow=[SLOW]))
    assert "BTC short $133 (slow call 1700000000, 2% of the balance at its trailing stop)" in d.reason
    acct = {"balance": 1000.0, "positions": {"BTC": d.targets["BTC"]}, "brackets": {}, "absent": []}
    out = decide(sig(seq=2, slow=[SLOW]), DAY + 1005.0, DAY + 1010.0, acct, CFG, {"flatten": True}, d.memory)
    assert out.targets["BTC"] == 0.0 and out.parts == {"BTC": ("trend", 2.0)}  # FLATTEN: the report says trend
