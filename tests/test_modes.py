"""Mode gating, keys and the testnet rehearsal. Every exchange here is the fake one."""

import asyncio
import io
import json
import logging
import sys
import threading
import types

import pytest

from conftest import payload
from fake_lighter import FakeLighter
from fuze import cli, config, keys, lighter_venue, modes
from fuze.agent import Agent
from fuze.lighter_venue import LighterVenue

KEY = "0x" + "5e" * 40  # a made-up API key; it must never show up anywhere but its own store


class Tty(io.StringIO):
    def isatty(self):
        return True


def answers(monkeypatch, *replies, secret=KEY):
    it = iter(replies)
    monkeypatch.setattr("sys.stdin", Tty())
    monkeypatch.setattr("builtins.input", lambda _: next(it))
    monkeypatch.setattr("getpass.getpass", lambda _: secret)


@pytest.fixture
def exchanges(monkeypatch):
    """A fake Lighter per network, the SDK counted as installed, and keys and account indexes set."""
    fakes = {"testnet": FakeLighter(), "mainnet": FakeLighter(balance=500.0)}
    monkeypatch.setattr(lighter_venue, "connect", lambda cfg, net: fakes[net])
    monkeypatch.setattr(modes, "sdk_installed", lambda *a: True)
    monkeypatch.setenv("FUZE_NO_KEYRING", "1")
    config.save({**config.DEFAULTS, "testnet_account": 77, "mainnet_account": 5})
    keys.save("testnet", KEY)
    keys.save("mainnet", KEY)
    return fakes


def rehearsed(fakes):
    ex = LighterVenue(fakes["testnet"], config.home() / "lighter-testnet.json", net="testnet", index=77)
    rec = modes.rehearse(ex, sleep=lambda s: None, say=lambda s: None)
    config.write_json(config.home() / "rehearsal.json", rec)
    return rec


# --- the rehearsal --------------------------------------------------------------------------------------------------

def test_rehearsal_confirms_every_step_by_reading_the_account(exchanges):
    rec = rehearsed(exchanges)
    assert rec["ok"] and [s["step"] for s in rec["steps"]] == list(modes.STEPS) and all(s["ok"] for s in rec["steps"])
    f = exchanges["testnet"]
    assert [s[0] for s in f.sent] == ["market", "stop", "tp_sl", "cancel", "cancel", "cancel", "market"]
    assert f.sent[0][2] == 40 and f.sent[-1][5] is True  # twice the smallest order, closed reduce-only
    assert f.sent[1] == ("stop", 1, 20, True, 480000, 460800)  # one half: sold at $48,000, 20% under the price
    assert f.sent[2][:3] == ("tp_sl", 1, 20)  # the other half
    assert f.pos[1] == 0 and f.orders == {} and modes.rehearsal_problem("lighter") == ""


def test_failed_rehearsal_cleans_up_and_keeps_mainnet_locked(exchanges):
    exchanges["testnet"].pair = "hidden"
    rec = rehearsed(exchanges)
    assert not rec["ok"] and rec["steps"][-1] == {"step": "protect", "ok": False, "tx": "cd" * 32,
                                                  "detail": "take profit and stop loss NOT shown on the account"}
    assert exchanges["testnet"].pos[1] == 0  # closed again
    assert "did not pass" in modes.rehearsal_problem("lighter")


@pytest.mark.parametrize("trouble,why", [("hidden", "NOT shown on the account"), ("refused", "refused by Lighter")])
def test_rehearsal_fails_when_the_emergency_stop_does_not_rest(exchanges, trouble, why):
    exchanges["testnet"].stop = trouble
    rec = rehearsed(exchanges)
    assert not rec["ok"] and rec["steps"][-1]["step"] == "guard" and why in rec["steps"][-1]["detail"]
    assert exchanges["testnet"].pos[1] == 0 and "did not pass" in modes.rehearsal_problem("lighter")


def test_rehearsal_fails_when_the_emergency_stop_is_taken_for_a_pair(exchanges, monkeypatch):
    from fuze import lighter_venue
    monkeypatch.setattr(lighter_venue, "GUARD_TYPE", "something-else")  # Lighter names the order type another way
    rec = rehearsed(exchanges)
    assert not rec["ok"] and rec["steps"][-1]["step"] == "guard" and exchanges["testnet"].orders == {}


def test_rehearsal_says_why_when_the_opening_order_does_not_fill(exchanges):
    exchanges["testnet"].fill = "none"
    rec = rehearsed(exchanges)
    assert not rec["ok"] and rec["steps"][0]["step"] == "open" and "nobody was selling at 61,800.00 or less" in rec["steps"][0]["detail"]


def test_check_reads_the_testnet_account_from_simulation_once_its_key_is_stored(exchanges, monkeypatch):
    from fuze import checks, venue
    monkeypatch.setattr(venue, "open_venue", lambda cfg, home, **kw: LighterVenue(
        exchanges[cfg["mode"]], config.home() / "lighter-testnet.json", net=cfg["mode"], index=77))
    rows = {r["check"]: r for r in checks.setup_report(read_account=True)}
    assert config.load()["mode"] == "simulation" and rows["Lighter testnet account read (no order sent)"]["ok"]
    keys.delete("testnet")
    assert not any("Lighter" in r["check"] for r in checks.setup_report(read_account=True))


def test_rehearsal_needs_a_flat_account(exchanges):
    exchanges["testnet"].pos[0] = 0.1
    assert not rehearsed(exchanges)["ok"] and exchanges["testnet"].sent == []


@pytest.mark.parametrize("field,value,why", [("machine", "elsewhere", "another machine"),
                                             ("version", "0.0.1", "with FUZE 0.0.1"),
                                             ("net", "mainnet", "not from testnet")])
def test_rehearsal_is_for_this_machine_and_version(exchanges, field, value, why):
    rec = rehearsed(exchanges)
    config.write_json(config.home() / "rehearsal.json", {**rec, field: value})
    assert why in modes.rehearsal_problem("lighter")


def test_cli_rehearse(exchanges, monkeypatch, capsys):
    answers(monkeypatch, "yes")
    assert cli.main(["rehearse"]) == 0 and "PASSED" in capsys.readouterr().out
    monkeypatch.setattr("sys.stdin", io.StringIO("yes\n"))
    assert cli.main(["rehearse"]) == 2  # not a terminal


# --- changing the mode ----------------------------------------------------------------------------------------------

def test_testnet_needs_a_terminal_and_raise(exchanges, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("RAISE\n"))
    assert cli.main(["mode", "testnet"]) == 2 and config.load()["mode"] == "simulation"
    answers(monkeypatch, "raise")
    assert cli.main(["mode", "testnet"]) == 1 and config.load()["mode"] == "simulation"
    answers(monkeypatch, "RAISE")
    assert cli.main(["mode", "testnet"]) == 0 and config.load()["mode"] == "testnet"
    out = capsys.readouterr().out
    assert "balance $1,000.00" in out and "testnet.app.lighter.xyz/explorer/accounts/77" in out
    assert exchanges["testnet"].sent == []  # reading only


def test_mainnet_is_locked_without_the_rehearsal(exchanges, monkeypatch, capsys):
    answers(monkeypatch, "RAISE", "REAL MONEY")
    assert cli.main(["mode", "mainnet"]) == 2 and config.load()["mode"] == "simulation"
    assert "fuze rehearse" in capsys.readouterr().out
    config.save({**config.load(), "mode": "mainnet"})  # even a hand-edited config.json does not start it
    assert cli.main(["run"]) == 2 and "rehearsal" in capsys.readouterr().out


def test_mainnet_after_the_rehearsal_needs_raise_and_the_phrase(exchanges, monkeypatch, capsys):
    rehearsed(exchanges)
    answers(monkeypatch, "all", "RAISE", "real money")
    assert cli.main(["mode", "mainnet"]) == 1 and config.load()["mode"] == "simulation"
    answers(monkeypatch, "lots", "all", "RAISE", "REAL MONEY")  # the balance ceiling: an amount or `all`, nothing else
    assert cli.main(["mode", "mainnet"]) == 0 and config.load()["mode"] == "mainnet"
    assert config.load()["max_balance_usd"] is None
    assert "app.lighter.xyz/explorer/accounts/5" in capsys.readouterr().out


def test_mainnet_unlock_asks_testnet_to_confirm_the_rehearsal(exchanges, monkeypatch, capsys):
    rec = rehearsed(exchanges)
    assert rec["account"] == 77 and rec["key_index"] == 4
    assert {s["step"]: s["tx"] for s in rec["steps"]}["open"] in exchanges["testnet"].txs
    answers(monkeypatch, "all", "RAISE", "REAL MONEY")
    assert cli.main(["mode", "mainnet"]) == 0
    assert "Confirmed by Lighter testnet" in capsys.readouterr().out
    assert [s[0] for s in exchanges["mainnet"].sent] == []  # mainnet: read only


FORGED = {"ok": True, "net": "testnet", "account": 77, "key_index": 4, "steps": [
    {"step": s, "ok": True, "tx": None} for s in modes.STEPS]}


@pytest.mark.parametrize("forge,why", [
    (lambda rec: {**FORGED, "machine": rec["machine"], "version": rec["version"], "t": rec["t"]},
     "no transaction for its open order"),
    (lambda rec: {**rec, "steps": [{**s, "tx": "12" * 40} if s["tx"] else s for s in rec["steps"]]},
     "does not confirm"),
    (lambda rec: {**rec, "t": rec["t"] - 86400 * 30}, "at another time"),
    (lambda rec: {**rec, "account": 99}, "account 99"),
])
def test_a_forged_rehearsal_record_does_not_unlock_mainnet(exchanges, monkeypatch, capsys, forge, why):
    """Every local field can be written by hand; Lighter testnet's own record of the orders cannot."""
    rec = rehearsed(exchanges)
    assert modes.rehearsal_problem("lighter") == ""  # the old, local-only check
    config.write_json(config.home() / "rehearsal.json", forge(rec))
    answers(monkeypatch, "RAISE", "REAL MONEY")
    assert cli.main(["mode", "mainnet"]) == 2 and config.load()["mode"] == "simulation"
    out = capsys.readouterr().out
    assert "stays locked" in out and why in out


def test_orders_from_another_testnet_account_do_not_unlock_mainnet(exchanges, monkeypatch, capsys):
    rehearsed(exchanges)
    for t in exchanges["testnet"].txs.values():
        t["account_index"] = 12345  # someone else's rehearsal, copied into this record
    answers(monkeypatch, "RAISE", "REAL MONEY")
    assert cli.main(["mode", "mainnet"]) == 2 and "another account or API key" in capsys.readouterr().out


def test_mainnet_stays_locked_when_testnet_cannot_be_reached(exchanges, monkeypatch, capsys):
    rehearsed(exchanges)
    exchanges["testnet"].down = True
    answers(monkeypatch, "RAISE", "REAL MONEY")
    assert cli.main(["mode", "mainnet"]) == 2 and config.load()["mode"] == "simulation"
    out = capsys.readouterr().out
    assert "could not reach Lighter testnet" in out and "try again later" in out
    monkeypatch.setattr(lighter_venue, "connect", lambda cfg, net: (_ for _ in ()).throw(OSError("no route")))
    answers(monkeypatch, "RAISE", "REAL MONEY")
    assert cli.main(["mode", "mainnet"]) == 2 and "could not open Lighter testnet" in capsys.readouterr().out


def test_a_new_version_needs_a_new_rehearsal_and_says_why(exchanges):
    rec = rehearsed(exchanges)
    config.write_json(config.home() / "rehearsal.json", {**rec, "version": "0.2.0"})
    why = modes.rehearsal_problem("lighter")
    assert "0.2.0" in why and "changes code that sends orders" in why


# --- real money is its user's choice: no record decides it, and every other protection refuses on its own ----------

def record_server(body: bytes):
    """A signal server on this computer whose public record says `body`; `seen` is every path it was asked for."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, args=(0.01,), daemon=True).start()
    return httpd, seen


def to_mainnet(monkeypatch, way: str) -> int:
    """Choose real money in one of the three ways, answering what each asks."""
    if way == "mode":
        answers(monkeypatch, "all", "RAISE", "REAL MONEY")
        return cli.main(["mode", "mainnet"])
    if way == "go-live":
        answers(monkeypatch, "mainnet", "all", "RAISE", "REAL MONEY")
        return cli.main(["go-live"])
    flags = [] if way == "init" else ["--yes", "--mode", "mainnet"]  # the question, or its command-line form
    first = ["", "mainnet", *[""] * 12] if way == "init" else []
    answers(monkeypatch, *first, "mainnet", "all", "RAISE", "REAL MONEY")
    return cli.main(["init", "--force", *flags])


@pytest.mark.parametrize("way", ["mode", "go-live", "init", "init flags"])
@pytest.mark.parametrize("body", [
    None,  # the server cannot be reached
    b'{"proven": {"won": 230, "n": 600, "avg": -3.1, "t": -1.9, "open": false}}',  # the calls lost
    b'{"proven": {"won": 0, "n": 0, "avg": null, "t": null, "open": false}}',
    b"<html>maintenance</html>",
])
def test_mainnet_is_chosen_whatever_the_record_says(exchanges, monkeypatch, capsys, asked, way, body):
    rehearsed(exchanges)
    monkeypatch.setattr("time.sleep", lambda s: None)
    httpd, seen = record_server(body) if body else (None, [])
    if httpd:
        where = f"http://127.0.0.1:{httpd.server_address[1]}"
        monkeypatch.setitem(config.DEFAULTS, "server", where)
        config.save({**config.load(), "server": where})
    assert cli.main(["mode"]) == 0
    assert to_mainnet(monkeypatch, way) == 0 and config.load()["mode"] == "mainnet"
    out = capsys.readouterr().out
    assert "you can lose everything you put on this account" in out.lower()
    assert "Past results of our calls (fuze.trade/calls) promise no profit." in out
    assert "proven calls" not in out and "Confirmed by Lighter testnet" in out
    assert exchanges["mainnet"].sent == []  # read only
    assert cli.main(["mode", "mainnet"]) == 0 and cli.main(["mode", "simulation"]) == 0
    if httpd:
        httpd.shutdown()
        httpd.server_close()
    assert asked == [] and seen == []  # nobody was asked, so no record can decide it


def test_nothing_in_the_agent_reads_the_public_record():
    from pathlib import Path
    src = Path(cli.__file__).parent
    assert not [p.name for p in src.rglob("*") if p.suffix in (".py", ".js", ".html") and "v1/record" in p.read_text()]


def old_rehearsal(f):
    path = config.home() / "rehearsal.json"
    config.write_json(path, {**config.read_json(path), "version": "0.28.0"})


DECLINED = (["no"], "Real money stays locked until the rehearsal passes")  # go-live and init offer the rehearsal at once


@pytest.mark.parametrize("broken,replies,said,guided", [
    (lambda f: (config.home() / "rehearsal.json").unlink(), (), "the testnet rehearsal has not been done on this machine",
     DECLINED),
    (old_rehearsal, (), "the rehearsal was done with FUZE 0.28.0", DECLINED),
    (lambda f: f["testnet"].txs.clear(), (), "Lighter testnet does not confirm the rehearsal's open order", None),
    (lambda f: keys.delete("mainnet"), (), "no Lighter mainnet API key stored",  # they ask for it: a bad one is no key
     (["mainnet", "", ""], "64 hexadecimal characters")),
    (lambda f: f["mainnet"].pos.update({1: 0.01}), (), "already holds positions or orders that FUZE did not open", None),
    (lambda f: f["mainnet"].pos.update({12: 3.0}), (), "already holds positions or orders that FUZE did not open", None),
    (lambda f: f["mainnet"].orders.update({7: {"market_index": 1, "type": "limit"}}), (), "already holds positions or orders", None),
    (lambda f: f["mainnet"].orders.update({7: {"market_index": 12, "type": "stop-loss"}}), (), "already holds positions or orders", None),
    (lambda f: None, ("all", "raise"), "Not changed.", None),
    (lambda f: None, ("all", "RAISE", "real money"), "Not changed.", None),
    (lambda f: None, ("all", "RAISE", ""), "Not changed.", None),
])
@pytest.mark.parametrize("way", ["mode", "go-live", "init"])
def test_each_protection_still_refuses_on_its_own(exchanges, monkeypatch, capsys, way, broken, replies, said, guided):
    """Everything is ready for real money but one thing, in each of the three ways to choose it."""
    rehearsed(exchanges)
    monkeypatch.setattr("time.sleep", lambda s: None)
    broken(exchanges)
    asks = []
    if way != "mode":
        asks, said = guided or (["mainnet"], said)
    if way == "init":
        asks = ["", "mainnet", *[""] * 12, *asks]
    answers(monkeypatch, *asks, *replies, secret="short")
    code = cli.main({"mode": ["mode", "mainnet"], "go-live": ["go-live"], "init": ["init", "--force"]}[way])
    assert code in (1, 2) and config.load()["mode"] == "simulation" and exchanges["mainnet"].sent == []
    assert said in capsys.readouterr().out


@pytest.mark.parametrize("way", [["mode", "mainnet"], ["go-live"], ["init", "--force", "--yes", "--mode", "mainnet"]])
def test_mainnet_is_never_chosen_without_a_terminal(exchanges, monkeypatch, capsys, way):
    rehearsed(exchanges)
    monkeypatch.setattr("sys.stdin", io.StringIO("mainnet\nall\nRAISE\nREAL MONEY\n"))
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("asked something without a terminal"))
    assert cli.main(way) == 2 and config.load()["mode"] == "simulation"
    assert "terminal" in capsys.readouterr().out


def test_mainnet_is_refused_while_something_is_open_in_testnet(exchanges, monkeypatch, capsys):
    rehearsed(exchanges)
    config.save({**config.load(), "mode": "testnet"})
    exchanges["testnet"].pos[1] = -0.003
    for way in (["mode", "mainnet"], ["go-live"]):
        answers(monkeypatch, "no")  # not CLOSE
        assert cli.main(way) == 2 and config.load()["mode"] == "testnet"
        assert "Positions are open in testnet" in capsys.readouterr().out and exchanges["testnet"].pos[1] == -0.003


def test_mainnet_is_refused_while_the_agent_runs(exchanges, monkeypatch, capsys):
    rehearsed(exchanges)
    lock = cli._lock()
    for way in (["mode", "mainnet"], ["go-live"]):
        answers(monkeypatch, "mainnet")  # go-live asks where to go before it comes to the switch
        assert cli.main(way) == 2 and "Stop it first" in capsys.readouterr().out
    lock.close()
    assert config.load()["mode"] == "simulation"


def test_init_with_mainnet_walks_the_same_steps_from_nothing(monkeypatch, capsys):
    """No account, no key, no rehearsal: the answer "mainnet" leads through all four steps, in order."""
    fakes = {"testnet": FakeLighter(), "mainnet": FakeLighter(balance=500.0)}
    monkeypatch.setattr(lighter_venue, "connect", lambda cfg, net: fakes[net])
    monkeypatch.setattr(LighterVenue, "settle_s", 0.0)
    monkeypatch.setattr(modes, "sdk_installed", lambda *a: True)
    monkeypatch.setenv("FUZE_NO_KEYRING", "1")
    # the exchange, the money, the sizing, public or private, save; then testnet account 77 + key, the rehearsal, carry
    # on to mainnet, account 5 + key, the ceiling, and both confirmations
    answers(monkeypatch, "", "mainnet", *[""] * 12, "77", "", "yes", "mainnet", "5", "", "300", "RAISE", "REAL MONEY")
    assert cli.main(["init"]) == 0 and config.load()["mode"] == "mainnet" and config.load()["max_balance_usd"] == 300
    out = capsys.readouterr().out
    steps = [out.index(s) for s in ("Step 1 of 4", "Step 2 of 4", "PASSED", "Step 3 of 4", "Step 4 of 4",
                                    "Confirmed by Lighter testnet", "promise no profit", "Mode: Lighter mainnet")]
    assert steps == sorted(steps) and KEY not in out and fakes["mainnet"].sent == []


def test_an_upgrade_leaves_every_mode_as_it_was(exchanges, monkeypatch, capsys):
    """A folder agent 0.28.0 left behind, rehearsed and with both keys: simulation stays simulation."""
    rehearsed(exchanges)
    old_rehearsal(exchanges)
    for mode in config.MODES:
        saved = {**config.DEFAULTS, "testnet_account": 77, "mainnet_account": 5, "mode": mode}
        config.write_json(config.home() / "config.json", saved)
        assert config.load()["mode"] == mode and cli.main(["mode"]) == 0 and cli.main(["limits"]) == 0
        assert json.loads((config.home() / "config.json").read_text())["mode"] == mode
    capsys.readouterr()
    assert cli.main(["run"]) == 2  # an agent in real money waits for the rehearsal with the new version, as always
    assert "the rehearsal was done with FUZE 0.28.0" in capsys.readouterr().out


def test_mode_change_refused_while_positions_are_open(exchanges, monkeypatch, capsys):
    answers(monkeypatch, "RAISE")
    cli.main(["mode", "testnet"])
    exchanges["testnet"].pos[1] = -0.003
    rehearsed_ok = {"ok": True, "net": "testnet", "machine": modes.machine(), "version": cli.__version__,
                    "steps": [{"step": s, "ok": True} for s in modes.STEPS]}
    config.write_json(config.home() / "rehearsal.json", rehearsed_ok)
    answers(monkeypatch, "close")  # only the exact word closes anything
    assert cli.main(["mode", "simulation"]) == 2 and "Positions are open in testnet" in capsys.readouterr().out
    assert config.load()["mode"] == "testnet" and exchanges["testnet"].pos[1] == -0.003
    answers(monkeypatch, "CLOSE")  # closed with a reduce-only market order, then the switch; safer, so no RAISE
    assert cli.main(["mode", "simulation"]) == 0 and config.load()["mode"] == "simulation"
    assert exchanges["testnet"].pos[1] == 0.0 and "nothing is open in testnet now" in capsys.readouterr().out


def test_leaving_simulation_closes_the_simulated_positions(exchanges, monkeypatch, capsys):
    from fuze.venue import open_venue
    sim = open_venue(config.load(), config.home())
    sim.mark({"BTC": 60000.0})
    sim.market("BTC", -0.01, 60000.0)
    assert sim.account(fresh=True)["positions"]["BTC"] == -0.01
    answers(monkeypatch, "RAISE")
    assert cli.main(["mode", "testnet"]) == 0 and config.load()["mode"] == "testnet"
    assert "simulated positions" in capsys.readouterr().out
    assert not any(open_venue({**config.load(), "mode": "simulation"}, config.home()).account()["positions"].values())


def test_go_live_walks_from_nothing_to_real_money_and_remembers_it(monkeypatch, capsys):
    """No account, no key, no rehearsal: one command asks for each in turn. Afterwards going back to simulation and
    to real money again asks for no key and no rehearsal."""
    fakes = {"testnet": FakeLighter(), "mainnet": FakeLighter(balance=500.0)}
    monkeypatch.setattr(lighter_venue, "connect", lambda cfg, net: fakes[net])
    monkeypatch.setenv("FUZE_NO_KEYRING", "1")
    monkeypatch.setattr(modes, "sleep", lambda s: None, raising=False)
    monkeypatch.setattr("time.sleep", lambda s: None)
    config.save(config.DEFAULTS)
    monkeypatch.setattr("sys.stdin", io.StringIO("77\n"))
    assert cli.main(["go-live"]) == 2 and keys.state("testnet") != "set"  # not a terminal: nothing asked, nothing set
    monkeypatch.setattr(modes, "sdk_installed", lambda *a: False)
    answers(monkeypatch)
    assert cli.main(["go-live"]) == 2 and "signing library" in capsys.readouterr().out
    monkeypatch.setattr(modes, "sdk_installed", lambda *a: True)
    # testnet account 77 + key, the rehearsal (yes), then "testnet": follow with test money first
    answers(monkeypatch, "77", "", "yes", "testnet", "RAISE")
    assert cli.main(["go-live"]) == 0 and config.load()["mode"] == "testnet" and keys.state("testnet") == "set"
    out = capsys.readouterr().out
    assert "Step 1 of 4" in out and "PASSED" in out and "carries on with real money" in out and KEY not in out
    assert not modes.rehearsal_problem("lighter")
    # again: steps 1 and 2 are skipped; mainnet account 5 + key, then RAISE and the phrase
    # ... and how much of that account the agent may count: it holds $500, $300 is said
    answers(monkeypatch, "5", "", "300", "RAISE", "REAL MONEY")
    assert cli.main(["go-live"]) == 0 and config.load()["mode"] == "mainnet"
    out = capsys.readouterr().out
    assert "Passed on this computer with this version" in out and "Generate API key" in out and KEY not in out
    assert "a wallet used for nothing else" in out and "holds only the money you want to trade" in out
    assert config.load()["max_balance_usd"] == 300 and "Balance ceiling: $300" in out
    assert cli.main(["go-live"]) == 0 and "already trade real money" in capsys.readouterr().out
    # back to practice and to real money again: nothing is typed but the confirmations
    answers(monkeypatch)
    assert cli.main(["mode", "simulation"]) == 0 and config.load()["mode"] == "simulation"
    assert keys.state("mainnet") == "set" and config.load()["mainnet_account"] == 5 and not modes.rehearsal_problem("lighter")
    answers(monkeypatch, "RAISE", "REAL MONEY")  # the ceiling is remembered too, and said again
    assert cli.main(["mode", "mainnet"]) == 0 and config.load()["mode"] == "mainnet"
    assert "Your balance ceiling is $300: the agent counts that much" in capsys.readouterr().out
    answers(monkeypatch, "mainnet", "RAISE", "REAL MONEY")  # and go-live from simulation asks only where to go
    cli.main(["mode", "simulation"])
    assert cli.main(["go-live"]) == 0 and config.load()["mode"] == "mainnet"


def test_go_live_stops_when_lighter_refuses_the_key(monkeypatch, capsys):
    def refuse(cfg, net):
        raise RuntimeError("invalid key for /home/me/.fuze/lighter-testnet.key")
    monkeypatch.setattr(lighter_venue, "connect", refuse)
    monkeypatch.setattr(modes, "sdk_installed", lambda *a: True)
    monkeypatch.setenv("FUZE_NO_KEYRING", "1")
    config.save(config.DEFAULTS)
    answers(monkeypatch, "77", "")
    assert cli.main(["go-live"]) == 2 and config.load()["mode"] == "simulation"
    out = capsys.readouterr().out
    assert "does not accept" in out and "fuze keys testnet" in out and KEY not in out


def test_mode_change_refused_when_the_new_account_is_not_empty(exchanges, monkeypatch, capsys):
    exchanges["testnet"].pos[0] = 0.5
    answers(monkeypatch, "RAISE")
    assert cli.main(["mode", "testnet"]) == 2 and "an account of its own" in capsys.readouterr().out


def test_mode_change_refused_while_the_agent_runs(exchanges, monkeypatch, capsys):
    lock = cli._lock()
    answers(monkeypatch, "RAISE")
    assert cli.main(["mode", "testnet"]) == 2 and "Stop it first" in capsys.readouterr().out
    lock.close()


def test_missing_keys_block_the_mode(monkeypatch, capsys):
    monkeypatch.setattr(config, "EXTRAS", ("mcp", "lighter"))  # whatever else this computer has installed
    monkeypatch.setattr(modes, "sdk_installed", lambda *a: False)
    config.save(dict(config.DEFAULTS))
    answers(monkeypatch, "RAISE")
    assert cli.main(["mode", "testnet"]) == 2
    out = capsys.readouterr().out
    assert "[mcp,lighter]" in out and "fuze keys testnet" in out
    assert "fuze-agent" not in out.replace(f'"fuze-agent[mcp,lighter] @ git+{config.REPO}"', "")  # never by bare name


@pytest.mark.parametrize("route,marker", [("uv", "uv-receipt.toml"), ("pipx", "pipx_metadata.json")])
def test_install_hint_for_tool_installs(route, marker, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "EXTRAS", ("mcp", "lighter"))  # whatever else this computer has installed
    (tmp_path / marker).write_text("")
    monkeypatch.setattr(sys, "prefix", str(tmp_path))
    hint = config.pip_hint("mcp,lighter")
    spec = f'"fuze-agent[mcp,lighter] @ git+https://github.com/robert-schmidt/fuze"'
    assert hint == (f"run: uv tool install {spec}" if route == "uv" else f"run: pipx install --force {spec}")


def test_install_hint_for_a_checkout_and_for_pip(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "EXTRAS", ("mcp", "lighter"))  # whatever else this computer has installed
    monkeypatch.setattr(sys, "prefix", str(tmp_path))
    monkeypatch.setattr(config, "install_route", lambda: ("checkout", "/src/my fuze", False))
    assert config.pip_hint("mcp,lighter").endswith("cd '/src/my fuze' && " + sys.executable +
                                                   " -m pip install '.[mcp,lighter]'")
    monkeypatch.setattr(config, "install_route", lambda: ("pip", "", False))
    assert config.pip_hint("mcp,lighter") == (f"run: {sys.executable} -m pip install "
                                              f'"fuze-agent[mcp,lighter] @ git+{config.REPO}"')


def test_init_asks_the_mode(exchanges, monkeypatch, capsys):
    (config.home() / "config.json").unlink()
    answers(monkeypatch, "", "testnet", "", "", "", "", "", "", "", "", "", "", "", "", "77", "", "RAISE")  # exchange, mode, horizon,
    #          risk per trade, adds, caps x3, coins, activity x2, confidence, private, save, account, index
    assert cli.main(["init"]) == 0 and config.load()["mode"] == "testnet"


def test_init_without_a_terminal_stays_in_simulation(capsys):
    assert cli.main(["init", "--yes", "--mode", "testnet"]) == 2 and config.load()["mode"] == "simulation"
    assert "fuze mode testnet" in capsys.readouterr().out


def test_check_in_a_live_mode_reads_and_sends_nothing(exchanges, monkeypatch, capsys):
    config.save({**config.load(), "mode": "testnet"})
    cli.main(["check"])
    out = capsys.readouterr().out
    assert "[ok] Lighter testnet account read (no order sent): balance $1,000.00" in out
    assert "[ok] Lighter testnet API key: set" in out and exchanges["testnet"].sent == []


def test_note_when_the_follower_is_more_real_than_the_source():
    assert "REAL money" in modes.realer_note("mainnet", "paper")
    assert "practice money" in modes.realer_note("mainnet", "paper")
    assert "test money" in modes.realer_note("testnet", "paper")
    assert modes.realer_note("simulation", "mainnet") == "" and modes.realer_note("mainnet", "mainnet") == ""


# --- keys -----------------------------------------------------------------------------------------------------------

def test_keys_are_typed_hidden_at_a_terminal_only(monkeypatch, capsys):
    monkeypatch.setenv("FUZE_NO_KEYRING", "1")
    config.save(dict(config.DEFAULTS))
    monkeypatch.setattr("sys.stdin", io.StringIO(KEY + "\n"))
    assert cli.main(["keys", "testnet"]) == 2 and keys.state("testnet") == "missing"
    with pytest.raises(SystemExit):
        cli.main(["keys", "testnet", "--key", KEY])  # never a command-line argument
    answers(monkeypatch, "77", "")
    assert cli.main(["keys", "testnet"]) == 0
    assert keys.state("testnet") == "set" and keys.load("testnet") == KEY[2:]
    f = config.home() / "lighter-testnet.key"
    assert f.stat().st_mode & 0o777 == 0o600 and config.load()["testnet_account"] == 77
    assert KEY[2:] not in capsys.readouterr().out + json.dumps(config.load())
    answers(monkeypatch, "", "", secret="not a key")
    assert cli.main(["keys", "testnet"]) == 2 and keys.load("testnet") == KEY[2:]  # a bad key changes nothing


@pytest.mark.parametrize("bad,why", [("ab" * 36, "it has 72 hexadecimal characters"),
                                     ("0x" + "ab" * 41, "it has 82 hexadecimal characters"),
                                     ("not a key", "it is not hexadecimal text")])
def test_a_key_of_the_wrong_shape_saves_nothing_not_even_the_account(monkeypatch, capsys, bad, why):
    monkeypatch.setenv("FUZE_NO_KEYRING", "1")
    config.save(dict(config.DEFAULTS))
    answers(monkeypatch, "999999999999", "", secret=bad)
    assert cli.main(["keys", "testnet"]) == 2
    out = capsys.readouterr().out
    assert "64 hexadecimal characters" in out and why in out and "Nothing was saved" in out and bad not in out
    assert config.load()["testnet_account"] is None and keys.state("testnet") == "missing"


@pytest.mark.parametrize("known", [True, False])
def test_a_new_kind_of_key_is_stored_only_when_lighter_knows_it(monkeypatch, capsys, known):
    """64 characters is also the length of a wallet's private key: one that is not the account's API key never lands on disk."""
    monkeypatch.setenv("FUZE_NO_KEYRING", "1")
    config.save(dict(config.DEFAULTS))
    sdk, sc, new, seen = types.ModuleType("lighter"), types.ModuleType("lighter.signer_client"), "5e" * 32, []
    sc.CreateOrderTxReq = object

    class Client:
        def __init__(self, **kw):
            seen.append((kw["account_index"], kw["api_private_keys"]))

        def check_client(self):
            return None if known else "public key mismatch"

        async def close(self):
            pass

    sdk.SignerClient = Client
    monkeypatch.setitem(sys.modules, "lighter", sdk)
    monkeypatch.setitem(sys.modules, "lighter.signer_client", sc)
    answers(monkeypatch, "77", "9", secret="0x" + new)
    assert cli.main(["keys", "testnet"]) == (0 if known else 2) and seen == [(77, {9: new})]
    out = capsys.readouterr().out
    assert new not in out and (keys.load("testnet"), config.load()["testnet_account"]) == ((new, 77) if known else (None, None))
    assert known or ("Nothing was saved" in out and "wallet's private key" in out)


def test_an_older_key_still_works_and_says_when_lighter_retires_it(monkeypatch, capsys):
    monkeypatch.setenv("FUZE_NO_KEYRING", "1")
    config.save(dict(config.DEFAULTS))
    answers(monkeypatch, "77", "")
    assert cli.main(["keys", "testnet"]) == 0 and keys.load("testnet") == KEY[2:]
    assert "15 January 2027" in capsys.readouterr().out


def test_a_stored_key_of_the_wrong_length_fails_in_plain_words_before_the_sdk(monkeypatch):
    monkeypatch.setenv("FUZE_NO_KEYRING", "1")
    config.save({**config.DEFAULTS, "testnet_account": 77})
    config.atomic_write(config.home() / "lighter-testnet.key", "ab" * 36)  # stored by an older version
    config.write_json(config.home() / "keys.json", {"testnet": "file"})
    monkeypatch.setitem(sys.modules, "lighter", None)  # the SDK is never reached
    with pytest.raises(RuntimeError) as e:
        lighter_venue.connect(config.load(), "testnet")
    assert "64 hexadecimal" in str(e.value) and "fuze keys testnet" in str(e.value)
    assert "abab" not in str(e.value)


def test_a_refused_key_closes_the_sdk_session(monkeypatch):
    sdk = types.ModuleType("lighter")
    sc = types.ModuleType("lighter.signer_client")
    sc.CreateOrderTxReq = object
    closed = []

    class Session:
        async def close(self):
            closed.append(True)

    class Refuses:
        def __init__(self, **kw):
            self.api_client = Session()  # like the SDK: the HTTP session exists before the key is checked
            raise ValueError("invalid private key length. expected: 40 got: 36")

    sdk.SignerClient = Refuses
    monkeypatch.setitem(sys.modules, "lighter", sdk)
    monkeypatch.setitem(sys.modules, "lighter.signer_client", sc)
    with pytest.raises(RuntimeError) as e:
        lighter_venue.LighterClient("testnet", 77, 4, KEY)
    assert closed == [True] and "64 hexadecimal characters" in str(e.value) and "fuze keys testnet" in str(e.value)


def test_os_keyring_is_used_when_available(monkeypatch):
    store = {}
    fail = types.ModuleType("keyring.backends.fail")
    fail.Keyring = type("Keyring", (), {})
    kr = types.ModuleType("keyring")
    kr.get_keyring = lambda: object()
    kr.set_password = lambda s, u, p: store.__setitem__((s, u), p)
    kr.get_password = lambda s, u: store.get((s, u))
    kr.delete_password = lambda s, u: store.pop((s, u))
    monkeypatch.setitem(sys.modules, "keyring", kr)
    monkeypatch.setitem(sys.modules, "keyring.backends", types.ModuleType("keyring.backends"))
    monkeypatch.setitem(sys.modules, "keyring.backends.fail", fail)
    monkeypatch.delenv("FUZE_NO_KEYRING", raising=False)
    assert keys.save("mainnet", KEY) == "the OS keyring"
    assert store == {("fuze-agent", "lighter-mainnet"): KEY[2:]}
    assert not (config.home() / "lighter-mainnet.key").exists()
    assert keys.state("mainnet") == "set" and keys.load("mainnet") == KEY[2:]
    keys.delete("mainnet")
    assert store == {} and keys.state("mainnet") == "missing"


def test_no_keyring_backend_falls_back_to_a_private_file(monkeypatch):
    fail = types.ModuleType("keyring.backends.fail")
    fail.Keyring = type("Keyring", (), {})
    kr = types.ModuleType("keyring")
    kr.get_keyring = lambda: fail.Keyring()
    monkeypatch.setitem(sys.modules, "keyring", kr)
    monkeypatch.setitem(sys.modules, "keyring.backends", types.ModuleType("keyring.backends"))
    monkeypatch.setitem(sys.modules, "keyring.backends.fail", fail)
    monkeypatch.delenv("FUZE_NO_KEYRING", raising=False)
    assert keys.save("testnet", KEY).endswith("lighter-testnet.key")


def test_sdk_errors_never_quote_the_key(monkeypatch):
    """LighterClient with a stand-in SDK whose errors contain the key."""
    sdk = types.ModuleType("lighter")
    sc = types.ModuleType("lighter.signer_client")
    sc.CreateOrderTxReq = object

    class Refuses:
        def __init__(self, **kw):
            raise ValueError("bad key " + kw["api_private_keys"][4])

    class Mismatch:
        def __init__(self, **kw):
            self.kw = kw

        def check_client(self):
            return "key " + self.kw["api_private_keys"][4] + " does not match"

        async def close(self):
            pass

    monkeypatch.setitem(sys.modules, "lighter", sdk)
    monkeypatch.setitem(sys.modules, "lighter.signer_client", sc)
    for cls in (Refuses, Mismatch):
        sdk.SignerClient = cls
        with pytest.raises(RuntimeError) as e:
            lighter_venue.LighterClient("testnet", 77, 4, KEY)
        assert KEY[2:] not in str(e.value) and "5e5e" not in str(e.value)


def test_chain_id_is_explicit(monkeypatch):
    sdk = types.ModuleType("lighter")
    sc = types.ModuleType("lighter.signer_client")
    sc.CreateOrderTxReq = object
    seen = {}

    class Client:
        def __init__(self, **kw):
            seen.update(kw)

        def check_client(self):
            return None

    sdk.SignerClient = Client
    monkeypatch.setitem(sys.modules, "lighter", sdk)
    monkeypatch.setitem(sys.modules, "lighter.signer_client", sc)
    lighter_venue.LighterClient("testnet", 77, 4, KEY)
    assert (seen["url"], seen["chain_id"]) == ("https://api.testnet.lighter.xyz", 300)
    lighter_venue.LighterClient("mainnet", 5, 4, KEY)
    assert (seen["url"], seen["chain_id"]) == ("https://mainnet.zklighter.elliot.ai", 304)


def test_the_key_never_reaches_logs_status_or_any_mcp_tool(exchanges, signer, caplog, monkeypatch, capsys):
    from fuze.mcp_server import build

    caplog.set_level(logging.DEBUG)
    config.save({**config.load(), "mode": "testnet"})
    clock = lambda: 1010.0  # noqa: E731
    a = Agent(config.load(), home=config.home(), keys=signer.keys, clock=clock, sleep=lambda s: None,
              exchange=LighterVenue(exchanges["testnet"], config.home() / "lighter-testnet.json", clock, "testnet", 77))
    exchanges["testnet"].fill = "half"
    a.handle(json.dumps(signer.envelope(payload(ts=1005.0, expires=1065.0))))
    a.handle(json.dumps(signer.envelope({"bad": KEY})))
    cli.main(["status"])
    cli.main(["check"])
    cli.main(["keys"])
    cli.main(["mode"])
    app = build()
    outputs = []
    for name, args in [("status", {}), ("signal", {}), ("trades", {"n": 50}), ("setup_check", {}),
                       *[("docs", {"topic": t}) for t in ("modes", "setup", "safety", "status")]]:
        res = asyncio.run(app.call_tool(name, args))
        outputs.append("".join(c.text for c in res.content))
    files = "".join(p.read_text(errors="ignore") for p in config.home().iterdir()
                    if p.is_file() and p.name != "lighter-testnet.key" and p.name != "lighter-mainnet.key")
    seen = caplog.text + capsys.readouterr().out + "".join(outputs) + files
    assert KEY[2:] not in seen and KEY[2:12] not in seen
    assert json.loads(outputs[0])["api_key"] == {"testnet": "set", "mainnet": "set"}  # "set", and nothing more


def test_no_mcp_tool_takes_a_key_or_changes_the_mode():
    from fuze.mcp_server import build

    tools = asyncio.run(build().list_tools())
    for t in tools:
        props = set(t.input_schema.get("properties", {}))
        assert not {"key", "api_key", "secret", "mode", "account", "private_key"} & props
        assert "mode" not in t.name and "key" not in t.name
