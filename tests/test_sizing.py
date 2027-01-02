import pytest

from fuze import config
from fuze.follow import entry_units
from fuze.sizing import (STOP_FLOOR, at_stop, conf_factor, describe, entry_usd, example, fit, fmt, horizon_words, raised)

BASE = config.validate({})  # risk per trade 2%, 3 adds, no cap per position, max_x 3, daily loss 10%, horizon 1


def cfg(**kw):
    return config.validate({**BASE, **kw})


def test_the_lower_the_confidence_the_smaller_the_entry():
    want = {0.5: 0.25, 0.51: 0.6, 0.52: 1.2, 0.53: 1.3, 0.54: 1.4, 0.55: 1.5, 0.6: 2.0, 0.9: 2.0, 1.0: 2.0}
    assert {c: round(conf_factor(c), 9) for c in want} == want
    steps = [conf_factor(0.5 + i / 1000) for i in range(501)]
    assert steps == sorted(steps)
    # never more than before 0.25.0 (1 at 0.50, straight to 2 at 0.60): the change raises nobody's risk
    assert all(f <= min(2.0, 1 + i / 100) + 1e-9 for i, f in enumerate(steps))


def test_a_slow_call_is_not_measured_and_risks_the_risk_per_trade():
    assert conf_factor(None) == 1.0
    slow = {"coin": "BTC", "id": 1, "side": "short", "confidence": 0.5, "px": 100.0, "stop": 0.15, "repeats": 1}
    assert entry_units(slow, 100.0, BASE, 1000.0) * 100 == pytest.approx(-133.3333, abs=1e-3)
    short = {**{k: v for k, v in slow.items() if k != "stop"}, "tp": 98.0, "sl": 102.0}
    assert entry_units(short, 100.0, BASE, 1000.0) * 100 == pytest.approx(-250.0)  # an unsure short-term call: a quarter


def test_an_entry_loses_the_risk_per_trade_at_its_stop():
    """size = risk% x balance / stop distance x confidence factor."""
    assert entry_usd(BASE, 1000.0, None, 0.02) == pytest.approx(1000.0)  # 2% of $1,000 lost over a 2% stop
    assert entry_usd(BASE, 1000.0, 0.5, 0.02) == pytest.approx(250.0)
    assert entry_usd(BASE, 1000.0, 0.52, 0.02) == pytest.approx(1200.0)
    assert entry_usd(BASE, 1000.0, 0.6, 0.02) == pytest.approx(2000.0)
    assert entry_usd(BASE, 1000.0, 0.55, 0.02) == pytest.approx(1500.0)
    assert entry_usd(cfg(risk_per_trade=0.5), 2000.0, None, 0.01) == pytest.approx(1000.0)
    for usd, risk in ((1000.0, 2.0), (1500.0, 3.0), (2000.0, 4.0)):
        assert at_stop(usd, 0.02, 1000.0) == risk


def test_a_stop_close_to_the_price_never_makes_a_huge_entry():
    assert entry_usd(BASE, 1000.0, None, 0.001) == entry_usd(BASE, 1000.0, None, STOP_FLOOR) == pytest.approx(4000.0)
    assert entry_usd(BASE, 1000.0, None, 0.0) == pytest.approx(4000.0)


def test_the_entry_is_worked_out_on_the_counted_balance():
    assert entry_usd(cfg(max_balance_usd=500.0), 1000.0, None, 0.02) == pytest.approx(500.0)


def test_at_stop():
    assert at_stop(1500.0, 0.01, 1000.0) == 1.5 and at_stop(-1500.0, 0.01, 1000.0) == 1.5
    assert at_stop(1e9, 0.5, 1000.0) == 100.0 and at_stop(100.0, 0.01, 0.0) == 100.0


def test_worked_example():
    assert example(BASE, 1000.0) == ("With $1,000, a call at confidence 0.52 with its stop loss 2% away opens $1,200 of "
                                      "Bitcoin; if that stop loss fills it loses $24.00, 2.40% of the balance.")
    capped = example(cfg(max_position_usd=500), 1000)
    assert "opens $500 of Bitcoin ($1,200 before your caps)" in capped and "loses $10.00, 1.00%" in capped
    assert "a call at confidence 0.60" in example(cfg(confidence_min=0.6), 1000)  # one the agent would open
    slow = example(cfg(horizon=10, confidence_min=0.6), 1000)  # our slow calls: sized on the trailing stop's distance, 15% here
    assert slow == ("With $1,000, a slow call whose trailing stop follows 15% behind the price "
                    "opens $133 of Bitcoin; if the call ends that far from your entry it loses $20.00, 2.00% of the "
                    "balance.")


def test_describe_in_plain_words():
    text = " ".join(describe(cfg(risk_per_trade=0.5, max_adds=2, max_position_usd=300), 1000))
    assert "Risk per trade: 0.5%." in text and "carries no size" in text
    assert "0.3% at 0.51 (the standard lowest confidence), 0.6% at 0.52, 1% at 0.60 or more, and only 0.125% at 0.50." in text
    assert "2.4% at 0.52" in describe(BASE, 1000)[0] and "0.5% at 0.50" in describe(BASE, 1000)[0] and "4% at 0.60 or more" in describe(BASE, 1000)[0]
    assert "distance from your entry. The signal" in describe(cfg(horizon=10), 1000)[0] and "confidence" not in describe(cfg(horizon=10), 1000)[0]
    assert "up to 2 adds per call" in text and "$300" in text and "3 times" in text
    assert "never adds" in " ".join(describe(cfg(max_adds=0), 1000))
    for gone in ("risk score", "Risk allowed", "share of your balance", "fixed"):
        assert gone not in text
    assert fmt("risk_per_trade", 1.0) == "1% of the balance at the stop loss" and fmt("max_adds", 1) == "up to 1 add per call"


@pytest.mark.parametrize("change,up", [
    ({"risk_per_trade": 3}, ["risk_per_trade"]),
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
    ({"confidence_min": 0.54}, []),  # fewer calls
    ({"horizon": 10}, ["horizon"]),  # our slow calls: held for days, under the emergency stop alone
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
    assert "Markets: BTC, HYPE." in text


MARGIN_NOTE = ("Scaled down so the margin Lighter holds for all positions together stays within 90% of your balance (a "
               "position's margin is its value divided by the highest leverage Lighter allows on its market).")


def margin(usd, f, lev=None):
    """The margin Lighter holds for these positions: each one's value over its market's highest leverage."""
    from fuze.sizing import MAX_LEVERAGE
    lev = {**MAX_LEVERAGE, **(lev or {})}
    return sum(abs(v) * f[c] / lev[c] for c, v in usd.items())


def test_the_table_has_every_coins_highest_leverage_on_lighter():
    """As Lighter's mainnet market list showed it on 25 December 2026 (min_initial_margin_fraction 200, 200, 500,
    2000, 400, 500): the simulation's table, and the fallback for a market the list gives none for."""
    from fuze.protocol import COINS
    from fuze.sizing import MARGIN_USE, MAX_LEVERAGE
    assert MAX_LEVERAGE == {"BTC": 50.0, "ETH": 50.0, "HYPE": 20.0, "LIT": 5.0, "SOL": 25.0, "ZEC": 20.0}
    assert set(MAX_LEVERAGE) == set(COINS) and MARGIN_USE == 0.9


def test_lighters_highest_leverage_caps_a_coin_and_the_margin_scales_all():
    """LIT at 5 times the balance would hold all of it as margin: it is cut to 5 times, then every coin is scaled
    down together until the margin is 90% of the balance."""
    usd = {"LIT": 8000.0, "HYPE": 1000.0, "BTC": 1000.0}
    f, notes = fit(usd, cfg(max_x=25), 1000.0)
    k = 900 / (5000 / 5 + 1000 / 20 + 1000 / 50)  # $1,070 of margin brought to $900
    assert f["LIT"] == pytest.approx(5000 / 8000 * k) and f["HYPE"] == pytest.approx(k) == f["BTC"]
    assert notes == ["Cut LIT to 5 times your balance, the highest leverage Lighter allows on it.", MARGIN_NOTE]
    assert margin(usd, f) == pytest.approx(900)
    f, _ = fit({"HYPE": 30000.0}, cfg(max_x=25, max_balance_usd=1000.0), 5000.0)  # on the counted balance
    assert f["HYPE"] * 30000 == pytest.approx(18000)  # 20 times $1,000, then 90% of its margin


def test_sol_is_held_at_no_more_than_25_times_the_balance():
    from fuze.sizing import MAX_LEVERAGE
    assert MAX_LEVERAGE["SOL"] == 25.0
    f, notes = fit({"SOL": 30000.0}, cfg(max_x=25), 1000.0)  # cut to $25,000, whose margin is $1,000: then to $900
    assert f["SOL"] == pytest.approx(25000 / 30000 * 0.9)
    assert notes == ["Cut SOL to 25 times your balance, the highest leverage Lighter allows on it.", MARGIN_NOTE]


def test_the_margin_of_all_positions_together_stays_within_90_percent_of_the_balance():
    f, notes = fit({"LIT": 4000.0, "BTC": 2000.0}, cfg(max_x=25), 1000.0)  # $800 + $40 of margin: room left
    assert f == {"LIT": 1.0, "BTC": 1.0} and notes == []
    f, notes = fit({"LIT": 4500.0, "BTC": 5000.0}, cfg(max_x=25), 1000.0)  # $900 + $100: scaled by 0.9
    assert f == {"LIT": pytest.approx(0.9), "BTC": pytest.approx(0.9)} and notes == [MARGIN_NOTE]
    f, _ = fit({"LIT": 4500.0}, cfg(max_x=25, max_balance_usd=500.0), 5000.0)  # on the counted balance: $450
    assert f["LIT"] * 4500 == pytest.approx(2250)


def test_positions_held_count_in_the_margin_first():
    f, notes = fit({"BTC": 10000.0}, cfg(max_x=25), 1000.0, taken={"LIT": 4000.0})  # $800 held, $100 left
    assert f["BTC"] == pytest.approx(0.5) and notes == [MARGIN_NOTE]
    f, _ = fit({"BTC": 10000.0}, cfg(max_x=25), 1000.0, taken={"LIT": 4500.0})  # what is held takes it all
    assert f["BTC"] == 0.0


def test_the_leverage_the_exchange_gives_wins_over_the_table():
    """On Lighter the venue reads each market's highest leverage from the market list; the table fills the rest."""
    f, notes = fit({"BTC": 10000.0}, cfg(max_x=25), 1000.0, lev={"BTC": 10})  # $1,000 of margin at 10 times
    assert f["BTC"] == pytest.approx(0.9) and notes == [MARGIN_NOTE]
    f, notes = fit({"BTC": 10000.0}, cfg(max_x=25), 1000.0, lev={"BTC": 20})
    assert f["BTC"] == 1.0 and notes == []
    f, _ = fit({"BTC": 10000.0, "LIT": 4500.0}, cfg(max_x=25), 1000.0, lev={"BTC": 50, "LIT": 0})  # 0: table
    assert f["LIT"] == pytest.approx(900 / 1100)


def test_the_cap_per_position_and_the_exposure_cap_with_what_is_held():
    f, notes = fit({"BTC": 2000.0, "ETH": 500.0}, cfg(max_position_usd=1000), 1000.0)
    assert f == {"BTC": 0.5, "ETH": 1.0} and notes == ["Cut to your cap of $1,000 per position."]
    f, notes = fit({"BTC": 2000.0, "ETH": 2000.0}, BASE, 1000.0, taken={"HYPE": 1000.0})  # $2,000 left of 3 x $1,000
    assert f["BTC"] == pytest.approx(0.5) and f["ETH"] == pytest.approx(0.5)
    assert notes == ["Scaled down to your exposure cap of 3 times the balance."]
    f, _ = fit({"BTC": 1000.0}, BASE, 1000.0, taken={"HYPE": 5000.0})  # what is held takes it all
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


def test_a_lower_confidence_raises_risk_and_a_higher_one_does_not():
    cur = cfg(confidence_min=0.54)
    assert raised(cur, cfg(confidence_min=0.53), 1000.0) == ["confidence_min"] == raised(cur, BASE, 1000.0)
    assert raised(cur, cfg(confidence_min=0.55), 1000.0) == raised(cur, cur, 1000.0) == []
    from fuze.sizing import confidence_words
    assert confidence_words(cfg(confidence_min=0.5)) == (
        "Lowest confidence: 0.50. The agent opens our calls whatever their confidence.")
    assert confidence_words(BASE).startswith("Lowest confidence: 0.51.")
    assert confidence_words(cur).startswith("Lowest confidence: 0.54.") and confidence_words(cur) in describe(cur, 1000.0)
    assert fmt("confidence_min", 0.5) == "0.50" and "slow calls are not measured" in confidence_words(cfg(
        confidence_min=0.54, horizon=10))


def test_the_example_names_a_market_the_user_follows():
    cfg = {**config.DEFAULTS, "coins": ["commodity"]}
    assert "opens $1,000 of such a market ($1,200 before your caps)" in example(cfg, 1000.0)
    assert "of Ether" in example({**cfg, "coins": ["ETH", "commodity"]}, 1000.0)
    assert "of Bitcoin" in example(dict(config.DEFAULTS), 1000.0)
    slow = {**cfg, "horizon": 10}  # our slow calls are on the six coins only
    assert "nothing is opened" in example(slow, 1000.0) and "nothing is opened" in horizon_words(slow)
