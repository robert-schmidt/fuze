"""FUZE signal protocol v3: verify, check and validate envelopes (see docs/PROTOCOL.md).

Version 1 (/v1/signal: Bitcoin and Ether, one scalp on Bitcoin, no scores) is still served for agents 0.4.x and 0.5.0,
version 2 (/v2/signal: four coins) for agents 0.6.x; this agent reads version 3 only and refuses a version 1 or 2
message. Version 3 is version 2 with one more rule: a coin this agent does not know is not a reason to refuse the
message. It must still be well formed (COIN_NAME, at most MAX_COINS coins, every rule of its target and scalp), and is
then left out of what clean() returns, named in the cleaned message's `ignored` list, so a newer coin never needs a
version 4.

Since 29 November 2026 a version 3 message may also carry an activity score, 0 to 100: on a coin's target how busy its
market is now, on a short-term trade how busy it was when the trade opened. Both are optional (the server leaves out
what it does not know); when present they must be whole numbers from 0 to 100 or the message is refused.
"""

from __future__ import annotations

import base64
import binascii
import json
import math
import re
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from fuze.config import read_json, write_json

# The only keys this release trusts. A new key arrives in a release, never over the network.
PINNED = {"k1": "4YwkvSXI90nvycvuDte8h9N1ULf00v+PM95Yj3+8iNU="}

VERSION = 3
PATHS = ("/v3/signal", "/v3/stream")  # one message, and the same messages as server-sent events
COINS = ("BTC", "ETH", "HYPE", "LIT", "XMR")  # the coins this agent trades, in this order everywhere
NAMES = {"BTC": "Bitcoin", "ETH": "Ether", "HYPE": "HYPE", "LIT": "LIT", "XMR": "Monero"}  # in plain words
COIN_NAME = re.compile(r"[A-Za-z0-9]{1,20}")  # any coin a message names, known or not (checked with fullmatch)
MAX_COINS = 32  # the most coins one message may name
OLDER = (1, 2)  # versions the server still serves for older agents; this agent refuses them in plain words
STATES = ("live", "flat", "offline")
SOURCES = ("paper", "testnet", "mainnet")
MAX_PAYLOAD = 16_384  # bytes; a real payload is well under 1 KB
MAX_X = 50.0
MAX_FUTURE_S = 30.0
MAX_SCORE = 100  # a part's risk score: how much of our balance it can lose on a bad day, in tenths of a percent
#                  The activity score has the same range: how busy a coin's market is against its own last six days
TREND_SLACK = 1e-3  # trend.x is the coin's x less its scalp's x, rounded by the server
MAX_LIFETIME_S = 60.0  # PROTOCOL.md: a message is valid until `expires`, 60 s after `ts`; a longer life is dropped
LIFETIME_SLACK_S = 0.001  # float rounding of two unix times with milliseconds


def _b64(text) -> bytes | None:
    try:
        return base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError, TypeError):
        return None


def verify(envelope, keys=PINNED) -> dict | None:
    """Check the signature over the payload TEXT with a pinned key, then parse. None if anything is wrong."""
    if not isinstance(envelope, dict):
        return None
    payload, sig, kid = envelope.get("payload"), envelope.get("sig"), envelope.get("kid")
    if not (isinstance(payload, str) and isinstance(sig, str) and isinstance(kid, str)) or kid not in keys:
        return None
    data = payload.encode("utf-8")
    raw_sig, raw_key = _b64(sig), _b64(keys[kid])
    if len(data) > MAX_PAYLOAD or raw_sig is None or len(raw_sig) != 64 or raw_key is None or len(raw_key) != 32:
        return None
    try:
        Ed25519PublicKey.from_public_bytes(raw_key).verify(raw_sig, data)
        msg = json.loads(payload, parse_constant=lambda c: None)  # NaN/Infinity become None, then fail below
    except (InvalidSignature, ValueError):
        return None
    return msg if isinstance(msg, dict) else None


def _num(v, lo=-math.inf, hi=math.inf) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and lo <= v <= hi


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and 0 <= v < 2**53


def _price(v) -> bool:
    return _num(v, 0.0, 1e9) and v > 0


def _score(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= MAX_SCORE


def clean(msg: dict) -> dict | None:
    """Strict shape check of a verified v3 payload, every rule of docs/PROTOCOL.md. Returns only the known fields, or
    None. `lev` of a scalp is for people reading the page and is dropped; a follower sizes from `x` alone. `entry` (our
    average entry, optional) is kept only as the point a `scalp_wait` is measured from (follow.wait_check).

    Every coin is checked by every rule, known or not. A coin not in COINS is then left out of `targets` and `scalps`
    (the agent wants 0 of it and never opens it) and named in `ignored`, in the order the message gives them, so the
    agent can say so."""
    if not (_int(msg.get("seq")) and _int(msg.get("rev"))):
        return None
    ts, exp = msg.get("ts"), msg.get("expires")
    if not (_num(ts, 0) and _num(exp, 0) and 0 < exp - ts <= MAX_LIFETIME_S + LIFETIME_SLACK_S):
        return None
    if msg.get("source") not in SOURCES or msg.get("state") not in STATES:
        return None
    why = msg.get("why", "")
    if not isinstance(why, str) or len(why) > 2000:
        return None
    targets, scalps = msg.get("targets"), msg.get("scalps")
    if not isinstance(targets, dict) or not isinstance(scalps, list) or len(targets) > MAX_COINS:
        return None
    if not all(isinstance(c, str) and COIN_NAME.fullmatch(c) for c in targets):
        return None
    out_t = {}
    for coin, t in targets.items():
        if not (isinstance(t, dict) and _num(t.get("x"), -MAX_X, MAX_X) and _price(t.get("px"))):
            return None
        tr = t.get("trend")
        if not (isinstance(tr, dict) and _num(tr.get("x"), -MAX_X, MAX_X) and _score(tr.get("score"))):
            return None
        if tr["x"] == 0 and tr["score"] != 0:  # a part with x == 0 has score 0
            return None
        if "id" in tr and not _int(tr["id"]):  # optional: changes only when the server changes its slow part
            return None
        if "activity" in t and not _score(t["activity"]):  # optional: left out when the server does not know it
            return None
        out_t[coin] = {"x": float(t["x"]), "px": float(t["px"]),
                       "trend": {"x": float(tr["x"]), "score": tr["score"], **({"id": tr["id"]} if "id" in tr else {})},
                       **({"activity": t["activity"]} if "activity" in t else {})}
    if msg["state"] == "live" and not out_t:
        return None
    out_s = []
    for sc in scalps:
        if not isinstance(sc, dict) or not isinstance(sc.get("coin"), str) or sc["coin"] not in out_t \
                or any(s["coin"] == sc["coin"] for s in out_s):
            return None  # at most one per coin, each coin present in targets
        x, whole = sc.get("x"), out_t[sc["coin"]]["x"]
        if not (_num(x, -MAX_X, MAX_X) and x != 0 and _price(sc.get("tp")) and _price(sc.get("sl"))
                and _int(sc.get("id")) and _score(sc.get("score"))):
            return None
        if x * whole <= 0 or abs(x) > abs(whole) + 1e-6:  # the scalp is part of the coin's position
            return None
        if "activity" in sc and not _score(sc["activity"]):  # optional: its coin's activity when the trade opened
            return None
        out_s.append({"coin": sc["coin"], "x": float(x), "tp": float(sc["tp"]), "sl": float(sc["sl"]),
                      "id": sc["id"], "score": sc["score"],
                      **({"activity": sc["activity"]} if "activity" in sc else {}),
                      **({"entry": float(sc["entry"])} if _price(sc.get("entry")) else {})})
    scalp_x = {s["coin"]: s["x"] for s in out_s}
    for coin, t in out_t.items():  # the trend part is what is left of the coin's position without its scalp
        if abs(t["trend"]["x"] - (t["x"] - scalp_x.get(coin, 0.0))) > TREND_SLACK:
            return None
    why = "".join(ch for ch in why if ch.isprintable())
    ignored = [c for c in out_t if c not in COINS]  # well formed, but not a coin this agent trades
    return {"v": VERSION, "seq": msg["seq"], "rev": msg["rev"], "ts": float(ts), "expires": float(exp),
            "source": msg["source"], "state": msg["state"],
            "targets": {c: t for c, t in out_t.items() if c in COINS},
            "scalps": [s for s in out_s if s["coin"] in COINS], "why": why, "ignored": ignored}


def scalp_of(signal, coin: str) -> dict | None:
    """The coin's scalp in a cleaned v3 signal, or None."""
    return next((s for s in (signal or {}).get("scalps") or [] if s["coin"] == coin), None)


class Guard:
    """Applies PROTOCOL.md's checks in order and remembers the last accepted time stamp on disk."""

    def __init__(self, path: Path, keys=PINNED):
        self.path, self.keys = Path(path), keys
        last = (read_json(self.path, {}) or {}).get("ts", 0.0)
        self.last_ts = float(last) if _num(last, 0) else 0.0
        self.why = ""  # why the last envelope was dropped, in plain words

    def _drop(self, why: str) -> None:
        self.why = why
        return None

    def accept(self, envelope, now: float) -> dict | None:
        msg = verify(envelope, self.keys)  # 1. pinned key, signature
        if msg is None:
            return self._drop("bad or unknown signature")
        v = msg.get("v")
        if v != VERSION or isinstance(v, bool):  # 2. version
            older = v in OLDER and isinstance(v, int) and not isinstance(v, bool)
            return self._drop(f"a version {v} message: this agent reads version {VERSION} of the signal ({PATHS[0]})"
                              if older else "unknown protocol version")
        msg = clean(msg)  # signed but malformed is still dropped
        if msg is None:
            return self._drop("signed message with a bad shape")
        if msg["ts"] <= self.last_ts:  # 3. replay: time stamps only move forward
            return self._drop("not newer than the last accepted message (replay)")
        if not now < msg["expires"]:  # 4. time
            return self._drop("expired")
        if msg["ts"] > now + MAX_FUTURE_S:
            return self._drop("time stamp in the future")
        write_json(self.path, {"ts": msg["ts"]})
        self.last_ts, self.why = msg["ts"], ""
        return msg
