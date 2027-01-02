import asyncio
import json
import sys

import pytest
from mcp import Client, StdioServerParameters
from mcp.server.mcpserver.exceptions import ToolError

from fuze import config

TOOLS = {"status", "signal", "trades", "setup_check", "docs", "pause", "flatten", "lower_limits", "ui"}


def test_mcp_server_over_stdio(fuze_home):
    config.save(dict(config.DEFAULTS))
    params = StdioServerParameters(command=sys.executable, args=["-m", "fuze", "mcp"],
                                   env={"FUZE_HOME": str(fuze_home)})

    async def go():
        async with Client(params) as c:
            tools = {t.name: t for t in (await c.list_tools()).tools}
            assert set(tools) == TOOLS
            for name in ("pause", "flatten", "lower_limits"):
                assert "only reduce risk" in tools[name].description
            st = await c.call_tool("status", {})
            assert not st.is_error and "fuze run" in st.content[0].text
            assert not (await c.call_tool("pause", {})).is_error
            raised = await c.call_tool("lower_limits", {"max_x": 5.0})
            assert raised.is_error and "can only lower" in raised.content[0].text
            assert (await c.call_tool("lower_limits", {"risk_per_trade": 0.0})).is_error  # below the allowed range
            assert (await c.call_tool("trades", {"n": 0})).is_error
            assert (await c.call_tool("docs", {"topic": "../../etc/passwd"})).is_error
            ok = await c.call_tool("lower_limits", {"max_x": 2.0, "risk_per_trade": 0.5})
            assert not ok.is_error

    asyncio.run(go())
    assert (fuze_home / "PAUSE").exists() and not (fuze_home / "FLATTEN").exists()
    cfg = config.load()
    assert cfg["max_x"] == 2.0 and cfg["risk_per_trade"] == 0.5 and cfg["daily_loss_frac"] == 0.1


def test_no_tool_can_undo_or_raise():
    from fuze.mcp_server import build

    names = {t.name for t in asyncio.run(build().list_tools())}
    assert names == TOOLS
    assert not names & {"resume", "unflatten", "raise_limits", "set_server", "set_mode", "run"}


def call(name, **args):
    from fuze.mcp_server import build

    res = asyncio.run(build().call_tool(name, args))
    return json.loads(res.content[0].text)


def test_status_shows_sizing_in_plain_words(fuze_home):
    config.save(dict(config.DEFAULTS))
    st = call("status")
    text = " ".join(st["sizing"])
    assert "Risk per trade: 2%." in text and "opens $1,200 of Bitcoin" in text
    assert (st["risk_per_trade"], st["max_adds"], st["horizon"]) == (2.0, 3, 1)


def test_lower_limits_lowers_risk_per_trade_adds_and_caps_only(fuze_home):
    config.save(dict(config.DEFAULTS))
    with pytest.raises(ToolError, match="can only lower"):
        call("lower_limits", risk_per_trade=3.0)
    assert call("lower_limits", risk_per_trade=0.5)["risk_per_trade"] == 0.5
    with pytest.raises(ToolError, match="can only lower"):
        call("lower_limits", max_adds=5)
    assert call("lower_limits", max_adds=0)["max_adds"] == 0
    with pytest.raises(ToolError, match="can only lower"):
        call("lower_limits", max_adds=1)
    assert call("lower_limits", max_position_usd=300.0)["max_position_usd"] == 300.0  # adding a cap is allowed
    with pytest.raises(ToolError, match="can only lower"):
        call("lower_limits", max_position_usd=400.0)
    assert call("lower_limits", max_position_usd=200.0)["max_position_usd"] == 200.0
    with pytest.raises(ToolError, match="can only lower"):
        call("lower_limits", daily_loss_frac=0.2)
    assert call("lower_limits", daily_loss_frac=0.05)["daily_loss_frac"] == 0.05
    with pytest.raises(ToolError, match="number"):
        call("lower_limits", max_position_usd=float("nan"))
    cfg = config.load()
    assert (cfg["risk_per_trade"], cfg["max_adds"], cfg["max_position_usd"]) == (0.5, 0, 200.0)


def test_lower_limits_makes_the_add_rule_stricter_only(fuze_home):
    config.save({**config.DEFAULTS, "add_from_bps": 50.0})  # saved with 0.14.x's standard
    assert call("lower_limits", add_at_loss=False, add_from_bps=80.0)["add_at_loss"] is False
    for raise_ in ({"add_at_loss": True}, {"add_from_bps": 60.0}, {"trail": False}):
        with pytest.raises(ToolError, match="--add-at-loss on|--add-from-bps 60|--trail off"):
            call("lower_limits", **raise_)
    assert call("lower_limits", trail=True)["trail"] is True
    cfg = config.load()
    assert (cfg["add_at_loss"], cfg["add_from_bps"], cfg["trail"]) == (False, 80.0, True)


@pytest.mark.parametrize("old", ["percent", "fixed_usd", "risk_allowed", "size_mode"])
def test_the_retired_sizing_arguments_are_refused(fuze_home, old):
    config.save(dict(config.DEFAULTS))
    with pytest.raises(ToolError, match=f"does not take {old}"):
        call("lower_limits", **{old: 5.0})
    assert config.load() == config.validate(dict(config.DEFAULTS))


def test_no_tool_switches_the_mode_the_horizon_or_removes_a_cap():
    from fuze.mcp_server import build

    tools = {t.name: t for t in asyncio.run(build().list_tools())}
    props = set(tools["lower_limits"].input_schema["properties"])
    assert props == {"risk_per_trade", "max_adds", "max_position_usd", "max_x", "daily_loss_frac", "max_balance_usd",
                     "markets", "coins", "activity_min", "activity_max", "confidence_min", "add_at_loss", "add_from_bps", "trail"}
    assert not any(k in t.input_schema.get("properties", {}) for t in tools.values() for k in ("size_mode", "horizon"))


# --- unknown arguments, and a server pointed at a folder with no agent ----------------------------------------------

@pytest.mark.parametrize("tool,args", [("lower_limits", {"max_x": 0.5, "horizon": 1}),
                                       ("status", {"verbose": True}), ("pause", {"now": 1})])
def test_unknown_arguments_are_refused_and_change_nothing(fuze_home, tool, args):
    config.save(dict(config.DEFAULTS))
    with pytest.raises(ToolError, match="does not take") as e:
        call(tool, **args)
    assert "Nothing was changed" in str(e.value)
    assert config.load()["max_x"] == 3.0 and not (fuze_home / "PAUSE").exists()


@pytest.mark.parametrize("name", ["mode", "api_key", "key", "private_key", "secret", "server", "seed_phrase"])
def test_mode_or_key_arguments_get_the_terminal_answer_and_are_never_echoed(fuze_home, name, caplog):
    config.save(dict(config.DEFAULTS))
    value = "5e" * 40
    with pytest.raises(ToolError) as e:
        call("lower_limits", max_x=0.4, **{name: value})
    text = str(e.value)
    assert "in a terminal" in text and "never be pasted into a chat" in text and value not in text
    assert value not in caplog.text and config.load()["max_x"] == 3.0
    assert not any(value in p.read_text(errors="ignore") for p in fuze_home.rglob("*") if p.is_file())


def test_switches_without_an_agent_in_the_folder_are_errors(fuze_home):
    """An MCP client that passes no FUZE_HOME looks in another folder: success there would reach nobody."""
    for tool, args in (("pause", {}), ("flatten", {}), ("lower_limits", {"max_x": 1.0})):
        with pytest.raises(ToolError, match="No FUZE agent is set up in") as e:
            call(tool, **args)
        assert str(fuze_home) in str(e.value) and "fuze mcp-config" in str(e.value)
    assert not fuze_home.exists()  # nothing written, not even the folder
    st = call("status")
    assert st["agent_found"] is False and "fuze mcp-config" in st["problem"]
    from fuze.mcp_server import build
    res = asyncio.run(build().call_tool("setup_check", {}))
    first = json.loads(res.content[0].text)
    first = first[0] if isinstance(first, list) else first
    assert first["ok"] is False and "No FUZE agent is set up" in first["detail"]


def test_status_shows_our_calls_what_the_agent_aims_for_and_what_is_held_in_dollars(fuze_home):
    config.save(dict(config.DEFAULTS))
    btc = {"coin": "BTC", "id": 3, "side": "short", "confidence": 0.55, "repeats": 1, "px": 58000.0, "tp": 57400.0,
           "sl": 58500.0, "opened": 0.5}
    config.write_json(fuze_home / "status.json", {
        "t": 0, "account": {"balance": 1000.0, "positions": {}, "brackets": {}}, "min_change_usd": 20.0,
        "wanted": {"BTC": -17 / 58000, "ETH": 0.0},
        "signal": {"v": 5, "rev": 5, "state": "live", "source": "paper", "why": "", "prices": {"BTC": 58000.0,
                   "ETH": 1600.0}, "activity": {"BTC": 40}, "calls": [btc]}})
    st = call("status")
    btc_row = next(r for r in st["positions_usd"] if r["coin"] == "BTC")
    assert btc_row["asked_usd"] == -17.0 and btc_row["held_usd"] == 0.0 and btc_row["under_min_change"]
    words = " ".join(st["positions_in_words"])
    assert "the agent aims for short $17, you hold none" in words and "under $20" in words and "stays unfollowed" in words
    assert st["calls"] == [btc] and st["activity"] == {"BTC": 40} and st["calls_followed"] == "our short-term calls"
    config.save({**config.DEFAULTS, "horizon": 10})  # slow: the agent follows our slow calls instead
    st = call("status")
    assert st["calls"] == [] and "this message carries none" in st["calls_followed"]
    slow = {"coin": "BTC", "id": 1700000000, "side": "long", "confidence": 0.5, "px": 61000.0, "stop": 0.15,
            "repeats": 1, "opened": 0.5}
    status = config.read_json(fuze_home / "status.json")
    status["signal"]["slow"] = [slow]
    config.write_json(fuze_home / "status.json", status)
    st = call("status")
    assert st["calls"] == [slow] and st["calls_followed"] == "our slow calls"


def test_a_refused_raise_names_the_command_to_type(fuze_home):
    """A newcomer's AI tool said "run fuze --help" because the refusal gave no flag (new-user test, 2026-11-25)."""
    config.save(dict(config.DEFAULTS))
    for asked, command in (({"max_x": 5.0}, "`fuze limits --max-x 5`"),
                           ({"risk_per_trade": 3.0}, "`fuze limits --risk-per-trade 3`"),
                           ({"max_adds": 6}, "`fuze limits --max-adds 6`"),
                           ({"daily_loss_frac": 0.2}, "`fuze limits --daily-loss 20`")):
        with pytest.raises(ToolError) as e:
            call("lower_limits", **asked)
        assert command in str(e.value) and "RAISE" in str(e.value)
    from fuze.mcp_server import DOCS
    assert "ui tool" in DOCS["status"] and "Testnet trades" not in DOCS["status"]


def test_setup_check_does_not_call_a_missing_config_valid(fuze_home):
    from fuze import checks
    rows = {r["check"]: r for r in checks.setup_report()}
    assert not rows["config.json is valid"]["ok"] and "fuze init" in rows["config.json is valid"]["detail"]
    config.save(dict(config.DEFAULTS))
    assert {r["check"]: r for r in checks.setup_report()}["config.json is valid"]["ok"]


def test_lower_limits_can_remove_coins_only(fuze_home):
    config.save(dict(config.DEFAULTS))
    assert call("lower_limits", coins=["eth", "BTC"])["coins"] == ["BTC", "ETH"]
    with pytest.raises(ToolError, match="can only lower") as e:
        call("lower_limits", coins=["BTC", "ETH", "LIT"])
    assert "`fuze limits --markets BTC,ETH,LIT`" in str(e.value)
    with pytest.raises(ToolError, match="at least one"):
        call("lower_limits", coins=[])
    assert config.load()["coins"] == ["BTC", "ETH"]
    st = call("status")
    assert st["coins"] == ["BTC", "ETH"] and any("Markets: BTC, ETH." in line for line in st["sizing"])


def test_lower_limits_narrows_the_activity_range_and_never_widens_it(fuze_home):
    config.save(dict(config.DEFAULTS))
    assert call("lower_limits", activity_min=30)["activity_min"] == 30
    assert call("lower_limits", activity_max=80, activity_min=35)["activity_max"] == 80
    for wider in ({"activity_min": 34}, {"activity_max": 81}):
        with pytest.raises(ToolError, match="can only lower limits") as e:
            call("lower_limits", **wider)
        assert "fuze limits --activity-" in str(e.value) and "RAISE" in str(e.value)
    with pytest.raises(ToolError, match="activity_min must not be above activity_max"):
        call("lower_limits", activity_min=90)
    cfg = config.load()
    assert (cfg["activity_min"], cfg["activity_max"]) == (35, 80)
    st = call("status")
    assert (st["activity_min"], st["activity_max"]) == (35, 80)
    assert any(line.startswith("Activity allowed: 35 to 80.") for line in st["sizing"])


def test_lower_limits_raises_the_lowest_confidence_and_never_lowers_it(fuze_home):
    config.save(dict(config.DEFAULTS))
    assert call("lower_limits", confidence_min=0.54)["confidence_min"] == 0.54
    with pytest.raises(ToolError, match="can only lower limits") as e:
        call("lower_limits", confidence_min=0.52)
    assert "`fuze limits --confidence-min 0.52`" in str(e.value) and "--confirm RAISE" in str(e.value)
    for bad in (0.545, 1.2, 54.0):
        with pytest.raises(ToolError, match="confidence_min must"):
            call("lower_limits", confidence_min=bad)
    assert config.load()["confidence_min"] == 0.54
    st = call("status")
    assert st["confidence_min"] == 0.54 and any(x.startswith("Lowest confidence: 0.54.") for x in st["sizing"])


def test_trades_reads_past_the_zero_bytes_a_hard_stop_left(fuze_home):
    from fuze.mcp_server import build

    fuze_home.mkdir(exist_ok=True)
    (fuze_home / "trades.jsonl").write_text('{"coin": "BTC", "px": 1}\n\0\0\0{"coin": "ETH", "px": 2}\n{"coin": "B\n')
    res = asyncio.run(build().call_tool("trades", {}))
    assert [json.loads(x.text)["coin"] for x in res.content] == ["BTC", "ETH"]
