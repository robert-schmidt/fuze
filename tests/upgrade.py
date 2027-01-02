"""One long run of the agent on messages without the field `markets`, in all three places it trades, and everything it does
in it: orders, state.json, status.json, log lines, what it says. upgrade.json holds what agent 0.28.0 did, recorded with

    PYTHONPATH=<the 0.28.0 source>/src python tests/upgrade.py > tests/upgrade.json

test_markets.py compares it with this version: an agent with saved settings trades the same after the upgrade."""

import hashlib
import json
import logging
import os
import tempfile
from unittest.mock import patch

from conftest import Signer, payload
from fake_hyperliquid import FakeHyperliquid
from fake_lighter import FakeLighter

WHERE = ("simulation", "lighter", "hyperliquid")
SAVED = ({"coins": ["BTC", "ETH", "HYPE", "LIT", "SOL", "ZEC"], "confidence_min": 0.5, "risk_per_trade": 0.6},
         {"coins": ["BTC", "SOL"], "max_x": 1.2, "trail": False},
         {"coins": ["BTC", "ETH"], "horizon": 10})
PX = {"BTC": 60000.0, "ETH": 2000.0, "HYPE": 34.0, "LIT": 2.5, "SOL": 100.0, "ZEC": 819.0}


def k(coin, id, px=None, side="long", repeats=1, **kw):
    px, s = px or PX[coin], 1 if side == "long" else -1
    return {"coin": coin, "id": id, "side": side, "confidence": 0.52, "px": px, "tp": px * (1 + 0.02 * s), "sl": px * (1 - 0.02 * s),
            "repeats": repeats, "opened": 900.0, **kw}


def slow(coin, id, side="long"):
    return {"coin": coin, "id": id, "side": side, "confidence": 0.5, "px": PX[coin], "stop": 0.15, "opened": 900.0}


ALL = [k("BTC", 1), k("ETH", 2, side="short"), k("SOL", 3), k("ZEC", 4, confidence=0.5), k("LIT", 5), k("HYPE", 6)]
STEPS = [  # (seconds later, prices, what the message changes, a file put in the folder before it)
    (0, {}, {"calls": []}, None),
    (30, {}, {"rev": 2, "calls": ALL, "slow": [slow("BTC", 90), slow("ETH", 91, "short")]}, None),
    (30, {"BTC": 60500.0}, {"rev": 2, "calls": ALL, "slow": [slow("BTC", 90), slow("ETH", 91, "short")]}, None),  # the moving stop
    (30, {"SOL": 99.3}, {"rev": 3, "calls": [*ALL[:2], k("SOL", 3, repeats=2), *ALL[3:]], "slow": [slow("BTC", 90)]}, None),  # an add
    (30, {}, {"rev": 4, "calls": [k("BTC", 7, side="short"), ALL[2]], "slow": [], "prices": {**PX, "DOGE": 0.2, "XAU": 3570.0},
              "activity": {"BTC": 40}}, None),  # a turn, and names an agent does not know
    (30, {}, {"rev": 5, "calls": [k("BTC", 7, side="short"), {**k("SOL", 8), "coin": "XAU"}], "prices": {**PX, "XAU": 3570.0}}, None),
    (30, {"ETH": 1900.0}, {"rev": 6, "calls": [k("ETH", 9)]}, None),  # the exchange's price is far from the message's
    (30, {}, {"rev": 7, "calls": [{**k("BTC", 10), "tp": 1.0}]}, None),  # malformed: dropped
    (30, {}, {"rev": 8, "calls": [k("ETH", 11), k("BTC", 12)], "slow": [slow("ETH", 92)]}, None),
    (30, {}, {"rev": 8, "calls": [k("ETH", 11), k("BTC", 12)]}, "PAUSE"),
    (30, {}, {"rev": 9, "calls": [k("ETH", 11)]}, "FLATTEN"),
    (3600, {}, None, None)]


def run(where, saved) -> list:
    """Per step: what the agent said, and a fingerprint of all it has written and sent so far."""
    from fuze import config
    from fuze.agent import Agent
    signer, t, lines, out = Signer(), [1000.0], [], []
    with tempfile.TemporaryDirectory() as home:
        os.environ["FUZE_HOME"] = home
        clock, home = lambda: t[0], config.ensure_home()
        config.write_json(home / "config.json", {**saved, "exchange": "lighter" if where == "simulation" else where})
        px, sent, ex = dict(PX), lambda: [], None
        if where == "lighter":
            from fuze.lighter_venue import LighterVenue
            f = FakeLighter()
            px, sent = f.px, lambda: [f.levs, f.sent]
            ex = LighterVenue(f, home / "lighter.json", clock, net="mainnet", index=77)
        elif where == "hyperliquid":
            from eth_account import Account
            from fuze.hyperliquid_venue import HyperliquidClient, HyperliquidVenue
            key = "0x" + "11" * 32
            f = FakeHyperliquid(net="mainnet", agent=Account.from_key(key).address, clock=clock)
            f.px.update(PX)
            px, sent = f.px, lambda: f.actions
            net = patch.object(HyperliquidClient, "post", lambda self, path, body: f.post(path, json.loads(json.dumps(body))))
            net.start()  # before the client is made: it asks about the account at once, and no test reads the network
            c = HyperliquidClient("mainnet", "0x" + "a1" * 20, key, clock=clock)
            c.pace.cap, ex = 10 ** 9, HyperliquidVenue(c, clock, net="mainnet")
        a = Agent(config.load(), home=home, keys=signer.keys, clock=clock, exchange=ex, sleep=lambda s: None)
        seen = logging.Handler()
        seen.emit = lambda r: lines.append(r.getMessage())
        log = logging.getLogger("fuze")
        log.addHandler(seen), log.setLevel(logging.INFO)
        for i, (wait, moved, changes, flag) in enumerate(STEPS):
            t[0] += wait
            px.update({**PX, **moved})
            if flag:
                (home / flag).touch()
            if changes is not None:
                p = payload(seq=i + 1, ts=t[0], expires=t[0] + 60, **{"prices": {**PX, **(moved if "ETH" not in moved else {})}, **changes})
                a.handle(json.dumps(signer.envelope(json.dumps(p))))
            said = a.last_reason
            a.tick()
            status = {x: v for x, v in config.read_json(home / "status.json", {}).items() if x not in ("version", "pid")}
            files = {p.name: p.read_text() for p in sorted(home.iterdir()) if p.name not in ("status.json", "config.json", "agent.lock", "fuze.log")
                     and p.is_file()}
            whole = json.dumps([status, files, sent(), lines], default=str)
            for secret in (str(home), os.path.realpath(home)):
                whole = whole.replace(secret, "~")
            out.append({"said": said, "sha": hashlib.sha256(whole.encode()).hexdigest(), "_": whole})
        log.removeHandler(seen)
        if where == "hyperliquid":
            net.stop()
    return out


if __name__ == "__main__":
    print(json.dumps({f"{w} {i}": [{x: v for x, v in s.items() if x != "_"} for s in run(w, c)] for w in WHERE for i, c in enumerate(SAVED)}, indent=1))
