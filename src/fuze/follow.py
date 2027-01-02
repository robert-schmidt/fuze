"""The follow decision: a pure function from (signal, account, limits, flags, memory) to target positions.

No I/O here. `memory` is a small dict the agent keeps between calls; decide() returns the updated copy. Per coin it
remembers the call it follows and what it took of it (`calls`: its units, adds, the repeats it has seen, and its own
moving stop), the take profit and stop loss the agent placed (`prots`) and the call that already closed at one of them
(`done`), so that call is never opened again.

The signal carries our algorithm's calls and nothing of any account (protocol v5, owner 2026-12-11: "the signal should
be agent agnostic"): per coin the open call, its side and confidence, the price it opened at (`px`), the take profit
and stop loss it set then, and how many times our algorithm has made it (`repeats`). What to do with it is decided
here, from the user's settings alone (followed(), decide()); the standard settings are the rules our own account runs:
- open: a call on one of the user's coins, opened at an activity in the user's range and at the user's lowest confidence
  or more, while the price is still between its take profit and stop loss and with its stop loss no more than 2.5% from
  its price, is opened with one entry sized from `risk_per_trade` on the call's stop distance (entry_units,
  sizing.entry_usd).
- levels (own_levels): at horizon 1 the take profit and stop loss rest at the call's distances from the agent's OWN
  average entry, as the exchange shows it. After an add in profit the stop loss is at least that new average entry;
  after an add at a loss both move out with the average. With `trail` on, the stop climbs our ladder once the
  position is far enough in profit from its own entry (lock_bps: 50 bps keeps 25, 80 keeps 50, then every 30 bps 30
  more) and never moves back. A call opened in a busy, fast market (fast()) has no moving stop: it keeps its take
  profit and stop loss. The pair is placed again only when one of its levels changes.
- add: when our algorithm repeats the call (`repeats` rises), one more entry, sized the same way at that moment, if
  the position has fewer than `max_adds` adds and is at a loss (with `add_at_loss`) or at least `add_from_bps` in
  profit from its own average entry; in between nothing is added (add_problem). With `add_by_confidence` the repeat's
  own confidence decides instead, and sizes the add. Horizon 1 only.
- turn: a new call on the other side of a coin held at horizon 1 closes what is held and opens the new side; the agent
  cancels the old take profit and stop loss, closes with a reduce-only order, then opens (agent.trade).
- new id: a call may also give way to a new one on the same coin while still open (our side ends a call under 0.51
  when a surer one comes). On the same side the position is brought to one entry of the new call, under the new call's
  distances from the agent's own average entry; if the settings do not open the new call, what is held is closed.
- close: at horizon 1, when the call leaves the signal, or when its own pair fills first.
Sizes are fixed when an entry is taken: the price moving does not resize a position. One position per coin, as the
exchange holds it.

The caps (sizing.fit) bound what the agent opens and adds, never what it holds (0.16.0, after a replay of 50,198 calls
on one account: cutting what is held to make room for the next call cost a tenth more trading and gained nothing). A
new call or an add takes the room left beside what is held; when less than ROOM_MIN of what the caps allow it with
nothing held fits there, it is not taken at all (a sliver of a position is not worth its fills), and a short-term call
passed over for room is not opened later.
Only the user lowering a cap cuts what is held, every coin in proportion.

The horizon: 1 follows our short-term calls as above. Above 1 the agent follows our slow calls instead (the signal's
`slow`: the side our slow trend rule holds on a coin, for days to weeks): it opens one entry at the market when the
call is live, sized from `risk_per_trade` on the call's `stop` (how far its trailing stop follows the price), holds
it under no take profit or stop loss of its own, and closes it when the call leaves the signal. Meanwhile the
emergency stop (guard_plan) rests on the exchange for it. A slow position that was held and is gone from the account
(that stop filled, or it was closed on the exchange) is not opened again on the same call. No adds, no moving stop,
no activity range, no lowest confidence, no wait. A message without `slow` says nothing of them: what is held stays,
nothing opens.
A position opened by an agent before 0.16.0 at a horizon above 1 keeps the take profit and stop loss it rests under
until one of them fills.

When the agent opens (outside()): the user's `activity_min` to `activity_max` is the range of a coin's activity score
in which a call may be opened. A call carries the activity its coin had when it opened, fixed for its id, so it is
opened whole or not at all (one already held is kept when the range is narrowed). The same goes for `confidence_min`,
the lowest confidence: the chance that a call wins, as our model measured it when it opened, fixed for its id too.

Markets outside COINS, which the message describes (protocol.markets), are decided by the same rules. Beside them: the user
follows them by type, their own exchange has a say in whether they are opened (strange() in decide, venue.unfit), and a
fault of a feed never closes one: what is held on a market this message leaves out or puts on hold, or whose exchange does
not answer, stays as it is (`still` in decide).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from fuze.config import ADD_NEVER, LIMITS, follows
from fuze.protocol import COINS, NAMES, VERSION, call_of, label
from fuze.sizing import NEW_ALL, at_stop, counted, entry_usd, fit
from fuze.venue import SILENT, SLIP_REDUCE

MIN_DIFF_USD = 10.0  # ignore changes smaller than this ...
MIN_DIFF_FRAC = 0.02  # ... or than 2% of the balance, unless the target is zero
NOISE_USD = 1.0  # a difference under a dollar (balance and price wiggle) is not worth a word
STALE_S = 60.0  # no valid message for this long = offline
SCALP_SL_MAX = 0.025  # a call whose stop loss is further than this from its price is not opened or added to (0.21.0: our calls' stop is 2%, plus room for price steps; 1.5% before)
# Our account's moving stop (owner 2026-11-27), the `trail` setting's ladder: (bps in profit from the average entry,
# bps of profit the stop loss then keeps); past the last rung, every LADDER_STEP bps further it keeps LADDER_STEP more
LADDER = ((50.0, 25.0), (80.0, 50.0))
LADDER_STEP = 30.0
# No moving stop on a call opened while its coin's activity and speed were both this high (0.18.0, fast()): there the
# ladder closed the big winners early. A pre-registered test on six years of our calls: about a third less lost, 48% of
# the trades won instead of 60%, the worst day -16.5% instead of -14.3%
FAST_MIN = 50
ROOM_MIN = 0.5  # a new call or an add is taken only when at least this share of what the caps allow it (with nothing
#                 held) fits beside what is held
# The emergency stop: a stop order that rests on the exchange for any part of a position with no take profit / stop
# loss of its own (a position on one of our slow calls, a slow part an older agent opened, a piece added by hand). It
# is not a trading rule: while the agent follows a live signal it is kept GUARD_FRAC from the price, on both sides of a
# move, and it fills only when nobody is moving it (the agent is off, or the signal is gone or paused).
GUARD_FRAC = 0.20  # how far from the price the stop is set
# The settings that only say which calls are opened or added to: a change to one never closes, cuts or drops what is held
OPENS = ("activity_min", "activity_max", "confidence_min", "add_by_confidence")
# add_by_confidence: the least a repeat is measured at, and how far in profit an add still goes in (1% of a call's 2%
# is then left to its take profit). Chosen on 2022 to 2024; docs/account/short-term/adding.md has the test
ADD_LEAST, ADD_TO_BPS = 0.50, 100.0
APART_MAX = 0.01  # the exchange's own price and the signal's may be this far apart before nothing is opened there: two
#                   exchanges quote a coin within about 0.25% of each other, so further apart one of the two is wrong
GONE_S = 86400.0  # a market outside COINS that no message named for this long while it was held: its call is over, as one
#                   lives at most 24 hours, and what is held is closed
BARE_S = 5.0  # a short-term position seen without its pair for this long (a second account read) is acted on ...
BARE_AGAIN_S = 60.0  # ... and again this often while it stays so: the wait after a refused order
PAIR_SLACK = 0.02  # a resting pair is kept while the size wanted is within 2% of it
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
    parts: dict = None  # coin -> ("scalp" or "trend" for a slow call, risk) for each coin it trades, for the report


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


def outside(cfg, call: dict) -> str:
    """Empty when a call may be opened at the activity score and the confidence it opened at; otherwise why not, in
    plain words. A slow call has neither an activity nor a measured confidence: always empty.

    The whole range, 0 to 100, allows every activity, known or not. With a narrower range an activity the signal does
    not carry counts as outside: opening nothing is the careful side. The confidence is compared as it is shown, to two
    decimals."""
    if "stop" in call:
        return ""
    lo, hi, activity = cfg["activity_min"], cfg["activity_max"], call.get("activity")
    if (lo, hi) != (0, 100):
        if activity is None:
            return f"activity not known, and you allow only {lo} to {hi}"
        if activity < lo:
            return f"activity {activity}, under your lowest of {lo}"
        if activity > hi:
            return f"activity {activity}, above your highest of {hi}"
    conf, least = round(call.get("confidence") or 0.5, 2), cfg["confidence_min"]
    return f"confidence {conf:.2f}, under your lowest of {least:.2f}" if conf < least else ""


def for_horizon(signal, cfg) -> dict:
    """The signal as this agent reads it: at a horizon above 1 its calls are our slow calls (None when the message
    carries none: nothing is known of them)."""
    return signal if cfg.get("horizon", 1) == 1 else {**signal, "calls": signal.get("slow")}


def entry_units(call: dict, px: float, cfg, bal: float) -> float:
    """One entry of a call in coin units, signed, bought or sold at `px`, sized on the call's stop distance
    (sizing.entry_usd): a short-term call's stop loss from its price, the distance the agent's own stop rests from
    its own entry; a slow call's `stop`, how far its trailing stop follows the price (not measured: no confidence)."""
    stop = call["stop"] if "stop" in call else abs(call["sl"] / call["px"] - 1)
    return (1 if call["side"] == "long" else -1) * entry_usd(
        cfg, bal, None if "stop" in call else call["confidence"], stop) / px


def lock_bps(g: float) -> float | None:
    """The profit in bps from the average entry that the stop loss keeps once a position is g bps in profit (LADDER,
    then LADDER_STEP); None under the first rung. 50 -> 25, 80 -> 50, 110 -> 80, 140 -> 110, ..."""
    lock = max((b for a, b in LADDER if g >= a), default=None)
    top, kept = LADDER[-1]
    if lock is not None and LADDER_STEP and g >= top:
        lock = max(lock, kept + LADDER_STEP * int((g - top) / LADDER_STEP + 1e-9))
    return lock


def fast(call: dict) -> bool:
    """Whether the call opened in a busy, fast market: its activity and its speed, both fixed when it opened, at
    FAST_MIN or more. One the signal does not give is not known, and then the call is not fast."""
    return all((call.get(k) or 0) >= FAST_MIN for k in ("activity", "speed"))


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


def apart(price: float, called: float) -> str:
    """Empty while the exchange's own price and the signal's agree; else why nothing is opened or added there."""
    return (f"the exchange's price, {price:,.6g}, is more than {APART_MAX:.0%} from the signal's, {called:,.6g}"
            if abs(price / called - 1) > APART_MAX else "")


def refused(coin: str, called, account: dict) -> str:
    """Why the agent opens nothing on a market at any step now, for the status and the page (decide says it only at the
    first step): what the exchange's own facts say against it, or its price too far from the signal's, `called`. Empty
    when neither. account: the one in status.json."""
    def of(key):
        d = account.get(key)
        return d.get(coin) if isinstance(d, dict) else None

    why, its = of("blocked"), next((v for v in (of("prices"), of("marks")) if isinstance(v, (int, float)) and v > 0), 0)
    return why if isinstance(why, str) and why else apart(its, called) if its and called else ""


def add_problem(cfg, cur: dict, call: dict, entry: float, price: float, called: float | None = None) -> str:
    """Empty when a repeat of the call adds one entry to the position the agent holds on it: horizon 1, fewer than
    `max_adds` adds, and the position at a loss (with `add_at_loss`) or at least `add_from_bps` in profit from its
    own average entry; with `add_by_confidence` instead, the repeat measured at ADD_LEAST or more and the position less
    than ADD_TO_BPS in profit. Otherwise why not, in plain words. price: the exchange's own, what the entry is measured
    against; called: the signal's, what the call's levels are measured against (the same one when not given)."""
    called = called or price
    n, lo = cfg["max_adds"], cfg["add_from_bps"]
    if cur["h"] > 1:
        return f"it is held at horizon {cur['h']}"
    if not n:
        return "you allow no adds"
    if cur["adds"] >= n:
        return f"it has your {n} add{'s' if n > 1 else ''} already"
    g = (1 if call["side"] == "long" else -1) * (price / entry - 1) * 1e4
    if cfg["add_by_confidence"]:
        p = call.get("repeat_confidence")
        if p is None:
            return "the signal does not say how likely the repeat is to win, and you add by that"
        if p < ADD_LEAST:
            return f"the repeat was measured at {p:.2f}, and you add from {ADD_LEAST:.2f}"
        if g >= ADD_TO_BPS:
            return f"it is {round(g):+d} bps from your average entry, and you add under {ADD_TO_BPS:+g} bps"
        return apart(price, called) or call_problem(call, called)
    if not ((lo < ADD_NEVER and g >= lo) or (g < 0 and cfg["add_at_loss"])):
        rule = (("only at a loss" if lo >= ADD_NEVER else f"at a loss or from {lo:+g} bps") if cfg["add_at_loss"]
                else "neither at a loss nor in profit" if lo >= ADD_NEVER else f"from {lo:+g} bps, never at a loss")
        return f"it is {round(g):+d} bps from your average entry, and you add {rule}"
    return apart(price, called) or call_problem(call, called)


def followed(signal, cfg, absent=(), held=None, opened=None) -> tuple:
    """The calls of a live signal this agent follows: ({coin: call}, notes).

    Per coin: not in the user's `coins` (or no market for it on this exchange): wanted at 0, and its call is ignored;
    otherwise its call, unless it would be opened now while the activity or the confidence it opened at is outside what
    the user allows (outside()). The notes say each skip in plain words.

    opened: {coin: id} of the calls this agent has taken. Activity and confidence decide only whether a call is opened,
    so one already taken is kept when the user narrows them: nothing closes because of it."""
    calls, notes, held = {}, [], held or {}
    told = signal.get("markets") or {}
    for c in signal["prices"]:
        name, k = NAMES[c], next((x for x in signal["calls"] if x["coin"] == c), None)
        if not follows(cfg, c, told):
            if k and c in COINS and set(cfg["coins"]) & set(COINS) or held.get(c):  # who follows none of the six knows
                notes.append(f"{name} is not among your markets: " + ("what you hold of it is closed."
                                                                     if held.get(c) else "not followed."))
            continue
        if c in absent:
            if k:
                notes.append(f"The exchange lists no {c} market here: {name} is not traded.")
            continue
        why = outside(cfg, k) if k and (opened or {}).get(c) != k["id"] else ""
        if why:
            notes.append(f"The {name} call opened at {why}: not followed.")
        elif k:
            calls[c] = k
    return calls, notes


def wait_check(signal, cfg, m, opened, px) -> tuple:
    """The user's `scalp_wait`: a call is opened only once the price has moved scalp_wait% against it from the call's
    price (a short waits for a bounce up, a long for a dip). Updates m["armed"] (coin -> id of a call whose point was
    reached) and m["seen"]; returns ({coin: point price not reached yet}, a point was reached on this step).

    The price is checked at each step, so a wick between two steps is not seen (ponytail: a resting limit order on the
    exchange would catch it; add one if the steps prove too coarse). A call held already is never held back. One outside
    COINS that was refused at its point (m["strange"]) waits for it again once the price has left it."""
    w = (cfg.get("scalp_wait") or 0.0) if cfg.get("horizon", 1) == 1 else 0.0  # a slow call is never waited on
    live = {k["coin"]: k for k in signal["calls"]}
    seen = {c: v for c, v in (m.get("seen") or {}).items() if c in live and live[c]["id"] == v[0]}
    armed = {c: i for c, i in (m.get("armed") or {}).items() if c in live and live[c]["id"] == i}
    late, new = {}, False
    for c, k in live.items():
        if c not in px:
            continue
        seen.setdefault(c, [k["id"], px[c]])
        if not w or opened.get(c) == k["id"] or armed.get(c) == k["id"] != (m.get("strange") or {}).get(c):
            continue
        s = 1 if k["side"] == "long" else -1
        point = k["px"] * (1 - s * w / 100)
        if s * (px[c] - point) <= 0:
            armed[c], new = k["id"], new or c not in armed
        else:
            late[c] = point
            armed.pop(c, None)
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
    signal = for_horizon(signal, cfg)
    if signal["calls"] is None:
        return {}
    calls, _ = followed(signal, cfg)
    usd = {c: entry_units(k, signal["prices"][c], cfg, bal) * signal["prices"][c] for c, k in calls.items()}
    f, _ = fit(usd, cfg, bal)
    return {c: v * f[c] for c, v in usd.items()}


def compare(wanted: dict, held: dict, px: dict, tol) -> list:
    """Per coin, what the agent aims for and what is held, in dollars, and whether the difference is under the
    smallest change the agent makes. For `fuze status`, the MCP status tool and `fuze ui`."""
    out = []
    for c in (*COINS, *sorted({*(wanted or {}), *(held or {})} - set(COINS))):
        p = px.get(c)
        w, h = (wanted or {}).get(c), (held or {}).get(c, 0.0)
        if not p or not h and (w is None or not w and c not in COINS):  # another market, neither wanted nor held: no line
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

    lines = [f"{label(r['coin'])}: the agent aims for {side(r['asked_usd'])}, you hold {side(r['held_usd'])}" for r in rows]
    small = [label(r["coin"]) for r in rows if r["under_min_change"]]
    if small:
        lines.append(f"The difference on {' and '.join(small)} is under ${tol:,.0f}, the smallest change the agent "
                     "makes (the larger of $10 and 2% of your balance), so it is not traded now.")
    if any(r["under_min_change"] and abs(r["held_usd"]) < 0.005 for r in rows):
        lines.append("A market held at none because its size is under that step stays unfollowed at this size.")
    return lines


def utc_day(now: float) -> str:
    return datetime.fromtimestamp(now, timezone.utc).date().isoformat()


def call_problem(call: dict, px: float) -> str:
    """Empty if the call may be opened or added to at the price `px`: the price still between the call's stop loss and
    take profit, and its stop loss no further than SCALP_SL_MAX from its price. A slow call has neither level: it
    may be opened at any price while it is live."""
    if "stop" in call:
        return ""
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
    unread = account.get("unread") or {}  # markets outside COINS whose exchange does not answer now (Agent.read)
    # a slow position, and any outside COINS, seen on the account at any step: `on` (not one that only the memory tells of)
    for c, cur in (m.get("calls") or {}).items():
        if (cur.get("slow") or c not in COINS and not unread.get(c)) and held.get(c, 0.0) * cur["units"] > 0:
            cur["on"] = True
    bal = counted(cfg, real)  # what sizes are worked out on: never more than the user's balance ceiling
    # COINS, then every other market named in the signal, held, or still in the memory of a call
    coins = (*COINS, *sorted({*((signal or {}).get("prices") or {}), *held, *(m.get("calls") or {}), *(m.get("prots") or {}),
                              *(c for c, v in (m.get("set") or {}).items() if v)} - set(COINS)))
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
        was = m.get("calls") or {}  # a slow call's position is reported as part "trend"
        part = {c: ("trend" if was.get(c, {}).get("slow") else "scalp", was.get(c, {}).get("risk", 0.0)) for c in coins}
        # what an exchange that has not answered since the start holds is known from here alone: kept until it is closed
        m.update(rev=None, set={c: held.get(c, 0.0) if unread.get(c) else 0.0 for c in coins},
                 wanted={c: 0.0 for c in coins}, calls={}, waiting={})
        return Decision(True, {c: 0.0 for c in coins}, {}, {}, reason, m, {c: part[c] for c in coins if held.get(c)})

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
    signal = for_horizon(signal, cfg)
    if signal["calls"] is None:
        return hold("This message carries no slow calls, the ones your horizon follows: holding what we have and "
                    "opening nothing new.")

    rev = signal["rev"]
    tol = min_change(bal)
    m["min_change"] = tol
    # The signal's prices are Lighter's. An exchange that quotes a coin a little apart gives its own (account "prices"):
    # then sizes, orders and everything measured from the agent's own entry (the moving stop, the add rule) use those,
    # and only the call's own levels and the wait are compared with the signal's.
    called, theirs = signal["prices"], account.get("prices") or {}
    px = {c: theirs.get(c) or v for c, v in called.items()}
    last = m.get("set") or {}
    drift = {c for c in coins
             if abs(held.get(c, 0.0) - last.get(c, 0.0)) * px.get(c, 1.0) > (tol if c in px else 1e-9)}
    limits = {k: cfg.get(k) for k in LIMITS}
    same = m.get("rev") == rev
    old = m.get("limits")
    changed = old not in (None, limits)  # `fuze limits` or the MCP tool changed them, also while the agent was stopped
    recut = changed and any(limits[k] != old.get(k) for k in LIMITS if k not in OPENS)  # more than which calls it opens
    opened = {c: p["id"] for c, p in prots.items() if shown.get(c) == p["id"]}  # the calls held under their pair now

    # Of the markets outside COINS, what each is (as it was when it was opened, while it is held: Agent.learn), and those this
    # step leaves as they are. On them nothing is opened, added to, moved or closed: the signal has put the market on hold,
    # the message gives no price of it, or its exchange does not answer. The last two are faults of a feed, not the end of a
    # call. What is held stays under its own pair (a slow call's: under the emergency stop); once that pair is gone, or
    # after GONE_S without a word of the market, it is closed
    told = {**(signal.get("markets") or {}), **(account.get("known") or {})}
    brake = {c: "our signal has it on hold" for c, d in (signal.get("markets") or {}).items() if d.get("hold")}
    signal = {**signal, "markets": told}
    mem, blocked, marks = m.get("calls") or {}, account.get("blocked") or {}, account.get("marks") or {}
    entries = account.get("entries") or {}  # each held coin's average entry, as the exchange shows it

    def at(c):  # what one unit is worth: outside COINS by the agent's own exchange, as the signal's price there can be wrong
        return px[c] if c in COINS else theirs.get(c) or marks.get(c) or px.get(c) or entries.get(c) or 0.0

    # past its stop loss by more than a close may cost, and still held: that order found nobody (on Lighter it is a limit
    # order, and a market that opens again after a weekend can jump over it). It is closed at market, on hold or not
    jumped = [c for c, p in prots.items() if c not in COINS and held.get(c) and c not in unread and (theirs.get(c) or marks.get(c))
              and (at(c) / p["sl"] - 1) * (1 if p["units"] > 0 else -1) < -SLIP_REDUCE]
    for c in jumped:
        px[c], done[c] = at(c), prots[c]["id"]
    gone = {c: (m.get("gone") or {}).get(c, now) for c in coins if c not in COINS and c not in called and held.get(c)}
    still = {c: SILENT if c in unread else brake.get(c, "this message gives no price of it")
             for c in sorted({*coins, *told} - set(COINS)) if (c in unread or c in brake or c not in called)
             and follows(cfg, c, told) and now - gone.get(c, now) < GONE_S and c not in jumped
             and (not held.get(c) or c in unread or c in shown or (mem.get(c) or {}).get("slow"))}
    eased = sorted(still) != (m.get("still") or [])  # one more or one less is a change, also at the same revision
    for name, v in (("gone", gone), ("still", sorted(still))):
        m.pop(name, None)
        if v:
            m[name] = v
    # of those, where more is held than the pair covers (an add that was not seen to fill): the pair is placed again for all
    # of it, at its old levels
    thin = [c for c in still if c not in unread and c in opened and held.get(c, 0.0) * prots[c]["units"] > 0
            and abs(held[c]) > abs(prots[c]["units"]) * (1 + PAIR_SLACK)]
    pending, reached = wait_check(signal, cfg, m, opened, called)

    def far(c):
        """Empty for one of COINS, and while the exchange's own price of any other market agrees with the signal's."""
        mark = None if c in COINS else theirs.get(c) or marks.get(c)
        return apart(mark, called[c]) if mark and c in called else ""

    def own(c, k, cur, e=None):  # (tp, sl, stop) of the call held on c at horizon 1, from its own average entry
        # the moving stop never moves back, so a price of the signal's that the exchange does not confirm never moves it
        return own_levels(k, cur, e or entries.get(c) or k["px"], px.get(c) if theirs.get(c) or not far(c) else None,
                          cfg["trail"] and not fast(k))

    # a held pair whose own levels changed (the ladder moved its stop, its average entry moved): placed again
    moved = any(cur["h"] == 1 and opened.get(c) == cur["id"] and k and k["id"] == cur["id"] and c in px and c not in still
                and own(c, k, cur)[:2] != (prots[c]["tp"], prots[c]["sl"])
                for c, cur, k in ((c, cur, call_of(signal, c)) for c, cur in (m.get("calls") or {}).items()))
    # held on a short-term call with no pair of its own resting: placing it failed or could not be read back, or the
    # order that closes the position without it was refused. Seen again BARE_S later (the position and the orders are
    # two reads: a pair that just filled is not one of these), it is acted on, then once every BARE_AGAIN_S
    bare = [c for c, cur in (m.get("calls") or {}).items()
            if cur["h"] == 1 and held.get(c, 0.0) * cur["units"] > 0 and opened.get(c) != cur["id"] and c not in still]
    # one of these whose call is over here and whose closing order did not go through yet, also under the smallest change
    bare += [c for c in m.get("bare") or [] if c not in (m.get("calls") or {}) and c not in opened
             and abs(held.get(c, 0.0)) * px.get(c, 0.0) >= MIN_DIFF_USD]
    if not bare:
        m.pop("bare_at", None)
        m.pop("bare", None)
    naked = bool(bare) and now >= m.setdefault("bare_at", now + BARE_S)
    if naked:
        m["bare_at"], m["bare"] = now + BARE_AGAIN_S, bare

    def strange(c):
        """Empty for one of COINS; for any other market why it is not opened or added to now: what its exchange says of it
        (venue.unfit), or a price there that is not the signal's."""
        return brake.get(c) or blocked.get(c) or (far(c) and far(c) + ": it may be another market under that name, or one "
                                                                     "priced in another unit")

    # a call that was not opened for such a reason, which is over now: looked at again, with every other check
    again = any(k and k["id"] == i and c not in still and not strange(c)
                for c, i in (m.get("strange") or {}).items() for k in [call_of(signal, c)])
    late = m.pop("late", False)  # a call waits for the room of a market that is being closed: looked at again at every step
    # (`back`: a pair that was cancelled and is not placed again yet, agent.apply)
    if not (drift or changed or reached or moved or naked or eased or late or jumped or thin or again or m.get("back")) and same:
        return hold(f"Following revision {rev}; nothing to change.")
    m.pop("strange", None)

    notes = [f"{NAMES[c]}: the price there is far past its stop loss, which could not fill; what you hold of it is closed."
             for c in jumped]
    if naked:
        notes.append(f"{' and '.join(NAMES[c] for c in bare)}: held with no take profit and stop loss confirmed on the "
                     "exchange; they are placed again, or the position is closed if its call is over.")
    if changed:
        notes.append("Your limits changed: the caps apply now, the rest to the next entry.")
    elif same and drift - fired:
        notes.append("Resync: the held position no longer matched what we last set.")
    # the calls it has taken, by the pairs resting on what is held (a memory that was lost, or not written before a stop,
    # knows nothing of them) and by its memory: until the exchange shows a new position and its pair, only the memory
    # knows an order was sent for it
    has = {**{c: i for c, i in shown.items() if held.get(c)},
           **{c: cur["id"] for c, cur in (m.get("calls") or {}).items() if last.get(c) and c in COINS or held.get(c)}}
    calls, skipped = followed(signal, cfg, account.get("absent") or (), held, has)
    notes += skipped
    before = dict(m.get("calls") or {})
    mine, units, wait, avg = dict(before), {}, {}, {}  # avg: the average entry expected after this step's order
    added, undo, said = {}, {}, {}  # coin -> the units this step's add puts on, before the caps; the call before it
    passed = {c: i for c, i in (m.get("passed") or {}).items() if (calls.get(c) or {}).get("id") == i}
    stops = {c: cur.get("stop") for c, cur in before.items()}  # the moving stops before this step
    for c in coins:
        k, cur = calls.get(c), mine.get(c)
        # a slow position rests under no pair, and the answer to placing another's can be lost: once seen on the account and
        # then gone, that call is over here (unless we closed it ourselves: nothing is `last` set then)
        if cur and cur.get("on") and (cur.get("slow") or last.get(c)) and not held.get(c, 0.0) * cur["units"] > 0:
            done[c] = cur["id"]
            if cur.get("slow"):
                notes.append(f"{NAMES[c]}: the position on slow call {cur['id']} is no longer on the exchange (its "
                             "emergency stop filled, or it was closed there): that call is not opened again.")
        if cur and done.get(c) == cur["id"]:  # its own take profit or stop loss filled: that call is over here
            mine.pop(c)
            cur = None
        if c in still:
            if held.get(c):
                notes.append(f"{NAMES[c]}: {still[c]}; what you hold of it is kept as it is.")
            elif k:
                notes.append(f"The {NAMES[c]} call {k['id']} is not opened: {still[c]}.")
            continue
        if cur and c not in COINS and not held.get(c):  # its order did not fill: the next try is a new opening, and passes
            mine.pop(c)  # every check below again (its exchange, the price, the caps)
            cur = None
        if cur and cur["h"] > 1 and opened.get(c) == cur["id"] and follows(cfg, c, told) and c in px:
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
            if k["id"] == done.get(c):
                notes.append(f"{NAMES[c]}: call {k['id']} is over here; what is still held of it is closed."
                             if held.get(c) else f"{NAMES[c]}: the agent's position on call {k['id']} already " + (
                                 "left the exchange" if "stop" in k else "closed at its own stop loss or take profit")
                             + "; that call is not opened again.")
                continue
            problem = ("less than half of its entry fit under your caps when it was called"
                       if k["id"] == passed.get(c) else
                       strange(c) or apart(px[c], called[c]) or call_problem(k, called[c]))
            if problem:
                notes.append(f"The {NAMES[c]} call {k['id']} is not opened: {problem}.")
                if k["id"] != passed.get(c) and strange(c):
                    m.setdefault("strange", {})[c] = k["id"]
                continue
            h = cfg["horizon"]
            cur = mine[c] = {"id": k["id"], "side": k["side"], "h": h, "seen": k["repeats"], "adds": 0,
                             "units": entry_units(k, px[c], cfg, bal), "be": False, "stop": None,
                             **({"slow": True} if "stop" in k else {})}
            avg[c] = px[c]  # opened at about the price now; agent.apply sets its pair from the entry it got
        elif cur["seen"] is None:  # migrated from an older agent: what it holds already follows these repeats
            cur["seen"] = k["repeats"]
        elif k["repeats"] > cur["seen"]:  # our algorithm made the call again
            e = entries.get(c) or k["px"]
            if cur["h"] == 1:  # the ladder at this price on the entry before the add
                cur["stop"] = own(c, k, cur, e)[2]
            why = add_problem(cfg, cur, k, e, px[c], called[c]) or strange(c)
            if why:
                notes.append(f"{NAMES[c]}: our algorithm repeated call {k['id']}; the agent does not add ({why}).")
            else:
                # the add's size follows the repeat's own confidence when that is what let it in
                again = {**k, "confidence": k["repeat_confidence"]} if cfg["add_by_confidence"] else k
                more, undo[c] = entry_units(again, px[c], cfg, bal), dict(cur)
                was = held.get(c, 0.0) if held.get(c, 0.0) * more > 0 else cur["units"]
                avg[c] = (abs(was) * e + abs(more) * px[c]) / (abs(was) + abs(more))  # about where the average goes
                cur["be"] = cur.get("be") or (not cfg["add_by_confidence"]  # an add in profit: the stop to the entry
                                              and (px[c] - e) * (1 if k["side"] == "long" else -1) > 0)
                cur["units"] += more
                added[c] = more
                cur["adds"] += 1
                said[c] = (f"{NAMES[c]}: our algorithm repeated call {k['id']}; the agent adds one entry "
                           f"({cur['adds']} of your {cfg['max_adds']}).")
            cur["seen"] = k["repeats"]
        units[c] = cur["units"]
    notes += wait.values()
    m["waiting"] = {c + " call": w for c, w in wait.items()}

    wide = {c for c, cur in mine.items() if cur["h"] > 1 and opened.get(c) == cur["id"] and c in units}
    # held on its call since the last step: never cut to make room for a new call or an add, never grown by the caps
    kept = {c for c in units if c not in wide and (before.get(c) or {}).get("id") == mine[c]["id"] and last.get(c)
            and (c in COINS or held.get(c))}
    # ... at what was last set for it, never more than the call's own entries before this step's add (a 0.10 agent's
    # `set` counted a slow part beside the call: that part is closed)
    keep = {c: min(abs(last[c]), abs(units[c] - added.get(c, 0.0))) for c in kept}
    # outside COINS also what is held on the same side when a new call replaced the old one: it has its room already, and only
    # the rest of the new call's entry is asked for
    over = {c: min(abs(held[c]), abs(units[c])) for c in units if c not in COINS and c not in kept and c not in wide
            and held.get(c, 0.0) * units[c] > 0}
    keep.update(over)
    # the part of an entry there that did not fill is asked for again, but never past what they may hold together
    if sum(u * at(c) for c, u in keep.items() if c not in COINS) + sum(
            abs(held.get(c, 0.0)) * at(c) for c in still) > NEW_ALL * bal:
        keep = {c: u if c in COINS else min(u, abs(held.get(c, 0.0))) for c, u in keep.items()}
    lev = account.get("leverage")  # each market's leverage as the exchange gives it
    taken = {c: abs(units[c]) * px[c] for c in wide}  # what is held takes its part of max_x and of the margin first
    taken.update({c: abs(held[c]) * at(c) for c in still if held.get(c)})
    if recut:  # you lowered a cap: what is held is cut to it, every coin in proportion
        g, cut = fit({c: u * at(c) for c, u in keep.items()}, cfg, bal, taken, lev)
        notes += cut
        keep = {c: u * g[c] for c, u in keep.items()}
    taken.update({c: u * at(c) for c, u in keep.items()})
    new = {c: abs(added[c] if c in kept else units[c]) - over.get(c, 0.0) for c in units
           if c not in wide and (c not in kept or c in added) and abs(units[c]) > over.get(c, 0.0)}
    ask = {c: u * px[c] for c, u in new.items()}
    # What is held outside COINS and not wanted any more (its call ended or turned, or the new one is smaller) takes its room
    # until it is gone: such a market can be shut, and then its close finds nobody. What it leaves too little room for waits
    # for the next step, by when it is normally closed; if it is not, what fits beside it is opened
    ending = {c: usd for c, u in held.items() if c not in COINS and c not in still
              and (usd := (abs(u) - over.get(c, keep.get(c, 0.0))) * at(c)) >= MIN_DIFF_USD}
    # ... and one of those that cannot be closed now because it is left as it is
    leaving = {c for c in still if held.get(c) and c not in mine}
    free = fit(ask, cfg, bal, {c: usd for c, usd in taken.items() if c not in leaving}, lev)[0] if ending or leaving else {}
    taken.update({c: usd + taken.get(c, 0.0) for c, usd in ending.items()})
    f, cut = fit(ask, cfg, bal, taken, lev)  # the room left, shared in proportion
    alone = fit(ask, cfg, bal, None, lev)[0]  # what the caps allow of them with nothing held (a cap per position, say)
    short = [c for c in new if f[c] < ROOM_MIN * alone[c]]  # less than half of that fits beside what is held
    for c in [c for c in new if c in ending or f[c] < free.get(c, 0.0) - 1e-9 and (c in short or not late)]:
        new.pop(c)
        if c in over:
            continue
        m["late"] = True
        notes.append(f"The {NAMES[c]} call {mine[c]['id']} waits until what is held of {' and '.join(NAMES[x] for x in sorted({*ending, *leaving}))} and not "
                     "wanted any more is closed.")
        if c in kept:  # an add: the repeat stays unseen
            mine[c] = undo[c]
            units[c] = mine[c]["units"]
            said.pop(c, None)
        else:
            mine.pop(c), units.pop(c)
        avg.pop(c, None)
    short = [c for c in short if c in new]
    notes += cut if len(short) < len(new) else []
    for c in short:  # ponytail: one pass; the room a passed one leaves is not shared again
        new.pop(c)
        if c in over:
            continue
        if c in kept:  # the add is not made and not counted; the repeat counts as seen
            mine[c] = {**undo[c], "seen": mine[c]["seen"]}
            units[c] = mine[c]["units"]
            avg.pop(c, None)
            said[c] = (f"{NAMES[c]}: our algorithm repeated call {mine[c]['id']}; the agent does not add (less than "
                       "half of the entry fits under your caps beside what you hold).")
            continue
        cur = mine.pop(c)
        units.pop(c)
        avg.pop(c, None)
        if cur.get("slow"):  # a slow call lasts days: it is opened once the room is there
            notes.append(f"The {NAMES[c]} slow call {cur['id']} is not opened yet: less than half of its entry fits "
                         "under your caps beside what you hold.")
        else:
            passed[c] = cur["id"]
            notes.append(f"The {NAMES[c]} call {cur['id']} is not opened: less than half of its entry fits under "
                         "your caps beside what you hold.")
    notes += said.values()
    m["passed"] = passed
    side = {c: 1 if units[c] > 0 else -1 for c in units}
    wanted = {c: units[c] if c in wide else side[c] * (keep.get(c, 0.0) + new.get(c, 0.0) * f.get(c, 0.0))
              if c in units else held.get(c, 0.0) if c in still else 0.0 for c in coins}
    targets = {}
    for c in (c for c in coins if c not in still):
        want, h = wanted[c], held.get(c, 0.0)
        shrink = recut and want * h >= 0 and abs(want) < abs(h)  # lowered caps: every coin shrinks, however little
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
        if cur.get("slow"):  # no pair of its own: the emergency stop rests for it (guard_plan); what it loses if the
            cur["risk"] = at_stop(targets[c] * px[c], k["stop"], bal)  # call ends its trailing stop's distance away
            continue
        # its own levels from its own average entry; the ladder's stop is remembered
        tp, sl, cur["stop"] = own(c, k, cur, avg.get(c))
        if cur["stop"] is not None and cur["stop"] != stops.get(c):
            notes.append(f"{NAMES[c]}: the moving stop sets the stop loss at {cur['stop']:,.6g}.")
        if cfg["trail"] and fast(k):
            notes.append(f"No moving stop on the {NAMES[c]} call {k['id']}: it opened in a busy, fast market (activity "
                         f"{k['activity']}, speed {k['speed']}, both {FAST_MIN} or more).")
        cur["risk"] = at_stop(targets[c] * px[c], abs(px[c] - sl) / px[c], bal)
        # the pair covers what is held for the call, a step under the smallest change included, so its stop loss or
        # take profit closes all of it (agent.protect: never more than is held)
        brackets[c] = {"coin": c, "units": targets[c], "tp": tp, "sl": sl, "id": k["id"], "risk": cur["risk"]}
    for c in thin:
        targets[c], brackets[c] = held[c], {**prots[c], "units": held[c]}
    for c in targets:
        if abs(targets[c] - held.get(c, 0.0)) > 1e-12:  # what this decision trades on the coin, for the report
            cur = mine.get(c) or before.get(c) or {}
            parts[c] = ("trend" if cur.get("slow") else "scalp", cur.get("risk", 0.0))
    m.update(rev=rev, set={**targets, **{c: held[c] for c in still if held.get(c)}}, limits=limits, calls=mine)

    def words(c, v):
        if abs(v) < 0.005:
            return f"{label(c)} none"
        cur = mine.get(c) or {}
        sl, e = (brackets.get(c) or {}).get("sl"), avg.get(c) or entries.get(c)
        if sl and e and (sl - e) * v > 0:  # the moving stop is past the average entry: it closes with a profit
            return f"{label(c)} {'short' if v < 0 else 'long'} ${abs(v):,.0f} (call {cur['id']}, its stop loss now in profit)"
        return (f"{label(c)} {'short' if v < 0 else 'long'} ${abs(v):,.0f}"
                + (f" ({'slow call' if cur.get('slow') else 'call'} {cur['id']}, {cur['risk']:g}% of the balance at "
                   f"its {'trailing stop' if cur.get('slow') else 'stop loss'})" if "risk" in cur else ""))

    six = set(COINS) if set(cfg["coins"]) & set(COINS) else ()  # named also at none, unless none of them is followed
    head = f"Following revision {rev}: the agent aims for " + (", ".join(
        words(c, targets[c] * px[c]) for c in targets if c in px and (c in six or targets[c])) or "nothing") + "."
    small = [c for c in targets if c in px and wanted[c] and abs(targets[c] - wanted[c]) * px[c] >= NOISE_USD
             and abs(targets[c] - held.get(c, 0.0)) < 1e-12]
    if small:
        notes.append(f"The change on {' and '.join(map(label, small))} is under ${tol:,.0f}, the smallest change the agent makes "
                     "(the larger of $10 and 2% of your balance), so it is not traded.")
    return Decision(True, targets, brackets, px, " ".join([head] + notes), m, parts)
