import stat

import pytest

from fuze import config


def test_defaults_and_private_files(fuze_home):
    cfg = config.save(dict(config.DEFAULTS))
    assert cfg == config.load() and cfg["mode"] == "simulation"
    assert cfg["risk_per_trade"] == 2.0 and cfg["max_adds"] == 3 and cfg["max_position_usd"] is None
    assert not {"size_mode", "percent", "fixed_usd", "risk_allowed"} & set(cfg)
    assert stat.S_IMODE(fuze_home.stat().st_mode) == 0o700
    assert stat.S_IMODE((fuze_home / "config.json").stat().st_mode) == 0o600
    assert not list(fuze_home.glob(".tmp-*"))


@pytest.mark.parametrize("url", ["http://fuze.trade", "ftp://fuze.trade", "https://user:pw@fuze.trade",
                                 "https://fuze.trade/x", "https://fuze.trade?a=1", "https://", 5,
                                 "http://localhost.evil.com"])
def test_bad_servers(url):
    with pytest.raises(ValueError):
        config.validate({"server": url})


@pytest.mark.parametrize("url", ["https://fuze.trade/", "http://localhost:8080", "http://127.0.0.1:9"])
def test_good_servers(url):
    assert config.validate({"server": url})["server"] == url.rstrip("/")


@pytest.mark.parametrize("bad", [{"mode": "live"}, {"mode": "paper"}, {"mode": None},
                                 {"scale": True}, {"scale": "0.1"}, {"max_x": 26},
                                 {"max_x": 0.05}, {"daily_loss_frac": 0.6}, {"daily_loss_frac": 0.001},
                                 {"stale_flat_min": 0}, {"dry_balance": "1000"}, {"surprise": 1},
                                 {"risk_per_trade": 0.05}, {"risk_per_trade": 10.5}, {"risk_per_trade": True},
                                 {"risk_per_trade": "1"}, {"risk_per_trade": None}, {"risk_per_trade": float("nan")},
                                 {"max_adds": -1}, {"max_adds": 11}, {"max_adds": 1.5}, {"max_adds": True},
                                 {"max_adds": "2"}, {"max_adds": None},
                                 {"max_position_usd": 5}, {"max_position_usd": 2e6},
                                 {"max_position_usd": float("inf")}, {"max_position_usd": "500"},
                                 {"testnet_account": -1}, {"testnet_account": "12"}, {"testnet_account": 1.5},
                                 {"mainnet_account": True}, {"testnet_key_index": 3}, {"mainnet_key_index": 255},
                                 {"mainnet_key_index": None}])
def test_bad_values(bad):
    with pytest.raises(ValueError):
        config.validate(bad)


def test_mode_message_is_clear():
    with pytest.raises(ValueError, match="simulation.*testnet.*mainnet"):
        config.validate({"mode": "real"})


@pytest.mark.parametrize("mode", ["simulation", "testnet", "mainnet"])
def test_three_modes(mode):
    assert config.validate({"mode": mode})["mode"] == mode


def test_old_dry_mode_is_simulation(fuze_home):
    config.ensure_home()
    (fuze_home / "config.json").write_text('{"mode": "dry"}')
    assert config.load()["mode"] == "simulation"


def test_invalid_file_refused(fuze_home):
    config.ensure_home()
    (fuze_home / "config.json").write_text('{"max_x": 100}')
    with pytest.raises(ValueError):
        config.load()


@pytest.mark.parametrize("old,risk", [
    ({"percent": 10.0}, 1.0), ({"size_mode": "percent", "percent": 100.0}, 10.0), ({"percent": 5}, 0.5),
    ({"percent": 1.0}, 0.1), ({"size_mode": "fixed", "fixed_usd": 100.0}, 1.0),
    ({"size_mode": "fixed", "fixed_usd": 100.0, "percent": 90.0}, 1.0),  # fixed mode: the share was not in use
    ({"scale": 0.1}, 1.0), ({"scale": 0.25}, 2.5), ({"scale": 1}, 10.0), ({"scale": 0.5, "percent": 5}, 0.5),
    ({"risk_allowed": 60}, 1.0), ({"size_mode": "percent"}, 1.0),
])
def test_an_older_sizing_becomes_risk_per_trade(old, risk):
    """0.10.x and before: a share of the balance followed our position, whose entries risked about a tenth of it at
    our stop; a fixed amount, or no sizing, takes 1%, the standard before 0.22.0. The retired fields are gone after a load."""
    cfg = config.validate(old)
    assert cfg["risk_per_trade"] == risk
    assert not {"size_mode", "percent", "fixed_usd", "risk_allowed", "scale"} & set(cfg)


def test_an_update_never_raises_a_saved_risk(fuze_home):
    """The standard became 2% in 0.22.0: a new setup gets it, a saved config keeps its own, or the old 1% if it names
    none."""
    config.ensure_home()
    for saved, risk in (({"risk_per_trade": 1.0}, 1.0), ({"risk_per_trade": 0.3}, 0.3), ({"max_x": 2.0}, 1.0),
                        ({"size_mode": "fixed", "fixed_usd": 100.0}, 1.0), ({"percent": 5}, 0.5)):
        config.write_json(fuze_home / "config.json", saved)
        assert config.load()["risk_per_trade"] == risk
        assert config.save(config.load())["risk_per_trade"] == risk == config.load()["risk_per_trade"]
    (fuze_home / "config.json").unlink()
    assert config.load()["risk_per_trade"] == 2.0


def test_a_new_value_wins_over_an_old_one():
    assert config.validate({"percent": 100.0, "risk_per_trade": 0.5})["risk_per_trade"] == 0.5


def test_old_config_file_still_loads(fuze_home):
    config.ensure_home()
    (fuze_home / "config.json").write_text('{"mode": "dry", "scale": 0.25, "max_x": 2.0, "daily_loss_frac": 0.1}')
    cfg = config.load()
    assert cfg["risk_per_trade"] == 2.5 and cfg["max_x"] == 2.0 and "scale" not in cfg
    config.save(cfg)
    text = (fuze_home / "config.json").read_text()
    assert "scale" not in text and "percent" not in text and '"risk_per_trade": 2.5' in text


def test_a_0_10_config_file_loads_with_its_sizing_carried_over(fuze_home):
    config.ensure_home()
    old = {**{k: v for k, v in config.DEFAULTS.items() if k not in ("risk_per_trade", "max_adds")},
           "size_mode": "percent", "percent": 100.0, "fixed_usd": 100.0, "risk_allowed": 60, "horizon": 10}
    config.write_json(fuze_home / "config.json", old)
    cfg = config.load()
    assert cfg["risk_per_trade"] == 10.0 and cfg["max_adds"] == 3 and cfg["horizon"] == 10


def test_risk_per_trade_and_max_adds():
    assert config.validate({"risk_per_trade": 0.1})["risk_per_trade"] == 0.1
    assert config.validate({"risk_per_trade": 10})["risk_per_trade"] == 10.0
    assert config.validate({"max_adds": 0})["max_adds"] == 0 and config.validate({"max_adds": 10.0})["max_adds"] == 10
    assert type(config.validate({"max_adds": 3.0})["max_adds"]) is int
    with pytest.raises(ValueError, match="max_adds must be a whole number from 0 to 10"):
        config.validate({"max_adds": 11})
    assert {"risk_per_trade", "max_adds"} <= set(config.LIMITS)
    assert not {"size_mode", "percent", "fixed_usd", "risk_allowed"} & set(config.LIMITS)


def test_the_add_rule_and_the_moving_stop_default_to_our_accounts_rules():
    from fuze.sizing import raised
    cfg = config.validate({})
    assert (cfg["add_at_loss"], cfg["add_from_bps"], cfg["trail"], cfg["max_adds"]) == (True, 1000.0, True, 3)  # 0.15.0: never in profit
    assert config.validate({"add_from_bps": 0})["add_from_bps"] == 0.0
    for bad in ({"add_from_bps": -1}, {"add_from_bps": 1001}, {"add_at_loss": "yes"}, {"trail": 1}):
        with pytest.raises(ValueError):
            config.validate(bad)
    assert {"add_at_loss", "add_from_bps", "trail"} <= set(config.LIMITS)
    assert config.validate({"max_adds": 4})["max_adds"] == 4  # a config saved with the old standard keeps 4
    safer = {**cfg, "add_at_loss": False}
    assert raised(cfg, safer, 1000.0) == [] and raised(safer, cfg, 1000.0) == ["add_at_loss"]
    assert raised(cfg, {**cfg, "add_from_bps": 80.0}, 1000.0) == ["add_from_bps"]  # adds in profit: a raise
    assert config.validate({"add_from_bps": 50.0})["add_from_bps"] == 50.0  # a config saved with the old standard keeps it
    score = {**cfg, "add_by_confidence": True}  # off unless turned on; each rule adds where the other does not
    assert cfg["add_by_confidence"] is False and "add_by_confidence" in config.LIMITS
    assert raised(cfg, score, 1000.0) == raised(score, cfg, 1000.0) == ["add_by_confidence"]
    assert raised(cfg, {**cfg, "trail": False}, 1000.0) == ["trail"] and raised({**cfg, "trail": False}, cfg, 1000.0) == []


def test_current_balance(fuze_home):
    cfg = config.validate({})
    assert config.current_balance(cfg) == 1000.0
    config.write_json(config.ensure_home() / "status.json", {"account": {"balance": 1234.5}})
    assert config.current_balance(cfg) == 1234.5
    (fuze_home / "status.json").write_text("not json")
    assert config.current_balance(cfg) == 1000.0


def test_coins_defaults_and_rules(fuze_home):
    config.ensure_home()
    (fuze_home / "config.json").write_text('{"mode": "simulation", "percent": 5.0}')  # a 0.5.0 config without them
    cfg = config.load()  # never chose its coins: the four 0.6.x followed for it, not a fifth by surprise
    assert cfg["risk_per_trade"] == 0.5 and cfg["coins"] == ["BTC", "ETH", "HYPE", "LIT"]
    assert config.save(cfg)["coins"] == ["BTC", "ETH", "HYPE", "LIT"] and config.load()["coins"] == cfg["coins"]
    (fuze_home / "config.json").unlink()
    assert config.load()["coins"] == ["BTC", "ETH", "HYPE", "LIT", "SOL", "ZEC"]  # a brand-new config: all six
    assert config.validate({"coins": ["LIT", "BTC", "LIT"]})["coins"] == ["BTC", "LIT"]  # fixed order, no repeats
    for bad, why in (({"coins": []}, "at least one"), ({"coins": ["DOGE"]}, "among BTC"), ({"coins": "BTC"}, "list"),
                     ({"coins": ["btc"]}, "among BTC")):
        with pytest.raises(ValueError, match=why):
            config.validate(bad)
    from fuze.protocol import COINS
    assert tuple(config.DEFAULTS["coins"]) == COINS and "coins" in config.LIMITS


def test_a_stored_four_coin_config_keeps_four_and_a_fresh_one_has_six(fuze_home):
    """0.6.x wrote the coins it followed into config.json (every save writes them): such a user chose four and keeps
    four on 0.7.0, also through a later save. A new config follows all six."""
    config.ensure_home()
    four = ["BTC", "ETH", "HYPE", "LIT"]
    config.write_json(fuze_home / "config.json", {**config.DEFAULTS, "coins": four})
    assert config.load()["coins"] == four
    assert config.save({**config.load(), "max_x": 2.0})["coins"] == four and config.load()["coins"] == four
    (fuze_home / "config.json").unlink()
    assert config.load()["coins"] == ["BTC", "ETH", "HYPE", "LIT", "SOL", "ZEC"]
    assert config.validate({"coins": ["ZEC", "SOL"]})["coins"] == ["SOL", "ZEC"]
    with pytest.raises(ValueError, match="among BTC"):
        config.validate({"coins": ["XMR"]})  # FUZE no longer calls Monero


def test_a_saved_five_coin_config_never_gets_zcash_by_an_update(fuze_home):
    """0.19.0 also calls Zcash. A settings file saved before keeps exactly its five coins, after a load and after a later
    save of something else; following Zcash is a raise the user confirms. Only a brand-new setup follows all six."""
    config.ensure_home()
    five = ["BTC", "ETH", "HYPE", "LIT", "SOL"]
    config.write_json(fuze_home / "config.json", {**config.DEFAULTS, "coins": five})
    assert config.load()["coins"] == five
    assert config.save({**config.load(), "max_x": 2.0})["coins"] == five
    assert config.load()["coins"] == five == config.read_json(fuze_home / "config.json")["coins"]
    (fuze_home / "config.json").unlink()
    assert config.load()["coins"] == [*five, "ZEC"]


def test_a_saved_config_with_monero_reads_solana_in_its_place(fuze_home):
    """0.13.0: FUZE calls Solana instead of Monero. A saved list with XMR gets SOL in its place, never twice (no raise:
    one coin for the other); a list without XMR is left as it is; the file itself changes at the next save."""
    config.ensure_home()
    for saved, read in ((["BTC", "ETH", "HYPE", "LIT", "XMR"], ["BTC", "ETH", "HYPE", "LIT", "SOL"]), (["XMR"], ["SOL"]),
                        (["BTC", "XMR", "SOL"], ["BTC", "SOL"]), (["ETH", "XMR"], ["ETH", "SOL"]),
                        (["BTC", "ETH"], ["BTC", "ETH"])):
        config.write_json(fuze_home / "config.json", {**config.DEFAULTS, "coins": saved})
        assert config.load()["coins"] == read
        assert config.read_json(fuze_home / "config.json")["coins"] == saved  # read, not written
    config.save(config.load())
    assert config.read_json(fuze_home / "config.json")["coins"] == ["BTC", "ETH"]
    config.write_json(fuze_home / "config.json", {**config.DEFAULTS, "coins": ["XMR"]})
    assert config.save(config.load())["coins"] == ["SOL"] and config.read_json(fuze_home / "config.json")["coins"] == ["SOL"]


def test_the_activity_range_is_two_whole_numbers_from_0_to_100_lowest_first():
    cfg = config.validate({})
    assert (cfg["activity_min"], cfg["activity_max"]) == (0, 100)  # the standard: the agent opens at any activity
    assert {"activity_min", "activity_max"} <= set(config.LIMITS)  # a change reaches the running agent
    ok = config.validate({"activity_min": 30.0, "activity_max": 80})
    assert (ok["activity_min"], ok["activity_max"]) == (30, 80) and type(ok["activity_min"]) is int
    assert config.validate({"activity_min": 50, "activity_max": 50})["activity_min"] == 50
    for bad in ({"activity_min": -1}, {"activity_max": 101}, {"activity_min": 30.5}, {"activity_min": True},
                {"activity_max": "80"}, {"activity_min": None}):
        with pytest.raises(ValueError, match="whole number from 0 to 100"):
            config.validate(bad)
    with pytest.raises(ValueError, match="activity_min must not be above activity_max"):
        config.validate({"activity_min": 60, "activity_max": 40})


def test_the_lowest_confidence_is_from_050_to_1_with_two_decimals_and_an_old_config_keeps_every_call(fuze_home):
    assert config.validate({})["confidence_min"] == 0.51 and "confidence_min" in config.LIMITS
    config.ensure_home()
    old = {k: v for k, v in config.DEFAULTS.items() if k != "confidence_min"}  # saved by agent 0.22.0
    config.write_json(fuze_home / "config.json", old)
    assert config.load()["confidence_min"] == 0.5  # an agent set up before the setting existed opens every call, as it did
    assert config.save(config.load())["confidence_min"] == config.load()["confidence_min"] == 0.5  # also once saved again
    for ok in (0.5, 0.52, 0.54, 0.57, 0.58, 0.6, 1):
        assert config.save({**config.DEFAULTS, "confidence_min": ok}) == config.load() and config.load()["confidence_min"] == ok
    for bad in (0.49, 1.01, 54, 0, float("nan"), "0.54", True, None):
        with pytest.raises(ValueError, match="confidence_min must be"):
            config.validate({"confidence_min": bad})
    with pytest.raises(ValueError, match="at most two decimals"):
        config.validate({"confidence_min": 0.545})
