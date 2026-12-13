"""The follow decision: a pure function from (signal, account, limits, flags, memory) to target positions.

No I/O here. `memory` is a small dict the agent keeps between calls; decide() returns the updated copy. Per coin it
remembers the call it follows and what it took of it (`calls`: its units, adds, the repeats it has seen, and its own
moving stop), the take profit and stop loss the agent placed (`prots`) and the call that already closed at one of them
(`done`), so that call is never opened again.

The signal carries our algorithm's calls and nothing of any account (protocol v5, owner 2026-12-11: "the signal should
be agent agnostic"): per coin the open call, its side and confidence, the price it opened at (`px`), the take profit
and stop loss it set then, and how many times our algorithm has made it (`repeats`). What to do with it is decided
here, from the user's settings alone (followed(), decide()); the standard settings are the rules our own account runs:
- open: a call on one of the user's coins, opened at an activity in the user's range, while the price is still between
  its take profit and stop loss and with its stop loss no more than 1.5% from its price, is opened with one entry sized
  from `risk_per_trade` on the call's stop distance (entry_units, sizing.entry_usd).
- levels (own_levels): at horizon 1 the take profit and stop loss rest at the call's distances from the agent's OWN
  average entry, as the exchange shows it. After an add in profit the stop loss is at least that new average entry;
  after an add at a loss both move out with the average. With `trail` on, the stop climbs our ladder once the
  position is far enough in profit from its own entry (lock_bps: 50 bps keeps 25, 80 keeps 50, then every 30 bps 30
  more) and never moves back. The pair is placed again only when one of its levels changes.
- add: when our algorithm repeats the call (`repeats` rises), one more entry, sized the same way at that moment, if
  the position has fewer than `max_adds` adds and is at a loss (with `add_at_loss`) or at least `add_from_bps` in
  profit from its own average entry; in between nothing is added (add_problem). Horizon 1 only.
- turn: a new call on the other side of a coin held at horizon 1 closes what is held and opens the new side; the agent
  cancels the old take profit and stop loss, closes with a reduce-only order, then opens (agent.trade).
- close: at horizon 1, when the call leaves the signal, or when its own pair fills first.
Sizes are fixed when an entry is taken: the price moving does not resize a position. The caps (sizing.fit) apply at
every step. One position per coin, as the exchange holds it.

The horizon (widen()): from 1 (scalper) to 10 (slow). At 1 the agent holds the call under its own pair as above.
Above 1 it opens the call the same way, at a smaller size, with its own take profit and stop loss further from the
call's price (wider()); from then on that pair alone closes it: the call's repeats, its end and our next call on that
coin no longer change it. A position keeps the horizon it opened at when the user changes the setting.

When the agent opens (outside()): the user's `activity_min` to `activity_max` is the range of a coin's activity score
in which a call may be opened. A call carries the activity its coin had when it opened, fixed for its id, so it is
opened whole or not at all (one already held is kept when the range is narrowed).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from fuze.config import ADD_NEVER, LIMITS
from fuze.protocol import COINS, NAMES, VERSION, call_of
from fuze.sizing import at_stop, counted, entry_usd, fit

MIN_DIFF_USD = 10.0  # ignore changes smaller than this ...
MIN_DIFF_FRAC = 0.02  # ... or than 2% of the balance, unless the target is zero
NOISE_USD = 1.0  # a difference under a dollar (balance and price wiggle) is not worth a word
STALE_S = 60.0  # no valid message for this long = offline
SCALP_SL_MAX = 0.015  # a call whose stop loss is further than 1.5% from its price is not opened or added to
# Our account's moving stop (owner 2026-11-27), the `trail` setting's ladder: (bps in profit from the average entry,
# bps of profit the stop loss then keeps); past the last rung, every LADDER_STEP bps further it keeps LADDER_STEP more
LADDER = ((50.0, 25.0), (80.0, 50.0))
LADDER_STEP = 30.0
WIDEST = 10.0  # horizon 10: take profit and stop loss ten times as far from the call's price as the call's (1% -> 10%)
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
    the update itself never adds; `parts`, `scalp` and the re-check notes are dropped. 0.11.0 to 0.13.x followed
    signal v4, whose calls counted our account's entries: each call it holds forgets the count (`seen` None), so the
    first v5 message sets it from the call's repeats and the update itself never adds; its pair is placed again at the
    agent's own levels by the next step (no order to the position)."""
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
        m["v"] = VERSION
    if m.get("v") != VERSION:  # a v4 agent's memory: `seen` counted our account's entries, not the call's repeats
        m["calls"] = {c: {**cur, "seen": None} for c, cur in (m.get("calls") or {}).items()}
        m["v"] = VERSION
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
    """(how many times as far from the call's price the take profit and stop loss rest, the size factor) at horizon h:
    (1, 1) at 1, (10, 0.5) at 10, evenly on a log scale between."""
    m = WIDEST ** ((h - 1) / 9)
    return m, m ** -SIZE_POW


def wider(call: dict, m: float) -> tuple:
    """(tp, sl) of a call at m times their distances from the call's price, no further than FAR of it. From the call's
    price, not from the price the agent opens at (owner 2026-12-06): a position opened after a wait (scalp_wait) or
    late keeps its full width; a price between the call's take profit and stop loss is always inside the wider pair."""
    e, s = call["px"], (1 if call["side"] == "long" else -1)

    def far(level):
        return min(FAR, m * abs(level - e) / e)

    return e * (1 + s * far(call["tp"])), e * (1 - s * far(call["sl"]))


def entry_units(call: dict, px: float, cfg, bal: float, h: int) -> float:
    """One entry of a call in coin units, signed, bought or sold at `px`. At horizon 1 it is sized on the call's stop
    distance (its stop loss from its price), the distance the agent's own stop rests from its own entry; above 1 on
    the distance from `px` to the wider stop loss, over its widening m, so an entry loses risk_per_trade x m x the size
    factor at its own stop wherever it opens. Times the horizon's size factor (sizing.entry_usd)."""
    m, f = widen(h)
    stop = abs(call["sl"] / call["px"] - 1) if h == 1 else abs(px - wider(call, m)[1]) / px / m
    usd = entry_usd(cfg, bal, call["confidence"], stop, f)
    return (1 if call["side"] == "long" else -1) * usd / px


def lock_bps(g: float) -> float | None:
    """The profit in bps from the average entry that the stop loss keeps once a position is g bps in profit (LADDER,
    then LADDER_STEP); None under the first rung. 50 -> 25, 80 -> 50, 110 -> 80, 140 -> 110, ..."""
    lock = max((b for a, b in LADDER if g >= a), default=None)
    top, kept = LADDER[-1]
    if lock is not None and LADDER_STEP and g >= top:
        lock = max(lock, kept + LADDER_STEP * int((g - top) / LADDER_STEP + 1e-9))
    return lock


def own_levels(call: dict, cur: dict, entry: float, price: float | None = None, trail: bool = False) -> tuple:
    """(tp, sl, stop) of a call held at horizon 1, from the agent's own average entry: the call's take profit and stop
    loss scaled from its price to that entry (the same distances). After an add in profit (cur["be"]) the stop loss is
    at least the entry. cur["stop"] is a stop the ladder moved, an absolute price that never moves back; with `trail`
    the ladder runs at `price` and may move it further. Returns the moved stop to remember (or None) as `stop`."""
    s = 1 if call["side"] == "long" else -1
    better = max if s > 0 else min
    tp, sl, stop = entry * call["tp"] / call["px"], entry * call["sl"] / call["px"], cur.get("stop")
    rung = lock_bps(s * (price / entry - 1) * 1e4) if trail and price else None
    if rung is not None:
        x = entry * (1 + s * rung / 1e4)
        stop = x if stop is None else better(stop, x)
    if cur.get("be"):
        sl = better(sl, entry)
    if stop is not None:
        sl = better(sl, stop)
    return tp, sl, stop


def add_problem(cfg, cur: dict, call: dict, entry: float, price: float) -> str:
    """Empty when a repeat of the call adds one entry to the position the agent holds on it: horizon 1, fewer than
    `max_adds` adds, and the position at a loss (with `add_at_loss`) or at least `add_from_bps` in profit from its
    own average entry. Otherwise why not, in plain words."""
    n, lo = cfg["max_adds"], cfg["add_from_bps"]
    if cur["h"] > 1:
        return f"it is held at horizon {cur['h']}"
    if not n:
        return "you allow no adds"
    if cur["adds"] >= n:
        return f"it has your {n} add{'s' if n > 1 else ''} already"
    g = (1 if call["side"] == "long" else -1) * (price / entry - 1) * 1e4
    if not ((lo < ADD_NEVER and g >= lo) or (g < 0 and cfg["add_at_loss"])):
        rule = (("only at a loss" if lo >= ADD_NEVER else f"at a loss or from {lo:+g} bps") if cfg["add_at_loss"]
                else "neither at a loss nor in profit" if lo >= ADD_NEVER else f"from {lo:+g} bps, never at a loss")
        return f"it is {round(g):+d} bps from your average entry, and you add {rule}"
    return call_problem(call, price)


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
    """The user's `scalp_wait`: a call is opened only once the price has moved scalp_wait% against it from the call's
    price (a short waits for a bounce up, a long for a dip). Updates m["armed"] (coin -> id of a call whose point was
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
        point = k["px"] * (1 - s * w / 100)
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
    """Empty if the call may be opened or added to at the price `px`: the price still between the call's stop loss and
    take profit, and its stop loss no further than SCALP_SL_MAX from its price."""
    s = 1 if call["side"] == "long" else -1
    if (px - call["sl"]) * s <= 0:
        return "the price is past its stop loss"
    if abs(call["sl"] / call["px"] - 1) > SCALP_SL_MAX:
        return f"its stop loss is more than {SCALP_SL_MAX:.1%} from its price"
    if (call["tp"] - px) * s <= 0:
        return "the price is past its take profit"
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
    fired = set()  # coins whose pair fired since the last step: why what is held changed, not a resync
    for c, p in prots.items():
        if shown.get(c) != p["id"]:  # its stop loss or take profit fired (or it was cancelled on the exchange)
            if done.get(c) != p["id"]:
                fired.add(c)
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
    drift = {c for c in COINS
             if abs(held.get(c, 0.0) - last.get(c, 0.0)) * px.get(c, 1.0) > (tol if c in px else 1e-9)}
    limits = {k: cfg.get(k) for k in LIMITS}
    same = m.get("rev") == rev
    changed = same and m.get("limits") not in (None, limits)  # `fuze limits` or the MCP tool changed them
    opened = {c: p["id"] for c, p in prots.items() if shown.get(c) == p["id"]}  # the calls held under their pair now
    pending, reached = wait_check(signal, cfg, m, opened, px)
    entries = account.get("entries") or {}  # each held coin's average entry, as the exchange shows it

    def own(c, k, cur, e=None):  # (tp, sl, stop) of the call held on c at horizon 1, from its own average entry
        return own_levels(k, cur, e or entries.get(c) or k["px"], px.get(c), cfg["trail"])

    # a held pair whose own levels changed (the ladder moved its stop, its average entry moved): placed again
    moved = any(cur["h"] == 1 and opened.get(c) == cur["id"] and k and k["id"] == cur["id"] and c in px
                and own(c, k, cur)[:2] != (prots[c]["tp"], prots[c]["sl"])
                for c, cur, k in ((c, cur, call_of(signal, c)) for c, cur in (m.get("calls") or {}).items()))
    if same and not drift and not changed and not reached and not moved:
        return hold(f"Following revision {rev}; nothing to change.")

    notes = []
    if changed:
        notes.append("Your limits changed: the caps apply now, the rest to the next entry.")
    elif same and drift - fired:
        notes.append("Resync: the held position no longer matched what we last set.")
    calls, skipped = followed(signal, cfg, account.get("absent") or (), held, opened)
    notes += skipped
    before = dict(m.get("calls") or {})
    mine, units, wait, avg = dict(before), {}, {}, {}  # avg: the average entry expected after this step's order
    added = {}  # coin -> the units this step's add puts on, before the caps
    stops = {c: cur.get("stop") for c, cur in before.items()}  # the moving stops before this step
    for c in COINS:
        k, cur = calls.get(c), mine.get(c)
        if cur and done.get(c) == cur["id"]:  # its own take profit or stop loss filled: that call is over here
            mine.pop(c)
            cur = None
        if cur and cur["h"] > 1 and opened.get(c) == cur["id"] and c in cfg["coins"] and c in px:
            if k and k["id"] != cur["id"]:  # held under its own pair, whatever the call does
                notes.append(f"{NAMES[c]}: the position opened on call {cur['id']} is held until its own take profit "
                             f"or stop loss; call {k['id']} is not followed.")
            # held at what its pair covers, the size it opened at after the caps: cur["units"] was the entry before
            # them, and the caps no longer apply to it, so it grew to that size past its pair (0.11.0 to 0.13.0)
            units[c] = cur["units"] = prots[c]["units"]
            continue
        if cur and (not k or k["id"] != cur["id"]):  # the call it followed ended, or a new one replaced it (a turn)
            if held.get(c) and call_of(signal, c) is None:
                notes.append(f"{NAMES[c]}: call {cur['id']} ended; its position is closed.")
            mine.pop(c)
            cur = None
        if not k:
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
            cur = mine[c] = {"id": k["id"], "side": k["side"], "h": h, "seen": k["repeats"], "adds": 0,
                             "units": entry_units(k, px[c], cfg, bal, h), "be": False, "stop": None}
            avg[c] = px[c]  # opened at about the price now; agent.apply sets its pair from the entry it got
        elif cur["seen"] is None:  # migrated from an older agent: what it holds already follows these repeats
            cur["seen"] = k["repeats"]
        elif k["repeats"] > cur["seen"]:  # our algorithm made the call again
            e = entries.get(c) or k["px"]
            if cur["h"] == 1:  # the ladder at this price on the entry before the add
                cur["stop"] = own(c, k, cur, e)[2]
            why = add_problem(cfg, cur, k, e, px[c])
            if why:
                notes.append(f"{NAMES[c]}: our algorithm repeated call {k['id']}; the agent does not add ({why}).")
            else:
                more = entry_units(k, px[c], cfg, bal, 1)
                was = held.get(c, 0.0) if held.get(c, 0.0) * more > 0 else cur["units"]
                avg[c] = (abs(was) * e + abs(more) * px[c]) / (abs(was) + abs(more))  # about where the average goes
                cur["be"] = cur.get("be") or (px[c] - e) * (1 if k["side"] == "long" else -1) > 0  # an add in profit
                cur["units"] += more
                added[c] = more
                cur["adds"] += 1
                notes.append(f"{NAMES[c]}: our algorithm repeated call {k['id']}; the agent adds one entry "
                             f"({cur['adds']} of your {cfg['max_adds']}).")
            cur["seen"] = k["repeats"]
        units[c] = cur["units"]
    notes += wait.values()
    m["waiting"] = {c + " call": w for c, w in wait.items()}

    wide = {c for c, cur in mine.items() if cur["h"] > 1 and opened.get(c) == cur["id"] and c in units}
    taken = {c: units[c] * px[c] for c in wide}  # what the held wide ones take of max_x and of the margin
    f, cut = fit({c: u * px[c] for c, u in units.items() if c not in wide}, cfg, bal, taken,
                 account.get("leverage"))  # the caps; each market's leverage as the exchange gives it
    notes += cut
    wanted = {c: units[c] * (1.0 if c in wide else f[c]) if c in units else 0.0 for c in COINS}
    for c, cur in mine.items():  # a held position never grows by the caps (another call ending frees room): only an
        # add under your add rules makes it bigger. The caps may still cut it to make room for a new call (0.14.1)
        if c in units and c not in wide and (before.get(c) or {}).get("id") == cur["id"] and last.get(c):
            top = abs(last[c]) + abs(added.get(c, 0.0) * f[c])
            if abs(wanted[c]) > top:
                wanted[c] = top if wanted[c] > 0 else -top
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
        if cur["h"] == 1:  # its own levels from its own average entry; the ladder's stop is remembered
            tp, sl, cur["stop"] = own(c, k, cur, avg.get(c))
            if cur["stop"] is not None and cur["stop"] != stops.get(c):
                notes.append(f"{NAMES[c]}: the moving stop sets the stop loss at {cur['stop']:,.6g}.")
        else:
            tp, sl = (prots[c]["tp"], prots[c]["sl"]) if (prots.get(c) or {}).get("id") == k["id"] else \
                wider(k, widen(cur["h"])[0])
        cur["risk"] = at_stop(targets[c] * px[c], abs(px[c] - sl) / px[c], bal)
        # the pair covers what is held for the call, a step under the smallest change included, so its stop loss or
        # take profit closes all of it (agent.protect: never more than is held)
        brackets[c] = {"coin": c, "units": targets[c], "tp": tp, "sl": sl, "id": k["id"], "risk": cur["risk"],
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
