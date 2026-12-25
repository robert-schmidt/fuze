"""A made-up mainnet state in a FUZE folder, for tests of `fuze ui` and for its screenshots. No real key anywhere:
keys.json says the key is in the OS keyring, which keys.state() reports as "set" without reading anything.

    FUZE_HOME=/some/temp/dir python tests/ui_fixture.py [pid]   writes it (status refreshed with the given pid)
"""

from __future__ import annotations

import json
import os
import sys
import time

from fuze import __version__, config, modes

SECRET = "ab" * 32  # what a key looks like; tests check it never reaches the page


def mainnet_home(now: float | None = None, pid: int | None = None, key_file: bool = False) -> None:
    now = time.time() if now is None else now
    h = config.ensure_home()
    config.save({**config.DEFAULTS, "mode": "mainnet", "mainnet_account": 281474, "testnet_account": 1207,
                 "risk_per_trade": 0.5, "daily_loss_frac": 0.05, "activity_min": 20})
    if key_file:  # the key in a 0600 file, as without a keyring
        config.atomic_write(h / "lighter-mainnet.key", SECRET)
        config.write_json(h / "keys.json", {"mainnet": "file", "testnet": "keyring"})
    else:
        config.write_json(h / "keys.json", {"mainnet": "keyring", "testnet": "keyring"})
    config.write_json(h / "rehearsal.json", {"ok": True, "net": "testnet", "machine": modes.machine(),
                                             "version": __version__, "t": now - 86400,
                                             "steps": [{"step": s, "ok": True} for s in modes.STEPS]})
    link = "https://app.lighter.xyz/explorer/accounts/281474"
    sig = {"v": 5, "seq": 90211, "rev": 412, "ts": now - 3, "expires": now + 57, "source": "paper", "state": "live",
           "prices": {"BTC": 58520.0, "ETH": 1642.4, "HYPE": 34.12, "LIT": 2.59, "SOL": 59.01, "ZEC": 819.0},
           "activity": {"BTC": 63, "ETH": 48, "HYPE": 12, "LIT": 31, "ZEC": 55},  # SOL's activity: not known
           "calls": [{"coin": "BTC", "id": 796, "side": "short", "confidence": 0.58, "repeats": 2, "px": 58911.0,
                      "tp": 58029.0, "sl": 59180.0, "opened": now - 3 * 3600, "activity": 71, "speed": 88},
                     {"coin": "ETH", "id": 795, "side": "long", "confidence": 0.51, "repeats": 1, "px": 1630.1,
                      "tp": 1660.0, "sl": 1615.0, "opened": now - 2 * 3600, "activity": 48},
                     {"coin": "HYPE", "id": 797, "side": "short", "confidence": 0.52, "repeats": 1, "px": 34.12,
                      "tp": 33.8, "sl": 34.4, "opened": now - 60, "activity": 12}],
           "why": "Short Bitcoin and HYPE after a failed push higher; long Ether on its own strength."}
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    # Bitcoin: two entries at risk per trade 0.5% and confidence 0.58 (the second when our algorithm made the call again),
    # at horizon 1 under the call's take profit and stop loss distances from its own average entry. Ether: one entry
    # an agent before 0.16.0 opened at horizon 5, before the setting went back to 1, held under its own pair, 2.78 times
    # as far as the call's, at 74% of the size; it is held under that pair until one of them fills.
    prots = {"BTC": {"coin": "BTC", "units": -0.0743, "tp": 58029.0, "sl": 59180.0, "id": 796, "risk": 2.02},
             "ETH": {"coin": "ETH", "units": 0.652, "tp": 1713.3, "sl": 1588.08, "id": 795, "risk": 1.46, "h": 5}}
    config.write_json(h / "state.json", {
        "mode": "mainnet", "rev": 412, "day": day, "day_start": 2460.0, "prots": prots, "done": {},
        "calls": {"BTC": {"id": 796, "side": "short", "h": 1, "seen": 2, "adds": 1, "units": -0.0743, "risk": 2.02},
                  "ETH": {"id": 795, "side": "long", "h": 5, "seen": 1, "adds": 0, "units": 0.652, "risk": 1.46}}})
    config.write_json(h / "status.json", {
        "t": now - 1, "pid": pid or os.getpid(), "version": __version__, "mode": "mainnet",
        "server": "https://fuze.trade", "account_link": link, "note": modes.realer_note("mainnet", "paper"),
        "reason": "Following revision 412: the agent aims for BTC short $4,348 (call 796, 2.02% of the balance at its "
                  "stop loss), ETH long $1,071 (call 795, 1.46% of the balance at its stop loss), HYPE none, LIT none, "
                  "SOL none, ZEC none. The HYPE call opened at activity 12, under your lowest of 20: not followed.",
        "flags": {"pause": False, "flatten": False},
        "account": {"balance": 2431.8, "positions": {"BTC": -0.0743, "ETH": 0.652},
                    "brackets": {"BTC": 796, "ETH": 795}},
        "signal": sig, "received_at": now - 2.5, "last_drop": "", "pending": None,
        "limits": {}, "started": now - 3 * 3600 - 420,
        "book": {"BTC": {"entry": 58911.0, "mark": 58520.0}, "ETH": {"entry": 1630.1, "mark": 1642.4}},
        "protected": prots,
        "day": day, "day_start": 2460.0, "stopped_day": None, "min_change_usd": 48.64,
        "wanted": {"BTC": -0.0743, "ETH": 0.652, "HYPE": 0.0, "LIT": 0.0, "SOL": 0.0, "ZEC": 0.0},
        "waiting": {}})
    tx = "0x" + "c3" * 32
    rows = [{"t": now - 3 * 3600, "mode": "mainnet", "coin": "BTC", "asked": -0.0371, "units": -0.0371,
             "worst": 58725.0, "reduce_only": False, "kind": "market", "result": "filled", "tx": tx,
             "link": f"https://app.lighter.xyz/explorer/logs/{tx}"},
            {"t": now - 5400, "mode": "mainnet", "coin": "BTC", "asked": -0.0372, "units": -0.0372,
             "worst": 58508.0, "reduce_only": False, "kind": "market", "result": "filled", "tx": tx,
             "link": f"https://app.lighter.xyz/explorer/logs/{tx}"},
            {"t": now - 3600, "mode": "mainnet", "coin": "ETH", "asked": 0.66, "units": 0.652, "worst": 1638.3,
             "reduce_only": False, "kind": "market", "result": "filled in part", "tx": tx,
             "link": "https://evil.example/explorer/logs/x"}]  # a link to anywhere but Lighter's explorer is dropped
    (h / "trades.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

if __name__ == "__main__":
    mainnet_home(pid=int(sys.argv[1]) if len(sys.argv) > 1 else None)
