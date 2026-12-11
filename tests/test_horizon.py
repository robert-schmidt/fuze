"""The horizon (0.10.0): 1 the scalper, our call as we hold it; above 1 a wider pair of its own, a smaller size, held
until one end fills, whatever our account does (no adds, no turn, no close). One position per coin."""

import json

import pytest

from conftest import call, payload
from fake_lighter import FakeLighter
from fuze import config
from fuze.agent import Agent
from fuze.follow import decide, widen
from fuze.lighter_venue import LighterVenue
from fuze.protocol import clean
from fuze.sizing import raised
from fuze.venue import Venue

CFG = {"risk_per_trade": 1.0, "max_adds": 4, "max_position_usd": None, "max_x": 3.0, "max_balance_usd": None,
       "daily_loss_frac": 0.1, "stale_flat_min": None, "coins": ["BTC", "ETH", "HYPE", "LIT", "SOL"],
       "activity_min": 0, "activity_max": 100, "horizon": 10, "add_at_loss": True, "add_from_bps": 50.0,
       "trail": True}
DAY = 86400.0 * 20000
# the usual call: a Bitcoin short at confidence 0.55 under a take profit 1% and a stop loss 0.7% from the price
ONE = 0.01 * 1000 / 0.007 * 1.5 / 60000  # one entry at horizon 1, in BTC


def sig(**kw):
    return clean(payload(ts=DAY + 1000.0, expires=DAY + 1060.0, **kw))


def run(s, pos=None, brackets=None, memory=None, **cfg):
    acct = {"balance": 1000.0, "positions": pos or {}, "brackets": dict(brackets or {}), "absent": []}
    return decide(s, DAY + 1005.0, DAY + 1010.0, acct, {**CFG, **cfg}, {}, memory or {})


def placed(d):
    return {**d.memory, "prots": {**(d.memory.get("prots") or {}), **d.brackets}}


def test_widen_runs_from_ours_to_ten_times_at_half_the_size():
    assert widen(1) == (1.0, 1.0)
    m, f = widen(10)
    assert m == pytest.approx(10.0) and f == pytest.approx(0.5, abs=0.002)
    m, f = widen(5)
    assert m == pytest.approx(2.78, abs=0.01) and f == pytest.approx(0.736, abs=0.002)


def test_horizon_10_opens_at_half_the_size_under_a_pair_ten_times_as_far():
    d = run(sig())
    b = d.brackets["BTC"]
    assert b["units"] == pytest.approx(-ONE * widen(10)[1]) and b["h"] == 10
    assert b["tp"] == pytest.approx(60000 * (1 - 0.10)) and b["sl"] == pytest.approx(60000 * (1 + 0.07))
    assert b["risk"] == pytest.approx(1.5 * 10 * widen(10)[1], abs=0.01)  # a full stop: about 5 times horizon 1
    assert d.targets["BTC"] == pytest.approx(b["units"]) and d.targets["ETH"] == 0.0


def test_horizon_1_is_our_call_with_our_levels():
    d = run(sig(), horizon=1)
    assert d.brackets["BTC"] == {"coin": "BTC", "units": pytest.approx(-ONE), "tp": 59400.0, "sl": 60420.0, "id": 7,
                                 "risk": 1.5}


def test_a_wide_position_is_held_when_our_call_closes_and_a_new_one_is_not_followed():
    d = run(sig())
    held = {"BTC": d.targets["BTC"]}
    gone = sig(seq=2, rev=2, prices={"BTC": 59000.0, "ETH": 2000.0}, call=None)
    d2 = run(gone, pos=held, brackets={"BTC": 7}, memory=placed(d))
    assert d2.targets["BTC"] == held["BTC"] and d2.brackets["BTC"] == d.brackets["BTC"]  # the same pair: nothing replaced
    new = sig(seq=3, rev=3, prices={"BTC": 59000.0, "ETH": 2000.0},
              call=call(id=8, side="long", px=59000.0, tp=59600.0, sl=58500.0))
    d3 = run(new, pos=held, brackets={"BTC": 7}, memory=placed(d2))
    assert d3.targets["BTC"] == held["BTC"] and d3.brackets["BTC"]["id"] == 7
    assert "held until its own take profit or stop loss; call 8 is not followed" in d3.reason


def test_a_wide_position_does_not_add_with_our_account():
    d = run(sig())
    held = {"BTC": d.targets["BTC"]}
    d2 = run(sig(seq=2, rev=2, call=call(repeats=2)), pos=held, brackets={"BTC": 7}, memory=placed(d))
    assert d2.targets["BTC"] == held["BTC"] and d2.brackets["BTC"] == d.brackets["BTC"]


FOLLOW2 = {"horizon": 5, "max_x": 1.0, "coins": ["BTC", "ETH"], "scalp_wait": 0.3}  # with risk per trade 1%
K877 = call(id=877, confidence=0.53, px=43678.0, tp=43116.0, sl=43934.0)


def test_a_wide_position_cut_by_the_caps_stays_at_what_its_pair_covers():
    """follow2, 6 December 2026: call 877 opened at 1.91 times the balance before the caps, cut to 1 by max_x 1. At the
    next revision (our account added) agents 0.11.0 to 0.13.0 took it to the size before the caps, 1.92 times, past
    its pair: the pair's stop loss closed 1.02 times of it, a market order the rest."""
    d = run(sig(call=K877, prices={"BTC": 43817.0, "ETH": 2000.0}), **FOLLOW2)  # bounced past 43,809: opened
    b = d.brackets["BTC"]
    assert d.targets["BTC"] * 43817 == pytest.approx(-1000.0) and b["units"] == d.targets["BTC"]
    # 2.78 times ours from our entry 43,678 (since 0.13.2; 0.11 to 0.13.1 widened from the price it opened at, 44,142.56,
    # so the 0.3% wait left the stop at 0.74% instead of the full width)
    assert b["sl"] == pytest.approx(43678 + widen(5)[0] * 256, abs=0.01) and b["h"] == 5
    held = {"BTC": d.targets["BTC"]}
    added = sig(seq=2, rev=2, call={**K877, "repeats": 2}, prices={"BTC": 43962.0, "ETH": 2000.0})
    d2 = run(added, pos=held, brackets={"BTC": 877}, memory=placed(d), **FOLLOW2)
    assert d2.targets["BTC"] == held["BTC"] and d2.brackets["BTC"] == b
    assert d2.memory["calls"]["BTC"]["units"] == held["BTC"]


def test_the_simulated_agent_closes_a_capped_wide_position_whole_at_its_own_stop(signer):
    config.save({**config.DEFAULTS, **FOLLOW2, "dry_balance": 1000.0})
    t, trades = [1000.0], []

    class Rec:
        def trade(self, coin, side, why, x, px, **kw):
            trades.append(why)

        def __getattr__(self, name):
            return lambda *a, **k: None

    a = Agent(home=config.ensure_home(), keys=signer.keys, clock=lambda: t[0], sleep=lambda s: None, reporter=Rec())
    for px, rev, n in ((43817.0, 1, 1), (43962.0, 2, 2), (44400.0, 2, 2)):  # opened, our account adds, its stop (44,390)
        t[0] += 300
        a.handle(json.dumps(signer.envelope(payload(seq=int(t[0]), rev=rev, ts=t[0], expires=t[0] + 60,
                                                    prices={"BTC": px, "ETH": 2000.0}, call={**K877, "repeats": n}))))
    assert trades == ["open", "sl"] and not a.acct["positions"].get("BTC")


def test_when_its_own_pair_fills_it_is_flat_and_the_next_call_opens():
    d = run(sig())
    gone = sig(seq=2, rev=2, call=None, prices={"BTC": 54000.0})
    d2 = run(gone, pos={}, brackets={}, memory=placed(d))  # the take profit filled: nothing held, no pair shown
    assert d2.memory["done"]["BTC"] == 7 and d2.targets["BTC"] == 0.0 and d2.brackets == {}
    new = sig(seq=3, rev=3, prices={"BTC": 54000.0},
              call=call(id=8, side="long", px=54000.0, tp=54600.0, sl=53500.0))
    d3 = run(new, memory=placed(d2))
    assert d3.brackets["BTC"]["id"] == 8 and d3.targets["BTC"] > 0


def test_a_position_keeps_the_horizon_it_opened_at():
    d = run(sig(), horizon=1)  # opened as a scalper
    held = {"BTC": d.targets["BTC"]}
    d2 = run(sig(seq=2, rev=2), pos=held, brackets={"BTC": 7}, memory=placed(d))  # now horizon 10
    assert d2.brackets["BTC"]["tp"] == 59400.0 and "h" not in d2.brackets["BTC"] and d2.targets["BTC"] == held["BTC"]
    gone = sig(seq=3, rev=3, call=None)
    assert run(gone, pos=held, brackets={"BTC": 7}, memory=placed(d2)).targets["BTC"] == 0.0  # closes with ours
    w = run(sig(), horizon=10)  # opened slow, then the setting goes back to 1: still held under its own pair
    held = {"BTC": w.targets["BTC"]}
    assert run(gone, pos=held, brackets={"BTC": 7}, memory=placed(w), horizon=1).targets["BTC"] == held["BTC"]


def test_a_wide_position_counts_against_the_exposure_cap():
    d = run(sig(call=call(confidence=0.6, sl=60300.0)))  # $2,000 of Bitcoin short, held wide
    eth = call(coin="ETH", id=9, side="long", confidence=0.6, px=2000.0, tp=2040.0, sl=1990.0)  # $4,000 of Ether
    s = sig(seq=2, rev=2, calls=[eth])
    d2 = run(s, pos={"BTC": d.targets["BTC"]}, brackets={"BTC": 7}, memory=placed(d), horizon=1)
    btc, ethv = abs(d2.targets["BTC"]) * 60000, abs(d2.targets["ETH"]) * 2000
    assert btc == pytest.approx(4000 * widen(10)[1], rel=0.001)  # the held wide position as it is
    assert btc + ethv == pytest.approx(3000, rel=0.01)  # max_x 3 on $1,000


def test_leaving_the_coins_or_flat_closes_a_wide_position():
    d = run(sig())
    held = {"BTC": d.targets["BTC"]}
    assert run(sig(seq=2, rev=2), pos=held, brackets={"BTC": 7}, memory=placed(d), coins=["ETH"]).targets["BTC"] == 0.0
    flat = sig(seq=2, rev=2, state="flat", calls=[])
    assert run(flat, pos=held, brackets={"BTC": 7}, memory=placed(d)).targets["BTC"] == 0.0


def test_the_setting():
    assert config.validate({})["horizon"] == 1 and config.validate({"horizon": 5.0})["horizon"] == 5
    for bad in (0, 11, 2.5, "5", True):
        with pytest.raises(ValueError, match="horizon"):
            config.validate({"horizon": bad})
    cur = config.validate({})
    assert raised(cur, {**cur, "horizon": 10}, 1000.0) == ["horizon"]  # a full stop loss costs about 5 times as much
    assert raised({**cur, "horizon": 10}, cur, 1000.0) == []


def test_the_agent_on_lighter_rests_the_wide_pair_and_keeps_it(signer):
    fake, t = FakeLighter(), [1010.0]
    clock = lambda: t[0]  # noqa: E731
    home = config.ensure_home()
    ex = LighterVenue(fake, home / "lighter-testnet.json", clock, net="testnet", index=77)
    ex.slip = Venue.slip
    cfg = config.validate({"mode": "testnet", "testnet_account": 77, "horizon": 10})
    a = Agent(cfg, home=home, keys=signer.keys, clock=clock, exchange=ex, sleep=lambda s: None)

    def send(**kw):
        a.handle(json.dumps(signer.envelope(payload(ts=t[0] - 5, expires=t[0] + 55, **kw))))

    send()
    pair = [o for o in fake.sent if o[0] == "tp_sl"]
    assert len(pair) == 1 and pair[0][4] == 540000 and pair[0][6] == 642000  # $54,000 and $64,200 at one decimal
    assert fake.pos[1] == pytest.approx(-0.01789) and a.memory["prots"]["BTC"]["h"] == 10 and not fake.pos.get(0)
    n = len(fake.sent)
    t[0] += 6
    send(seq=2, rev=2, call=None)  # our call closed: the agent holds
    assert len(fake.sent) == n and fake.pos[1] == pytest.approx(-0.01789)


def test_a_changed_horizon_is_reported_again(fuze_home):
    """The Fellowship shows the horizon: a change reaches the running agent's next step and its hello."""
    class Rec:
        def __init__(self):
            self.hellos = []

        def hello(self, cfg):
            self.hellos.append(cfg.get("horizon"))

        def __getattr__(self, name):
            return lambda *a, **k: None

    config.save(dict(config.DEFAULTS))
    rec = Rec()
    a = Agent(home=config.ensure_home(), keys={}, clock=lambda: 1010.0, reporter=rec)
    a.tick()
    config.save({**config.load(), "horizon": 7})
    a.tick()
    assert rec.hellos == [1, 7]


def test_a_wide_position_from_0_10_reports_its_risk_at_its_own_stop():
    """A position an agent 0.10 opened wide carries no risk figure: it is worked out from its own pair (0.11.1)."""
    old = {"prots": {"BTC": {"coin": "BTC", "units": -0.0814, "tp": 54000.0, "sl": 64200.0, "id": 7, "score": 60,
                             "h": 10}}, "rev": 1, "set": {"BTC": -0.0814}}
    d = run(sig(seq=2, rev=2), pos={"BTC": -0.0814}, brackets={"BTC": 7}, memory=old)
    # 0.0814 BTC with its stop 4,200 above 60,000, on $1,000: 34.19% of the balance
    assert d.memory["calls"]["BTC"]["risk"] == pytest.approx(34.19, abs=0.01) and "34.19% of the balance" in d.reason
    assert d.brackets["BTC"]["tp"] == 54000.0 and d.targets["BTC"] == -0.0814  # its own pair, held as it was


def test_a_wide_pair_is_measured_from_our_entry_and_risks_the_same_after_a_bounce():
    """Owner 2026-12-06 ("fix it"): the wider pair is m times our distances from our entry, not from the price the
    agent opens at, so a position opened after a wait keeps its full width; it is sized on its own stop, so it risks
    the same share of the balance wherever it opens."""
    at, later = run(sig()), run(sig(prices={"BTC": 60200.0, "ETH": 2000.0}))  # opened at our entry; after a bounce up
    for d in (at, later):
        b = d.brackets["BTC"]
        assert b["tp"] == pytest.approx(60000 * (1 - 0.10)) and b["sl"] == pytest.approx(60000 * (1 + 0.07))
    assert later.brackets["BTC"]["risk"] == pytest.approx(at.brackets["BTC"]["risk"], rel=1e-9)
    assert abs(later.targets["BTC"]) > abs(at.targets["BTC"])  # closer to its stop, so a larger size for the same risk
