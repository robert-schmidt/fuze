"""FUZE signal protocol v5: verify, check and validate envelopes (see docs/PROTOCOL.md).

Version 5 (11 December 2026) publishes our algorithm's calls and nothing of any account: per coin the open call, its
side, its confidence, the price it opened at (`px`), the take profit and stop loss it set then (fixed for the call), how
many times our algorithm has made it (`repeats`), and each coin's price. Everything an agent does with a call (its
size, its adds, its own take profit and stop loss, its moving stop) is decided here, from the user's own settings
(follow.decide). Versions 1 to 4 described our account's position; this agent refuses them in plain words. A coin this
agent does not know is not a reason to refuse the message: it must still be well formed, and is then left out of what
clean() returns and named in its `ignored` list, so a newer coin needs no new version.

Since 18 December 2026 a message may also carry our slow calls (`slow`): per coin the side our slow trend rule holds,
the price it opened at and how far its trailing stop follows (`stop`). An agent at a horizon above 1 follows those
and not the short-term calls (follow.decide); an agent before 0.16.0 does not read the field.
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

VERSION = 5
PATHS = ("/v5/signal", "/v5/stream")  # one message, and the same messages as server-sent events
COINS = ("BTC", "ETH", "HYPE", "LIT", "SOL", "ZEC")  # the coins this agent trades, in this order everywhere
NAMES = {"BTC": "Bitcoin", "ETH": "Ether", "HYPE": "HYPE", "LIT": "LIT", "SOL": "Solana",
         "ZEC": "Zcash"}  # in plain words
COIN_NAME = re.compile(r"[A-Za-z0-9]{1,20}")  # any coin a message names, known or not (checked with fullmatch)
MAX_COINS = 32  # the most coins one message may name
OLDER = (1, 2, 3, 4)  # versions older agents read; this agent refuses them in plain words
STATES = ("live", "flat", "offline")
SOURCES = ("paper", "testnet", "mainnet")
MAX_PAYLOAD = 16_384  # bytes; a real payload is well under 1 KB
SIDES = ("long", "short")
SLOW_STOP_MIN, SLOW_STOP_MAX = 0.01, 0.5  # a slow call's `stop`: from 1% to half the price
MAX_REPEATS = 1000  # how many times our algorithm made a call: 1 at its open, 1 more each time it makes it again
MAX_FUTURE_S = 30.0
MAX_SCORE = 100  # the activity score: how busy a coin's market is against its own last six days, 0 to 100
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
    """Strict shape check of a verified v5 payload, every rule of docs/PROTOCOL.md. Returns only the known fields, or
    None. Every coin is checked by every rule, known or not; a coin not in COINS is then left out of `prices`,
    `activity` and `calls` (the agent wants 0 of it and never opens it) and named in `ignored`, so the agent can say so.

    A call: one per coin, for a coin that has a price; its side; confidence from 0.5 to 1; the price it opened at,
    its take profit and stop loss as prices, the take profit on the winning side of that price and the stop loss on
    the losing side; repeats, a whole number from 1 to MAX_REPEATS; when it opened; optionally the activity and
    the speed its coin had then, and repeat_confidence, the chance that its latest repeat wins (0 to 1).

    A slow call (`slow`, an optional list; None here when the message has none): one per coin, for a coin that has a
    price; its id, side and confidence; the price it opened at; `stop`, how far behind its best price since then it
    ends, as a fraction of the price from SLOW_STOP_MIN to SLOW_STOP_MAX; when it opened. It has no take profit or
    stop loss and is never repeated (repeats 1 here)."""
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
    prices, calls, act = msg.get("prices"), msg.get("calls"), msg.get("activity", {})
    if not (isinstance(prices, dict) and isinstance(calls, list) and isinstance(act, dict)) \
            or len(prices) > MAX_COINS or len(act) > MAX_COINS or len(calls) > MAX_COINS:
        return None
    if not all(isinstance(c, str) and COIN_NAME.fullmatch(c) and _price(v) for c, v in prices.items()):
        return None
    if not all(c in prices and _score(v) for c, v in act.items()):  # optional: a coin's activity now
        return None
    if msg["state"] == "live" and not prices:
        return None
    out = []
    for k in calls:
        if not isinstance(k, dict) or not isinstance(k.get("coin"), str) or k["coin"] not in prices \
                or any(o["coin"] == k["coin"] for o in out):
            return None  # at most one per coin, each coin priced
        if not (_int(k.get("id")) and k.get("side") in SIDES and _num(k.get("confidence"), 0.5, 1.0)
                and _int(k.get("repeats")) and 1 <= k["repeats"] <= MAX_REPEATS and _price(k.get("px"))
                and _price(k.get("tp")) and _price(k.get("sl")) and _num(k.get("opened"), 0)):
            return None
        s = 1 if k["side"] == "long" else -1
        if (k["tp"] - k["px"]) * s <= 0 or (k["px"] - k["sl"]) * s <= 0:  # take profit and stop loss on their sides
            return None
        if not all(_score(k[f]) for f in ("activity", "speed") if f in k):  # optional: its coin's when the call opened
            return None
        if "repeat_confidence" in k and not _num(k["repeat_confidence"], 0, 1.0):  # optional (agent 0.26.0)
            return None
        out.append({"coin": k["coin"], "id": k["id"], "side": k["side"], "confidence": float(k["confidence"]),
                    "px": float(k["px"]), "tp": float(k["tp"]), "sl": float(k["sl"]), "repeats": k["repeats"],
                    "opened": float(k["opened"]), **{f: k[f] for f in ("activity", "speed", "repeat_confidence") if f in k}})
    slow = msg.get("slow")  # optional (agent 0.16.0): our slow calls; without the key they are not known
    if slow is not None:
        if not isinstance(slow, list) or len(slow) > MAX_COINS:
            return None
        for k in slow:
            if not isinstance(k, dict) or not isinstance(k.get("coin"), str) or k["coin"] not in prices \
                    or sum(o.get("coin") == k["coin"] for o in slow if isinstance(o, dict)) != 1:
                return None  # at most one per coin, each coin priced
            if not (_int(k.get("id")) and k.get("side") in SIDES and _num(k.get("confidence"), 0.5, 1.0)
                    and _price(k.get("px")) and _num(k.get("stop"), SLOW_STOP_MIN, SLOW_STOP_MAX)
                    and _num(k.get("opened"), 0)):
                return None
        slow = [{"coin": k["coin"], "id": k["id"], "side": k["side"], "confidence": float(k["confidence"]),
                 "px": float(k["px"]), "stop": float(k["stop"]), "repeats": 1, "opened": float(k["opened"])}
                for k in slow if k["coin"] in COINS]
    if msg["state"] != "live" and (out or slow):  # flat and offline carry no call
        return None
    why = "".join(ch for ch in why if ch.isprintable())
    ignored = [c for c in prices if c not in COINS]  # well formed, but not a coin this agent trades
    return {"v": VERSION, "seq": msg["seq"], "rev": msg["rev"], "ts": float(ts), "expires": float(exp),
            "source": msg["source"], "state": msg["state"],
            "prices": {c: float(v) for c, v in prices.items() if c in COINS},
            "activity": {c: v for c, v in act.items() if c in COINS},
            "calls": [k for k in out if k["coin"] in COINS], "slow": slow, "why": why, "ignored": ignored}


def call_of(signal, coin: str) -> dict | None:
    """The coin's call in a cleaned v5 signal, or None."""
    return next((k for k in (signal or {}).get("calls") or [] if k["coin"] == coin), None)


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
        if msg["ts"] == self.last_ts:  # the message already accepted, sent again when the stream reconnects (hourly)
            return self._drop("")
        if msg["ts"] < self.last_ts:  # 3. replay: time stamps only move forward
            return self._drop("not newer than the last accepted message (replay)")
        if not now < msg["expires"]:  # 4. time
            return self._drop("expired")
        if msg["ts"] > now + MAX_FUTURE_S:
            return self._drop("time stamp in the future")
        write_json(self.path, {"ts": msg["ts"]})
        self.last_ts, self.why = msg["ts"], ""
        return msg
