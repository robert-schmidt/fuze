"""The follow decision: a pure function from (signal, account, limits, flags, memory) to target positions.

No I/O here. `memory` is a small dict the agent keeps between calls; decide() returns the updated copy. Per coin it
remembers the take profit and stop loss the agent placed (`prots`) and the short-term trade that already closed at one
of them (`done`), so that trade is never opened again.

What is followed (followed()): per coin, the coin's short-term trade (scalp) when its risk score at the user's horizon
is at or under the user's `risk_allowed`; a coin not in the user's `coins`, or one the exchange lists no market for, is
wanted at 0. One position per coin, as the exchange holds it. The trend part of the signal is not followed: since
6 December 2026 our account holds none (owner: an agent is a scalper or slow, never both netted on one coin). Then
every limit applies as before (sizing.fit).

The horizon (widen()): from 1 (scalper) to 10 (slow). At 1 the agent holds what our account holds of the trade, under
our take profit and stop loss as they move, and closes when we close. Above 1 it opens on our trade the same way, at a
smaller size, with its own take profit and stop loss further from the price (wider()); from then on that pair alone
closes it: our moves, adds and close no longer change it, and our next trade on that coin is not followed while it is
open. A position keeps the horizon it opened at when the user changes the setting.

When the agent opens (outside()): the user's `activity_min` to `activity_max` is the range of a coin's activity score
in which a trade may be opened. A short-term trade carries the activity its coin had when the trade opened, fixed like
its risk score, so it is opened whole or not at all (one already held is kept when the range is narrowed).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone

from fuze.config import LIMITS
from fuze.protocol import COINS, NAMES, VERSION, scalp_of
from fuze.sizing import base_usd, counted, fit

MIN_DIFF_USD = 10.0  # ignore changes smaller than this ...
MIN_DIFF_FRAC = 0.02  # ... or than 2% of the balance, unless the target is zero
NOISE_USD = 1.0  # a difference under a dollar (balance and price wiggle) is not worth a word
RECHECK_S = 300.0  # on the same revision, compare what the signal asks for with what is held this often
RECHECK_FRAC = 0.10  # ... and correct only a coin that is off by more than this share of its size (and the band
#                      above): x drifting with the price alone must not cause small orders every few minutes
STALE_S = 60.0  # no valid message for this long = offline
SCALP_SL_MAX = 0.015  # a scalp stop loss further than 1.5% from the price is refused
WIDEST = 10.0  # horizon 10: take profit and stop loss ten times as far from the price as ours (stop 1% -> 10%)
SIZE_POW = 0.3  # ... at that factor ** -0.3 of the size: half at horizon 10, so leverage falls, but far less than the
#                 stop widens; the risk score of a trade grows by factor ** 0.7 (5 times at 10) and risk_allowed bounds it
FAR = 0.5  # no widened level further than half the price away (a short's take profit stays above 0)
# The emergency stop: a stop order that rests on the exchange for any part of a position with no take profit / stop
# loss of its own (a slow part an older agent opened, a trade whose pair could not rest). It is not a trading rule:
# while the agent follows a live signal it is kept GUARD_FRAC from the price, on both sides of a move, and it fills
# only when nobody is moving it (the agent is off, or the signal is gone or paused).
GUARD_FRAC = 0.20  # how far from the price the stop is set
GUARD_STEP = 0.05  # it is set again once the price is this far from where it was set
GUARD_AGE_S = 14 * 86400.0  # ... or once it is this old: placed for 28 days (the SDK's default; Lighter allows 5 min
#                             to 30 days)
PART_MOVED = 0.02  # for the trade report: a part counts as changed when its x moved by more than this share of it


@dataclass
class Decision:
    act: bool  # True: bring positions to `targets` and the take profit / stop loss pairs to `brackets`
    targets: dict  # coin -> units (negative = short); empty when holding
    brackets: dict  # coin -> {"coin", "units", "tp", "sl", "id", "score"} for that coin's short-term part
    px: dict  # coin -> the signal price to trade at (missing = use the exchange's own price)
    reason: str
    memory: dict
    parts: dict = None  # coin -> (part, score) when one part of the signal explains this change, for the trade report


def migrate(memory) -> dict:
    """The memory of agent 0.5.0 in this version's form. It kept one protected short-term part, `prot`, the trade it
    decided, `scalp`, and the id of one that closed at its take profit or stop loss, `scalp_done` (version 1 of the
    signal has one short-term trade, always on Bitcoin). Each becomes the entry of its coin, so a take profit and stop
    loss resting on the exchange at the update is still known, and a closed trade is still not opened again."""
    m = dict(memory or {})
    if "prot" in m:
        p = m.pop("prot")
        if isinstance(p, dict) and p.get("coin") in COINS:
            m["prots"] = {**(m.get("prots") or {}), p["coin"]: p}
    m.pop("scalp", None)  # what was decided; `prots` holds what was placed and confirmed
    if "scalp_done" in m:
        d = m.pop("scalp_done")
        if isinstance(d, int) and not isinstance(d, bool):
            m["done"] = {**(m.get("done") or {}), "BTC": d}
    return m


def outside(cfg, activity) -> str:
    """Empty when a part may be opened at this activity score; otherwise why not, in plain words.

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
    """(how many times further from the price than ours the take profit and stop loss rest, the share of the size) at
    horizon h: (1, 1) at 1, about (2.8, 0.74) at 5, (10, 0.5) at 10."""
    m = WIDEST ** ((h - 1) / 9)
    return m, m ** -SIZE_POW


def score_at(scalp: dict, h: int) -> int:
    """A short-term trade's risk score at horizon h: the loss at its stop grows with the distance and shrinks with the
    size, so the score is the signal's times both (the signal's own at horizon 1), capped at 100."""
    m, f = widen(h)
    return min(100, round(scalp["score"] * m * f))


def wider(scalp: dict, px: float, m: float) -> tuple:
    """(take profit, stop loss) m times as far from `px` as the trade's own, each at most FAR of the price away."""
    s = 1 if scalp["x"] > 0 else -1

    def far(level):
        return min(FAR, m * abs(level - px) / px)

    return px * (1 + s * far(scalp["tp"])), px * (1 - s * far(scalp["sl"]))


def followed(signal, cfg, absent=(), held=None, opened=None) -> tuple:
    """The short-term trades of a live signal this agent follows: ({coin: scalp}, notes).

    Per coin, as docs/PROTOCOL.md says: not in the user's `coins` (or no market for it on this exchange): 0, and the
    coin's scalp is ignored; otherwise its scalp when its risk score at the user's horizon (score_at) is at or under
    `risk_allowed` and the activity it opened at is in the user's range (outside()). A trade is followed whole or
    skipped whole. The notes say each skip in plain words. The trend part is not followed (the module's docstring).

    opened: {coin: id} of the short-term trades this agent holds under their own pair. Activity decides only whether a
    trade is opened, so one already held is kept when the user narrows the range: nothing closes because of it."""
    scalps, notes, held = {}, [], held or {}
    ra, mine, h = cfg["risk_allowed"], cfg["coins"], cfg.get("horizon", 1)
    for c, t in signal["targets"].items():
        name, sc = NAMES[c], scalp_of(signal, c)
        if c not in mine:
            if t["x"] or held.get(c):
                notes.append(f"{name} is not among your coins: " + ("what you hold of it is closed."
                                                                     if held.get(c) else "not followed."))
            continue
        if c in absent:
            if t["x"]:
                notes.append(f"The exchange lists no {c} market here: {name} is not traded.")
            continue
        quiet = outside(cfg, sc.get("activity")) if sc and (opened or {}).get(c) != sc["id"] else ""
        if sc and score_at(sc, h) > ra:
            notes.append(f"The {name} short-term trade scores {score_at(sc, h)}"
                         + (f" at your horizon of {h}" if h > 1 else "") + f", above your risk allowed of {ra}: "
                         "not followed.")
        elif sc and quiet:
            notes.append(f"The {name} short-term trade opened at {quiet}: not followed.")
        elif sc:
            scalps[c] = sc
    return scalps, notes


def wait_check(signal, cfg, m, opened, px) -> tuple:
    """The user's `scalp_wait`: a short-term trade is opened only once the price has moved scalp_wait% against it from
    the signal's entry (a short waits for a bounce up, a long for a dip), measured from the scalp's `entry`, or from
    the price when this agent first saw it. Updates m["armed"] (coin -> id of a trade whose point was reached) and
    m["seen"]; returns ({coin: point price not reached yet}, a point was reached on this step).

    The price is checked at each step, so a wick between two steps is not seen (ponytail: a resting limit order on the
    exchange would catch it; add one if the steps prove too coarse). A trade held already is never held back."""
    w = cfg.get("scalp_wait") or 0.0
    live = {sc["coin"]: sc for sc in signal["scalps"]}
    seen = {c: v for c, v in (m.get("seen") or {}).items() if c in live and live[c]["id"] == v[0]}
    armed = {c: i for c, i in (m.get("armed") or {}).items() if c in live and live[c]["id"] == i}
    late, new = {}, False
    for c, sc in live.items():
        seen.setdefault(c, [sc["id"], px[c]])
        if not w or opened.get(c) == sc["id"] or armed.get(c) == sc["id"]:
            continue
        s = 1 if sc["x"] > 0 else -1
        point = (sc.get("entry") or seen[c][1]) * (1 - s * w / 100)
        if s * (px[c] - point) <= 0:
            armed[c], new = sc["id"], True
        else:
            late[c] = point
    m["seen"], m["armed"] = seen, armed
    return late, new


def min_change(bal: float) -> float:
    """The smallest change in dollars the agent makes on a coin (except closing it): the larger of $10 and 2%."""
    return max(MIN_DIFF_USD, MIN_DIFF_FRAC * bal)


def asked_usd(signal, cfg, bal: float) -> dict:
    """Coin -> the position value in dollars the signal asks for at these limits, caps included: the parts at or under
    the risk allowed, on the user's coins (a scalp part as sent)."""
    if not signal or signal.get("state") != "live" or signal.get("v") != VERSION:  # a status.json of an older version
        return {}
    base, size = base_usd(cfg, bal), widen(cfg.get("horizon", 1))[1]
    scalps, _ = followed(signal, cfg)
    usd = {c: scalps[c]["x"] * base * size if c in scalps else 0.0 for c in signal["targets"]}
    k, _ = fit(usd, cfg, bal)
    return {c: v * k[c] for c, v in usd.items()}


def compare(wanted: dict, held: dict, px: dict, tol) -> list:
    """Per coin, what the signal asks for and what is held, in dollars, and whether the difference is under the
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
    px = {c: t.get("px") for c, t in (sig.get("targets") or {}).items() if isinstance(t, dict)}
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

    lines = [f"{r['coin']}: the signal asks for {side(r['asked_usd'])}, you hold {side(r['held_usd'])}" for r in rows]
    small = [r["coin"] for r in rows if r["under_min_change"]]
    if small:
        lines.append(f"The difference on {' and '.join(small)} is under ${tol:,.0f}, the smallest change the agent "
                     "makes (the larger of $10 and 2% of your balance), so it is not traded now.")
    if any(r["under_min_change"] and abs(r["held_usd"]) < 0.005 for r in rows):
        lines.append("A coin held at none because its size is under that step stays unfollowed at this size.")
    return lines


def utc_day(now: float) -> str:
    return datetime.fromtimestamp(now, timezone.utc).date().isoformat()


def scalp_problem(scalp: dict, px: float) -> str:
    """Empty if the scalp's stop loss and take profit make sense around `px`."""
    short = scalp["x"] < 0
    sl, tp = scalp["sl"], scalp["tp"]
    if (sl <= px) if short else (sl >= px):
        return "its stop loss is not on the losing side of the price"
    if abs(sl - px) / px > SCALP_SL_MAX:
        return f"its stop loss is more than {SCALP_SL_MAX:.1%} away from the price"
    if (tp >= px) if short else (tp <= px):
        return "its take profit is not on the winning side of the price"
    return ""


def guard_plan(held: float, covered: float, px: float, resting, now: float, following: bool, tol: float) -> tuple:
    """The emergency stop one coin needs. Pure.

    held: units on the account; covered: the units of them that rest under the scalp's own pair; resting: the stop
    the exchange shows now ({"units", "stop", "ref", "t"}) or None; following: a live signal is being followed (the
    only time the stop moves with the price); tol: a size difference in units too small to replace the order for.
    Returns ("none" | "keep" | "remove" | "place", {"units", "stop", "ref"} for "place")."""
    rest = held - covered
    if held * rest <= 0:  # nothing held, or the scalp's pair closes all of it
        return ("remove" if resting else "none"), None
    if resting and resting["units"] * rest > 0 and abs(resting["units"] - rest) <= tol:
        moved = following and abs(px / resting["ref"] - 1) >= GUARD_STEP
        if not moved and now - resting["t"] < GUARD_AGE_S:
            return "keep", None
        if not following:  # only old: the same stop again, so a quiet signal never moves it
            return "place", {"units": rest, "stop": resting["stop"], "ref": resting["ref"]}
    return "place", {"units": rest, "stop": px * (1 - GUARD_FRAC if rest > 0 else 1 + GUARD_FRAC), "ref": px}


def _explain(before, after) -> tuple | None:
    """(part, score) when one part of a coin changed and the other did not; None when both or neither did (a resize
    to new limits, a re-check, a resync). before/after: {"trend": [x, score], "scalp": [x, score]}."""
    moved = {k: abs(after[k][0] - before[k][0]) > PART_MOVED * max(abs(after[k][0]), abs(before[k][0])) + 1e-9
             for k in ("trend", "scalp")}
    if moved["trend"] == moved["scalp"]:
        return None
    part = "trend" if moved["trend"] else "scalp"
    return part, after[part][1] if after[part][0] else before[part][1]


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
        m.update(rev=None, set={c: 0.0 for c in COINS}, wanted={c: 0.0 for c in COINS}, parts={}, waiting={})
        return Decision(True, {c: 0.0 for c in COINS}, {}, {}, reason, m, {})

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

    rev, base = signal["rev"], base_usd(cfg, bal)
    tol = min_change(bal)
    m["min_change"] = tol
    px = {c: t["px"] for c, t in signal["targets"].items()}
    last = m.get("set") or {}
    drift = any(abs(held.get(c, 0.0) - last.get(c, 0.0)) * px.get(c, 1.0) > (tol if c in px else 1e-9)
                for c in COINS)
    limits = {k: cfg.get(k) for k in LIMITS}
    same = m.get("rev") == rev
    changed = same and m.get("limits") not in (None, limits)  # `fuze limits` or the MCP tool changed them
    recheck = same and not drift and not changed and now - m.get("checked", 0.0) >= RECHECK_S
    opened = {c: p["id"] for c, p in prots.items() if shown.get(c) == p["id"]}  # the short-term trades held now
    pending, reached = wait_check(signal, cfg, m, opened, px)
    if same and not drift and not changed and not recheck and not reached:
        return hold(f"Following revision {rev}; nothing to change.")

    notes = []
    if changed:
        notes.append("Your limits changed: resized to them.")
    elif same and drift:
        notes.append("Resync: the held position no longer matched what we last set.")
    scalps, skipped = followed(signal, cfg, account.get("absent") or (), held, opened)
    notes += skipped
    # held at a horizon above 1: its own pair closes it, whatever the signal does (leaving the user's coins closes it,
    # and so does everything that closes all: flat, the daily loss stop, FLATTEN)
    wide = {c: prots[c] for c in opened if prots[c].get("h", 1) > 1 and c in cfg["coins"] and c in px}
    for c, p in wide.items():
        sc = scalps.pop(c, None)
        if sc and sc["id"] != p["id"]:
            notes.append(f"{NAMES[c]}: the position opened on trade {p['id']} is held until its own take profit or "
                         f"stop loss; trade {sc['id']} is not followed.")
    wait = {}
    for c in [c for c in scalps if c in pending]:
        del scalps[c]
        wait[c] = (f"{NAMES[c]}: the short-term trade waits for the price to reach {pending[c]:,.6g} "
                   f"(your wait of {cfg['scalp_wait']:g}%).")
    notes += wait.values()
    usd, scalp_usd, hs = {}, {}, {}
    for c, sc in scalps.items():
        kept = same and (prots.get(c) or {}).get("id") == sc["id"]  # open and protected: keep it
        problem = "it already closed at its stop loss or take profit" if sc["id"] == done.get(c) \
            else "" if kept else scalp_problem(sc, px[c])
        if problem:
            notes.append(f"The {NAMES[c]} short-term trade is not opened: {problem}.")
            continue
        hs[c] = 1 if opened.get(c) == sc["id"] else cfg["horizon"]  # one held keeps the horizon it opened at
        usd[c] = scalp_usd[c] = sc["x"] * base * widen(hs[c])[1]
    taken = sum(abs(p["units"]) * px[c] for c, p in wide.items())  # what the held wide ones take of max_x
    k, cut = fit(usd, cfg, bal, taken)  # the caps: one factor per coin
    notes += cut

    wanted = {c: wide[c]["units"] if c in wide else usd.get(c, 0.0) * k[c] / px[c] if c in usd else 0.0
              for c in COINS}
    m["waiting"] = {c + " scalp": w for c, w in wait.items()}
    targets = {}
    for c in COINS:
        want, h = wanted[c], held.get(c, 0.0)
        band = max(tol, RECHECK_FRAC * abs(want) * px[c]) if recheck and c in px else tol
        shrink = changed and want * h >= 0 and abs(want) < abs(h)  # lowered limits: every coin shrinks, however little
        targets[c] = want if want == 0 or shrink or abs(want - h) * px.get(c, 0.0) >= band else h
    m["checked"], m["wanted"] = now, wanted
    if recheck:
        if all(abs(targets[c] - held.get(c, 0.0)) < 1e-12 for c in COINS):
            return hold(f"Following revision {rev}; nothing to change.")
        notes.insert(0, "Re-check: the held position was further from what the signal asks for than the dead band.")
    brackets = {c: dict(p) for c, p in wide.items()}  # its own pair, as placed: nothing is replaced
    for c, su in scalp_usd.items():
        if targets[c] * su > 0:
            units = su * k[c] / px[c]
            units = min(abs(units), abs(targets[c])) * (1 if units > 0 else -1)
            sc, h = scalps[c], hs[c]
            tp, sl = (sc["tp"], sc["sl"]) if h == 1 else wider(sc, px[c], widen(h)[0])
            brackets[c] = {"coin": c, "units": units, "tp": tp, "sl": sl, "id": sc["id"], "score": score_at(sc, h),
                           **({"h": h} if h > 1 else {})}
    parts, explained = {}, {}
    for c in COINS:
        before = (m.get("parts") or {}).get(c) or {"trend": [0.0, 0], "scalp": [0.0, 0]}
        parts[c] = before if c in wide else {"trend": [0.0, 0], "scalp": [
            scalps[c]["x"] if c in brackets else 0.0, brackets[c]["score"] if c in brackets else 0]}
        why = _explain(before, parts[c])
        if why:
            explained[c] = why
    m.update(rev=rev, set=targets, limits=limits, parts=parts)

    def words(v):
        return "none" if abs(v) < 0.005 else f"{'short' if v < 0 else 'long'} ${abs(v):,.0f}"

    asked = ", ".join(f"{c} {words(wanted[c] * px[c])}" for c in COINS if c in px)
    after = ", ".join(f"{c} {words(targets[c] * px[c])}" for c in COINS if c in px)
    head = f"Following revision {rev}: the signal asks for {asked} at your limits" + \
        ("." if asked == after else f"; the agent aims for {after}.")
    small = [c for c in COINS if c in px and wanted[c] and abs(targets[c] - wanted[c]) * px[c] >= NOISE_USD
             and abs(targets[c] - held.get(c, 0.0)) < 1e-12]
    if small:
        notes.append(f"The change on {' and '.join(small)} is under ${tol:,.0f}, the smallest change the agent makes "
                     "(the larger of $10 and 2% of your balance), so it is not traded.")
    return Decision(True, targets, brackets, px, " ".join([head] + notes), m, explained)
