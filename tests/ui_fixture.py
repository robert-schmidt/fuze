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
                 "risk_per_trade": 0.5, "max_position_usd": 400.0, "daily_loss_frac": 0.05, "activity_min": 20})
    if key_file:  # the key in a 0600 file, as without a keyring
        config.atomic_write(h / "lighter-mainnet.key", SECRET)
        config.write_json(h / "keys.json", {"mainnet": "file", "testnet": "keyring"})
    else:
        config.write_json(h / "keys.json", {"mainnet": "keyring", "testnet": "keyring"})
    config.write_json(h / "rehearsal.json", {"ok": True, "net": "testnet", "machine": modes.machine(),
                                             "version": __version__, "t": now - 86400,
                                             "steps": [{"step": s, "ok": True} for s in modes.STEPS]})
    link = "https://app.lighter.xyz/explorer/accounts/281474"
    sig = {"v": 4, "seq": 90211, "rev": 412, "ts": now - 3, "expires": now + 57, "source": "paper", "state": "live",
           "prices": {"BTC": 58520.0, "ETH": 1642.4, "HYPE": 34.12, "LIT": 2.59, "XMR": 416.25},
           "activity": {"BTC": 63, "ETH": 48, "HYPE": 12, "LIT": 31},  # XMR's activity: not known
           "calls": [{"coin": "BTC", "id": 796, "side": "short", "confidence": 0.58, "entries": 2, "entry": 58911.0,
                      "tp": 58029.0, "sl": 59442.0, "opened": now - 3 * 3600, "activity": 71},
                     {"coin": "ETH", "id": 795, "side": "long", "confidence": 0.51, "entries": 1, "entry": 1630.1,
                      "tp": 1660.0, "sl": 1615.0, "opened": now - 2 * 3600, "activity": 48},
                     {"coin": "HYPE", "id": 797, "side": "short", "confidence": 0.52, "entries": 1, "entry": 34.12,
                      "tp": 33.8, "sl": 34.4, "opened": now - 60, "activity": 12}],
           "why": "Short Bitcoin and HYPE after a failed push higher; long Ether on its own strength."}
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    config.write_json(h / "status.json", {
        "t": now - 1, "pid": pid or os.getpid(), "version": __version__, "mode": "mainnet",
        "server": "https://fuze.trade", "account_link": link, "note": modes.realer_note("mainnet", "paper"),
        "reason": "Following revision 412: the agent aims for BTC short $205 (call 796, 0.18% of the balance at its "
                  "stop loss), ETH long $40 (call 795, 0.02% of the balance at its stop loss), HYPE none, LIT none, "
                  "XMR none. The HYPE call opened at activity 12, under your lowest of 20: not followed.",
        "flags": {"pause": False, "flatten": False},
        "account": {"balance": 2431.8, "positions": {"BTC": -0.0035, "ETH": 0.0244},
                    "brackets": {"BTC": 796, "ETH": 795}},
        "signal": sig, "received_at": now - 2.5, "last_drop": "", "pending": None,
        "limits": {}, "started": now - 3 * 3600 - 420,
        "book": {"BTC": {"entry": 58911.0, "mark": 58520.0}, "ETH": {"entry": 1630.1, "mark": 1642.4}},
        "protected": {"BTC": {"coin": "BTC", "units": -0.0035, "tp": 58029.0, "sl": 59442.0, "id": 796, "risk": 0.18},
                      "ETH": {"coin": "ETH", "units": 0.0244, "tp": 1660.0, "sl": 1615.0, "id": 795, "risk": 0.02}},
        "day": day, "day_start": 2460.0, "stopped_day": None, "min_change_usd": 48.64,
        "wanted": {"BTC": -0.0035, "ETH": 0.0244, "HYPE": 0.0, "LIT": 0.0, "XMR": 0.0},
        "waiting": {}})
    tx = "0x" + "c3" * 32
    rows = [{"t": now - 3 * 3600, "mode": "mainnet", "coin": "BTC", "asked": -0.0035, "units": -0.0035,
             "worst": 58620.0, "reduce_only": False, "kind": "market", "result": "filled", "tx": tx,
             "link": f"https://app.lighter.xyz/explorer/logs/{tx}"},
            {"t": now - 2 * 3600, "mode": "mainnet", "coin": "ETH", "asked": 0.025, "units": 0.0244, "worst": 1650.0,
             "reduce_only": False, "kind": "market", "result": "filled in part", "tx": tx,
             "link": "https://evil.example/explorer/logs/x"}]  # a link to anywhere but Lighter's explorer is dropped
    (h / "trades.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


if __name__ == "__main__":
    mainnet_home(pid=int(sys.argv[1]) if len(sys.argv) > 1 else None)
