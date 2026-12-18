import base64
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

VECTORS = json.loads((Path(__file__).parent / "vectors.json").read_text())
TEST_KEYS = {"test": VECTORS["public_key"]}


@pytest.fixture(autouse=True)
def fuze_home(tmp_path, monkeypatch):
    home = tmp_path / "fuze"
    monkeypatch.setenv("FUZE_HOME", str(home))
    return home


OPEN_RECORD = {"proven": {"won": 260, "n": 600, "avg": 4.2, "t": 2.6, "open": True}}  # meets the lock's rule


@pytest.fixture(autouse=True)
def fuze_record(monkeypatch):
    """FUZE's public record, as modes.real_money reads it: open unless a test says otherwise. No test reads the network;
    a test sets `record["doc"]` to another answer, or to an exception to raise."""
    from fuze import modes
    record = {"doc": OPEN_RECORD, "asked": [], "real": modes.fetch_record}

    def fetch(server, timeout=5.0):
        record["asked"].append(server)
        if isinstance(record["doc"], Exception):
            raise record["doc"]
        return record["doc"]

    monkeypatch.setattr(modes, "fetch_record", fetch)
    return record


class Signer:
    """A key made inside the test, never published."""

    def __init__(self, kid="t"):
        self.kid, self.sk = kid, Ed25519PrivateKey.generate()
        pub = self.sk.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.keys = {kid: base64.b64encode(pub).decode()}

    def envelope(self, payload) -> dict:
        text = payload if isinstance(payload, str) else json.dumps(payload)
        return {"payload": text, "sig": base64.b64encode(self.sk.sign(text.encode())).decode(), "kid": self.kid}


@pytest.fixture
def signer():
    return Signer()


CALL = {"coin": "BTC", "id": 7, "side": "short", "confidence": 0.55, "px": 60000.0, "tp": 59400.0, "sl": 60420.0,
        "repeats": 1, "opened": 990.0}  # the usual call: a Bitcoin short, stop loss 0.7% and take profit 1% from its price


def call(**kw) -> dict:
    """A call: CALL with these fields changed."""
    return {**CALL, **kw}


def payload(**kw) -> dict:
    """A version 5 payload. Shortcut for tests: `call=` (one call or None) becomes `calls`; a call given as a dict
    gets the fields of CALL it does not have. Anything else given is left as it is."""
    p = {"v": 5, "seq": 1, "rev": 1, "ts": 1000.0, "expires": 1060.0, "source": "paper", "state": "live",
         "prices": {"BTC": 60000.0, "ETH": 2000.0}, "calls": [dict(CALL)], "why": "test"}
    if "call" in kw:
        k = kw.pop("call")
        kw["calls"] = [k] if k else []
    p.update(kw)
    if isinstance(p.get("calls"), list):
        p["calls"] = [{**CALL, **k} if isinstance(k, dict) and "coin" in k else k for k in p["calls"]]
    return p


def payload_v4(**kw) -> dict:
    """A version 4 payload, as /v4/signal served it for agents 0.11 to 0.13: our account's position per call."""
    p = {"v": 4, "seq": 1, "rev": 1, "ts": 1000.0, "expires": 1060.0, "source": "paper", "state": "live",
         "prices": {"BTC": 60000.0, "ETH": 2000.0}, "why": "test",
         "calls": [{"coin": "BTC", "id": 7, "side": "short", "confidence": 0.55, "entries": 1, "entry": 60000.0,
                    "tp": 59400.0, "sl": 60420.0, "opened": 990.0}]}
    p.update(kw)
    return p


def payload_v3(**kw) -> dict:
    """A version 3 payload, as /v3/signal served it for agents 0.6 to 0.10."""
    p = {"v": 3, "seq": 1, "rev": 1, "ts": 1000.0, "expires": 1060.0, "source": "paper", "state": "live",
         "targets": {"BTC": {"x": -1.8, "px": 60000.0, "trend": {"x": -0.6, "score": 10}},
                     "ETH": {"x": -0.4, "px": 2000.0, "trend": {"x": -0.4, "score": 10}}},
         "scalps": [{"coin": "BTC", "x": -1.2, "tp": 59400.0, "sl": 60420.0, "id": 7, "score": 12}], "why": "test"}
    p.update(kw)
    return p


def payload_v1(**kw) -> dict:
    """A version 1 payload, as /v1/signal serves it for agents 0.4.x and 0.5.0."""
    p = {"v": 1, "seq": 1, "rev": 1, "ts": 1000.0, "expires": 1060.0, "source": "paper", "state": "live",
         "targets": {"BTC": {"x": -1.8, "px": 60000.0}, "ETH": {"x": -0.4, "px": 2000.0}},
         "scalp": {"coin": "BTC", "x": -1.2, "tp": 59400.0, "sl": 60420.0, "id": 7}, "why": "test"}
    p.update(kw)
    return p
