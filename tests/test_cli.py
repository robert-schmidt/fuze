import io
import time

import pytest

from fuze import cli, config


class Tty(io.StringIO):
    def isatty(self):
        return True


def answers(monkeypatch, *replies):
    """A terminal on stdin; input() returns these replies in order and fails if asked more."""
    it = iter(replies)
    monkeypatch.setattr("sys.stdin", Tty())
    monkeypatch.setattr("builtins.input", lambda _: next(it))


def test_run_refuses_other_modes(capsys):
    assert cli.main(["run", "--mode", "mainnet"]) == 2  # the mode is a setting, changed only with `fuze mode`
    assert "fuze mode mainnet" in capsys.readouterr().out


def test_flags_and_init(fuze_home, monkeypatch):
    assert cli.main(["init"]) == 0
    cli.main(["pause"])
    cli.main(["flatten"])
    assert (fuze_home / "PAUSE").exists() and (fuze_home / "FLATTEN").exists()
    answers(monkeypatch, "RESUME", "UNFLATTEN")
    assert cli.main(["resume"]) == 0 and cli.main(["unflatten"]) == 0
    assert not (fuze_home / "PAUSE").exists() and not (fuze_home / "FLATTEN").exists()


def test_resume_and_unflatten_need_a_terminal_and_the_typed_word(fuze_home, monkeypatch, capsys):
    cli.main(["init"])
    cli.main(["pause"])
    cli.main(["flatten"])
    monkeypatch.setattr("sys.stdin", io.StringIO("RESUME\nUNFLATTEN\n"))  # piped, not a terminal
    assert cli.main(["resume"]) == 2 and cli.main(["unflatten"]) == 2
    assert "not a terminal" in capsys.readouterr().out
    assert (fuze_home / "PAUSE").exists() and (fuze_home / "FLATTEN").exists()
    answers(monkeypatch, "yes", "yes")
    assert cli.main(["resume"]) == 1 and cli.main(["unflatten"]) == 1
    assert (fuze_home / "PAUSE").exists() and (fuze_home / "FLATTEN").exists()


def test_raise_prompt_lists_what_raises_the_risk(fuze_home, monkeypatch, capsys):
    cli.main(["init", "--risk-per-trade", "0.5"])
    answers(monkeypatch, "RAISE")
    assert cli.main(["limits", "--risk-per-trade", "2", "--max-adds", "2"]) == 0  # fewer adds: not a raise
    out = capsys.readouterr().out
    raising = next(line for line in out.splitlines() if line.startswith("You are RAISING"))
    assert "risk per trade 0.5% of the balance at the stop loss -> 2% of the balance at the stop loss" in raising
    assert "adds per call" not in raising and "After the change: With $1,000" in out
    assert config.load()["risk_per_trade"] == 2.0 and config.load()["max_adds"] == 2


def test_help_and_messages_name_the_real_folder_and_plain_numbers(fuze_home, capsys):
    with pytest.raises(SystemExit):
        cli.main(["--help"])
    assert str(fuze_home) in "".join(capsys.readouterr().out.split())  # argparse wraps long lines
    cli.main(["init"])
    assert cli.main(["limits", "--max-position-usd", "5"]) == 2
    out = capsys.readouterr().out
    assert "1,000,000" in out and "e+06" not in out


def test_lowering_is_free_raising_needs_a_terminal(fuze_home, monkeypatch, capsys):
    cli.main(["init"])
    monkeypatch.setattr("sys.stdin", io.StringIO("RAISE\n"))  # not a TTY
    assert cli.main(["limits", "--max-x", "2"]) == 0
    assert cli.main(["limits", "--max-x", "4"]) == 2
    assert "not a terminal" in capsys.readouterr().out
    assert cli.main(["limits", "--stale-flat-min", "30"]) == 0  # turning it on lowers risk
    assert cli.main(["limits", "--stale-flat-min", "off"]) == 2
    assert config.load()["max_x"] == 2.0 and config.load()["stale_flat_min"] == 30.0


def test_limits_say_when_the_running_agent_is_another_version(fuze_home, capsys):
    cli.main(["init"])
    for v, words in ((cli.__version__, "applies the caps within seconds"), ("0.28.0", "is version 0.28.0, this command is")):
        config.write_json(fuze_home / "status.json", {"t": time.time(), "version": v})
        capsys.readouterr()
        assert cli.main(["limits", "--max-x", "2"]) == 0 and words in capsys.readouterr().out


def test_raising_on_a_tty_needs_typed_confirmation(fuze_home, monkeypatch):
    cli.main(["init"])
    monkeypatch.setattr("sys.stdin", Tty())
    monkeypatch.setattr("builtins.input", lambda _: "yes")
    assert cli.main(["limits", "--risk-per-trade", "5"]) == 1 and config.load()["risk_per_trade"] == 2.0
    monkeypatch.setattr("builtins.input", lambda _: "RAISE")
    assert cli.main(["limits", "--risk-per-trade", "5"]) == 0 and config.load()["risk_per_trade"] == 5.0


def test_bad_limit_value(fuze_home):
    cli.main(["init"])
    assert cli.main(["limits", "--max-x", "100"]) == 2
    assert cli.main(["limits", "--risk-per-trade", "nan"]) == 2
    assert cli.main(["limits", "--risk-per-trade", "11"]) == 2
    assert cli.main(["limits", "--max-adds", "11"]) == 2
    assert cli.main(["limits", "--daily-loss", "0.1"]) == 2  # in percent now: 10 means 10%
    assert cli.main(["limits", "--max-position-usd", "lots"]) == 2
    assert config.load() == config.validate({})


# --- setting it up --------------------------------------------------------------------------------------------------

def test_init_with_flags_no_terminal(fuze_home, capsys):
    assert cli.main(["init", "--risk-per-trade", "0.5", "--max-adds", "2", "--max-position-usd", "200",
                     "--max-x", "2", "--daily-loss", "5"]) == 0
    cfg = config.load()
    assert (cfg["mode"], cfg["risk_per_trade"], cfg["max_adds"], cfg["max_position_usd"], cfg["max_x"],
            cfg["daily_loss_frac"]) == ("simulation", 0.5, 2, 200.0, 2.0, 0.05)
    assert "$200 of Bitcoin ($300 before your caps)" in capsys.readouterr().out


def test_init_without_flags_or_terminal_writes_safe_defaults(fuze_home, capsys):
    assert cli.main(["init"]) == 0
    assert config.load() == config.validate({})
    assert "opens $1,200 of Bitcoin" in capsys.readouterr().out


def test_init_never_overwrites_without_force(fuze_home, monkeypatch):
    assert cli.main(["init", "--risk-per-trade", "0.5"]) == 0
    assert cli.main(["init", "--risk-per-trade", "0.8"]) == 1  # flags given but not applied: say so with the exit code
    assert cli.main(["init"]) == 0
    assert config.load()["risk_per_trade"] == 0.5
    assert cli.main(["init", "--force", "--risk-per-trade", "0.3"]) == 0  # lower: no confirmation needed
    assert config.load()["risk_per_trade"] == 0.3
    assert cli.main(["init", "--force", "--yes", "--risk-per-trade", "5"]) == 2  # higher: --yes is not a confirmation
    assert config.load()["risk_per_trade"] == 0.3
    answers(monkeypatch, "RAISE")
    assert cli.main(["init", "--force", "--yes", "--risk-per-trade", "5"]) == 0
    assert config.load()["risk_per_trade"] == 5.0


def test_init_force_starts_in_simulation(fuze_home):
    config.ensure_home()
    (fuze_home / "config.json").write_text('{"mode": "warp"}')  # not valid: compared with the defaults
    assert cli.main(["init", "--force"]) == 0 and config.load()["mode"] == "simulation"


def test_init_force_refuses_while_in_a_live_mode(fuze_home):
    config.save({**config.DEFAULTS, "mode": "mainnet", "mainnet_account": 5})
    assert cli.main(["init", "--force"]) == 2 and config.load()["mode"] == "mainnet"


def test_init_asks_on_a_terminal(fuze_home, monkeypatch, capsys):
    answers(monkeypatch, "", "", "", "0.5", "2", "none", "", "5", "", "", "", "0.54", "", "")  # the mode first (Enter
    #   keeps simulation), the horizon (Enter keeps 1), then risk per trade, adds, the caps, coins and activity (Enter
    #   keeps them), the lowest confidence, private, save (Enter)
    assert cli.main(["init"]) == 0
    cfg = config.load()
    assert (cfg["risk_per_trade"], cfg["max_adds"], cfg["max_position_usd"], cfg["max_x"], cfg["daily_loss_frac"]) \
        == (0.5, 2, None, 3.0, 0.05)
    assert cfg["coins"] == ["BTC", "ETH", "HYPE", "LIT", "SOL", "ZEC"] and cfg["confidence_min"] == 0.54
    out = capsys.readouterr().out
    assert "$350 of Bitcoin" in out and "Risk per trade: 0.5%." in out and "Markets: BTC, ETH, HYPE, LIT, SOL, ZEC." in out


def test_init_asks_risk_per_trade_adds_and_coins_in_one_plain_sentence_each(fuze_home, monkeypatch, capsys):
    asked = []
    answers(monkeypatch, "", "", "", "11", "1.5", "-1", "3", "", "", "", "doge", "eth btc", "", "", "0.545", "", "", "")
    monkeypatch.setattr("builtins.input", lambda q="", _f=__import__("builtins").input: (asked.append(q), _f(q))[1])
    assert cli.main(["init"]) == 0
    cfg = config.load()
    assert cfg["risk_per_trade"] == 1.5 and cfg["max_adds"] == 3 and cfg["coins"] == ["BTC", "ETH"]  # fixed order
    assert any(q.startswith("Risk per trade: how much of your balance may one entry lose if its stop loss fills")
               and q.endswith("[2]: ") for q in asked)
    assert any(q.startswith("Adds per call:") and q.endswith("[3]: ") for q in asked)
    which, = {q for q in asked if q.startswith("Which markets should the agent follow?")}
    assert "Type all for the six coins, the standard: BTC, ETH, HYPE, LIT, SOL, ZEC." in which
    assert "commodity (such as gold, silver and oil), index (such as the Nasdaq 100)" in which
    assert "also one it starts to carry later" in which and "no more than 1 times your balance" in which
    assert which.endswith("type all,commodity,index [BTC,ETH,HYPE,LIT,SOL,ZEC]: ")
    assert not any("risk score" in q or "share of your balance" in q for q in asked)
    out = capsys.readouterr().out
    assert "between 0.1 and 10" in out and "max_adds must be a whole number from 0 to 10" in out
    assert "markets must be among" in out and "confidence_min must have at most two decimals" in out


def test_init_asks_again_after_a_bad_answer_and_can_be_declined(fuze_home, monkeypatch, capsys):
    answers(monkeypatch, "", "", "", "abc", "50", "1", "", "", "", "", "", "", "", "", "", "n")
    assert cli.main(["init"]) == 1 and not (fuze_home / "config.json").exists()
    out = capsys.readouterr().out
    assert "between 0.1 and 10" in out and "not a number" in out and "Not saved" in out


def test_init_yes_on_a_terminal_asks_nothing(fuze_home, monkeypatch):
    answers(monkeypatch)  # any question would fail
    assert cli.main(["init", "--yes", "--risk-per-trade", "0.7"]) == 0 and config.load()["risk_per_trade"] == 0.7


# --- adjusting: every change that can raise risk needs RAISE typed at a terminal ----------------------------------

START = ["--risk-per-trade", "0.5", "--max-adds", "2", "--max-position-usd", "500", "--max-x", "3", "--daily-loss",
         "10", "--stale-flat-min", "30", "--coins", "btc eth"]


@pytest.mark.parametrize("flags", [
    ["--risk-per-trade", "0.6"],
    ["--max-adds", "3"],
    ["--horizon", "2"],
    ["--max-position-usd", "600"],
    ["--max-position-usd", "off"],
    ["--max-x", "4"],
    ["--daily-loss", "20"],
    ["--stale-flat-min", "off"],
    ["--coins", "BTC,ETH,HYPE,LIT"],
])
def test_every_raise_needs_confirmation(fuze_home, monkeypatch, capsys, flags):
    cli.main(["init"])
    assert cli.main(["limits"] + START) == 0  # START only lowers the defaults
    before = config.load()
    monkeypatch.setattr("sys.stdin", io.StringIO("RAISE\n"))
    assert cli.main(["limits"] + flags) == 2 and config.load() == before
    assert "--confirm RAISE" in capsys.readouterr().out
    assert cli.main(["limits"] + flags + ["--confirm", "raise"]) == 1 and config.load() == before   # the word, exactly
    answers(monkeypatch, "raise")
    assert cli.main(["limits"] + flags) == 1 and config.load() == before
    answers(monkeypatch, "RAISE")
    assert cli.main(["limits"] + flags) == 0 and config.load() != before


def test_confirm_flag_raises_without_a_terminal(fuze_home, monkeypatch, capsys):
    """Owner 2026-11-30: an AI tool may apply a raise the user asked for, with --confirm RAISE (no terminal needed)."""
    cli.main(["init"])
    monkeypatch.setattr("sys.stdin", io.StringIO(""))  # not a terminal
    assert cli.main(["limits", "--risk-per-trade", "3", "--confirm", "RAISE"]) == 0
    assert config.load()["risk_per_trade"] == 3.0 and "You are RAISING" in capsys.readouterr().out
    assert cli.main(["init", "--force", "--yes", "--risk-per-trade", "4"]) == 2 and config.load()["risk_per_trade"] == 3.0
    assert cli.main(["init", "--force", "--yes", "--risk-per-trade", "4", "--confirm", "RAISE"]) == 0
    assert config.load()["risk_per_trade"] == 4.0


def test_adding_zcash_to_a_saved_five_coin_setup_is_a_raise(fuze_home, monkeypatch, capsys):
    five = ["BTC", "ETH", "HYPE", "LIT", "SOL"]
    config.save({**config.DEFAULTS, "coins": five})
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    assert cli.main(["limits", "--coins", "all"]) == 2 and config.load()["coins"] == five
    answers(monkeypatch, "RAISE")
    assert cli.main(["limits", "--coins", "all"]) == 0 and config.load()["coins"] == [*five, "ZEC"]


def test_the_retired_sizing_flags_are_gone(fuze_home, capsys):
    cli.main(["init"])
    for flag in (["--percent", "5"], ["--fixed-usd", "50"], ["--size-mode", "fixed"], ["--risk-allowed", "20"]):
        with pytest.raises(SystemExit):
            cli.main(["limits"] + flag)


def test_lowering_needs_no_confirmation(fuze_home, monkeypatch):
    cli.main(["init"])
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    for flags in (["--risk-per-trade", "0.5"], ["--max-adds", "1"], ["--max-adds", "0"], ["--max-position-usd", "300"],
                  ["--max-x", "1"], ["--daily-loss", "3"], ["--max-position-usd", "200"], ["--coins", "BTC,LIT"],
                  ["--coins", "LIT"]):
        assert cli.main(["limits"] + flags) == 0, flags
    cfg = config.load()
    assert (cfg["risk_per_trade"], cfg["max_adds"], cfg["max_position_usd"]) == (0.5, 0, 200.0)
    assert cfg["coins"] == ["LIT"]


def test_a_lower_horizon_needs_no_confirmation(fuze_home, monkeypatch):
    cli.main(["init", "--horizon", "5", "--yes", "--confirm", "RAISE"])
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    assert cli.main(["limits", "--horizon", "1"]) == 0 and config.load()["horizon"] == 1


def test_limits_shows_the_sizing(fuze_home, capsys):
    cli.main(["init", "--risk-per-trade", "0.5"])
    capsys.readouterr()
    assert cli.main(["limits"]) == 0
    out = capsys.readouterr().out
    assert "Risk per trade: 0.5%." in out and "Adds per call: up to 3 adds per call." in out
    assert "fuze limits --risk-per-trade 0.5" in out


def test_the_add_rule_and_the_moving_stop_flags(fuze_home, monkeypatch, capsys):
    cli.main(["init"])
    monkeypatch.setattr("sys.stdin", io.StringIO(""))  # no terminal to type RAISE at
    assert cli.main(["limits", "--add-at-loss", "off"]) == 0  # stricter: no confirmation
    out = capsys.readouterr().out
    assert "Your add rule allows none: neither at a loss nor in profit." in out and "Saved. Add at a loss: no" in out and "Moving stop: on." in out
    assert cli.main(["limits", "--add-from-bps", "80"]) != 0 and config.load()["add_from_bps"] == 1000.0  # adds in profit: a raise
    assert cli.main(["limits", "--trail", "off"]) != 0 and config.load()["trail"] is True  # a raise
    assert cli.main(["limits", "--trail", "maybe"]) != 0
    cfg = config.load()
    assert (cfg["add_at_loss"], cfg["add_from_bps"], cfg["trail"]) == (False, 1000.0, True)


def test_ctrl_d_at_a_question_saves_nothing(fuze_home, monkeypatch):
    monkeypatch.setattr("sys.stdin", Tty())

    def eof(_):
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    assert cli.main(["init"]) == 1 and not (fuze_home / "config.json").exists()


# --- status in plain words, the small-size warning, the MCP settings helper -----------------------------------------

SIGNAL = {"v": 5, "rev": 5, "state": "live", "source": "paper", "why": "We hold a short on Bitcoin.", "seq": 1,
          "ts": 1.0, "expires": 61.0, "prices": {"BTC": 58000.0, "ETH": 1600.0}, "activity": {},
          "calls": [{"coin": "BTC", "id": 3, "side": "short", "confidence": 0.55, "repeats": 2, "px": 58000.0,
                     "tp": 57400.0, "sl": 58500.0, "opened": 0.5}]}


def test_status_is_plain_words_not_python_dicts(fuze_home, capsys):
    cli.main(["init"])
    config.write_json(fuze_home / "status.json", {
        "t": 0, "mode": "simulation", "reason": "Following revision 5; nothing to change.",
        "account": {"balance": 1000.0, "positions": {}, "brackets": {}}, "flags": {"pause": False, "flatten": True},
        "signal": SIGNAL, "min_change_usd": 20.0, "wanted": {"BTC": -17 / 58000, "ETH": -3.3 / 1600}})
    capsys.readouterr()
    assert cli.main(["status"]) == 0
    out = capsys.readouterr().out
    assert "{" not in out and "['" not in out and "': " not in out  # no Python dict or list printed
    assert "BTC: the agent aims for short $17, you hold none" in out and "under $20" in out
    assert "Our calls: BTC short (call 3, confidence 0.55, made 2 times). You allow confidence 0.51 or more." in out
    assert "signal asks" not in out
    assert "Flatten: ON (undo with `fuze unflatten`)" in out and "Pause: off" in out
    assert "practice money (paper)" in out


def test_status_above_horizon_1_lists_our_slow_calls(fuze_home, capsys):
    config.save({**config.DEFAULTS, "horizon": 10})
    st = {"t": 0, "mode": "simulation", "reason": "x", "signal": SIGNAL,
          "account": {"balance": 1000.0, "positions": {}, "brackets": {}}}
    config.write_json(fuze_home / "status.json", st)
    assert cli.main(["status"]) == 0
    assert "Our slow calls, the ones your horizon follows: this message carries none" in capsys.readouterr().out
    slow = {"coin": "BTC", "id": 1700000000, "side": "long", "confidence": 0.5, "px": 61000.0, "stop": 0.15,
            "repeats": 1, "opened": 0.5}
    config.write_json(fuze_home / "status.json", {**st, "signal": {**SIGNAL, "slow": [slow]}})
    assert cli.main(["status"]) == 0
    out = capsys.readouterr().out
    assert ("Our slow calls, the ones your horizon follows: BTC long (slow call 1700000000, opened at 61,000, its "
            "trailing stop 15% behind its best price)") in out and "Our calls:" not in out


def test_limits_warns_when_the_amount_can_never_open_anything(fuze_home, capsys):
    cli.main(["init"])
    config.write_json(fuze_home / "status.json", {"t": 0, "signal": SIGNAL,
                                                  "account": {"balance": 1000.0, "positions": {}, "brackets": {}}})
    capsys.readouterr()
    assert cli.main(["limits", "--max-position-usd", "500"]) == 0  # $500 of Bitcoin: fine
    assert "Warning" not in capsys.readouterr().out
    assert cli.main(["limits", "--max-position-usd", "17"]) == 0
    out = capsys.readouterr().out
    assert "Warning" in out and "BTC $17" in out and "Nothing would be opened" in out


def test_mcp_config_prints_absolute_command_and_fuze_home_for_every_tool(fuze_home, monkeypatch, capsys, tmp_path):
    import json as _json
    import sys as _sys
    cli.main(["init"])
    exe = tmp_path / "venv dir" / "bin" / "fuze"
    exe.parent.mkdir(parents=True)
    exe.write_text("#!/bin/sh\n")
    monkeypatch.setattr(_sys, "argv", [str(exe), "mcp-config"])
    capsys.readouterr()
    assert cli.main(["mcp-config"]) == 0
    out = capsys.readouterr().out
    home = str(fuze_home.resolve())
    for title in ("Claude Code", "Codex", "GitHub Copilot", "VS Code", "Cursor"):
        assert f"## {title}" in out
    import shlex
    env = shlex.quote(f"FUZE_HOME={home}")
    assert f"claude mcp add fuze --scope user -e {env} -- '{exe}' mcp" in out  # the space in the path is quoted
    assert f"codex mcp add fuze --env {env} -- '{exe}' mcp" in out
    assert f"opencode mcp add --global --env {env} fuze -- '{exe}' mcp" in out
    assert "code --add-mcp '{\"name\": \"fuze\", \"type\": \"stdio\", \"command\": \"" + str(exe) + '"' in out
    blocks = [b[b.index("{\n"):] for b in out.split("\n\n") if "{\n" in b]
    assert len(blocks) == 5  # Claude Code, Copilot, VS Code, Cursor, Zed
    for b in blocks:
        servers = next(iter(_json.loads(b).values()))
        assert servers["fuze"]["command"] == str(exe) and servers["fuze"]["args"] == ["mcp"]
        assert servers["fuze"]["env"] == {"FUZE_HOME": home}
    assert "WARNING" not in out
    for name, where in cli.SAME_JSON.items():  # the tools that take Cursor's JSON: listed once, printed one at a time
        assert f"- {name}: {where}" in out
        cli.main(["mcp-config", "--tool", name])
        one = capsys.readouterr().out
        assert f"## {where}" in one and _json.loads(one[one.index("{\n"):])["mcpServers"]["fuze"]["command"] == str(exe)


def test_mcp_config_without_a_fuze_on_path_uses_this_python(fuze_home, monkeypatch, capsys):
    import sys as _sys
    monkeypatch.setattr(_sys, "argv", ["/somewhere/pytest"])
    assert cli.fuze_command() == [_sys.executable, "-m", "fuze"]
    cli.main(["mcp-config", "--tool", "cursor"])
    out = capsys.readouterr().out
    assert "WARNING: No FUZE agent is set up in" in out and "## Cursor" in out and "## Codex" not in out


def test_the_lock_file_is_private(fuze_home):
    import stat
    from fuze import cli, config
    lock = cli._lock()
    try:
        assert stat.S_IMODE((config.home() / "agent.lock").stat().st_mode) == 0o600
    finally:
        lock.close()


def test_the_activity_range_narrows_at_once_and_widens_only_with_raise(fuze_home, monkeypatch, capsys):
    cli.main(["init"])
    monkeypatch.setattr("sys.stdin", io.StringIO(""))  # not a terminal
    assert cli.main(["limits", "--activity-min", "30", "--activity-max", "80"]) == 0  # narrower: applies at once
    cfg = config.load()
    assert (cfg["activity_min"], cfg["activity_max"]) == (30, 80)
    assert cli.main(["limits", "--activity-min", "10"]) == 2 and config.load()["activity_min"] == 30  # wider: refused
    assert cli.main(["limits", "--activity-min", "90"]) != 0 and config.load()["activity_min"] == 30  # above the top
    capsys.readouterr()
    answers(monkeypatch, "RAISE")
    assert cli.main(["limits", "--activity-min", "10", "--activity-max", "100"]) == 0
    out = capsys.readouterr().out
    raising = next(line for line in out.splitlines() if line.startswith("You are RAISING"))
    assert "lowest activity allowed 30 -> 10" in raising and "highest activity allowed 80 -> 100" in raising
    cfg = config.load()
    assert (cfg["activity_min"], cfg["activity_max"]) == (10, 100)
    capsys.readouterr()
    assert cli.main(["limits"]) == 0
    assert "Activity allowed: 10 to 100." in capsys.readouterr().out


def test_the_lowest_confidence_rises_at_once_and_falls_only_with_raise(fuze_home, monkeypatch, capsys):
    cli.main(["init"])
    monkeypatch.setattr("sys.stdin", io.StringIO(""))  # not a terminal
    assert cli.main(["limits", "--confidence-min", "0.54"]) == 0 and config.load()["confidence_min"] == 0.54
    out = capsys.readouterr().out
    assert "Saved. Lowest confidence: 0.54." in out and "The agent opens a call only at 0.54 or more" in out
    assert cli.main(["limits", "--confidence-min", "0.52"]) == 2 and config.load()["confidence_min"] == 0.54  # refused
    for bad in ("0.545", "0.4", "54"):
        assert cli.main(["limits", "--confidence-min", bad]) == 2 and config.load()["confidence_min"] == 0.54
    capsys.readouterr()
    assert cli.main(["limits", "--confidence-min", "0.52", "--confirm", "RAISE"]) == 0
    assert "You are RAISING: lowest confidence 0.54 -> 0.52" in capsys.readouterr().out
    answers(monkeypatch, "RAISE")
    assert cli.main(["limits", "--confidence-min", "0.5"]) == 0 and config.load()["confidence_min"] == 0.5
    assert cli.main(["init", "--force", "--yes", "--confidence-min", "0.55"]) == 0
    assert config.load()["confidence_min"] == 0.55 and cli.main(["check"]) in (0, 1)
    assert "lowest confidence 0.55" in capsys.readouterr().out


def test_status_says_each_coins_activity_and_what_waits_for_it(fuze_home, capsys):
    cli.main(["init", "--activity-min", "30"])
    sig = {**SIGNAL, "activity": {"BTC": 12, "ETH": 12}}
    late = "Bitcoin: call 3 waits for the price to reach 58,174 (your wait of 0.3%)."
    config.write_json(fuze_home / "status.json", {
        "t": 0, "mode": "simulation", "reason": "Following revision 5: ...", "flags": {},
        "account": {"balance": 1000.0, "positions": {}, "brackets": {}}, "signal": sig, "min_change_usd": 20.0,
        "wanted": {"BTC": 0.0}, "waiting": {"BTC": late}})
    capsys.readouterr()
    assert cli.main(["status"]) == 0
    out = capsys.readouterr().out
    assert "  Waiting: " + late in out and "BTC 12" in out and "You allow 30 to 100." in out
    assert "Activity allowed: 30 to 100." in out
