import pytest

from fuze import config
from fuze.sizing import (STOP_FLOOR, at_stop, conf_factor, describe, entry_usd, example, fit, fmt, raised)

BASE = config.validate({})  # risk per trade 1%, 4 adds, no cap per position, max_x 3, daily loss 10%, horizon 1


def cfg(**kw):
    return config.validate({**BASE, **kw})


def test_the_confidence_factor_runs_from_1_at_050_to_2_at_060_and_above():
    assert conf_factor(0.5) == 1.0 and conf_factor(0.55) == pytest.approx(1.5) and conf_factor(0.6) == 2.0
    assert conf_factor(0.9) == 2.0 and conf_factor(1.0) == 2.0


def test_an_entry_loses_the_risk_per_trade_at_its_stop():
    """size = risk% x balance / stop distance x confidence factor x horizon size factor."""
    assert entry_usd(BASE, 1000.0, 0.5, 0.01) == pytest.approx(1000.0)  # 1% of $1,000 lost over a 1% stop
    assert entry_usd(BASE, 1000.0, 0.6, 0.01) == pytest.approx(2000.0)
    assert entry_usd(BASE, 1000.0, 0.55, 0.02) == pytest.approx(750.0)
    assert entry_usd(cfg(risk_per_trade=0.5), 2000.0, 0.5, 0.01) == pytest.approx(1000.0)
    assert entry_usd(BASE, 1000.0, 0.5, 0.01, 0.5) == pytest.approx(500.0)  # the horizon's size factor
    for usd, stop in ((1000.0, 0.01), (750.0, 0.02)):
        assert at_stop(usd, stop, 1000.0) in (1.0, 1.5)


def test_a_stop_close_to_the_price_never_makes_a_huge_entry():
    assert entry_usd(BASE, 1000.0, 0.5, 0.001) == entry_usd(BASE, 1000.0, 0.5, STOP_FLOOR) == pytest.approx(2000.0)
    assert entry_usd(BASE, 1000.0, 0.5, 0.0) == pytest.approx(2000.0)


def test_the_entry_is_worked_out_on_the_counted_balance():
    assert entry_usd(cfg(max_balance_usd=500.0), 1000.0, 0.5, 0.01) == pytest.approx(500.0)


def test_at_stop():
    assert at_stop(1500.0, 0.01, 1000.0) == 1.5 and at_stop(-1500.0, 0.01, 1000.0) == 1.5
    assert at_stop(1e9, 0.5, 1000.0) == 100.0 and at_stop(100.0, 0.01, 0.0) == 100.0


def test_worked_example():
    assert example(BASE, 1000.0) == ("With $1,000, a call at confidence 0.55 with its stop loss 1% away opens $1,500 of "
                                      "Bitcoin; if that stop loss fills it loses $15.00, 1.50% of the balance.")
    capped = example(cfg(max_position_usd=1000), 1000)
    assert "opens $1,000 of Bitcoin ($1,500 before your caps)" in capped and "loses $10.00, 1.00%" in capped
    wide = example(cfg(horizon=10), 1000)
    assert "opens $752 of Bitcoin, under your own stop loss 10.0% away" in wide and "7.52% of the balance" in wide


def test_describe_in_plain_words():
    text = " ".join(describe(cfg(risk_per_trade=0.5, max_adds=2, max_position_usd=300), 1000))
    assert "Risk per trade: 0.5%." in text and "twice that, 1%" in text and "carries no size" in text
    assert "up to 2 adds per call" in text and "$300" in text and "3 times" in text
    assert "never adds" in " ".join(describe(cfg(max_adds=0), 1000))
    for gone in ("risk score", "Risk allowed", "share of your balance", "fixed"):
        assert gone not in text
    assert fmt("risk_per_trade", 1.0) == "1% of the balance at the stop loss" and fmt("max_adds", 1) == "up to 1 add per call"


@pytest.mark.parametrize("change,up", [
    ({"risk_per_trade": 2}, ["risk_per_trade"]),
    ({"risk_per_trade": 0.5}, []),
    ({"max_adds": 5}, ["max_adds"]),
    ({"max_adds": 0}, []),
    ({"max_x": 4}, ["max_x"]),
    ({"max_x": 2}, []),
    ({"daily_loss_frac": 0.2}, ["daily_loss_frac"]),
    ({"daily_loss_frac": 0.05}, []),
    ({"max_position_usd": 500}, []),  # adding a cap per position lowers risk
    ({"stale_flat_min": 30}, []),
    ({"coins": ["BTC", "ETH"]}, []),  # fewer coins
    ({"activity_min": 30, "activity_max": 80}, []),  # a narrower range of activity: the agent opens less often
    ({"horizon": 5}, ["horizon"]),  # a wider stop at a size that shrinks less: more lost at a full stop
])
def test_what_raises_risk(change, up):
    assert raised(BASE, cfg(**change), 1000.0) == up


def test_a_lower_horizon_is_not_a_raise():
    assert raised(cfg(horizon=10), cfg(horizon=1), 1000.0) == []


def test_removing_or_raising_a_cap_raises_risk():
    cur = cfg(max_position_usd=500, stale_flat_min=30)
    assert raised(cur, cfg(max_position_usd=None, stale_flat_min=30), 1000) == ["max_position_usd"]
    assert raised(cur, cfg(max_position_usd=600, stale_flat_min=30), 1000) == ["max_position_usd"]
    assert raised(cur, cfg(max_position_usd=400, stale_flat_min=None), 1000) == ["stale_flat_min"]


def test_adding_a_coin_raises_risk_and_removing_one_does_not():
    two = cfg(coins=["ETH", "BTC"])
    assert two["coins"] == ["BTC", "ETH"]
    assert raised(two, cfg(coins=["BTC", "ETH", "LIT"]), 1000.0) == ["coins"]
    assert raised(two, cfg(coins=["LIT"]), 1000.0) == ["coins"]  # a swap adds one
    assert raised(two, cfg(coins=["BTC"], risk_per_trade=0.5), 1000.0) == []


def test_describe_says_the_coins():
    text = " ".join(describe(cfg(coins=["BTC", "HYPE"]), 1000))
    assert "Coins: BTC, HYPE." in text


def test_lighters_highest_leverage_caps_a_coin():
    f, notes = fit({"LIT": 8000.0, "HYPE": 1000.0, "BTC": 1000.0}, cfg(max_x=25), 1000.0)
    assert f["LIT"] == pytest.approx(5000 / 8000) and f["HYPE"] == 1.0 and f["BTC"] == 1.0
    assert notes == ["Cut LIT to 5 times your balance, the highest leverage Lighter allows on it."]
    f, _ = fit({"HYPE": 30000.0}, cfg(max_x=25, max_balance_usd=1000.0), 5000.0)  # on the counted balance
    assert f["HYPE"] == pytest.approx(20000 / 30000)


def test_xmr_is_held_at_no_more_than_10_times_the_balance():
    from fuze.sizing import MAX_LEVERAGE
    assert MAX_LEVERAGE["XMR"] == 10.0
    f, notes = fit({"XMR": 12000.0, "BTC": 1000.0}, cfg(max_x=25), 1000.0)
    assert f["XMR"] == pytest.approx(10000 / 12000) and f["BTC"] == 1.0
    assert notes == ["Cut XMR to 10 times your balance, the highest leverage Lighter allows on it."]


def test_the_cap_per_position_and_the_exposure_cap_with_what_is_held_wide():
    f, notes = fit({"BTC": 2000.0, "ETH": 500.0}, cfg(max_position_usd=1000), 1000.0)
    assert f == {"BTC": 0.5, "ETH": 1.0} and notes == ["Cut to your cap of $1,000 per position."]
    f, notes = fit({"BTC": 2000.0, "ETH": 2000.0}, BASE, 1000.0, taken=1000.0)  # $2,000 left of 3 x $1,000
    assert f["BTC"] == pytest.approx(0.5) and f["ETH"] == pytest.approx(0.5)
    assert notes == ["Scaled down to your exposure cap of 3 times the balance."]
    f, _ = fit({"BTC": 1000.0}, BASE, 1000.0, taken=5000.0)  # the wide ones take it all
    assert f["BTC"] == 0.0


def test_widening_the_activity_range_raises_risk_and_narrowing_does_not():
    cur = cfg(activity_min=30, activity_max=80)
    assert raised(cur, cfg(activity_min=29, activity_max=80), 1000.0) == ["activity_min"]  # quieter hours too
    assert raised(cur, cfg(activity_min=30, activity_max=81), 1000.0) == ["activity_max"]  # busier hours too
    assert raised(cur, cfg(activity_min=0, activity_max=100), 1000.0) == ["activity_min", "activity_max"]
    assert raised(cur, cfg(activity_min=40, activity_max=70), 1000.0) == []
    from fuze.sizing import activity_words
    assert activity_words(cfg()) == "Activity allowed: any (0 to 100). The agent opens at any hour, busy or quiet."
    assert activity_words(cur).startswith("Activity allowed: 30 to 80.") and activity_words(cur) in describe(cur, 1000.0)
