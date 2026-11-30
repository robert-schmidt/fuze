import json

import pytest

from conftest import TEST_KEYS, VECTORS, payload, payload_v1
from fuze.protocol import COINS, MAX_COINS, PINNED, Guard, clean, verify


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
    assert g.accept(signer.envelope(payload(v=4)), 1010.0) is None and g.why == "unknown protocol version"
    assert g.accept(signer.envelope(payload(v=0)), 1010.0) is None and g.why == "unknown protocol version"
    assert g.accept(signer.envelope(payload(v=True)), 1010.0) is None
    assert g.accept(signer.envelope(payload(v=2.5)), 1010.0) is None
    assert g.accept(signer.envelope(payload(v=2.0)), 1010.0) is None and g.why == "unknown protocol version"


def test_a_version_1_message_is_refused_in_plain_words(tmp_path):
    """/v1/signal is still served for agents 0.4.x and 0.5.0; this agent reads version 3 and says so."""
    g = Guard(tmp_path / "g.json", TEST_KEYS)
    for env in VECTORS["v1"]:
        assert verify(env, TEST_KEYS)["v"] == 1  # correctly signed ...
        assert g.accept(env, 1010.0) is None  # ... and still refused
        assert g.why == "a version 1 message: this agent reads version 3 of the signal (/v3/signal)"
    assert g.last_ts == 0.0


def test_a_version_2_message_is_refused_in_plain_words(tmp_path, signer):
    """/v2/signal is still served, unchanged, for agents 0.6.x; this agent reads version 3 and says so."""
    g = Guard(tmp_path / "g.json", TEST_KEYS)
    for env in VECTORS["v2"]:
        assert verify(env, TEST_KEYS)["v"] == 2  # correctly signed, a well-formed version 2 message ...
        assert g.accept(env, 1010.0) is None  # ... and still refused
        assert g.why == "a version 2 message: this agent reads version 3 of the signal (/v3/signal)"
    g2 = Guard(tmp_path / "g2.json", signer.keys)
    assert g2.accept(signer.envelope(payload(v=2)), 1010.0) is None and "a version 2 message" in g2.why
    assert g.last_ts == 0.0 and g2.last_ts == 0.0


def test_a_version_1_shape_under_v3_is_refused(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    assert g.accept(signer.envelope(payload_v1(v=3)), 1010.0) is None and "shape" in g.why


def test_the_v3_vector_cleans_to_the_known_fields():
    msg = clean(verify(VECTORS["valid"][0], TEST_KEYS))
    assert list(msg["targets"]) == list(COINS) == ["BTC", "ETH", "HYPE", "LIT", "XMR"]
    assert msg["targets"]["LIT"] == {"x": 0.021, "px": 2.59, "trend": {"x": 0.021, "score": 13}}
    assert msg["targets"]["XMR"] == {"x": -0.05, "px": 416.25, "trend": {"x": -0.05, "score": 2}}
    assert msg["scalps"] == [{"coin": "BTC", "x": -1.2, "tp": 59400.0, "sl": 60420.0, "id": 7, "score": 12, "entry": 60000.0}]  # no lev; entry kept for scalp_wait
    assert msg["v"] == 3 and "scalp" not in msg and msg["ignored"] == []


def _mut(path, value):
    p = payload()
    obj = p
    for k in path[:-1]:
        obj = obj[k]
    obj[path[-1]] = value
    return p


def _both(**kw):
    """A payload whose BTC scalp is given in full (its trend part stays as payload() made it)."""
    p = payload()
    p["scalps"][0].update(kw)
    return p


def _two_btc():
    p = payload()
    p["scalps"].append(dict(p["scalps"][0], id=8))
    return p


MALFORMED = [
    _mut(["seq"], "1"), _mut(["seq"], True), _mut(["seq"], -1), _mut(["rev"], 1.5),
    _mut(["expires"], 999.0), _mut(["expires"], 5000.0), _mut(["state"], "short"), _mut(["source"], "x"),
    _mut(["targets", "BTC", "x"], 51.0), _mut(["targets", "BTC", "x"], "1"), _mut(["targets", "BTC", "px"], 0),
    _mut(["targets", "BTC", "px"], -5.0), _mut(["targets"], {"DOGE": {"x": 1, "px": 1}}), _mut(["targets"], []),
    _mut(["targets"], {}), _mut(["scalps", 0, "coin"], "SOL"), _mut(["scalps", 0, "x"], 1.2),
    _mut(["scalps", 0, "x"], -2.0), _mut(["scalps", 0, "x"], 0), _mut(["scalps", 0, "tp"], None),
    _mut(["scalps", 0, "sl"], -1.0), _mut(["scalps", 0, "id"], "7"), _mut(["scalps"], {}), _mut(["scalps"], None),
    _mut(["why"], 5), _mut(["why"], "x" * 2001),
    # version 2: trend parts, scores, one scalp per coin
    _mut(["targets", "BTC", "trend"], None), _mut(["targets", "BTC", "trend", "x"], "-0.6"),
    _mut(["targets", "BTC", "trend", "x"], -0.7),  # trend.x must be x less the scalp's x, within 0.001
    _mut(["targets", "ETH", "trend", "x"], -0.398),
    _mut(["targets", "BTC", "trend", "score"], 101), _mut(["targets", "BTC", "trend", "score"], -1),
    _mut(["targets", "BTC", "trend", "score"], 9.5), _mut(["targets", "BTC", "trend", "score"], True),
    _mut(["targets", "BTC", "trend", "score"], "9"), _mut(["targets", "BTC", "trend", "score"], None),
    _mut(["scalps", 0, "score"], 101), _mut(["scalps", 0, "score"], 12.0), _mut(["scalps", 0, "score"], None),
    _mut(["targets", "HYPE"], {"x": 0.0, "px": 30.0, "trend": {"x": 0.0, "score": 4}}),  # x == 0 has score 0
    _two_btc(),  # at most one scalp per coin
    _mut(["scalps", 0, "coin"], "LIT"),  # each scalp's coin is in targets
    _both(x=-1.8000011),  # |x| at most the coin's |x| + 1e-6
]


def test_a_scalp_its_coin_and_its_trend_part_must_add_up(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    p = payload(targets={"BTC": {"x": -1.8, "px": 60000.0, "trend": {"x": -0.6004, "score": 9}}})
    assert g.accept(signer.envelope(p), 1010.0)  # within 0.001 of x less its scalp
    p = payload(seq=2, ts=1001.0, scalp=None, targets={"BTC": {"x": -1.8, "px": 60000.0,
                                                               "trend": {"x": -0.6, "score": 9}}})
    assert g.accept(signer.envelope(p), 1010.0) is None  # no scalp: the trend part is the whole position


def test_five_coins_with_a_scalp_each(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    targets = {"BTC": {"x": -1.0, "px": 90000.0}, "ETH": {"x": 0.5, "px": 3000.0}, "HYPE": {"x": -0.3, "px": 34.0},
               "LIT": {"x": 0.2, "px": 2.5}, "XMR": {"x": -0.4, "px": 416.0}}
    scalps = [{"coin": c, "x": t["x"] / 2, "tp": t["px"] * (0.99 if t["x"] < 0 else 1.01),
               "sl": t["px"] * (1.01 if t["x"] < 0 else 0.99), "id": i, "score": 5} for i, (c, t) in
              enumerate(targets.items())]
    msg = g.accept(signer.envelope(payload(targets=targets, scalps=scalps)), 1010.0)
    assert [s["coin"] for s in msg["scalps"]] == list(COINS) and msg["targets"]["LIT"]["trend"]["x"] == 0.1
    assert msg["targets"]["XMR"]["trend"]["x"] == -0.2 and msg["ignored"] == []


@pytest.mark.parametrize("bad", MALFORMED)
def test_signed_but_malformed_is_dropped(tmp_path, signer, bad):
    g = Guard(tmp_path / "g.json", signer.keys)
    assert g.accept(signer.envelope(bad), 1010.0) is None
    assert g.last_ts == 0.0  # nothing was remembered


def test_nan_and_infinity_rejected(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    text = json.dumps(payload()).replace("-1.8", "NaN")
    assert g.accept(signer.envelope(text), 1010.0) is None
    text = json.dumps(payload()).replace("-1.8", "-Infinity")
    assert g.accept(signer.envelope(text), 1010.0) is None


def test_offline_with_empty_targets_ok(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    msg = g.accept(signer.envelope(payload(state="offline", targets={}, scalps=[])), 1010.0)
    assert msg and msg["state"] == "offline"


def test_extra_fields_dropped_and_control_chars_removed(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    msg = g.accept(signer.envelope(payload(extra="x", why="a\x1b[31mb")), 1010.0)
    assert "extra" not in msg and msg["why"] == "a[31mb"


def test_seq_restart_is_accepted_when_ts_is_newer(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)   # the signer was rebuilt: seq starts again, time does not
    assert g.accept(signer.envelope(payload(seq=900, ts=1000.0, expires=1060.0)), 1010.0)
    assert g.accept(signer.envelope(payload(seq=1, ts=1005.0, expires=1065.0)), 1010.0)
    assert g.accept(signer.envelope(payload(seq=2, ts=1004.0, expires=1064.0)), 1010.0) is None and "replay" in g.why


# --- version 3: a coin this agent does not know is ignored, never a reason to refuse -------------------------------

DOGE = {"x": 0.3, "px": 0.18, "trend": {"x": 0.1, "score": 2}}  # with its scalp
DOGE_ALONE = {"x": 0.3, "px": 0.18, "trend": {"x": 0.3, "score": 6}}  # without one
DOGE_SCALP = {"coin": "DOGE", "x": 0.2, "tp": 0.182, "sl": 0.178, "id": 8, "score": 2}


def _with(coin="DOGE", target=None, scalp=None, **kw):
    """payload() with one more coin, given in full, and its scalp (if any) after Bitcoin's."""
    p = payload(**kw)
    p["targets"][coin] = (DOGE_ALONE if scalp is None else DOGE) if target is None else target
    if scalp is not None:
        p["scalps"].append(scalp)
    return p


def test_the_unknown_coin_vector_is_accepted_and_the_coin_ignored(tmp_path):
    g = Guard(tmp_path / "g.json", TEST_KEYS)
    msg = g.accept(VECTORS["unknown_coin"], 1010.0)
    assert msg and msg["ignored"] == ["DOGE"] and "DOGE" not in msg["targets"]
    assert list(msg["targets"]) == list(COINS) and [s["coin"] for s in msg["scalps"]] == ["BTC"]


def test_a_well_formed_unknown_coin_is_left_out_of_the_cleaned_message(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    msg = g.accept(signer.envelope(_with(scalp=DOGE_SCALP)), 1010.0)
    assert msg and msg["ignored"] == ["DOGE"]
    assert set(msg["targets"]) == {"BTC", "ETH"} and [s["coin"] for s in msg["scalps"]] == ["BTC"]
    assert clean(payload())["ignored"] == []  # nothing unknown: an empty list
    for name in ("kPEPE", "1000SHIB", "A" * 20):  # letters of either case and digits, up to 20 of them
        assert clean(_with(name))["ignored"] == [name]


def test_a_live_message_with_only_unknown_coins_wants_none_of_the_known_ones(tmp_path, signer):
    g = Guard(tmp_path / "g.json", signer.keys)
    msg = g.accept(signer.envelope(payload(targets={"DOGE": DOGE}, scalps=[DOGE_SCALP])), 1010.0)
    assert msg and msg["state"] == "live" and msg["targets"] == {} and msg["scalps"] == []
    assert msg["ignored"] == ["DOGE"]


def _many(n):
    p = payload()
    for i in range(n - len(p["targets"])):
        p["targets"][f"C{i}"] = {"x": 0.0, "px": 1.0, "trend": {"x": 0.0, "score": 0}}
    return p


UNKNOWN_MALFORMED = [
    _with(target=dict(DOGE_ALONE, x="a")), _with(target=dict(DOGE_ALONE, px=0)), _with(target={"x": 0.3, "px": 0.18}),
    _with(target=dict(DOGE_ALONE, trend={"x": 0.3, "score": 101})), _with(target=dict(DOGE_ALONE, x=51.0)),
    _with(target={"x": 0.0, "px": 0.18, "trend": {"x": 0.0, "score": 3}}),  # x == 0 has score 0
    _with(target=DOGE),  # trend.x is x less its scalp's x: with no scalp, all of x
    _with(target=DOGE_ALONE, scalp=DOGE_SCALP),  # ... and with one, x less the scalp's x
    _with(scalp=dict(DOGE_SCALP, x=-0.2)), _with(scalp=dict(DOGE_SCALP, x=0.4)), _with(scalp=dict(DOGE_SCALP, tp="1")),
    _with(scalp=dict(DOGE_SCALP, score=None)), _with(scalp=dict(DOGE_SCALP, coin="SHIB")),  # its coin is not in targets
    _with(scalp=DOGE_SCALP) | {"scalps": payload()["scalps"] + [DOGE_SCALP, dict(DOGE_SCALP, id=9)]},  # two on DOGE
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


def test_a_scalp_naming_something_unhashable_is_dropped_not_raised():
    assert clean(_mut(["scalps", 0, "coin"], ["BTC"])) is None and clean(_mut(["scalps", 0, "coin"], {})) is None


def test_the_activity_vector_is_accepted_with_each_score_where_the_message_has_one(tmp_path):
    msg = Guard(tmp_path / "g.json", TEST_KEYS).accept(VECTORS["activity"], 1010.0)
    assert {c: t.get("activity") for c, t in msg["targets"].items()} == {"BTC": 37, "ETH": None, "HYPE": None,
                                                                         "LIT": None, "XMR": 81}
    assert [(s["coin"], s["activity"]) for s in msg["scalps"]] == [("BTC", 37), ("XMR", 81)]
    assert "activity" not in msg["targets"]["ETH"]  # not known: left out, never a guessed number


def test_a_message_without_activity_is_as_before_and_one_with_it_keeps_it():
    assert all("activity" not in t for t in clean(payload())["targets"].values())
    p = payload(targets={"BTC": {"x": -1.8, "px": 60000.0, "activity": 0}, "ETH": {"x": -0.4, "px": 2000.0}},
                scalps=[{"coin": "BTC", "x": -1.2, "tp": 59400.0, "sl": 60420.0, "id": 7, "activity": 100}])
    msg = clean(p)
    assert msg["targets"]["BTC"]["activity"] == 0 and msg["scalps"][0]["activity"] == 100


@pytest.mark.parametrize("bad", [101, -1, 50.0, "50", True, None, [50]])
def test_a_malformed_activity_drops_the_whole_message(bad):
    assert clean(payload(targets={"BTC": {"x": -1.8, "px": 60000.0, "activity": bad},
                                  "ETH": {"x": -0.4, "px": 2000.0}})) is None
    assert clean(payload(scalps=[{"coin": "BTC", "x": -1.2, "tp": 59400.0, "sl": 60420.0, "id": 7,
                                  "activity": bad}])) is None
