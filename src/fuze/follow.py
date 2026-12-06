"""The follow decision: a pure function from (signal, account, limits, flags, memory) to target positions.

No I/O here. `memory` is a small dict the agent keeps between calls; decide() returns the updated copy. Per coin it
remembers the call it follows and what it took of it (`calls`), the take profit and stop loss the agent placed
(`prots`) and the call that already closed at one of them (`done`), so that call is never opened again.

The signal carries calls, never sizes (protocol v4, owner 2026-12-06): per coin our account's call, its side and
confidence, how many entries it has, its take profit and stop loss. What to do with it is decided here, from the user's
settings alone (followed(), decide()):
- open: a call on one of the user's coins, opened at an activity in the user's range, with its stop loss on the losing
  side of the price and no more than 1.5% away, is opened with one entry sized from `risk_per_trade`
  (entry_units, sizing.entry_usd). An agent that first sees a call with several entries opens one.
- add: when our account adds to the call (its entries rise), one more entry, sized the same way at that moment, up to
  the user's `max_adds`, at horizon 1 only.
- turn: a new call on the other side of a coin held at horizon 1 closes what is held and opens the new side; the agent
  cancels the old take profit and stop loss, closes with a reduce-only order, then opens (agent.trade).
- close: at horizon 1, when the call leaves the signal (our take profit, stop loss or close), or when its own pair
  fills first.
Sizes are fixed when an entry is taken: the price moving does not resize a position. The caps (sizing.fit) apply at
every step. One position per coin, as the exchange holds it.

The horizon (widen()): from 1 (scalper) to 10 (slow). At 1 the agent holds the call as our account does, under our take
profit and stop loss as they move. Above 1 it opens the call the same way, at a smaller size, with its own take profit
and stop loss further from our entry (wider()); from then on that pair alone closes it: our moves, adds, turns and
close no longer change it, and our next call on that coin is not followed while it is open. A position keeps the
horizon it opened at when the user changes the setting.

When the agent opens (outside()): the user's `activity_min` to `activity_max` is the range of a coin's activity score
in which a call may be opened. A call carries the activity its coin had when it opened, fixed for its id, so it is
opened whole or not at all (one already held is kept when the range is narrowed).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from fuze.config import LIMITS
from fuze.protocol import COINS, NAMES, VERSION
from fuze.sizing import at_stop, counted, entry_usd, fit

MIN_DIFF_USD = 10.0  # ignore changes smaller than this ...
MIN_DIFF_FRAC = 0.02  # ... or than 2% of the balance, unless the target is zero
NOISE_USD = 1.0  # a difference under a dollar (balance and price wiggle) is not worth a word
STALE_S = 60.0  # no valid message for this long = offline
SCALP_SL_MAX = 0.015  # a call whose stop loss is further than 1.5% from the price is not opened or added to
WIDEST = 10.0  # horizon 10: take profit and stop loss ten times as far from our entry as ours (stop 1% -> 10%)
SIZE_POW = 0.3  # ... at that factor ** -0.3 of the size: half at horizon 10, so leverage falls, but far less than the
#                 stop widens: a full stop loss costs factor ** 0.7 times as much (5 times at 10)
FAR = 0.5  # no widened level further than half the price away (a short's take profit stays above 0)
# The emergency stop: a stop order that rests on the exchange for any part of a position with no take profit / stop
# loss of its own (a slow part an older agent opened, a piece added by hand). It is not a trading rule: while the agent
# follows a live signal it is kept GUARD_FRAC from the price, on both sides of a move, and it fills only when nobody is
# moving it (the agent is off, or the signal is gone or paused).
GUARD_FRAC = 0.20  # how far from the price the stop is set
GUARD_STEP = 0.05  # it is set again once the price is this far from where it was set
GUARD_AGE_S = 14 * 86400.0  # ... or once it is this old: placed for 28 days (the SDK's default; Lighter allows 5 min
#                             to 30 days)


@dataclass
class Decision:
    act: bool  # True: bring positions to `targets` and the take profit / stop loss pairs to `brackets`
    targets: dict  # coin -> units (negative = short); empty when holding
    brackets: dict  # coin -> {"coin", "units", "tp", "sl", "id", "risk"[, "h"]} for the call held on that coin
    px: dict  # coin -> the signal price to trade at (missing = use the exchange's own price)
    reason: str
    memory: dict
    parts: dict = None  # coin -> ("scalp", risk) for each coin this decision trades, for the trade report


def migrate(memory) -> dict:
    """Older agents' memory in this version's form. 0.5.0 kept one protected short-term part, `prot`, and the id of
    one that closed at its take profit or stop loss, `scalp_done` (Bitcoin only): each becomes its coin's entry, so a
    pair resting on the exchange at the update is still known, and a closed trade is not opened again. 0.10.x and
    before followed sizes, not calls: a position they hold under its pair is taken as the call it follows (its units,
    its horizon), so the pair keeps working, with the call's entries as the signal shows them next (`seen` None), so
    the update itself never adds; `parts`, `scalp` and the re-check notes are dropped."""
    m = dict(memory or {})
    if "prot" in m:
        p = m.pop("prot")
        if isinstance(p, dict) and p.get("coin") in COINS:
            m["prots"] = {**(m.get("prots") or {}), p["coin"]: p}
    if "scalp_done" in m:
        d = m.pop("scalp_done")
        if isinstance(d, int) and not isinstance(d, bool):
            m["done"] = {**(m.get("done") or {}), "BTC": d}
    for old in ("scalp", "parts", "checked"):
        m.pop(old, None)
    if "calls" not in m:
        m["calls"] = {c: {"id": p["id"], "side": "long" if p["units"] > 0 else "short", "h": p.get("h", 1),
                          "seen": None, "adds": 0, "units": p["units"], "risk": float(p.get("risk", 0.0))}
                      for c, p in (m.get("prots") or {}).items() if c in COINS and p.get("units")}
    return m


def outside(cfg, activity) -> str:
    """Empty when a call may be opened at this activity score; otherwise why not, in plain words.

    The whole range, 0 to 100, allows every activity, known or not. With a narrower range an activity the signal does
    not carry counts as outside: opening nothing is the careful side."""
    lo, hi = cfg["activity_min"], cfg["activity_max"]
    if (lo, hi) == (0, 100):
        return ""
    if activity is None:
        return f"activity not known, and you allow only {lo} to {hi}"
    if activity < lo:
        return f"activity {activity}, under your lowest of {lo}"
    if activity > hi:
        return f"activity {activity}, above your highest of {hi}"
    return ""


def widen(h: int) -> tuple:
    """(how many times as far from our entry the take profit and stop loss rest, the size factor) at horizon h:
    (1, 1) at 1, (10, 0.5) at 10, evenly on a log scale between."""
    m = WIDEST ** ((h - 1) / 9)
    return m, m ** -SIZE_POW


def wider(call: dict, m: float) -> tuple:
    """(tp, sl) of a call at m times their distances from our entry, no further than FAR of it. From our entry, not
    from the price the agent opens at (owner 2026-12-06): a position opened after a wait (scalp_wait) or late keeps
    its full width; a price between our take profit and stop loss is always inside the wider pair."""
    e, s = call["entry"], (1 if call["side"] == "long" else -1)

    def far(level):
        return min(FAR, m * abs(level - e) / e)

    return e * (1 + s * far(call["tp"])), e * (1 - s * far(call["sl"]))


def entry_units(call: dict, px: float, cfg, bal: float, h: int) -> float:
    """One entry of a call in coin units, signed: sized on the distance from `px` to the stop loss it rests under (ours,
    or at a horizon above 1 the wider one, over its widening m: so an entry loses risk_per_trade x m x the size factor
    at its own stop wherever it opens), times the horizon's size factor (sizing.entry_usd)."""
    m, f = widen(h)
    sl = call["sl"] if h == 1 else wider(call, m)[1]
    usd = entry_usd(cfg, bal, call["confidence"], abs(px - sl) / px / m, f)
    return (1 if call["side"] == "long" else -1) * usd / px


def followed(signal, cfg, absent=(), held=None, opened=None) -> tuple:
    """The calls of a live signal this agent follows: ({coin: call}, notes).

    Per coin: not in the user's `coins` (or no market for it on this exchange): wanted at 0, and its call is ignored;
    otherwise its call, unless it would be opened now while the activity it opened at is outside the user's range
    (outside()). The notes say each skip in plain words.

    opened: {coin: id} of the calls this agent holds under their own pair. Activity decides only whether a call is
    opened, so one already held is kept when the user narrows the range: nothing closes because of it."""
    calls, notes, held = {}, [], held or {}
    mine = cfg["coins"]
    for c in signal["prices"]:
        name, k = NAMES[c], next((x for x in signal["calls"] if x["coin"] == c), None)
        if c not in mine:
            if k or held.get(c):
                notes.append(f"{name} is not among your coins: " + ("what you hold of it is closed."
                                                                     if held.get(c) else "not followed."))
            continue
        if c in absent:
            if k:
                notes.append(f"The exchange lists no {c} market here: {name} is not traded.")
            continue
        quiet = outside(cfg, k.get("activity")) if k and (opened or {}).get(c) != k["id"] else ""
        if k and quiet:
            notes.append(f"The {name} call opened at {quiet}: not followed.")
        elif k:
            calls[c] = k
    return calls, notes


def wait_check(signal, cfg, m, opened, px) -> tuple:
    """The user's `scalp_wait`: a call is opened only once the price has moved scalp_wait% against it from our entry
    (a short waits for a bounce up, a long for a dip). Updates m["armed"] (coin -> id of a call whose point was
    reached) and m["seen"]; returns ({coin: point price not reached yet}, a point was reached on this step).

    The price is checked at each step, so a wick between two steps is not seen (ponytail: a resting limit order on the
    exchange would catch it; add one if the steps prove too coarse). A call held already is never held back."""
    w = cfg.get("scalp_wait") or 0.0
    live = {k["coin"]: k for k in signal["calls"]}
    seen = {c: v for c, v in (m.get("seen") or {}).items() if c in live and live[c]["id"] == v[0]}
    armed = {c: i for c, i in (m.get("armed") or {}).items() if c in live and live[c]["id"] == i}
    late, new = {}, False
    for c, k in live.items():
        if c not in px:
            continue
        seen.setdefault(c, [k["id"], px[c]])
        if not w or opened.get(c) == k["id"] or armed.get(c) == k["id"]:
            continue
        s = 1 if k["side"] == "long" else -1
        point = k["entry"] * (1 - s * w / 100)
        if s * (px[c] - point) <= 0:
            armed[c], new = k["id"], True
        else:
            late[c] = point
    m["seen"], m["armed"] = seen, armed
    return late, new


def min_change(bal: float) -> float:
    """The smallest change in dollars the agent makes on a coin (except closing it): the larger of $10 and 2%."""
    return max(MIN_DIFF_USD, MIN_DIFF_FRAC * bal)


def asked_usd(signal, cfg, bal: float) -> dict:
    """Coin -> one new entry of each call the agent would follow at these settings, in dollars, caps included (for
    `fuze limits`: is anything opened at this size at all)."""
    if not signal or signal.get("state") != "live" or signal.get("v") != VERSION:  # a status.json of an older version
        return {}
    calls, _ = followed(signal, cfg)
    usd = {c: entry_units(k, signal["prices"][c], cfg, bal, cfg.get("horizon", 1)) * signal["prices"][c]
           for c, k in calls.items()}
    f, _ = fit(usd, cfg, bal)
    return {c: v * f[c] for c, v in usd.items()}


def compare(wanted: dict, held: dict, px: dict, tol) -> list:
    """Per coin, what the agent aims for and what is held, in dollars, and whether the difference is under the
    smallest change the agent makes. For `fuze status`, the MCP status tool and `fuze ui`."""
    out = []
    for c in COINS:
        p = px.get(c)
        w, h = (wanted or {}).get(c), (held or {}).get(c, 0.0)
        if not p or (w is None and not h):
            continue
        a, b = (w or 0.0) * p, h * p
        under = bool(tol) and NOISE_USD <= abs(a - b) < tol and abs(w or 0.0) > 1e-12
        out.append({"coin": c, "asked_usd": round(a, 2), "held_usd": round(b, 2), "difference_usd": round(a - b, 2),
                    "under_min_change": under})
    return out


def from_status(s: dict) -> tuple:
    """(rows, smallest change) from status.json as the agent writes it; ([], None) when it has nothing to compare."""
    s = s if isinstance(s, dict) else {}
    a = s.get("account") if isinstance(s.get("account"), dict) else {}
    held = a.get("positions") if isinstance(a.get("positions"), dict) else {}
    wanted = s.get("wanted") if isinstance(s.get("wanted"), dict) else {}
    sig = s.get("signal") if isinstance(s.get("signal"), dict) else {}
    px = dict(sig["prices"]) if isinstance(sig.get("prices"), dict) else {}
    book = s.get("book") if isinstance(s.get("book"), dict) else {}
    for c, b in book.items():
        if isinstance(b, dict) and b.get("mark") and c not in px:
            px[c] = b["mark"]
    num = (int, float)
    wanted = {c: v for c, v in wanted.items() if isinstance(v, num) and not isinstance(v, bool)}
    held = {c: v for c, v in held.items() if isinstance(v, num) and not isinstance(v, bool)}
    px = {c: v for c, v in px.items() if isinstance(v, num) and not isinstance(v, bool) and v > 0}
    tol = s.get("min_change_usd") if isinstance(s.get("min_change_usd"), num) else None
    return compare(wanted, held, px, tol), tol


def describe_compare(rows: list, tol) -> list:
    """compare() in plain words, one line per coin, plus why nothing is traded when a difference is too small."""
    def side(v):
        return "none" if abs(v) < 0.005 else f"{'short' if v < 0 else 'long'} ${abs(v):,.0f}"

    lines = [f"{r['coin']}: the agent aims for {side(r['asked_usd'])}, you hold {side(r['held_usd'])}" for r in rows]
    small = [r["coin"] for r in rows if r["under_min_change"]]
    if small:
        lines.append(f"The difference on {' and '.join(small)} is under ${tol:,.0f}, the smallest change the agent "
                     "makes (the larger of $10 and 2% of your balance), so it is not traded now.")
    if any(r["under_min_change"] and abs(r["held_usd"]) < 0.005 for r in rows):
        lines.append("A coin held at none because its size is under that step stays unfollowed at this size.")
    return lines


def utc_day(now: float) -> str:
    return datetime.fromtimestamp(now, timezone.utc).date().isoformat()


def call_problem(call: dict, px: float) -> str:
    """Empty if the call's stop loss and take profit make sense around `px` for opening or adding."""
    short = call["side"] == "short"
    sl, tp = call["sl"], call["tp"]
    if (sl <= px) if short else (sl >= px):
        return "its stop loss is not on the losing side of the price"
    if abs(sl - px) / px > SCALP_SL_MAX:
        return f"its stop loss is more than {SCALP_SL_MAX:.1%} away from the price"
    if (tp >= px) if short else (tp <= px):
        return "its take profit is not on the winning side of the price"
    return ""


def guard_plan(held: float, covered: float, px: float, resting, now: float, following: bool, tol: float) -> tuple:
    """The emergency stop one coin needs. Pure.

    held: units on the account; covered: the units of them that rest under the call's own pair; resting: the stop
    the exchange shows now ({"units", "stop", "ref", "t"}) or None; following: a live signal is being followed (the
    only time the stop moves with the price); tol: a size difference in units too small to replace the order for.
    Returns ("none" | "keep" | "remove" | "place", {"units", "stop", "ref"} for "place")."""
    rest = held - covered
    if held * rest <= 0:  # nothing held, or the call's pair closes all of it
        return ("remove" if resting else "none"), None
    if resting and resting["units"] * rest > 0 and abs(resting["units"] - rest) <= tol:
        moved = following and abs(px / resting["ref"] - 1) >= GUARD_STEP
        if not moved and now - resting["t"] < GUARD_AGE_S:
            return "keep", None
        if not following:  # only old: the same stop again, so a quiet signal never moves it
            return "place", {"units": rest, "stop": resting["stop"], "ref": resting["ref"]}
    return "place", {"units": rest, "stop": px * (1 - GUARD_FRAC if rest > 0 else 1 + GUARD_FRAC), "ref": px}


def decide(signal, received_at, now, account, cfg, flags, memory) -> Decision:
    m = migrate(memory)
    real, held = account["balance"], account["positions"]
    shown = account.get("brackets") or {}  # coin -> the id of the pair the exchange shows resting
    bal = counted(cfg, real)  # what sizes are worked out on: never more than the user's balance ceiling
    today = utc_day(now)
    if m.get("day") != today:
        m["day"], m["day_start"] = today, real
    m.setdefault("live_at", now)
    prots, done = dict(m.get("prots") or {}), dict(m.get("done") or {})
    for c, p in prots.items():
        if shown.get(c) != p["id"]:  # its stop loss or take profit fired (or it was cancelled on the exchange)
            done[c] = p["id"]  # the entry stays in `prots` until the order step cancels whatever is left of the pair
    m["prots"], m["done"] = prots, done

    def close(reason):
        risk = {c: (m.get("calls") or {}).get(c, {}).get("risk", 0.0) for c in COINS}
        m.update(rev=None, set={c: 0.0 for c in COINS}, wanted={c: 0.0 for c in COINS}, calls={}, waiting={})
        return Decision(True, {c: 0.0 for c in COINS}, {}, {}, reason, m,
                        {c: ("scalp", risk[c]) for c in COINS if held.get(c)})

    def hold(reason):
        return Decision(False, {}, {}, {}, reason, m, {})

    if flags.get("flatten"):
        return close("FLATTEN is on: everything is closed and stays closed until you run `fuze unflatten`.")
    floor = m["day_start"] - cfg["daily_loss_frac"] * counted(cfg, m["day_start"])  # the loss counts on the ceiling too
    if m.get("stopped_day") == today or real <= 0 or real <= floor:
        m["stopped_day"] = today
        return close(f"Daily loss stop: the balance fell {cfg['daily_loss_frac']:.0%} or more since the start of "
                     "the UTC day. Everything is closed until the next UTC day.")
    if flags.get("pause"):
        return hold("PAUSE is on: holding what we have, no new orders until you run `fuze resume`.")

    fresh = (signal is not None and received_at is not None and now < signal["expires"]
             and now - received_at <= STALE_S)
    if fresh and signal["state"] != "offline":
        m["live_at"] = now
    else:
        quiet = now - m["live_at"]
        if cfg.get("stale_flat_min") and quiet > cfg["stale_flat_min"] * 60:
            return close(f"No live signal for {quiet / 60:.0f} minutes, more than your stale_flat_min: "
                         "everything is closed.")
        what = "The signal says it is offline" if fresh else "No fresh signal"
        return hold(f"{what}: holding what we have and opening nothing new.")
    if signal["state"] == "flat":
        return close("The signal is flat: everything is closed and we stay out.")

    rev = signal["rev"]
    tol = min_change(bal)
    m["min_change"] = tol
    px = dict(signal["prices"])
    last = m.get("set") or {}
    drift = any(abs(held.get(c, 0.0) - last.get(c, 0.0)) * px.get(c, 1.0) > (tol if c in px else 1e-9)
                for c in COINS)
    limits = {k: cfg.get(k) for k in LIMITS}
    same = m.get("rev") == rev
    changed = same and m.get("limits") not in (None, limits)  # `fuze limits` or the MCP tool changed them
    opened = {c: p["id"] for c, p in prots.items() if shown.get(c) == p["id"]}  # the calls held under their pair now
    pending, reached = wait_check(signal, cfg, m, opened, px)
    if same and not drift and not changed and not reached:
        return hold(f"Following revision {rev}; nothing to change.")

    notes = []
    if changed:
        notes.append("Your limits changed: the caps apply now, the rest to the next entry.")
    elif same and drift:
        notes.append("Resync: the held position no longer matched what we last set.")
    calls, skipped = followed(signal, cfg, account.get("absent") or (), held, opened)
    notes += skipped
    before = dict(m.get("calls") or {})
    mine, units, wait = dict(before), {}, {}
    for c in COINS:
        k, cur = calls.get(c), mine.get(c)
        if cur and done.get(c) == cur["id"]:  # its own take profit or stop loss filled: that call is over here
            mine.pop(c)
            cur = None
        if cur and cur["h"] > 1 and opened.get(c) == cur["id"] and c in cfg["coins"] and c in px:
            if k and k["id"] != cur["id"]:  # held under its own pair, whatever our account does
                notes.append(f"{NAMES[c]}: the position opened on call {cur['id']} is held until its own take profit "
                             f"or stop loss; call {k['id']} is not followed.")
            # held at what its pair covers, the size it opened at after the caps: cur["units"] was the entry before
            # them, and the caps no longer apply to it, so it grew to that size past its pair (0.11.0 to 0.13.0)
            units[c] = cur["units"] = prots[c]["units"]
            continue
        if cur and (not k or k["id"] != cur["id"]):  # the call it followed ended, or a new one replaced it (a turn)
            mine.pop(c)
            cur = None
        if not k:
            continue
        if cur and cur["h"] == 1 and not same and (px[c] - k["sl"]) * (1 if k["side"] == "long" else -1) <= 0:
            done[c] = k["id"]  # the price is past our stop loss: closed, as our own stop closes ours, and not reopened
            mine.pop(c)
            notes.append(f"The {NAMES[c]} call {k['id']} is closed: the price is past its stop loss.")
            continue
        if not cur and c in pending:
            wait[c] = (f"{NAMES[c]}: call {k['id']} waits for the price to reach {pending[c]:,.6g} "
                       f"(your wait of {cfg['scalp_wait']:g}%).")
            continue
        if not cur:
            problem = ("it already closed at its stop loss or take profit" if k["id"] == done.get(c)
                       else call_problem(k, px[c]))
            if problem:
                notes.append(f"The {NAMES[c]} call {k['id']} is not opened: {problem}.")
                continue
            h = cfg["horizon"]
            cur = mine[c] = {"id": k["id"], "side": k["side"], "h": h, "seen": k["entries"], "adds": 0,
                             "units": entry_units(k, px[c], cfg, bal, h)}
        elif cur["seen"] is None:  # migrated from 0.10.x: what it holds already follows these entries
            cur["seen"] = k["entries"]
        elif k["entries"] > cur["seen"]:  # our account added to the call
            why = (f"it is held at horizon {cur['h']}" if cur["h"] > 1 else "you allow no adds" if not cfg["max_adds"]
                   else f"it has your {cfg['max_adds']} add{'s' if cfg['max_adds'] > 1 else ''} already"
                   if cur["adds"] >= cfg["max_adds"] else call_problem(k, px[c]))
            if why:
                notes.append(f"{NAMES[c]}: our account added to call {k['id']}; the agent does not add ({why}).")
            else:
                cur["units"] += entry_units(k, px[c], cfg, bal, 1)
                cur["adds"] += 1
                notes.append(f"{NAMES[c]}: our account added to call {k['id']}; the agent adds one entry "
                             f"({cur['adds']} of your {cfg['max_adds']}).")
            cur["seen"] = k["entries"]
        units[c] = cur["units"]
    notes += wait.values()
    m["waiting"] = {c + " call": w for c, w in wait.items()}

    wide = {c for c, cur in mine.items() if cur["h"] > 1 and opened.get(c) == cur["id"] and c in units}
    taken = {c: units[c] * px[c] for c in wide}  # what the held wide ones take of max_x and of the margin
    f, cut = fit({c: u * px[c] for c, u in units.items() if c not in wide}, cfg, bal, taken,
                 account.get("leverage"))  # the caps; each market's leverage as the exchange gives it
    notes += cut
    wanted = {c: units[c] * (1.0 if c in wide else f[c]) if c in units else 0.0 for c in COINS}
    targets = {}
    for c in COINS:
        want, h = wanted[c], held.get(c, 0.0)
        shrink = changed and want * h >= 0 and abs(want) < abs(h)  # lowered caps: every coin shrinks, however little
        targets[c] = want if want == 0 or shrink or abs(want - h) * px.get(c, 0.0) >= tol else h
    m["wanted"] = wanted
    brackets, parts = {}, {}
    for c, cur in mine.items():
        if c not in units or not targets[c] * cur["units"] > 0:
            continue
        if c in wide:  # its own pair, as placed: nothing is replaced; what it loses at its own stop, now
            cur["risk"] = at_stop(units[c] * px[c], abs(px[c] - prots[c]["sl"]) / px[c], bal)
            brackets[c] = dict(prots[c])
            continue
        k = calls[c]
        tp, sl = (k["tp"], k["sl"]) if cur["h"] == 1 else \
            (prots[c]["tp"], prots[c]["sl"]) if (prots.get(c) or {}).get("id") == k["id"] else \
            wider(k, widen(cur["h"])[0])
        cur["risk"] = at_stop(wanted[c] * px[c], abs(px[c] - sl) / px[c], bal)
        # the pair is the call's size (agent.protect: never more than is held); what else is held, a piece added by
        # hand or a step under the smallest change, rests under the emergency stop
        brackets[c] = {"coin": c, "units": wanted[c], "tp": tp, "sl": sl, "id": k["id"], "risk": cur["risk"],
                       **({"h": cur["h"]} if cur["h"] > 1 else {})}
    for c in COINS:
        if abs(targets[c] - held.get(c, 0.0)) > 1e-12:  # what this decision trades on the coin, for the report
            parts[c] = ("scalp", (mine.get(c) or before.get(c) or {}).get("risk", 0.0))
    m.update(rev=rev, set=targets, limits=limits, calls=mine)

    def words(c, v):
        if abs(v) < 0.005:
            return f"{c} none"
        cur = mine.get(c) or {}
        return (f"{c} {'short' if v < 0 else 'long'} ${abs(v):,.0f}"
                + (f" (call {cur['id']}, {cur['risk']:g}% of the balance at its stop loss)" if "risk" in cur else ""))

    head = f"Following revision {rev}: the agent aims for " + ", ".join(words(c, targets[c] * px[c])
                                                                        for c in COINS if c in px) + "."
    small = [c for c in COINS if c in px and wanted[c] and abs(targets[c] - wanted[c]) * px[c] >= NOISE_USD
             and abs(targets[c] - held.get(c, 0.0)) < 1e-12]
    if small:
        notes.append(f"The change on {' and '.join(small)} is under ${tol:,.0f}, the smallest change the agent makes "
                     "(the larger of $10 and 2% of your balance), so it is not traded.")
    return Decision(True, targets, brackets, px, " ".join([head] + notes), m, parts)
