import json
import logging
import threading
import time
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from conftest import TEST_KEYS, VECTORS
from fuze import config
from fuze.agent import Agent, ScrubHex, opener


def test_hex_scrubbing_filter():
    rec = logging.LogRecord("fuze", logging.INFO, __file__, 1, "key %s and 0x%s ok", ("ab" * 32, "1f" * 20), None)
    ScrubHex().filter(rec)
    msg = rec.getMessage()
    assert "abab" not in msg and "1f1f" not in msg and msg.count("[hex removed]") == 2 and msg.endswith("ok")
    rec = logging.LogRecord("fuze", logging.INFO, __file__, 1, "seq 42 price 60000.5 deadbeef", None, None)
    ScrubHex().filter(rec)
    assert rec.getMessage() == "seq 42 price 60000.5 deadbeef"  # short hex and numbers stay


class Server:
    """A local FUZE server serving the published test vectors."""

    def __init__(self, stream=True, redirect=False):
        events = [VECTORS["tampered"]] + VECTORS["valid"]

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if redirect:
                    self.send_response(302)
                    self.send_header("Location", "http://example.com/")
                    self.end_headers()
                elif self.path == "/v5/stream" and stream:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    for i, e in enumerate(events):
                        self.wfile.write(f"id: {i}\ndata: {json.dumps(e)}\n\n".encode())
                elif self.path == "/v5/signal":
                    body = json.dumps(VECTORS["valid"][0]).encode()
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    self.send_error(404)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()


ONE = 0.01 * 1000 / 0.007 * 1.5 / 60000  # one entry of the vectors' call on $1,000 at risk per trade 1%


def run_agent(fuze_home, server, until):
    cfg = config.validate({"server": server.url, "risk_per_trade": 1.0})
    agent = Agent(cfg, home=config.ensure_home(), keys=TEST_KEYS, clock=lambda: 1010.0)
    stop = threading.Event()
    t = threading.Thread(target=agent.run, args=(stop,), daemon=True)
    t.start()
    deadline = time.time() + 10
    while time.time() < deadline and not until(config.read_json(fuze_home / "status.json") or {}):
        time.sleep(0.05)
    stop.set()
    t.join(5)
    server.httpd.shutdown()
    return config.read_json(fuze_home / "status.json")


def test_end_to_end_stream(fuze_home):
    st = run_agent(fuze_home, Server(), lambda s: (s.get("signal") or {}).get("seq") == 3)
    assert st["signal"]["rev"] == 2 and st["mode"] == "simulation"
    acct = st["account"]
    # revision 2: our Bitcoin call closed, and with it the position
    assert not any(acct["positions"].values())
    assert acct["brackets"] == {}
    trades = [json.loads(x) for x in (fuze_home / "trades.jsonl").read_text().splitlines()]
    assert [(t["coin"], t["units"]) for t in trades] == [("BTC", pytest.approx(-ONE)), ("BTC", pytest.approx(ONE))]
    assert config.read_json(fuze_home / "guard.json") == {"ts": st["signal"]["ts"]}


def test_end_to_end_polling_fallback(fuze_home):
    st = run_agent(fuze_home, Server(stream=False), lambda s: (s.get("signal") or {}).get("seq") == 1)
    assert st["account"]["positions"]["BTC"] == pytest.approx(-ONE)
    assert st["account"]["brackets"] == {"BTC": 7}


def test_redirects_are_not_followed():
    s = Server(redirect=True)
    with pytest.raises(urllib.error.HTTPError):
        opener().open(s.url + "/v4/signal", timeout=5)
    s.httpd.shutdown()


def test_tls_certificate_is_checked(tmp_path):
    import datetime
    import ssl

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(1).not_valid_before(now).not_valid_after(now + datetime.timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), False).sign(key, hashes.SHA256()))
    (tmp_path / "c.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (tmp_path / "k.pem").write_bytes(key.private_bytes(serialization.Encoding.PEM,
                                                       serialization.PrivateFormat.PKCS8,
                                                       serialization.NoEncryption()))
    s = Server()
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(tmp_path / "c.pem", tmp_path / "k.pem")
    s.httpd.socket = ctx.wrap_socket(s.httpd.socket, server_side=True)
    with pytest.raises(urllib.error.URLError, match="CERTIFICATE_VERIFY_FAILED"):
        opener().open(f"https://localhost:{s.httpd.server_address[1]}/v4/signal", timeout=5)
    s.httpd.shutdown()


def test_lowering_a_limit_shrinks_the_held_position_on_the_next_step(fuze_home, signer):
    """`fuze limits` / MCP lower_limits write config.json; the running agent applies a lower cap on its next step
    (seconds), on the same signal revision, and writes what it aims for next to what is held."""
    from conftest import payload
    config.save({**config.DEFAULTS, "risk_per_trade": 1.0})
    now = [1010.0]
    agent = Agent(home=config.ensure_home(), keys=signer.keys, clock=lambda: now[0])
    agent.handle(json.dumps(signer.envelope(payload(seq=1))))
    assert agent.acct["positions"]["BTC"] == pytest.approx(-ONE)
    config.save({**config.load(), "max_position_usd": 1000.0})  # what `fuze limits --max-position-usd 1000` does
    now[0] = 1015.0
    agent.handle(json.dumps(signer.envelope(payload(seq=2, ts=1015.0, expires=1075.0))))  # same revision
    assert agent.acct["positions"]["BTC"] == pytest.approx(-1000 / 60000)
    st = config.read_json(fuze_home / "status.json")
    assert "limits changed" in st["reason"] and st["wanted"]["BTC"] == pytest.approx(-1000 / 60000)
    assert st["min_change_usd"] == pytest.approx(20.0, rel=1e-2)


def test_log_lines_reach_only_the_scrubbing_handler():
    """Lighter's SDK configures the root logger; a line passed on to it would print twice, the second time unscrubbed."""
    import logging
    from fuze import agent
    before = list(agent.log.handlers)
    try:
        agent.setup_logging()
        assert agent.log.propagate is False
    finally:
        agent.log.handlers[:] = before
        agent.log.propagate = True


def test_the_moving_stop_and_an_add_in_profit_are_followed(fuze_home, signer):
    """The pair rests at the call's distances from the agent's own fill; the moving stop lifts it on the same revision
    once 50 bps in profit; a repeat in profit adds one entry and the stop goes to the new average entry; the price
    coming back through it closes the position, and the call is not opened again."""
    from conftest import call, payload
    config.save({**config.DEFAULTS, "risk_per_trade": 1.0, "max_x": 25.0, "add_from_bps": 50.0})  # adds in profit from +50
    now = [1010.0]
    agent = Agent(home=config.ensure_home(), keys=signer.keys, clock=lambda: now[0])

    def step(seq, rev, px, repeats):
        now[0] = 1005.0 + 5 * seq
        agent.handle(json.dumps(signer.envelope(payload(
            seq=seq, rev=rev, ts=now[0], expires=now[0] + 60, prices={"BTC": px, "ETH": 2000.0},
            call=call(repeats=repeats, tp=59100.0, sl=60600.0)))))

    def pair():
        return agent.memory["prots"]["BTC"]["tp"], agent.memory["prots"]["BTC"]["sl"]

    step(1, 1, 60000.0, 1)  # short, the call's stop 1% above its price: $1,500 at confidence 0.55
    first, e = agent.acct["positions"]["BTC"], agent.entries()["BTC"]
    assert first == pytest.approx(-0.025) and e < 60000.0  # the simulation fills a little worse than the price
    assert pair() == (pytest.approx(e * 0.985), pytest.approx(e * 1.01))  # from its own entry, not the call's price
    step(2, 1, 59640.0, 1)  # the same revision, about 59 bps in profit: the stop keeps 25
    assert pair()[1] == pytest.approx(e * 0.9975) and agent.acct["positions"]["BTC"] == first
    step(3, 2, 59640.0, 2)  # our algorithm makes the call again, the position in profit: one entry more
    both, avg = agent.acct["positions"]["BTC"], agent.entries()["BTC"]
    assert both == pytest.approx(first - 0.01 * 1000 / 0.01 * 1.5 / 59640, rel=1e-2) and e > avg > 59640.0  # balance: with its gain
    assert pair() == (pytest.approx(avg * 0.985), pytest.approx(avg)) and agent.memory["prots"]["BTC"]["units"] == both
    step(4, 2, avg + 30, 2)  # the price comes back through the stop at the new average entry
    assert agent.acct["brackets"] == {} and not agent.acct["positions"].get("BTC")
    step(5, 2, 59700.0, 2)  # still the same call: it stays closed
    assert agent.acct["brackets"] == {} and not agent.acct["positions"].get("BTC")


def test_a_new_revision_keeps_the_resting_pair(fuze_home, signer):
    """A new revision for another coin leaves Bitcoin's size and its resting pair as they are (sizes are fixed when an
    entry is taken); the moving stop still replaces it."""
    from conftest import call, payload
    config.save({**config.DEFAULTS, "risk_per_trade": 1.0})
    now = [1010.0]
    agent = Agent(home=config.ensure_home(), keys=signer.keys, clock=lambda: now[0])
    calls, place = [], agent.ex.protect
    agent.ex.protect = lambda *a: (calls.append(a), place(*a))[1]
    eth = call(coin="ETH", id=9, side="long", confidence=0.5, px=2000.0, tp=2020.0, sl=1980.0)

    def step(seq, rev, px, with_eth):
        now[0] = 1005.0 + 5 * seq
        agent.handle(json.dumps(signer.envelope(payload(
            seq=seq, rev=rev, ts=now[0], expires=now[0] + 60, prices={"BTC": px, "ETH": 2000.0},
            calls=[call(tp=59100.0, sl=60600.0)] + ([eth] if with_eth else [])))))

    step(1, 1, 60000.0, False)
    step(2, 2, 60130.0, True)  # another coin changed: a new revision
    step(3, 3, 59870.0, False)
    assert len([a for a in calls if a[0] == "BTC"]) == 1 and agent.acct["brackets"] == {"BTC": 7}
    step(4, 3, 59450.0, False)  # about 91 bps in profit: the moving stop keeps 50
    assert len([a for a in calls if a[0] == "BTC"]) == 2
    assert agent.memory["prots"]["BTC"]["sl"] == pytest.approx(agent.entries()["BTC"] * 0.995)
