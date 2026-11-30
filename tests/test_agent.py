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
                elif self.path == "/v3/stream" and stream:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    for i, e in enumerate(events):
                        self.wfile.write(f"id: {i}\ndata: {json.dumps(e)}\n\n".encode())
                elif self.path == "/v3/signal":
                    body = json.dumps(VECTORS["valid"][0]).encode()
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    self.send_error(404)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()


def run_agent(fuze_home, server, until):
    cfg = config.validate({"server": server.url})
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
    # revision 2: the Bitcoin short-term trade closed, its trend part stays; LIT's $2 is under the smallest change
    assert acct["positions"] == {"BTC": pytest.approx(-0.001, rel=1e-3), "ETH": pytest.approx(-0.02)}
    assert acct["brackets"] == {}
    trades = [json.loads(x) for x in (fuze_home / "trades.jsonl").read_text().splitlines()]
    assert [(t["coin"], t["units"]) for t in trades] == [
        ("BTC", pytest.approx(-0.003)), ("ETH", pytest.approx(-0.02)), ("BTC", pytest.approx(0.002, rel=1e-3))]
    assert config.read_json(fuze_home / "guard.json") == {"ts": st["signal"]["ts"]}


def test_end_to_end_polling_fallback(fuze_home):
    st = run_agent(fuze_home, Server(stream=False), lambda s: (s.get("signal") or {}).get("seq") == 1)
    assert st["account"]["positions"]["BTC"] == pytest.approx(-0.003)
    assert st["account"]["brackets"] == {"BTC": 7}


def test_redirects_are_not_followed():
    s = Server(redirect=True)
    with pytest.raises(urllib.error.HTTPError):
        opener().open(s.url + "/v3/signal", timeout=5)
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
        opener().open(f"https://localhost:{s.httpd.server_address[1]}/v3/signal", timeout=5)
    s.httpd.shutdown()


def test_lowering_a_limit_shrinks_the_held_position_on_the_next_step(fuze_home, signer):
    """`fuze limits` / MCP lower_limits write config.json; the running agent resizes on its next step (seconds), on
    the same signal revision, and writes what the signal asks for next to what is held."""
    from conftest import payload
    config.save(dict(config.DEFAULTS))
    now = [1010.0]
    agent = Agent(home=config.ensure_home(), keys=signer.keys, clock=lambda: now[0])
    agent.handle(json.dumps(signer.envelope(payload(seq=1))))
    btc = agent.acct["positions"]["BTC"]
    assert btc == pytest.approx(-0.003)
    config.save({**config.load(), "percent": 5.0})  # what `fuze limits --percent 5` does
    now[0] = 1015.0
    agent.handle(json.dumps(signer.envelope(payload(seq=2, ts=1015.0, expires=1075.0))))  # same revision
    assert agent.acct["positions"]["BTC"] == pytest.approx(btc / 2, rel=1e-3)  # the balance moved by slippage
    st = config.read_json(fuze_home / "status.json")
    assert "limits changed" in st["reason"] and st["wanted"]["BTC"] == pytest.approx(btc / 2, rel=1e-3)
    assert st["min_change_usd"] == pytest.approx(20.0, rel=1e-3)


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


def test_a_stop_moved_into_profit_and_an_added_entry_are_followed(fuze_home, signer):
    """Our stop follows a scalp that is in profit, and an entry is added only once it is. Each arrives as a new
    revision: the agent replaces its resting pair at the moved stop, then grows the position and the pair, and the moved
    stop closes the scalp part when the price comes back. It is not opened again."""
    from conftest import payload
    config.save(dict(config.DEFAULTS))
    now = [1010.0]
    agent = Agent(home=config.ensure_home(), keys=signer.keys, clock=lambda: now[0])

    def step(seq, rev, px, scalp_x, sl):
        now[0] = 1005.0 + 5 * seq
        agent.handle(json.dumps(signer.envelope(payload(
            seq=seq, rev=rev, ts=now[0], expires=now[0] + 60,
            targets={"BTC": {"x": -0.6 + scalp_x, "px": px}, "ETH": {"x": -0.4, "px": 2000.0}},
            scalp={"coin": "BTC", "x": scalp_x, "tp": 59100.0, "sl": sl, "id": 7}))))

    step(1, 1, 60000.0, -1.2, 60600.0)  # short, the scalp part under a stop 1% above its entry
    assert agent.memory["prots"]["BTC"]["sl"] == 60600.0 and agent.acct["positions"]["BTC"] == pytest.approx(-0.003)
    step(2, 2, 59640.0, -1.2, 59850.0)  # 60 bps in profit: the stop moved to 25 bps in profit
    assert agent.memory["prots"]["BTC"]["sl"] == 59850.0 and agent.acct["brackets"] == {"BTC": 7}
    assert agent.acct["positions"]["BTC"] == pytest.approx(-0.003)  # nothing traded
    step(3, 3, 59640.0, -1.8, 59850.0)  # an entry is added, the stop is kept
    assert agent.acct["positions"]["BTC"] == pytest.approx(-240 / 59640, rel=1e-2)
    assert agent.memory["prots"]["BTC"]["sl"] == 59850.0 and agent.memory["prots"]["BTC"]["units"] == pytest.approx(-180 / 59640, rel=1e-2)
    step(4, 3, 59860.0, -1.8, 59850.0)  # the price comes back through the moved stop
    assert agent.acct["brackets"] == {} and agent.acct["positions"]["BTC"] == pytest.approx(-60 / 59640, rel=5e-2)
    step(5, 3, 59700.0, -1.8, 59850.0)  # still the same revision: the closed scalp part stays closed
    assert agent.acct["brackets"] == {} and agent.acct["positions"]["BTC"] == pytest.approx(-60 / 59640, rel=5e-2)


def test_a_new_revision_with_the_same_levels_keeps_the_resting_pair(fuze_home, signer):
    """Each revision resizes the scalp part a hair with the price; the pair resting under it stays put (it was
    cancelled and placed again at every revision before 0.8.3). A moved stop still replaces it."""
    from conftest import payload
    config.save(dict(config.DEFAULTS))
    now = [1010.0]
    agent = Agent(home=config.ensure_home(), keys=signer.keys, clock=lambda: now[0])
    calls, place = [], agent.ex.protect
    agent.ex.protect = lambda *a: (calls.append(a), place(*a))[1]

    def step(seq, rev, px, eth, sl=60600.0):
        now[0] = 1005.0 + 5 * seq
        agent.handle(json.dumps(signer.envelope(payload(
            seq=seq, rev=rev, ts=now[0], expires=now[0] + 60,
            targets={"BTC": {"x": -1.8, "px": px}, "ETH": {"x": eth, "px": 2000.0}},
            scalp={"coin": "BTC", "x": -1.2, "tp": 59100.0, "sl": sl, "id": 7}))))

    step(1, 1, 60000.0, -0.4)
    step(2, 2, 60130.0, -0.6)  # another coin changed: a new revision, BTC's size moves with its price
    step(3, 3, 59870.0, -0.4)
    assert len(calls) == 1 and agent.acct["brackets"] == {"BTC": 7}
    step(4, 4, 59870.0, -0.4, sl=60300.0)  # the stop moved
    assert len(calls) == 2 and agent.memory["prots"]["BTC"]["sl"] == 60300.0
