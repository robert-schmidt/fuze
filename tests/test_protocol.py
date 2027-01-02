import json

import pytest

from conftest import CALL, TEST_KEYS, VECTORS, call, payload, payload_v1, payload_v3, payload_v4
from fuze.protocol import COINS, MAX_COINS, PINNED, Guard, call_of, clean, strict, verify


def test_test_key_is_not_pinned():
    assert VECTORS["public_key"] not in PINNED.values()
    assert "test" not in PINNED


@pytest.mark.parametrize("env", VECTORS["valid"])
def test_vectors_verify(env):
    msg = verify(env, TEST_KEYS)
    assert msg == json.loads(env["payload"])


def test_vectors_fail_with_pinned_key():
    assert all(verify(e) is None for e in VECTORS["valid"])  # kid "test" is not pinned
    env = dict(VECTORS["valid"][0], kid="k1")
    assert verify(env) is None  # and the test signature is not valid for the real key


def test_tampered_and_wrong_key(signer):
    assert verify(VECTORS["tampered"], TEST_KEYS) is None
    assert verify(VECTORS["valid"][0], {"test": next(iter(signer.keys.values()))}) is None


@pytest.mark.parametrize("bad", [None, [], {}, {"payload": "{}", "sig": "!!", "kid": "test"},
                                 {"payload": 1, "sig": "", "kid": "test"}])
def test_garbage_envelopes(bad):
    assert verify(bad, TEST_KEYS) is None


def test_guard_sequence_replay_and_restart(tmp_path):
    g = Guard(tmp_path / "guard.json", TEST_KEYS)
    v = VECTORS["valid"]
    assert [g.accept(e, 1010.0)["seq"] for e in v] == [1, 2, 3]
    assert g.accept(v[0], 1010.0) is None and "replay" in g.why
    assert g.accept(v[2], 1010.0) is None and g.why == ""  # the last one again (a reconnect): dropped without a word
    g2 = Guard(tmp_path / "guard.json", TEST_KEYS)  # restart: the last time stamp comes from disk
    assert g2.accept(v[2], 1010.0) is None


def test_guard_time_checks(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    assert g.accept(signer.envelope(payload(seq=1)), 1060.0) is None and g.why == "expired"
    assert g.accept(signer.envelope(payload(seq=2, ts=1100.0, expires=1160.0)), 1069.0) is None
    assert "future" in g.why
    assert g.accept(signer.envelope(payload(seq=3, ts=1100.0, expires=1160.0)), 1070.0)  # 30 s ahead is fine


@pytest.mark.parametrize("life,ok", [(60.0, True), (59.0, True), (60.5, False), (61.0, False), (120.0, False)])
def test_lifetime_is_at_most_60_s_as_the_protocol_says(tmp_path, signer, life, ok):
    g = Guard(tmp_path / "g.json", signer.keys)
    ts = 1795605183.449  # real-looking times: the difference of two such floats is not exactly 60
    msg = g.accept(signer.envelope(payload(ts=ts, expires=round(ts + life, 3))), ts + 1)
    assert bool(msg) == ok and (ok or "shape" in g.why)


def test_unknown_version_dropped(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    assert g.accept(signer.envelope(payload(v=6)), 1010.0) is None and g.why == "unknown protocol version"
    assert g.accept(signer.envelope(payload(v=0)), 1010.0) is None and g.why == "unknown protocol version"
    assert g.accept(signer.envelope(payload(v=True)), 1010.0) is None
    assert g.accept(signer.envelope(payload(v=2.5)), 1010.0) is None
    assert g.accept(signer.envelope(payload(v=3.0)), 1010.0) is None and g.why == "unknown protocol version"


@pytest.mark.parametrize("old", [payload_v1(), payload_v1(v=2), payload_v3(), payload_v4()])
def test_an_older_version_is_refused_in_plain_words(tmp_path, signer, old):
    """Versions 1 to 4 described our account's position; this agent reads version 5 and says so."""
    g = Guard(tmp_path / "g.json", signer.keys)
    assert g.accept(signer.envelope(old), 1010.0) is None
    assert g.why == f"a version {old['v']} message: this agent reads version 5 of the signal (/v5/signal)"
    assert g.last_ts == 0.0


def test_an_older_shape_under_v5_is_refused(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    for old in (payload_v4(v=5), payload_v3(v=5), payload_v1(v=5)):  # our account's entries and levels: not a v5 call
        assert g.accept(signer.envelope(old), 1010.0) is None and "shape" in g.why


def test_the_v5_vector_cleans_to_the_known_fields():
    msg = clean(verify(VECTORS["valid"][0], TEST_KEYS))
    assert msg["v"] == 5 and msg["prices"] == {"BTC": 60000.0, "ETH": 2000.0} and msg["activity"] == {}
    assert msg["calls"] == [{"coin": "BTC", "id": 7, "side": "short", "confidence": 0.55, "px": 60000.0,
                             "tp": 59400.0, "sl": 60420.0, "repeats": 1, "opened": 990.0}]
    assert msg["ignored"] == [] and "targets" not in msg and "scalps" not in msg
    assert clean(verify(VECTORS["valid"][2], TEST_KEYS))["calls"] == []  # no call open
    assert not any(w in e["payload"] for e in VECTORS["valid"]  # nothing of an account in any message
                   for w in ('"entries"', '"entry"', '"x"', '"units"', '"usd"', '"balance"', '"lev"'))


def test_the_vector_with_a_market_beside_the_six_passes_the_strict_rules(tmp_path):
    """Made by our signer with its test key: it checks what it signs by the strict rules, as older agents refuse whole
    what this one still reads in part."""
    env = VECTORS["markets"]
    raw = verify(env, TEST_KEYS)
    msg = strict(raw)
    assert msg and msg == clean(raw) and "partly" not in msg and msg["ignored"] == []
    assert msg["markets"] == {"XAU": {"type": "commodity", "lighter": "XAU", "hyperliquid": "xyz:GOLD"}}
    assert msg["prices"] == {"BTC": 60000.0, "ETH": 2000.0, "XAU": 4300.0} and msg["activity"] == {"XAU": 41}
    assert call_of(msg, "XAU") == {"coin": "XAU", "id": 1, "side": "long", "confidence": 0.52, "px": 4290.0,
                                   "tp": 4375.8, "sl": 4204.2, "repeats": 1, "opened": 1008.0, "activity": 41,
                                   "speed": 17}
    assert call_of(msg, "BTC")["id"] == 8 and "a long on gold" in msg["why"]
    # an agent before 0.29.0 does not read `markets`: to it gold is a well-formed name it does not know
    old = strict({k: v for k, v in raw.items() if k != "markets"})
    assert old["ignored"] == ["XAU"] and old["calls"] == [call_of(msg, "BTC")] and set(old["prices"]) == {"BTC", "ETH"}
    g = Guard(tmp_path / "guard.json", TEST_KEYS)  # newer than the other vectors, with a new revision
    assert [g.accept(e, 1010.0)["rev"] for e in [*VECTORS["valid"], env]] == [1, 1, 2, 3]


def test_call_of():
    msg = clean(payload())
    assert call_of(msg, "BTC")["id"] == 7 and call_of(msg, "ETH") is None and call_of(None, "BTC") is None


def _mut(path, value):
    p = payload()
    obj = p
    for k in path[:-1]:
        obj = obj[k]
    obj[path[-1]] = value
    return p


def _drop(field):
    p = payload()
    del p["calls"][0][field]
    return p


MALFORMED = [
    _mut(["seq"], "1"), _mut(["seq"], True), _mut(["seq"], -1), _mut(["rev"], 1.5),
    _mut(["expires"], 999.0), _mut(["expires"], 5000.0), _mut(["state"], "short"), _mut(["source"], "x"),
    _mut(["why"], 5), _mut(["why"], "x" * 2001),
    # prices
    _mut(["prices", "BTC"], 0), _mut(["prices", "BTC"], -5.0), _mut(["prices", "BTC"], "60000"),
    _mut(["prices", "BTC"], True), _mut(["prices"], []), _mut(["prices"], None),
    _mut(["prices"], {"ETH": 2000.0}),  # the call's coin has no price
    _mut(["prices"], {}),  # a live message prices its coins
    # calls
    _mut(["calls"], {}), _mut(["calls"], None), _mut(["calls", 0], "BTC"),
    _mut(["calls", 0, "coin"], "DOGE"), _mut(["calls", 0, "coin"], ["BTC"]), _mut(["calls", 0, "coin"], {}),
    _mut(["calls", 0, "id"], "7"), _mut(["calls", 0, "id"], -1), _mut(["calls", 0, "id"], 7.5),
    _mut(["calls", 0, "side"], "sell"), _mut(["calls", 0, "side"], None),
    _mut(["calls", 0, "confidence"], 0.49), _mut(["calls", 0, "confidence"], 1.01),
    _mut(["calls", 0, "confidence"], "0.6"), _mut(["calls", 0, "confidence"], True),
    _mut(["calls", 0, "repeats"], 0), _mut(["calls", 0, "repeats"], 1001), _mut(["calls", 0, "repeats"], 1.5),
    _mut(["calls", 0, "repeats"], True), _mut(["calls", 0, "repeats"], "2"), _mut(["calls", 0, "repeats"], -1),
    _mut(["calls", 0, "px"], 0), _mut(["calls", 0, "px"], "60000"), _mut(["calls", 0, "tp"], None),
    _mut(["calls", 0, "sl"], -1.0), _mut(["calls", 0, "opened"], -1.0), _mut(["calls", 0, "opened"], "990"),
    _mut(["calls", 0, "tp"], 60500.0),  # a short's take profit is under its price
    _mut(["calls", 0, "tp"], 60000.0),  # ... not at it
    _mut(["calls", 0, "sl"], 59900.0),  # ... and its stop loss above it
    _mut(["calls", 0, "sl"], 60000.0),
    _mut(["calls", 0, "px"], 59000.0),  # a price outside its own take profit and stop loss
    _mut(["calls", 0, "side"], "long"),  # a long's take profit is above its price
    _mut(["calls", 0, "activity"], 101), _mut(["calls", 0, "activity"], 50.0), _mut(["calls", 0, "activity"], None),
    _mut(["calls", 0, "speed"], 101), _mut(["calls", 0, "speed"], 50.0), _mut(["calls", 0, "speed"], None),
    _mut(["calls", 0, "speed"], True), _mut(["calls", 0, "speed"], -1),
    _mut(["calls", 0, "repeat_confidence"], 1.01), _mut(["calls", 0, "repeat_confidence"], -0.1),
    _mut(["calls", 0, "repeat_confidence"], None), _mut(["calls", 0, "repeat_confidence"], "0.5"),
    *[_drop(f) for f in ("coin", "id", "side", "confidence", "px", "tp", "sl", "repeats", "opened")],
    payload(calls=[CALL, call(id=8)]),  # at most one call per coin
    payload(state="flat"),  # flat and offline carry no call
    payload(state="offline"),
    # activity
    _mut(["activity"], {"BTC": 101}), _mut(["activity"], {"BTC": 50.0}), _mut(["activity"], {"BTC": True}),
    _mut(["activity"], {"DOGE": 50}),  # a coin with no price
    _mut(["activity"], []),
]


@pytest.mark.parametrize("bad", MALFORMED)
def test_signed_but_malformed_is_dropped(tmp_path, signer, bad):
    assert clean(bad) is None
    g = Guard(tmp_path / "g.json", signer.keys)
    assert g.accept(signer.envelope(bad), 1010.0) is None
    assert g.last_ts == 0.0  # nothing was remembered


def test_a_long_call_the_confidence_and_the_repeats_ranges():
    long = call(side="long", tp=60600.0, sl=59580.0)
    assert clean(payload(call=long))["calls"][0]["side"] == "long"
    for c in (0.5, 1.0, 1):
        assert clean(payload(call=call(confidence=c)))["calls"][0]["confidence"] == float(c)
    for n in (1, 5, 1000):
        assert clean(payload(call=call(repeats=n)))["calls"][0]["repeats"] == n
    k = clean(payload(call=call(px=60100, tp=59400, sl=60420)))["calls"][0]  # whole numbers as prices: read as floats
    assert (k["px"], k["tp"], k["sl"]) == (60100.0, 59400.0, 60420.0) and isinstance(k["px"], float)


def test_a_call_may_carry_the_activity_and_speed_it_opened_at():
    for extra in ({}, {"activity": 71}, {"speed": 0}, {"activity": 71, "speed": 100}, {"repeat_confidence": 0.48}):
        k = clean(payload(call=call(**extra)))["calls"][0]
        assert {f: k[f] for f in ("activity", "speed", "repeat_confidence") if f in k} == extra


def test_six_coins_with_a_call_each(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    prices = {"BTC": 90000.0, "ETH": 3000.0, "HYPE": 34.0, "LIT": 2.5, "SOL": 100.0, "ZEC": 819.0}
    calls = [{"coin": c, "id": i, "side": "short" if i % 2 else "long", "confidence": 0.5 + i / 10, "repeats": 1,
              "px": px, "tp": px * (0.99 if i % 2 else 1.01), "sl": px * (1.01 if i % 2 else 0.99), "opened": 900.0}
             for i, (c, px) in enumerate(prices.items())]
    msg = g.accept(signer.envelope(payload(prices=prices, calls=calls, activity={"BTC": 0, "SOL": 100})), 1010.0)
    assert [k["coin"] for k in msg["calls"]] == list(COINS) and msg["ignored"] == []
    assert msg["activity"] == {"BTC": 0, "SOL": 100}


def test_nan_and_infinity_rejected(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    text = json.dumps(payload()).replace("60420.0", "NaN")
    assert g.accept(signer.envelope(text), 1010.0) is None
    text = json.dumps(payload()).replace("60420.0", "Infinity")
    assert g.accept(signer.envelope(text), 1010.0) is None


def test_offline_and_flat_without_calls_ok(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    msg = g.accept(signer.envelope(payload(state="offline", prices={}, calls=[])), 1010.0)
    assert msg and msg["state"] == "offline"
    assert clean(payload(state="flat", calls=[]))["state"] == "flat"


def test_extra_fields_dropped_and_control_chars_removed(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    msg = g.accept(signer.envelope(payload(extra="x", why="a\x1b[31mb", calls=[call(x=-1.2, usd=13)])), 1010.0)
    assert "extra" not in msg and msg["why"] == "a[31mb"
    assert "x" not in msg["calls"][0] and "usd" not in msg["calls"][0]  # a size is never read


def test_seq_restart_is_accepted_when_ts_is_newer(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)   # the signer was rebuilt: seq starts again, time does not
    assert g.accept(signer.envelope(payload(seq=900, ts=1000.0, expires=1060.0)), 1010.0)
    assert g.accept(signer.envelope(payload(seq=1, ts=1005.0, expires=1065.0)), 1010.0)
    assert g.accept(signer.envelope(payload(seq=2, ts=1004.0, expires=1064.0)), 1010.0) is None and "replay" in g.why


# --- a coin this agent does not know is ignored, never a reason to refuse ------------------------------------------

DOGE_CALL = {"coin": "DOGE", "id": 8, "side": "long", "confidence": 0.6, "repeats": 1, "px": 0.18, "tp": 0.182,
             "sl": 0.178, "opened": 990.0}


def _with(coin="DOGE", price=0.18, k=None, **kw):
    """payload() with one more priced coin, and its call (if any) after Bitcoin's."""
    p = payload(**kw)
    p["prices"][coin] = price
    if k is not None:
        p["calls"].append(k)
    return p


def test_a_well_formed_unknown_coin_is_left_out_of_the_cleaned_message(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    msg = g.accept(signer.envelope(_with(k=DOGE_CALL, activity={"DOGE": 40, "BTC": 37})), 1010.0)
    assert msg and msg["ignored"] == ["DOGE"]
    assert set(msg["prices"]) == {"BTC", "ETH"} and [k["coin"] for k in msg["calls"]] == ["BTC"]
    assert msg["activity"] == {"BTC": 37}
    assert clean(payload())["ignored"] == []  # nothing unknown: an empty list
    for name in ("kPEPE", "1000SHIB", "A" * 20):  # letters of either case and digits, up to 20 of them
        assert clean(_with(name))["ignored"] == [name]


def test_a_live_message_with_only_unknown_coins_wants_none_of_the_known_ones(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    msg = g.accept(signer.envelope(payload(prices={"DOGE": 0.18}, calls=[DOGE_CALL])), 1010.0)
    assert msg and msg["state"] == "live" and msg["prices"] == {} and msg["calls"] == []
    assert msg["ignored"] == ["DOGE"]


def _many(n):
    p = payload()
    for i in range(n - len(p["prices"])):
        p["prices"][f"C{i}"] = 1.0
    return p


UNKNOWN_MALFORMED = [
    _with(price="a"), _with(price=0), _with(price=None),
    _with(k=dict(DOGE_CALL, side="short")),  # a short's take profit under its stop loss
    _with(k=dict(DOGE_CALL, tp="1")), _with(k=dict(DOGE_CALL, confidence=0.4)),
    _with(k=dict(DOGE_CALL, coin="SHIB")),  # its coin has no price
    _with(k=DOGE_CALL) | {"calls": payload()["calls"] + [DOGE_CALL, dict(DOGE_CALL, id=9)]},  # two on DOGE
    _with("../x"), _with("BTC "), _with(""), _with("A" * 21), _with("ДОГЕ"), _with("DO-GE"), _with("DOGE\n"),
    _many(MAX_COINS + 1), _many(300),
]


@pytest.mark.parametrize("bad", UNKNOWN_MALFORMED)
def test_a_malformed_unknown_coin_drops_the_whole_message(tmp_path, signer, bad):
    assert clean(bad) is None
    g = Guard(tmp_path / "g.json", signer.keys)
    assert g.accept(signer.envelope(bad), 1010.0) is None and g.last_ts == 0.0


def test_at_most_max_coins_may_be_named():
    assert clean(_many(MAX_COINS))["ignored"] == [f"C{i}" for i in range(MAX_COINS - 2)]
    assert clean(_many(MAX_COINS + 1)) is None


def test_activity_is_optional_and_kept_where_the_message_has_it():
    msg = clean(payload())
    assert msg["activity"] == {} and "activity" not in msg["calls"][0]
    msg = clean(payload(activity={"BTC": 0, "ETH": 100}, call=call(activity=37)))
    assert msg["activity"] == {"BTC": 0, "ETH": 100} and msg["calls"][0]["activity"] == 37
