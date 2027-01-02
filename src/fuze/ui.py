"""`fuze ui`: a read-only page about the agent, on this computer only (default http://127.0.0.1:3893).

The page polls /api/status every few seconds. It works with or without `fuze run`: it reads the files the agent writes
in the FUZE folder (status.json, its memory state.json, trades.jsonl, the PAUSE / FLATTEN flags) and config.json, and
when the agent is not running it reads the public signal itself to say what the signal is now (checked against the
pinned key; nothing is written, the agent's replay guard is not touched).

This process sits next to the API key, so:
  - it binds 127.0.0.1 only; there is no option to bind anything else;
  - it answers only requests whose Host header is 127.0.0.1:<port> or localhost:<port> (DNS rebinding);
  - GET only; a fixed list of paths, the static files are read once from the package at start; the query string is
    ignored, nothing in a request reaches the filesystem;
  - every answer carries a strict Content-Security-Policy; the page has no inline script or style and loads nothing
    from anywhere else (no fonts, analytics or CDNs);
  - the JSON is built field by field: modes, numbers, plain-words text, public explorer links, and the API key state
    as "set" or "missing" (keys.state). This module never reads a key and never names a key file;
  - nothing here trades or changes a setting: the page shows the command to type instead.
"""

from __future__ import annotations

import errno
import http.client
import json
import math
import os
import time
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from urllib.parse import urlsplit

from fuze import __version__, config, keys, modes, sizing
from fuze.checks import setup_report
from fuze.protocol import COIN_NAME, COINS, NAMES, PATHS, PINNED, TYPES, VERSION, clean, verify
from fuze.sizing import LABELS, counted, example, fmt
from fuze.venue import EXPLORER, HYPERLIQUID_EXPLORER, account_link

HOST = "127.0.0.1"  # never anything else: this page is for the person at this computer
PORT = 3893  # F-U-Z-E on a phone keypad
SITE, DOCS = "https://fuze.trade", "https://docs.fuze.trade"
RUNNING_S = 30.0  # the agent steps at least every few seconds; a status older than this means it is not running
PEEK_S = 10.0  # when the agent is not running: read the public signal at most this often
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "font-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
FILES = {  # path -> (file in fuze/static, content type). Nothing else is ever served.
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/archivo.woff2": ("archivo.woff2", "font/woff2"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}


# --- reading the FUZE folder, tolerant of anything missing or odd ------------------------------------------------

def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def _text(v, limit: int = 600) -> str:
    return "".join(ch for ch in v if ch.isprintable())[:limit] if isinstance(v, str) else ""


def _dict(d, key) -> dict:
    """d[key] when both are objects, else an empty one."""
    v = d.get(key) if isinstance(d, dict) else None
    return v if isinstance(v, dict) else {}


def _read(path) -> dict:
    try:
        d = config.read_json(path)
    except (ValueError, OSError):
        return {}
    return d if isinstance(d, dict) else {}


def _alive(pid) -> bool | None:
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        return None
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:  # exists, owned by someone else
        return True
    return True


def _since(path):
    try:
        return path.stat().st_mtime
    except OSError:
        return None


def _link(url):
    """Only an https link to an exchange's own explorer pages is passed to the page."""
    ok = isinstance(url, str) and any(url.startswith(e + "/") for e in (*EXPLORER.values(), *HYPERLIQUID_EXPLORER.values()))
    return url if ok and len(url) < 400 and url.isprintable() and " " not in url else None


def _utc_day(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).date().isoformat()


def _tail(path, n: int = 20) -> list:
    """The last n lines of trades.jsonl, newest first, as plain fields (reads at most the last 64 KB)."""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - 65536))
            data = f.read()
    except OSError:
        return []
    lines = data.decode("utf-8", "replace").splitlines()[1 if size > 65536 else 0:]
    out = []
    for line in reversed(lines):
        try:
            r = json.loads(line.replace("\0", ""))  # zero bytes a hard stop of the computer left
        except ValueError:
            continue
        if not isinstance(r, dict) or not _coin(r.get("coin")):
            continue
        out.append({"t": _num(r.get("t")), "coin": r["coin"], "name": NAMES[r["coin"]], "units": _num(r.get("units")),
                    "asked": _num(r.get("asked")), "px": _num(r.get("px")), "worst": _num(r.get("worst")),
                    "pnl": _num(r.get("pnl")), "kind": _text(r.get("kind"), 40), "result": _text(r.get("result"), 40),
                    "mode": r.get("mode") if r.get("mode") in config.MODES else None, "link": _link(r.get("link"))})
        if len(out) >= n:
            break
    return out


def _coin(c) -> bool:
    """A market's name as a message may give it: one of COINS, or one a message described."""
    return isinstance(c, str) and COIN_NAME.fullmatch(c) is not None


def _signal(sig, slow: bool = False) -> dict | None:
    """The fields of a verified, cleaned signal that the page shows. slow: the user's horizon is above 1, so the calls
    shown are the ones the agent follows there, our slow calls (`no_slow`: the message carries none)."""
    if not isinstance(sig, dict):
        return None
    told = sig.get("markets") or {}  # as protocol.clean passed them
    kinds = {c: d["type"] for c, d in told.items()}
    known = {*COINS, *kinds}
    got = sig.get("slow" if slow else "calls")
    calls = [k for k in got if isinstance(k, dict) and k.get("coin") in known] if isinstance(got, list) else []
    prices = sig.get("prices") if isinstance(sig.get("prices"), dict) else {}
    act = sig.get("activity") if isinstance(sig.get("activity"), dict) else {}

    def score(v):
        return v if isinstance(v, int) and not isinstance(v, bool) else None

    return {"state": sig.get("state") if sig.get("state") in ("live", "flat", "offline") else None,
            "rev": sig.get("rev") if isinstance(sig.get("rev"), int) else None,
            "seq": sig.get("seq") if isinstance(sig.get("seq"), int) else None,
            "ts": _num(sig.get("ts")), "expires": _num(sig.get("expires")),
            "source": sig.get("source") if sig.get("source") in modes.SOURCE_RANK else None,
            "why": _text(sig.get("why"), 2000),  # as much as the protocol lets through
            "prices": [{"coin": c, "name": NAMES[c], "px": _num(v), "activity": score(act.get(c))}
                       for c, v in sorted(prices.items(), key=lambda x: (x[0] not in COINS, x[0])) if c in known],
            "follows": "slow" if slow else "short-term", "no_slow": slow and not isinstance(got, list),
            "calls": [{"coin": k["coin"], "name": NAMES[k["coin"]], "side": k.get("side") if k.get("side") in
                       ("long", "short") else None, "confidence": _num(k.get("confidence")),
                       "repeats": score(k.get("repeats")), "open_px": _num(k.get("px")), "tp": _num(k.get("tp")),
                       "sl": _num(k.get("sl")), "id": score(k.get("id")), "activity": score(k.get("activity")),
                       "speed": score(k.get("speed")), **({"type": kinds[k["coin"]]} if k["coin"] in kinds else {}),
                       **({"hold": True} if (told.get(k["coin"]) or {}).get("hold") else {}),
                       "opened": _num(k.get("opened")), **({"stop": _num(k.get("stop"))} if slow else {})}
                      for k in calls]}


def _int(v, lo: int = 0, hi: int = 2 ** 53):  # a call's id as the protocol allows it (a slow call's is over 10^9)
    return v if isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi else None


def leverage(coin: str, read: dict | None = None, exchange: str = "lighter") -> float | None:
    """The leverage a coin's market runs at: the highest the exchange allows there, which the agent sets before it opens
    (lighter_venue, hyperliquid_venue), as the agent's last account read gives it (`read`), else sizing.LEVERAGE."""
    v = _num((read or {}).get(coin))
    return v if v and v >= 1 else sizing.LEVERAGE[exchange].get(coin)


def _verdict(k: dict, cfg: dict, state: str, fresh: bool, held: dict, mine: dict, done: dict, waiting: dict,
             rows: list, tol, absent, px: dict, passed: dict, a: dict, wanted: dict, unusual: dict,
             paired) -> dict:
    """What the agent does with one of our calls, checked in the order follow.decide checks it, in its words:
    {"do": "held" | "skipped" | "closed" | "off" | "waiting" | "", "why": plain words}. a: the account as status.json
    has it; wanted: what the agent aims for; unusual: _unusual() of each market it holds; paired: the markets with a take
    profit and a stop loss of their own."""
    from fuze.follow import call_problem, fast, outside, refused
    c, name, cid = k["coin"], k["name"], k["id"]
    cur, slow = mine.get(c) or {}, "stop" in k  # slow: one of our slow calls (a horizon above 1)
    if held.get(c) and cur.get("id") == cid and unusual.get(c):
        said = unusual[c]
        return {"do": "held", "why": said.removeprefix("Your agent ") if said.startswith("Your agent ") else f"holds it. {said}"}
    if held.get(c) and cur.get("id") == cid and slow:
        return {"do": "held", "why": "holds it with no take profit or stop loss of its own: the emergency stop rests "
                                     "for it, and it closes when the call ends."}
    if held.get(c) and cur.get("id") == cid and c not in paired:
        return {"do": "held", "why": "holds it. Its take profit and stop loss are not in place now: the emergency stop "
                                     "covers it, and your agent places them again or closes it."}
    if held.get(c) and cur.get("id") == cid:
        h = cur.get("h") or 1
        return {"do": "held", "why": "holds it" + (f" at horizon {h}, under its own take profit and stop loss."
                                                    if h > 1 else " at horizon 1, under its own take profit and stop "
                                                                  "loss from its own average entry: it adds by your "
                                                                  "add rule when the call repeats, "
                                                                  + ("" if c in COINS else f"as far as the limit of "
                                                                     f"{sizing.NEW_ALL:g} times your balance for all "
                                                                     "markets outside the six coins together leaves "
                                                                     "room, ") + "and closes when the call ends."
                                                                  + (" No moving stop: the call opened in a busy, "
                                                                     "fast market." if cfg["trail"] and fast(k)
                                                                     else ""))}
    if not config.follows(cfg, c, {c: k}):
        return {"do": "skipped", "why": f"does not follow it: {name} is not among your markets."}  # a coin: calls on
        # types not followed are only counted (snapshot)
    if c in absent:
        return {"do": "skipped", "why": f"does not follow it: the exchange lists no {c} market here."}
    if held.get(c) and (cur.get("h") or 1) > 1 and not cur.get("slow") and cur.get("id") is not None:
        return {"do": "skipped", "why": f"does not follow it: your position from call {cur['id']} is held at "
                                        f"horizon {cur['h']} until its own take profit or stop loss fills."}
    if done.get(c) == cid and held.get(c):
        return {"do": "closed", "why": "is closing what is left of it: the order has not gone through yet. The same call "
                                       "is not opened again."}
    if done.get(c) == cid:
        return {"do": "closed", "why": "no longer holds it: its position left the exchange (its emergency stop "
                                       "filled, or it was closed there), and the same call is not opened again."
                if slow else "no longer holds it: its take profit or stop loss filled, or your agent closed it "
                "because these orders could not be placed or did not fill; the same call is not opened again."}
    if passed.get(c) == cid:
        return {"do": "skipped", "why": "does not open it: less than half of its entry fit under your caps beside "
                                        "what you held when it was called."
                + ("" if c in COINS else " All markets outside the six coins together are held at no more than "
                   f"{sizing.NEW_ALL:g} times your balance.")}
    out = outside(cfg, k) if cur.get("id") != cid else ""  # one it has taken is kept, also before its position shows
    if out:
        return {"do": "skipped", "why": f"does not open it: it opened at {out}."}
    if k.get("hold"):
        return {"do": "skipped", "why": "does not open it: our signal has it on hold."}
    off = {"never": "it is not running", "stopped": "it is not running", "paused": "PAUSE is on",
           "flatten": "FLATTEN is on", "daily_stop": "your daily loss stop has closed everything for today"}.get(state)
    if off:
        return {"do": "off", "why": f"does not open it while {off}."}
    if not fresh:
        return {"do": "off", "why": "does not open it while the signal is not fresh."}
    p = px.get(c)
    why = _text(refused(c, p, a), 300)
    if why:
        return {"do": "skipped", "why": f"does not open it: {why}."}
    w = 0.0 if slow else cfg.get("scalp_wait") or 0.0
    if waiting.get(c) and w and k["open_px"] and k["side"]:
        point = k["open_px"] * (1 - (1 if k["side"] == "long" else -1) * w / 100)
        return {"do": "waiting", "why": f"waits to open it until the price reaches {point:,.6g}, your wait of {w:g}% "
                                        f"from the call's price."}
    problem = call_problem({**k, "px": k["open_px"]}, p) if p and k["side"] and None not in (
        k["tp"], k["sl"], k["open_px"]) else ""
    if problem:
        return {"do": "skipped", "why": f"does not open it: {problem}."}
    r = next((r for r in rows if r["coin"] == c), None)
    if r and r["under_min_change"] and abs(r["held_usd"]) < 0.005:
        return {"do": "skipped", "why": f"does not open it: its entry, ${abs(r['asked_usd']):,.0f}, is under "
                                        f"${tol:,.0f}, the smallest change it makes."}
    if slow and wanted.get(c) == 0:
        return {"do": "skipped", "why": "does not open it yet: too little room under your caps beside what you hold, or "
                                        "you just changed your horizon, which counts from the signal's next revision."}
    return {"do": "", "why": "does not hold it right now; its last step, at the top of this page, says why."}


def _last_settings(s: dict) -> dict:
    """The settings the agent last ran with, as far as status.json has them, while config.json cannot be read; without
    an agent's status the standard ones."""
    was = {**{k: v for k, v in _dict(s, "limits").items() if k in config.LIMITS}, "mode": s.get("mode"),
           "exchange": "hyperliquid" if "hyperliquid" in str(s.get("account_link")) else "lighter"}
    try:
        return config.validate({k: v for k, v in was.items() if v is not None})
    except ValueError:
        return config.validate({})


def _unusual(c: str, state: str, signal, a: dict, closing: bool, quiet: bool) -> str:
    """Why a position is not simply held until its call ends, in a sentence; empty when it is. signal: as status.json
    has it; closing: the agent wants none of it; quiet: no fresh signal, or it is offline. The page would otherwise say
    what does not happen now: that it adds, and closes with the call."""
    told = _dict(signal, "markets")
    if state in ("never", "stopped"):
        return "Until your agent runs again, nothing is added and it is not closed when the call ends."
    if state == "paused":
        return "PAUSE is on: nothing is added, and it is not closed when the call ends."
    if c in _dict(a, "unread"):
        return "Its exchange does not answer now: these figures are from the last read."
    if closing:
        return "Your agent is closing it: the order has not gone through yet."
    if quiet:
        return "No fresh signal: nothing is added, and it is not closed when the call ends, until the signal is back."
    if _dict(told, c).get("hold"):
        return "Our signal has it on hold: nothing is added or closed by the call, and its take profit and stop loss stay."
    if c not in COINS and c not in _dict(signal, "prices"):
        return "Our last message gives no price of it: it is kept as it is."
    return ""


def _flag(coins: list, more) -> str:
    """The value of `fuze limits --markets` for the markets followed now and the types in `more`."""
    return ",".join((["all"] if set(COINS) <= set(coins) else [c for c in coins if c in COINS])
                    + [t for t in TYPES if t in coins or t in more])


def peek(server: str, timeout: float = 4.0) -> dict | None:
    """The public signal now, verified against the pinned key, or None. Writes nothing (the agent's replay guard is
    the agent's own)."""
    from fuze.agent import MAX_LINE, opener

    req = urllib.request.Request(server + PATHS[0], headers={"User-Agent": f"fuze-agent/{__version__} (ui)"})
    try:
        with opener().open(req, timeout=timeout) as r:
            body = r.read(MAX_LINE + 1)
        if len(body) > MAX_LINE:
            return None
        msg = verify(json.loads(body), PINNED)
    except Exception:
        return None
    if not msg or msg.get("v") != VERSION or isinstance(msg.get("v"), bool):
        return None
    return clean(msg)


class Peeker:
    """peek(), at most every PEEK_S seconds, remembered between polls of the page."""

    def __init__(self, fetch=peek):
        self.fetch, self.t, self.msg, self.at = fetch, 0.0, None, None

    def get(self, server: str, now: float):
        if self.fetch and now - self.t >= PEEK_S:
            self.t = now
            msg = self.fetch(server)
            if msg:
                self.msg, self.at = msg, now
        return self.msg, self.at


def snapshot(now: float | None = None, peeker: Peeker | None = None) -> dict:
    """Everything the page shows, as plain JSON. Never a key, never a key file's name."""
    now = time.time() if now is None else now
    h = config.home()
    s = _read(h / "status.json")
    try:
        cfg, cfg_error = config.load(), ""
    except (ValueError, OSError) as e:
        cfg, cfg_error = _last_settings(s), _text(str(e), 300)
    mode = cfg["mode"]

    # the agent
    t = _num(s.get("t"))
    age = now - t if t else None
    alive = _alive(s.get("pid"))
    running = age is not None and age < RUNNING_S and alive is not False
    pause, flatten = h / "PAUSE", h / "FLATTEN"
    flags = {"pause": pause.exists(), "flatten": flatten.exists(),
             "daily_stop": s.get("stopped_day") == _utc_day(now)}
    if not s:
        state, since = "never", None
    elif not running:
        state, since = "stopped", t
    elif flags["flatten"]:
        state, since = "flatten", _since(flatten)
    elif flags["daily_stop"]:
        state, since = "daily_stop", None
    elif flags["pause"]:
        state, since = "paused", _since(pause)
    else:
        state, since = "running", _num(s.get("started"))
    agent_mode = s.get("mode") if s.get("mode") in config.MODES else None
    trading = agent_mode if running and agent_mode else mode

    # the account the agent last read, and the agent's memory of the calls it holds (follow.decide: per coin the call
    # it follows, its horizon, its adds and what it loses at its stop loss), when that memory is of the same account
    a = _dict(s, "account")
    # no account read since the agent started, or an account on an exchange that no agent here has read yet
    unknown = not isinstance(s.get("account"), dict) and (bool(s) or mode != "simulation")
    bal = _num(a.get("balance"))
    held = a.get("positions") if isinstance(a.get("positions"), dict) else {}
    held = {c: _num(v) for c, v in held.items() if _coin(c) and _num(v)}
    brackets = {c: b for c, b in a["brackets"].items() if _coin(c) and isinstance(b, int)} \
        if isinstance(a.get("brackets"), dict) else {}
    book = s.get("book") if isinstance(s.get("book"), dict) else {}
    guards = a.get("guards") if isinstance(a.get("guards"), dict) else {}
    absent = [c for c in a.get("absent") or [] if _coin(c)] if isinstance(a.get("absent"), list) else []
    levs = a.get("leverage") if isinstance(a.get("leverage"), dict) else {}  # the exchange's highest, per market
    prots = s.get("protected") if isinstance(s.get("protected"), dict) else {}
    if "coin" in prots:  # a status.json written by agent 0.5.0: one pair, and the ids the exchange showed as a list
        prots = {prots["coin"]: prots} if _coin(prots.get("coin")) else {}
        if isinstance(a.get("brackets"), list):
            brackets = {c: p.get("id") for c, p in prots.items() if p.get("id") in a["brackets"]}
    prots = {c: p for c, p in prots.items() if _coin(c) and isinstance(p, dict)}
    mem = _read(h / "state.json")
    ours = mem.get("mode") == s.get("mode") and bool(s)
    mine, done, passed = {}, {}, {}
    for c, k in (mem.get("calls") if ours and isinstance(mem.get("calls"), dict) else {}).items():
        if _coin(c) and isinstance(k, dict) and _int(k.get("id")) is not None:
            mine[c] = {"id": k["id"], "h": _int(k.get("h"), 1, 10) or 1, "adds": _int(k.get("adds")),
                       "risk": _num(k.get("risk")), "moved": _num(k.get("stop")) is not None or k.get("be") is True,
                       "slow": k.get("slow") is True}
    for key, into in (("done", done), ("passed", passed)):  # closed by its own pair; passed over for room
        for c, i in (mem.get(key) if ours and isinstance(mem.get(key), dict) else {}).items():
            if _coin(c) and _int(i) is not None:
                into[c] = i
    for c, p in prots.items():  # no memory of it (an agent before 0.11.0): the pair says which call it holds
        if c not in mine and _int(p.get("id")) is not None:
            mine[c] = {"id": p["id"], "h": _int(p.get("h"), 1, 10) or 1, "adds": None, "risk": _num(p.get("risk")),
                       "moved": False}
    slow = cfg["horizon"] > 1  # the agent follows our slow calls (follow.for_horizon)

    def seen(msg) -> dict | None:
        """The signal as the page shows it. Calls on types of market not followed are only counted (`left`), with the
        types (`left_types`) and the value of --markets that adds them. Settings that cannot be read hide nothing."""
        if not isinstance(msg, dict) or cfg_error:
            return _signal(msg, slow)
        mine_, n = config.shown(cfg, msg)
        types = {d.get("type") for d in _dict(msg, "markets").values() if isinstance(d, dict)} - set(cfg["coins"])
        out = _signal(mine_, slow)
        out.update(left=n, left_types=[x for x in TYPES if x in types], left_flag=_flag(cfg["coins"], types))
        return out
    sig = seen(s.get("signal"))
    received = _num(s.get("received_at"))
    sig_px = {x["coin"]: x["px"] for x in (sig or {}).get("prices", [])}
    sig_calls = {k["coin"]: k for k in (sig or {}).get("calls", [])}
    cfg_adds = cfg["max_adds"]
    wanted = _dict(s, "wanted")
    said, heard = (sig or {}).get("state"), _num(mem.get("live_at"))
    fresh = bool(sig and sig["expires"] and now < sig["expires"] and received and now - received <= 60)
    quiet, out_after = not fresh or said == "offline", cfg["stale_flat_min"]  # as follow.decide checks them
    out_now = (state in ("flatten", "daily_stop") or not quiet and said == "flat"
               or bool(quiet and out_after and heard and now - heard > out_after * 60))
    unusual = {c: _unusual(c, state, s.get("signal"), a, out_now or wanted.get(c) == 0, quiet) for c in held}
    positions = []
    for c in sorted(held, key=lambda c: (c not in COINS, c)):
        units = held.get(c)
        if not units:
            continue
        b = book.get(c) if isinstance(book.get(c), dict) else {}
        entry, mark = _num(b.get("entry")) or None, _num(b.get("mark")) or sig_px.get(c)
        result = units * (mark - entry) if entry and mark else None
        g = guards.get(c) if isinstance(guards.get(c), dict) else {}
        prot = prots.get(c, {})
        pid = _int(prot.get("id"))
        cur = mine.get(c) or {}
        if pid is not None and cur.get("id") != pid:  # the memory is of another call than the pair resting
            cur = {}
        call = pid if pid is not None else cur.get("id")
        h_ = cur.get("h") or _int(prot.get("h"), 1, 10) or 1
        risk = cur.get("risk") if cur.get("risk") is not None else _num(prot.get("risk"))
        k = sig_calls.get(c)
        lev, at = leverage(c, levs, cfg["exchange"]), entry or mark
        positions.append({"coin": c, "name": NAMES[c], "unusual": unusual[c], "unread": c in _dict(a, "unread"), "side": "short" if units < 0 else "long", "units": units,
                          "stop": _num(g.get("stop")) or None, "stop_units": _num(g.get("units")) or None,
                          "usd": abs(units) * mark if mark else None, "entry": entry, "mark": mark,
                          "result": result, "result_pct": result / (abs(units) * entry) * 100 if result is not None
                          else None,
                          "lev": lev, "margin": abs(units) * at / lev if lev and at else None,
                          "call": call, "horizon": h_, "tp": _num(prot.get("tp")) or None,
                          "sl": _num(prot.get("sl")) or None, "pair_units": _num(prot.get("units")) or None,
                          "protected": pid is not None and brackets.get(c) == pid, "risk": risk,
                          "adds": cur.get("adds"), "max_adds": cfg_adds if h_ == 1 else 0,
                          "entries": cur["adds"] + 1 if cur.get("adds") is not None else None,
                          "moved": bool(cur.get("moved")) and h_ == 1,  # its stop moved by the ladder or an add in profit
                          "slow": bool(cur.get("slow")),  # on one of our slow calls: no pair, never repeated
                          "repeats": k["repeats"] if k and call is not None and k["id"] == call and not slow else None})
    exposure = sum(p["usd"] or 0 for p in positions)
    margin = sum(p["margin"] or 0 for p in positions)
    from fuze.follow import describe_compare, from_status
    rows, tol = from_status(s) if running else ([], None)
    late = s.get("waiting") if running and isinstance(s.get("waiting"), dict) else {}  # calls held back by the wait
    waiting = {c.split(" ")[0]: _text(x, 400) for c, x in late.items()
               if isinstance(c, str) and c.split(" ")[0] in sig_px and isinstance(x, str)}
    shown = [r for r in rows if abs(r["asked_usd"]) >= 0.005 or abs(r["held_usd"]) >= 0.005]  # markets with something
    asked = {"rows": rows, "lines": [_text(x, 400) for x in describe_compare(shown, tol)], "waiting": waiting,
             "min_change": _num(tol) or None}
    day_start = _num(s.get("day_start"))
    today_known = bool(bal and day_start and s.get("day") == _utc_day(now))
    frac = cfg["daily_loss_frac"]
    daily = None
    if today_known:
        allowed, lost = counted(cfg, day_start) * frac, max(0.0, day_start - bal)
        daily = {"day_start": day_start, "floor": day_start - allowed, "allowed": allowed, "lost": lost,
                 "used": min(1.0, lost / allowed) if allowed else None}

    # the signal: the agent's last verified one, or (agent not running) the public one read by this page
    origin = "agent"
    if not running and peeker:
        msg, at = peeker.get(cfg["server"], now)
        if msg and (not sig or (msg.get("ts") or 0) > (sig["ts"] or 0)):
            sig, received, origin = seen(msg), at, "page"
    if sig:
        sig.update(origin=origin, received_at=received, age=now - sig["ts"] if sig["ts"] else None,
                   fresh=bool(sig["expires"] and now < sig["expires"] and received and now - received <= 60),
                   source_words=modes.SOURCE_NAMES.get(sig["source"], ""),
                   note=running and _text(s.get("note"), 1000)  # the agent's own, which begins with the other one
                   or (modes.realer_note(trading, sig["source"], config.title(cfg)) if sig["source"] else ""))
        px = {x["coin"]: x["px"] for x in sig["prices"] if x["px"]}
        for k in sig["calls"]:  # what the agent does with each of our calls, and why
            k["px"] = px.get(k["coin"])
            k["agent"] = _verdict(k, cfg, state, sig["fresh"] or origin == "page", held, mine, done, waiting, rows,
                                  tol, absent, px, passed, a, wanted, unusual, prots)
            if cfg_error and k["agent"]["do"] != "held":  # by standard settings, which are not the user's
                k["agent"] = {"do": "off", "why": "decides by the last settings it could read: config.json cannot be "
                              "read now." if running else "cannot start until config.json can be read."}

    nets = {net: {"key": keys.state(net, cfg["exchange"]), "account": config.account(cfg, net),
                  "link": _link(account_link(net, config.account(cfg, net)))} for net in config.NETS}
    sizing_bal = bal if bal and bal > 0 else cfg["dry_balance"]
    try:
        checks = [{"ok": bool(r["ok"]), "check": _text(r["check"], 120), "detail": _text(r["detail"], 400)}
                  for r in setup_report()]
    except Exception as e:  # a check that breaks must not take the page down
        checks = [{"ok": False, "check": "Setup check", "detail": _text(f"could not run: {type(e).__name__}")}]
    rehearsal = modes.rehearsal_problem(cfg["exchange"])
    return {
        "now": now, "version": __version__, "links": {"site": SITE, "docs": DOCS}, "server": cfg["server"],
        "agent": {"state": state, "running": running, "since": since, "last_step": t, "age": age,
                  "reason": _text(s.get("reason"), 1500), "mode": agent_mode,
                  "version": _text(s.get("version"), 20), "last_drop": _text(s.get("last_drop"), 200)},
        "flags": {**flags, "pause_since": _since(pause), "flatten_since": _since(flatten)},
        "mode": {"name": mode, "exchange": config.title(cfg), "trading": trading, "real_money": "mainnet" in (mode, trading),
                 "mismatch": bool(running and agent_mode and agent_mode != mode),
                 "explorer": _link(s.get("account_link")) if running else nets.get(mode, {}).get("link")},
        "account": {"balance": bal, "simulated_start": cfg["dry_balance"] if mode == "simulation" else None,
                    "today_known": today_known, "today": bal - day_start if today_known else None,
                    "today_pct": (bal - day_start) / day_start * 100 if today_known else None,
                    "unknown": unknown, "exposure": None if unknown else exposure,
                    "exposure_x": exposure / bal if bal else None,
                    "margin": margin if positions else None, "margin_pct": margin / bal * 100 if bal and positions
                    else None},
        "positions": positions, "asked": asked, "signal": sig,
        "limits": {"balance": sizing_bal, "counted": counted(cfg, sizing_bal), "risk_per_trade": cfg["risk_per_trade"],
                   "max_adds": cfg["max_adds"], "add_at_loss": cfg["add_at_loss"], "add_from_bps": cfg["add_from_bps"],
                   "add_by_confidence": cfg["add_by_confidence"],
                   "trail": cfg["trail"], "coins": list(cfg["coins"]),
                   "types_words": sizing.types_words([c for c in cfg["coins"] if c in TYPES]).strip(), "activity_min": cfg["activity_min"],
                   "activity_max": cfg["activity_max"], "confidence_min": cfg["confidence_min"],
                   "horizon": cfg["horizon"],
                   "max_x": cfg["max_x"], "exposure_usd": cfg["max_x"] * counted(cfg, sizing_bal),
                   "max_position_usd": cfg["max_position_usd"], "max_balance_usd": cfg["max_balance_usd"],
                   "stale_flat_min": cfg["stale_flat_min"], "scalp_wait": cfg["scalp_wait"],
                   "values": {k: fmt(k, cfg[k]) for k in LABELS}, "labels": dict(LABELS), "daily": daily,
                   "daily_frac": frac, "example": example(cfg, sizing_bal)},
        "trades": _tail(h / "trades.jsonl"), "checks": checks, "keys": nets,
        "rehearsal": "passed" if not rehearsal else rehearsal, "config_error": cfg_error,
    }


# --- the HTTP server --------------------------------------------------------------------------------------------

def _static() -> dict:
    root = resources.files("fuze") / "static"
    return {path: (root.joinpath(name).read_bytes(), ctype) for path, (name, ctype) in FILES.items()}


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = "fuze", ""
    timeout = 10  # a client that sends nothing does not hold a thread for long

    def version_string(self) -> str:  # no Python version in the Server header
        return "fuze"

    def log_message(self, *args) -> None:  # quiet: one line per poll would bury the terminal
        pass

    def _send(self, code: int, body: bytes, ctype: str, extra=None) -> None:
        self.send_response(code)
        for k, v in {"Content-Type": ctype, "Content-Length": str(len(body)), "Content-Security-Policy": CSP,
                     "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
                     "Cross-Origin-Resource-Policy": "same-origin", "Cross-Origin-Opener-Policy": "same-origin",
                     "X-Frame-Options": "DENY", "Cache-Control": "no-store", **(extra or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _plain(self, code: int, text: str, extra=None) -> None:
        self._send(code, (text + "\n").encode(), "text/plain; charset=utf-8", extra)

    def _host_ok(self) -> bool:
        hosts = self.headers.get_all("Host") or []
        port = self.server.server_address[1]
        return len(hosts) == 1 and hosts[0].strip().lower() in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self) -> None:
        if not self._host_ok():  # a page on another site that points its own name at 127.0.0.1 gets nothing
            return self._plain(421, "This page answers only at http://127.0.0.1 or http://localhost with its port.")
        path = urlsplit(self.path).path  # the query string is ignored
        if path == "/api/status":
            body = json.dumps(snapshot(peeker=self.server.peeker), allow_nan=False).encode()
            return self._send(200, body, "application/json")
        if path == "/api/ping":
            return self._send(200, json.dumps({"fuze": "ui", "version": __version__}).encode(), "application/json")
        if path in self.server.files:
            body, ctype = self.server.files[path]
            return self._send(200, body, ctype)
        return self._plain(404, "Not found.")

    def _refuse(self) -> None:
        self._plain(405, "This page is read-only: GET only.", {"Allow": "GET"})

    do_HEAD = do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_CONNECT = do_TRACE = _refuse


def make_server(port: int = PORT, peeker: Peeker | None = None) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer((HOST, port), Handler)
    httpd.daemon_threads = True
    httpd.files, httpd.peeker = _static(), peeker
    return httpd


def probe(port: int, timeout: float = 1.0) -> str:
    """The version of the FUZE page that answers on 127.0.0.1:port; empty when none does."""
    try:
        c = http.client.HTTPConnection(HOST, port, timeout=timeout)
        c.request("GET", "/api/ping", headers={"Host": f"{HOST}:{port}"})
        r = c.getresponse()
        d = json.loads(r.read(4096)) if r.status == 200 else {}
        c.close()
        return (_text(d.get("version"), 20) or "unknown") if d.get("fuze") == "ui" else ""
    except (OSError, ValueError, http.client.HTTPException, AttributeError):
        return ""


def where() -> dict:
    """For the MCP server: the page's address and whether it answers. Read only."""
    info = _read(config.home() / "ui.json")
    port = info.get("port")
    port = port if isinstance(port, int) and not isinstance(port, bool) and 1024 <= port <= 65535 else PORT
    url = f"http://{HOST}:{port}"
    up = bool(probe(port))
    return {"address": url, "running": up,
            "say": (f"The FUZE page is open at {url} (only on this computer, read-only)." if up else
                    f"The FUZE page is not running. Start it in a terminal with `fuze ui --open`; it will be at "
                    f"{url}."),
            "read_only": "The page shows status, balance, positions with their margin, our calls and what the agent "
                         "does with each, the settings and setup; it cannot trade or change settings."}


def _say(text: str) -> None:
    print(text, flush=True)


def serve(port: int = PORT, open_browser: bool = False, say=_say) -> int:
    if not 1024 <= port <= 65535:
        say("The port must be a whole number from 1024 to 65535.")
        return 2
    try:
        httpd = make_server(port, Peeker())
    except OSError as e:
        if e.errno != errno.EADDRINUSE:
            raise
        url = f"http://{HOST}:{port}"
        other = probe(port)
        if other == __version__:
            say(f"A FUZE page is already running at {url}. Open that, or stop it first.")
        elif other:
            say(f"A FUZE page of another version, {other}, is still running at {url}: stop it (Ctrl+C in its terminal) "
                "and start this one again.")
        else:
            say(f"Port {port} on {HOST} is taken by another program. Choose another: `fuze ui --port {port + 1}`.")
        return 2
    url = f"http://{HOST}:{port}"
    marker = config.ensure_home() / "ui.json"
    config.write_json(marker, {"port": port, "pid": os.getpid(), "t": time.time()})
    say(f"FUZE page: {url}  (only on this computer, read-only; it never trades). Ctrl+C to stop.")
    if open_browser:
        import webbrowser
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        say("Stopped the FUZE page.")
    finally:
        httpd.server_close()
        if _read(marker).get("pid") == os.getpid():
            marker.unlink(missing_ok=True)
    return 0
