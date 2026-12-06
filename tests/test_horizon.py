"""The horizon (0.10.0): 1 the scalper, our trade as we hold it; above 1 a wider pair of its own, a smaller size, held
until one end fills. One position per coin; the signal's trend part is not followed."""

import json

import pytest

from conftest import payload
from fake_lighter import FakeLighter
from fuze import config
from fuze.agent import Agent
from fuze.follow import decide, score_at, widen
from fuze.lighter_venue import LighterVenue
from fuze.protocol import clean
from fuze.sizing import raised
from fuze.venue import Venue

CFG = {"size_mode": "percent", "percent": 10.0, "fixed_usd": 100.0, "max_position_usd": None, "max_x": 3.0,
       "max_balance_usd": None, "daily_loss_frac": 0.1, "stale_flat_min": None, "risk_allowed": 60,
       "coins": ["BTC", "ETH", "HYPE", "LIT", "XMR"], "activity_min": 0, "activity_max": 100, "horizon": 10}
DAY = 86400.0 * 20000
# the usual signal: Bitcoin short 1.8 times our balance, of which a -1.2 short-term trade (score 12) under a take
# profit 1% and a stop loss 0.7% from the price; Ether a trend part only
SCALP = {"coin": "BTC", "x": -1.2, "tp": 59400.0, "sl": 60420.0, "id": 7}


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
    assert [round(score_at({"score": 12}, h)) for h in (1, 5, 10)] == [12, 25, 60]
    assert score_at({"score": 30}, 10) == 100  # capped


def test_horizon_10_opens_at_half_the_size_under_a_pair_ten_times_as_far():
    d = run(sig())
    b = d.brackets["BTC"]
    assert b["units"] == pytest.approx(-1.2 * 0.1 * 1000 * 0.5 / 60000, rel=0.01) and b["h"] == 10
    assert b["tp"] == pytest.approx(60000 * (1 - 0.10)) and b["sl"] == pytest.approx(60000 * (1 + 0.07))
    assert b["score"] == 60  # 12 x 10 x 0.5
    assert d.targets["BTC"] == pytest.approx(b["units"]) and d.targets["ETH"] == 0.0  # the trend part: not followed


def test_horizon_1_is_our_trade_with_our_levels():
    d = run(sig(), horizon=1)
    assert d.brackets["BTC"] == {"coin": "BTC", "units": pytest.approx(-0.002), "tp": 59400.0, "sl": 60420.0, "id": 7,
                                 "score": 12}


def test_a_wide_position_is_held_when_our_trade_closes_and_a_new_one_is_not_followed():
    d = run(sig())
    held = {"BTC": d.targets["BTC"]}
    gone = sig(seq=2, rev=2, targets={"BTC": {"x": 0.0, "px": 59000.0}, "ETH": {"x": -0.4, "px": 2000.0}}, scalp=None)
    d2 = run(gone, pos=held, brackets={"BTC": 7}, memory=placed(d))
    assert d2.targets["BTC"] == held["BTC"] and d2.brackets["BTC"] == d.brackets["BTC"]  # the same pair: nothing replaced
    new = sig(seq=3, rev=3, targets={"BTC": {"x": 0.9, "px": 59000.0}, "ETH": {"x": 0.0, "px": 2000.0}},
              scalp={"coin": "BTC", "x": 0.9, "tp": 59600.0, "sl": 58500.0, "id": 8})
    d3 = run(new, pos=held, brackets={"BTC": 7}, memory=placed(d2))
    assert d3.targets["BTC"] == held["BTC"] and d3.brackets["BTC"]["id"] == 7
    assert "held until its own take profit or stop loss; trade 8 is not followed" in d3.reason


def test_when_its_own_pair_fills_it_is_flat_and_the_next_trade_opens():
    d = run(sig())
    gone = sig(seq=2, rev=2, scalp=None, targets={"BTC": {"x": 0.0, "px": 54000.0}})
    d2 = run(gone, pos={}, brackets={}, memory=placed(d))  # the take profit filled: nothing held, no pair shown
    assert d2.memory["done"]["BTC"] == 7 and d2.targets["BTC"] == 0.0 and d2.brackets == {}
    new = sig(seq=3, rev=3, targets={"BTC": {"x": 0.9, "px": 54000.0}},
              scalp={"coin": "BTC", "x": 0.9, "tp": 54600.0, "sl": 53500.0, "id": 8})
    d3 = run(new, memory=placed(d2))
    assert d3.brackets["BTC"]["id"] == 8 and d3.targets["BTC"] > 0


def test_the_score_at_the_horizon_meets_risk_allowed():
    d = run(sig(), risk_allowed=59)
    assert d.brackets == {} and d.targets["BTC"] == 0.0
    assert "scores 60 at your horizon of 10, above your risk allowed of 59" in d.reason


def test_a_position_keeps_the_horizon_it_opened_at():
    d = run(sig(), horizon=1)  # opened as a scalper
    held = {"BTC": d.targets["BTC"]}
    d2 = run(sig(seq=2, rev=2), pos=held, brackets={"BTC": 7}, memory=placed(d))  # now horizon 10
    assert d2.brackets["BTC"]["tp"] == 59400.0 and "h" not in d2.brackets["BTC"] and d2.targets["BTC"] == held["BTC"]
    gone = sig(seq=3, rev=3, scalp=None, targets={"BTC": {"x": 0.0, "px": 60000.0}})
    assert run(gone, pos=held, brackets={"BTC": 7}, memory=placed(d2)).targets["BTC"] == 0.0  # closes with ours
    w = run(sig(), horizon=10)  # opened slow, then the setting goes back to 1: still held under its own pair
    held = {"BTC": w.targets["BTC"]}
    assert run(gone, pos=held, brackets={"BTC": 7}, memory=placed(w), horizon=1).targets["BTC"] == held["BTC"]


def test_a_wide_position_counts_against_the_exposure_cap():
    d = run(sig(), percent=100.0)  # -0.6 times the balance on Bitcoin, held wide
    eth = {"coin": "ETH", "x": 6.0, "tp": 2040.0, "sl": 1980.0, "id": 9, "score": 0}
    s = sig(seq=2, rev=2, targets={"BTC": {"x": 0.0, "px": 60000.0}, "ETH": {"x": 6.0, "px": 2000.0}}, scalps=[eth])
    d2 = run(s, pos={"BTC": d.targets["BTC"]}, brackets={"BTC": 7}, memory=placed(d), percent=100.0)
    btc, ethv = abs(d2.targets["BTC"]) * 60000, abs(d2.targets["ETH"]) * 2000
    assert btc == pytest.approx(600, rel=0.01) and btc + ethv == pytest.approx(3000, rel=0.01)  # max_x 3 on $1,000


def test_leaving_the_coins_or_flat_closes_a_wide_position():
    d = run(sig())
    held = {"BTC": d.targets["BTC"]}
    assert run(sig(seq=2, rev=2), pos=held, brackets={"BTC": 7}, memory=placed(d), coins=["ETH"]).targets["BTC"] == 0.0
    flat = sig(seq=2, rev=2, state="flat", targets={}, scalp=None)
    assert run(flat, pos=held, brackets={"BTC": 7}, memory=placed(d)).targets["BTC"] == 0.0


def test_the_setting():
    assert config.validate({})["horizon"] == 1 and config.validate({"horizon": 5.0})["horizon"] == 5
    for bad in (0, 11, 2.5, "5", True):
        with pytest.raises(ValueError, match="horizon"):
            config.validate({"horizon": bad})
    cur = config.validate({})
    assert raised(cur, {**cur, "horizon": 10}, 1000.0) == []  # risk_allowed bounds the trade's score at any horizon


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
    assert fake.pos[1] == pytest.approx(-0.001) and a.memory["prots"]["BTC"]["h"] == 10 and not fake.pos.get(0)
    n = len(fake.sent)
    t[0] += 6
    send(seq=2, rev=2, scalp=None, targets={"BTC": {"x": 0.0, "px": 60000.0}})  # our trade closed: the agent holds
    assert len(fake.sent) == n and fake.pos[1] == pytest.approx(-0.001)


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
