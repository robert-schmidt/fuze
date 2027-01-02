"""`fuze ui`: what the page shows, and the guards around a process that sits next to the API key."""

import asyncio
import http.client
import json
import re
import socket
import subprocess
import sys
import threading
import time
from importlib import resources

import pytest
from ui_fixture import SECRET, mainnet_home

from fuze import config, ui


@pytest.fixture
def page():
    httpd = ui.make_server(0)  # any free port, still 127.0.0.1 only
    threading.Thread(target=httpd.serve_forever, args=(0.05,), daemon=True).start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()


def get(httpd, path="/", host=None, method="GET"):
    port = httpd.server_address[1]
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.putrequest(method, path, skip_host=True)
    c.putheader("Host", host if host is not None else f"127.0.0.1:{port}")
    c.endheaders()
    r = c.getresponse()
    body = r.read()
    c.close()
    return r, body


def dead_pid() -> int:
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    return p.pid


# --- what it shows -----------------------------------------------------------------------------------------------

def test_mainnet_running_snapshot(fuze_home):
    mainnet_home()
    d = ui.snapshot()
    assert d["agent"]["state"] == "running" and d["agent"]["running"]
    assert d["mode"] == {**d["mode"], "name": "mainnet", "trading": "mainnet", "real_money": True, "mismatch": False}
    assert d["mode"]["explorer"] == "https://app.lighter.xyz/explorer/accounts/281474"
    assert d["account"]["balance"] == 2431.8 and d["account"]["today"] == pytest.approx(-28.2)
    btc, eth = d["positions"]
    assert (btc["side"], eth["side"]) == ("short", "long")
    assert btc["usd"] == pytest.approx(0.0743 * 58520) and btc["result"] == pytest.approx(-0.0743 * (58520 - 58911))
    # each position with the call it is held under: its pair, horizon, entries and what it loses at its stop
    assert btc == {**btc, "call": 796, "horizon": 1, "tp": 58029.0, "sl": 59180.0, "protected": True, "risk": 2.02,
                   "entries": 2, "adds": 1, "max_adds": 3, "repeats": 2, "moved": False}
    assert eth == {**eth, "call": 795, "horizon": 5, "tp": 1713.3, "sl": 1588.08, "protected": True, "risk": 1.46,
                   "entries": 1, "adds": 0, "max_adds": 0, "repeats": 1}  # its own wider pair, no adds above 1
    assert [k["name"] for k in d["signal"]["calls"]] == ["Bitcoin", "Ether", "HYPE"]
    assert d["signal"]["calls"][0] == {"coin": "BTC", "name": "Bitcoin", "side": "short", "confidence": 0.58,
                                       "repeats": 2, "open_px": 58911.0, "tp": 58029.0, "sl": 59180.0, "id": 796,
                                       "activity": 71, "speed": 88, "opened": pytest.approx(time.time() - 3 * 3600, abs=60),
                                       "px": 58520.0, "agent": {"do": "held", "why": "holds it at horizon 1, under its "
                                                                "own take profit and stop loss from its own average "
                                                                "entry: it adds by your add rule when the call "
                                                                "repeats, and closes when the call ends. No moving "
                                                                "stop: the call opened in a busy, fast market."}}
    assert d["signal"]["calls"][1]["speed"] is None  # the signal does not say
    assert d["signal"]["calls"][1]["agent"] == {"do": "held", "why": "holds it at horizon 5, under its own take "
                                                                     "profit and stop loss."}
    assert d["signal"]["prices"][0] == {"coin": "BTC", "name": "Bitcoin", "px": 58520.0, "activity": 63}
    assert not {"targets", "scalps"} & set(d["signal"]) and "shorts" not in d
    assert (d["limits"]["risk_per_trade"], d["limits"]["max_adds"], d["limits"]["horizon"]) == (0.5, 3, 1)
    assert d["limits"]["values"]["coins"] == "BTC, ETH, HYPE, LIT, SOL, ZEC"
    assert d["limits"]["exposure_usd"] == pytest.approx(3 * 2431.8)
    assert d["limits"]["example"].startswith("With $2,432, a call at confidence 0.52 with its stop loss 2% away opens")
    assert (d["signal"]["follows"], d["signal"]["no_slow"]) == ("short-term", False)  # horizon 1: our short-term calls
    assert "REAL money" in d["signal"]["note"] and d["signal"]["fresh"] and d["signal"]["origin"] == "agent"
    assert d["keys"]["mainnet"]["key"] == "set" and d["rehearsal"] == "passed"
    assert d["limits"]["daily"]["used"] == pytest.approx(28.2 / 123)
    links = [t["link"] for t in d["trades"]]
    assert links[0] is None and links[1].startswith("https://app.lighter.xyz/explorer/logs/")  # evil link dropped


def test_margin_is_the_value_at_the_entry_over_the_market_leverage(fuze_home):
    mainnet_home()
    d = ui.snapshot()
    btc, eth = d["positions"]
    assert (btc["lev"], eth["lev"]) == (ui.leverage("BTC"), ui.leverage("ETH")) == (50, 50)
    assert btc["margin"] == pytest.approx(0.0743 * 58911 / 50) and eth["margin"] == pytest.approx(0.652 * 1630.1 / 50)
    assert d["account"]["margin"] == pytest.approx(btc["margin"] + eth["margin"])
    assert d["account"]["margin_pct"] == pytest.approx(d["account"]["margin"] / 2431.8 * 100)
    assert [ui.leverage(c) for c in ("HYPE", "LIT", "SOL", "ZEC")] == [20, 5, 25, 20]  # sizing.MAX_LEVERAGE
    st = config.read_json(fuze_home / "status.json")
    st["account"]["positions"], st["book"] = {"HYPE": -3.0}, {"HYPE": {"mark": 34.0}}  # no entry known: at the price
    config.write_json(fuze_home / "status.json", st)
    hype, = ui.snapshot()["positions"]
    assert hype["margin"] == pytest.approx(3 * 34.0 / 20) and hype["call"] is None and hype["tp"] is None
    st["account"]["leverage"] = {"HYPE": 10, "BTC": "x"}  # the market leverage as the agent's account read gives it
    config.write_json(fuze_home / "status.json", st)
    hype, = ui.snapshot()["positions"]
    assert (hype["lev"], hype["margin"]) == (10, pytest.approx(3 * 34.0 / 10))


def test_what_the_agent_does_with_each_call(fuze_home):
    mainnet_home()

    def verdicts(**cfg):
        if cfg:
            config.save({**config.load(), **cfg})
        return {k["coin"]: k["agent"] for k in ui.snapshot()["signal"]["calls"]}

    hype = verdicts()["HYPE"]
    assert hype == {"do": "skipped", "why": "does not open it: it opened at activity 12, under your lowest of 20."}
    assert verdicts(activity_min=0, coins=["BTC", "ETH", "LIT"])["HYPE"]["why"] == \
        "does not follow it: HYPE is not among your markets."
    assert verdicts(coins=["BTC", "ETH", "HYPE", "LIT", "SOL", "ZEC"])["HYPE"] == {
        "do": "", "why": "does not hold it right now; its last step, at the top of this page, says why."}
    assert verdicts(confidence_min=0.53)["HYPE"] == {  # the call carries 0.52
        "do": "skipped", "why": "does not open it: it opened at confidence 0.52, under your lowest of 0.53."}
    assert verdicts()["ETH"]["do"] == "held" and ui.snapshot()["limits"]["confidence_min"] == 0.53  # it carries 0.51
    mem = config.read_json(fuze_home / "state.json")
    config.write_json(fuze_home / "state.json", {**mem, "calls": {**mem["calls"], "HYPE": {"id": 797, "h": 1}}})
    assert verdicts()["HYPE"]["do"] == ""  # taken a moment ago, its position not shown yet
    config.write_json(fuze_home / "state.json", mem)
    assert verdicts(confidence_min=0.52)["HYPE"]["do"] == ""
    st = config.read_json(fuze_home / "status.json")
    st["waiting"] = {"HYPE call": "HYPE: call 797 waits for the price to reach 34.22 (your wait of 0.3%)."}
    config.write_json(fuze_home / "status.json", st)
    assert verdicts(scalp_wait=0.3)["HYPE"] == {"do": "waiting", "why": "waits to open it until the price reaches "
                                                                        "34.2224, your wait of 0.3% from the call's price."}
    mem = config.read_json(fuze_home / "state.json")
    mem["done"] = {"HYPE": 797}  # its own take profit or stop loss filled in this account
    config.write_json(fuze_home / "state.json", mem)
    assert verdicts()["HYPE"]["do"] == "closed"
    mem["done"] = {}
    config.write_json(fuze_home / "state.json", mem)
    (fuze_home / "PAUSE").touch()
    assert verdicts(scalp_wait=0.0)["HYPE"] == {"do": "off", "why": "does not open it while PAUSE is on."}
    (fuze_home / "PAUSE").unlink()
    st["signal"]["calls"][2]["sl"] = 35.0  # 2.6% from the price: not opened
    config.write_json(fuze_home / "status.json", st)
    assert verdicts()["HYPE"]["why"] == "does not open it: its stop loss is more than 2.5% from its price."
    st["signal"]["calls"][1]["id"] = 799  # a new Ether call while the horizon-5 position from 795 is held
    config.write_json(fuze_home / "status.json", st)
    assert verdicts()["ETH"]["why"] == ("does not follow it: your position from call 795 is held at horizon 5 until "
                                        "its own take profit or stop loss fills.")


def test_above_1_the_page_shows_our_slow_calls_and_what_the_agent_does_with_each(fuze_home):
    mainnet_home()
    config.save({**config.load(), "horizon": 10})
    sig = ui.snapshot()["signal"]
    assert (sig["follows"], sig["no_slow"], sig["calls"]) == ("slow", True, [])  # this message carries no `slow`
    st, mem = config.read_json(fuze_home / "status.json"), config.read_json(fuze_home / "state.json")
    slow = {"coin": "BTC", "id": 1700000000, "side": "short", "confidence": 0.5, "px": 61000.0, "stop": 0.15,
            "repeats": 1, "opened": time.time() - 86400}
    st["signal"]["slow"] = [slow]
    config.write_json(fuze_home / "status.json", st)
    k, = ui.snapshot()["signal"]["calls"]  # the slow call instead of the three short-term ones
    assert k == {**k, "coin": "BTC", "side": "short", "id": 1700000000, "open_px": 61000.0, "stop": 0.15, "tp": None,
                 "sl": None, "activity": None, "px": 58520.0}
    assert k["agent"]["why"] == "does not hold it right now; its last step, at the top of this page, says why."
    st["protected"].pop("BTC")  # the agent opened it: one entry, no pair of its own
    st["account"]["brackets"].pop("BTC")
    config.write_json(fuze_home / "status.json", st)
    mem["calls"]["BTC"] = {"id": 1700000000, "side": "short", "h": 10, "seen": 1, "adds": 0, "units": -0.0743,
                           "risk": 1.0, "slow": True, "on": True}
    config.write_json(fuze_home / "state.json", mem)
    d = ui.snapshot()
    assert d["signal"]["calls"][0]["agent"] == {"do": "held", "why": "holds it with no take profit or stop loss of "
                                                "its own: the emergency stop rests for it, and it closes when the "
                                                "call ends."}
    btc = d["positions"][0]
    assert btc == {**btc, "call": 1700000000, "horizon": 10, "slow": True, "tp": None, "repeats": None, "risk": 1.0}
    st["account"]["positions"].pop("BTC")  # its emergency stop filled: that call is over here
    config.write_json(fuze_home / "status.json", st)
    mem["done"] = {"BTC": 1700000000}
    config.write_json(fuze_home / "state.json", mem)
    assert ui.snapshot()["signal"]["calls"][0]["agent"]["do"] == "closed"


def test_positions_without_the_agents_memory(fuze_home):
    mainnet_home()
    (fuze_home / "state.json").unlink()  # an agent before 0.11.0 kept no calls: the pairs say what is held
    btc, eth = ui.snapshot()["positions"]
    assert (btc["call"], btc["risk"], btc["entries"], btc["horizon"]) == (796, 2.02, None, 1)
    assert (eth["call"], eth["horizon"]) == (795, 5)
    mainnet_home()
    mem = config.read_json(fuze_home / "state.json")
    mem["mode"] = "testnet"  # notes about another account: not used
    mem["calls"]["BTC"]["risk"] = 9.9
    config.write_json(fuze_home / "state.json", mem)
    assert ui.snapshot()["positions"][0]["risk"] == 2.02


def test_the_page_shows_what_the_signal_asks_for_next_to_what_is_held(fuze_home):
    mainnet_home()
    st = config.read_json(fuze_home / "status.json")
    st.update(wanted={"BTC": -0.0743, "ETH": 0.0}, min_change_usd=48.6)
    config.write_json(fuze_home / "status.json", st)
    d = ui.snapshot()
    btc = next(r for r in d["asked"]["rows"] if r["coin"] == "BTC")
    assert btc["asked_usd"] == btc["held_usd"] and not btc["under_min_change"]
    assert any(line.startswith("BTC: the agent aims for short $") for line in d["asked"]["lines"])
    assert any(line.startswith("ETH: the agent aims for none, you hold long $") for line in d["asked"]["lines"])
    assert not any(line.startswith(("HYPE", "LIT", "SOL", "ZEC")) for line in d["asked"]["lines"])  # nothing either way
    assert d["asked"]["min_change"] == 48.6


def test_states_without_a_running_agent(fuze_home):
    config.save(dict(config.DEFAULTS))
    assert ui.snapshot()["agent"]["state"] == "never"
    mainnet_home(pid=dead_pid())
    d = ui.snapshot()
    assert d["agent"]["state"] == "stopped" and d["positions"][0]["call"] == 796
    mainnet_home()
    (fuze_home / "PAUSE").touch()
    assert ui.snapshot()["agent"]["state"] == "paused"
    (fuze_home / "FLATTEN").touch()
    assert ui.snapshot()["agent"]["state"] == "flatten"
    assert ui.snapshot(now=time.time() + 60)["agent"]["state"] == "stopped"  # no step for a minute


def test_what_is_not_known_is_not_shown_as_a_fact(fuze_home):
    """No account read since the start: not "nothing held". Settings that cannot be read: no verdict by the standard ones."""
    mainnet_home()
    st = config.read_json(fuze_home / "status.json")
    config.write_json(fuze_home / "status.json", {**st, "account": None, "note": "The exchange lacks a market."})
    d = ui.snapshot()
    assert d["account"]["unknown"] and d["account"]["exposure"] is None and d["positions"] == []
    assert d["signal"]["note"] == "The exchange lacks a market."  # the agent's own, while it runs
    config.write_json(fuze_home / "status.json", {**st, "limits": {"max_adds": 1, "max_x": 1.5}})
    assert not ui.snapshot()["account"]["unknown"]
    (fuze_home / "config.json").write_text("{not json")
    d = ui.snapshot()
    does = {k["coin"]: k["agent"] for k in d["signal"]["calls"]}
    assert d["mode"]["name"] == "mainnet" and not d["mode"]["mismatch"]  # the last settings the agent could read
    assert (d["limits"]["max_adds"], d["limits"]["max_x"]) == (1, 1.5)
    assert d["config_error"] and does["BTC"]["do"] == "held" and does["HYPE"]["why"].startswith("decides by the last settings it could read")


def test_the_page_reads_the_signal_when_the_agent_is_not_running(fuze_home):
    config.save(dict(config.DEFAULTS))
    seen = []
    msg = {"v": 5, "seq": 9, "rev": 3, "ts": time.time() - 1, "expires": time.time() + 59, "source": "mainnet",
           "state": "live", "prices": {"BTC": 60000.0}, "activity": {}, "calls": [], "why": "x"}
    peeker = ui.Peeker(lambda server: seen.append(server) or msg)
    d = ui.snapshot(peeker=peeker)
    assert d["signal"]["origin"] == "page" and d["signal"]["rev"] == 3 and seen == ["https://fuze.trade"]
    ui.snapshot(peeker=peeker)
    assert len(seen) == 1  # at most every PEEK_S seconds
    assert not (fuze_home / "guard.json").exists()  # the agent's replay guard is not touched


def test_no_key_and_no_key_file_in_the_json(fuze_home, page):
    mainnet_home(key_file=True)
    assert (fuze_home / "lighter-mainnet.key").read_text() == SECRET
    r, body = get(page, "/api/status")
    text = body.decode()
    assert r.status == 200 and json.loads(text)["keys"]["mainnet"]["key"] == "set"
    assert SECRET not in text and ".key" not in text and "lighter-mainnet" not in text


# --- the server's guards -----------------------------------------------------------------------------------------

def test_binds_loopback_only_and_serves_the_fixed_files(page):
    assert page.server_address[0] == "127.0.0.1"
    for path, (_, ctype) in ui.FILES.items():
        r, body = get(page, path)
        assert r.status == 200 and r.getheader("Content-Type") == ctype and body
        assert r.getheader("Content-Security-Policy").startswith(
            "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
            "font-src 'self'")
        assert r.getheader("X-Content-Type-Options") == "nosniff" and r.getheader("Server") == "fuze"
        assert "frame-ancestors 'none'" in r.getheader("Content-Security-Policy")  # no other page may frame it
        assert r.getheader("X-Frame-Options") == "DENY"
    r, _ = get(page, "/nothing-here")
    assert r.status == 404 and r.getheader("X-Frame-Options") == "DENY"


@pytest.mark.parametrize("host", ["evil.example", "evil.example:{port}", "127.0.0.1", "127.0.0.1:1",
                                  "localhost.evil.example:{port}", ""])
def test_wrong_host_is_refused(page, host):  # DNS rebinding: another site's name pointed at 127.0.0.1
    r, body = get(page, "/api/status", host=host.format(port=page.server_address[1]))
    assert r.status == 421 and b"balance" not in body


def test_localhost_name_is_accepted(page):
    assert get(page, "/api/ping", host=f"localhost:{page.server_address[1]}")[0].status == 200


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"])
def test_get_only(page, method):
    r, _ = get(page, "/api/status", method=method)
    assert r.status == 405 and r.getheader("Allow") == "GET"


@pytest.mark.parametrize("path", ["/../../etc/passwd", "/static/index.html", "/%2e%2e/config.json", "/config.json",
                                  "/status.json", "/index.html/..", "//etc/passwd", "/api/status/../../x"])
def test_nothing_outside_the_fixed_list(page, path):
    assert get(page, path)[0].status == 404


def test_query_string_is_ignored(page):
    r, body = get(page, "/app.js?file=../../config.json")
    assert r.status == 200 and body == (resources.files("fuze") / "static" / "app.js").read_bytes()


def test_static_files_have_no_inline_code_and_load_nothing_from_elsewhere():
    root = resources.files("fuze") / "static"
    html, css, js = ((root / n).read_text() for n in ("index.html", "app.css", "app.js"))
    assert re.findall(r"<script[^>]*>", html) == ['<script src="/app.js" defer>']
    assert "<style" not in html and " style=" not in html and not re.search(r"\son[a-z]+=", html)
    assert all(u.startswith("/") for u in re.findall(r'(?:src|href)="([^"]*)"', html)
               if not u.startswith(("https://fuze.trade", "https://docs.fuze.trade", "#")))
    assert re.findall(r'<link[^>]*href="([^"]*)"', html) == ["/favicon.svg", "/app.css", "/archivo.woff2"]
    assert "http" not in css and "@import" not in css
    assert re.findall(r"fetch\(([^,)]*)", js) == ['"/api/status"']
    assert "innerHTML" not in js and "eval" not in js and "localStorage" not in js
    assert set(ui.FILES.values()) <= {(n, t) for n, t in ui.FILES.values() if (root / n).is_file()}
    assert (root / "archivo-OFL.txt").read_text().count("SIL Open Font License") >= 2


# --- starting it -------------------------------------------------------------------------------------------------

def test_port_taken_says_so(fuze_home, capsys):
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen()
    port = s.getsockname()[1]
    try:
        assert ui.serve(port) == 2
    finally:
        s.close()
    assert f"Port {port} on 127.0.0.1 is taken" in capsys.readouterr().out


def test_an_older_page_left_open_over_an_update_is_named(fuze_home, page, capsys, monkeypatch):
    port = page.server_address[1]
    assert ui.probe(port) == ui.__version__ and ui.serve(port) == 2
    assert "already running" in capsys.readouterr().out
    monkeypatch.setattr(ui, "probe", lambda port: "0.29.0")
    assert ui.serve(port) == 2 and "another version, 0.29.0, is still running" in capsys.readouterr().out


def test_port_out_of_range(capsys):
    from fuze.cli import main
    assert main(["ui", "--port", "80"]) == 2
    assert "1024 to 65535" in capsys.readouterr().out


def test_no_option_to_bind_elsewhere():
    from fuze.cli import main
    with pytest.raises(SystemExit):
        main(["ui", "--host", "0.0.0.0"])


def test_mcp_ui_tool_reports_address_and_state(fuze_home, page, monkeypatch):
    from fuze.mcp_server import build

    def call():
        res = asyncio.run(build().call_tool("ui", {}))
        return json.loads(res.content[0].text)

    config.ensure_home()
    config.write_json(fuze_home / "ui.json", {"port": 1})  # out of range: the default address
    real = ui.probe
    monkeypatch.setattr(ui, "probe", lambda port: False)  # whatever runs on this machine's 3893
    d = call()
    assert d["address"] == "http://127.0.0.1:3893" and not d["running"] and "fuze ui --open" in d["say"]
    monkeypatch.setattr(ui, "probe", real)
    port = page.server_address[1]
    config.write_json(fuze_home / "ui.json", {"port": port, "pid": 1})
    d = call()
    assert d["running"] and d["address"] == f"http://127.0.0.1:{port}"


def test_agent_writes_what_the_page_needs(fuze_home):
    from test_agent import Server, run_agent

    st = run_agent(fuze_home, Server(stream=False), lambda s: (s.get("signal") or {}).get("seq") == 1)
    assert st["started"] and st["book"]["BTC"]["entry"] > 0 and st["book"]["BTC"]["mark"] > 0
    assert st["protected"]["BTC"]["id"] == 7 and st["protected"]["BTC"]["risk"] == 1.5 and st["day"]
    assert (st["limits"]["risk_per_trade"], st["limits"]["max_adds"]) == (1.0, 3) and "risk_allowed" not in st["limits"]
    assert st["limits"]["coins"] == ["BTC", "ETH", "HYPE", "LIT", "SOL", "ZEC"]
    mem = config.read_json(fuze_home / "state.json")  # the page reads each call's horizon, adds and risk from here
    assert mem["mode"] == st["mode"] and mem["calls"]["BTC"]["id"] == 7
    assert {"h", "adds", "risk"} <= set(mem["calls"]["BTC"]) and mem["calls"]["BTC"]["adds"] == 0


def test_a_status_written_by_0_5_0_still_shows_its_pair(fuze_home):
    mainnet_home()
    st = config.read_json(fuze_home / "status.json")
    st["protected"], st["account"]["brackets"] = st["protected"]["BTC"], [796]  # 0.5.0's form
    config.write_json(fuze_home / "status.json", st)
    (fuze_home / "state.json").unlink()
    d = ui.snapshot()
    assert d["positions"][0]["coin"] == "BTC" and d["positions"][0]["call"] == 796 and d["positions"][0]["protected"]


def test_the_page_has_each_activity_score_the_range_and_what_waits_for_it(fuze_home):
    mainnet_home()
    d = ui.snapshot()
    assert {t["coin"]: t["activity"] for t in d["signal"]["prices"]} == {"BTC": 63, "ETH": 48, "HYPE": 12, "LIT": 31,
                                                                         "SOL": None, "ZEC": 55}  # not known: none shown
    assert [k["activity"] for k in d["signal"]["calls"]] == [71, 48, 12]
    assert (d["limits"]["activity_min"], d["limits"]["activity_max"]) == (20, 100)
    assert d["signal"]["calls"][2]["activity"] == 12 and d["signal"]["calls"][2]["agent"]["do"] == "skipped"
    assert "The HYPE call opened at activity 12, under your lowest of 20: not followed." in d["agent"]["reason"]
    st = config.read_json(fuze_home / "status.json")
    wait = "HYPE: call 797 waits for the price to reach 34.22 (your wait of 0.3%)."
    st["waiting"] = {"HYPE call": wait}
    config.write_json(fuze_home / "status.json", st)
    assert ui.snapshot()["asked"]["waiting"] == {"HYPE": wait}
    st["waiting"] = {"HYPE": ["not text"], "DOGE": "x", "BTC": "<b>" + "y" * 900}  # a damaged file: text only, cut
    config.write_json(fuze_home / "status.json", st)
    w = ui.snapshot()["asked"]["waiting"]
    assert set(w) == {"BTC"} and len(w["BTC"]) == 400
    js = (ui.resources.files("fuze") / "static" / "app.js").read_text()
    assert '"Activity"' in js and "Activity allowed" in js and "Lowest confidence" in js


def test_every_term_has_its_help(fuze_home):
    """A "?" next to each term opens its help: one popover per term, shown on hover and on tap (no inline markup)."""
    js = (ui.resources.files("fuze") / "static" / "app.js").read_text()
    css = (ui.resources.files("fuze") / "static" / "app.css").read_text()
    tips = dict(re.findall(r"^  (\w+): \"([^\"]+)\",$", js, re.M))
    for k in ("conf", "act", "speed", "risk", "adds", "horizon", "size", "margin", "entry", "tpsl", "entries", "repeats",
              "callpx", "calltpsl", "addrule", "trail",
              "res", "riskstop", "maxx", "daily", "ceiling", "cap", "markets", "actrange", "stale", "wait", "held",
              "margins", "rev", "guard", "aim", "confmin"):
        assert len(tips.get(k, "")) > 60, k
        assert re.search(rf'(?:help\("{k}"|"{k}"[,\]])', js), f"{k} is never shown"
    words = " ".join(tips.values()).lower()
    assert not any(w in words for w in ("copies", "copy", "not yet", "proven", "audited", "guarantee"))
    assert "popovertarget" in js and "showPopover" in js and "hidePopover" in js and 'matchMedia("(hover: hover)")' in js
    assert ".hq{" in css and ".tipbox{" in css and "@supports (position-area:bottom)" in css
