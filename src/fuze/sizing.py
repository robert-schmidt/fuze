"""How big the agent's positions are. Pure functions, no I/O; used by follow, the CLI and the MCP server.

The signal carries no size (protocol v5, owner 2026-12-06 and 2026-12-11): a call says which coin, which side, its
confidence (the chance that it wins, as our model measured it when it opened), the price it opened at and its take
profit and stop loss (a slow call: how far its trailing stop follows instead). The agent sizes each entry itself
(follow.entry_units):
  risk_per_trade% of the counted balance is what one entry loses over the call's stop distance (a short-term call's
  stop loss from its price, the distance the agent's own stop rests from its own entry; a slow call's `stop`, how far
  its trailing stop follows the price),
  times the confidence factor (conf_factor: a quarter at confidence 0.50, 0.6 at 0.51, 1.2 at 0.52, rising to 2 at 0.60
  and above; 1 on a slow call, which is not measured).
Then the caps (fit): `max_position_usd` on any one market, the highest leverage the exchange allows on that market
× the counted balance, `max_x` × the counted balance across all markets, and the margin: cross margin holds each position's
value over its market's leverage, and all of it together must stay within MARGIN_USE of the counted balance. The markets
outside the six coins (protocol.markets) together also stay within NEW_ALL × the counted balance.
The agent sets every market it opens on to the highest leverage the exchange allows there (lighter_venue,
hyperliquid_venue), so a position's margin is its value over that leverage.

Which calls are followed at all is decided before (follow.decide): a coin not in `coins` is wanted at 0, and a call is
not opened while the activity it opened at is outside `activity_min` to `activity_max` or its confidence is under
`confidence_min`.
"""

from __future__ import annotations

from fuze.config import ADD_NEVER, DEFAULTS, title
from fuze.protocol import COINS, NAMES, TYPES

STOP_FLOOR = 0.005  # ponytail: an entry is sized as if its stop were at least 0.5% away, so a stop moved close to the
#                     price (our stop ladder) never makes a huge entry; the caps bound the rest
CONF_LEAST = 0.25  # the least of risk_per_trade an entry takes: an agent that follows every call opens an unsure one small
# The worked example: a call near the top of what most of ours carry, so the loss it shows is not the smallest one; its
# stop 2% away as our calls have
EXAMPLE = {"confidence": 0.52, "stop": 0.02}
EXAMPLE_SLOW = 0.15  # ... and at a horizon above 1 a slow call whose trailing stop follows 15% behind the price
# The highest leverage Lighter allows on each market, 10,000 over its min_initial_margin_fraction, as Lighter's mainnet
# market list (orderBookDetails) showed it on 25 December 2026: 200, 200, 500, 2000, 400 and 500 ten-thousandths.
# Exchange data, not a rule. On Lighter the agent reads these from the market list itself and sets each market to them
# before it opens there (lighter_venue); this table is for the simulation, `fuze limits`, and a market the list gives
# none for.
MAX_LEVERAGE = {"BTC": 50.0, "ETH": 50.0, "HYPE": 20.0, "LIT": 5.0, "SOL": 25.0, "ZEC": 20.0}
# The same on Hyperliquid: `maxLeverage` in its mainnet market list (the info request `meta`), read on 1 January 2027
LEVERAGE = {"lighter": MAX_LEVERAGE,
            "hyperliquid": {"BTC": 40.0, "ETH": 25.0, "HYPE": 10.0, "LIT": 5.0, "SOL": 20.0, "ZEC": 10.0}}
# What the exchange takes of a market order's value, each way, on an account with no discount. Lighter: a standard
# account pays none. Hyperliquid: its base tier's taker fee (`userFees`, read on 1 January 2027). For the simulation.
TAKER_FEE = {"lighter": 0.0, "hyperliquid": 0.00045}
# Headroom: the price moves between sizing and the fill, and a small loss must not bring maintenance margin near
MARGIN_USE = 0.9  # the margin of all positions together stays within 90% of the counted balance
# The most held of all markets outside COINS together, as a multiple of the balance, inside max_x: such a market can be
# shut for a night or a weekend and open again far past a stop loss
NEW_ALL = 1.0
LABELS = {"risk_per_trade": "risk per trade", "max_adds": "adds per call", "add_at_loss": "add at a loss",
          "add_from_bps": "adds in profit", "add_by_confidence": "adds by confidence", "trail": "moving stop",
          "max_position_usd": "cap per position", "max_x": "exposure cap", "max_balance_usd": "balance ceiling",
          "daily_loss_frac": "daily loss stop",
          "stale_flat_min": "close after no signal for", "coins": "markets",
          "activity_min": "lowest activity allowed", "activity_max": "highest activity allowed",
          "confidence_min": "lowest confidence",
          "scalp_wait": "short-term wait", "horizon": "horizon"}


def counted(cfg, bal: float) -> float:
    """The balance the agent counts: the account's, or the user's ceiling when the account holds more. Sizes, the
    exposure cap and the daily loss stop all use it, so money beyond the ceiling never makes a position bigger."""
    cap = cfg.get("max_balance_usd")
    return min(bal, cap) if cap else bal


def conf_factor(confidence: float | None) -> float:
    """How many times risk_per_trade an entry risks, by the call's confidence: 0.25 at 0.50, 0.6 at 0.51, 1.2 at 0.52,
    1.4 at 0.54, 2 at 0.60 and above. None (a slow call: not measured): 1.

    What a call earns on average grows with its confidence and is nothing at 0.50, so the size does too: 60 times what
    is over 0.50, until that meets the gentler line 1 + 10 times it at 0.52 (owner 2026-12-31: a lower score, a lower
    size. Before 0.25.0 the gentler line alone, 1 at 0.50. Replay of the standard rules on every call since 2022: the
    worst fall 52% instead of 86%)."""
    if confidence is None:
        return 1.0
    over = confidence - 0.5
    return min(2.0, max(CONF_LEAST, min(60 * over, 1 + 10 * over)))


def entry_usd(cfg, bal: float, confidence: float | None, stop: float) -> float:
    """One entry's value in dollars, before the caps: risk_per_trade% of the counted balance lost over `stop` (the
    fraction from the price to the call's stop loss, or a slow call's trailing stop distance, never under
    STOP_FLOOR), times the confidence factor."""
    return cfg["risk_per_trade"] / 100 * counted(cfg, bal) / max(stop, STOP_FLOOR) * conf_factor(confidence)


def at_stop(usd: float, stop: float, bal: float) -> float:
    """What a position of `usd` loses at a stop `stop` away, in percent of the balance (the trade report's risk)."""
    return round(min(100.0, abs(usd) * stop / bal * 100), 2) if bal > 0 else 100.0


def fit(usd: dict, cfg, bal: float, taken: dict | None = None, lev: dict | None = None) -> tuple:
    """Per-coin factors (at most 1) that bring position values inside the cap per position, the highest leverage of
    each coin's market, max_x, then the margin of all positions together (MARGIN_USE of the counted balance).
    taken: {coin: dollars} held outside `usd` (what the agent already holds: `usd` is then what a new call or an add
    would put on, follow.decide): counted against every cap first, and never cut here.
    lev: {coin: the highest leverage the exchange allows on its market} as the venue read it (account "leverage");
    LEVERAGE for any coin it does not give, and 1 for a market that is in neither.

    Returns (factors, notes).
    """
    cap, bal, taken = cfg.get("max_position_usd"), counted(cfg, bal), taken or {}
    lev = {**dict.fromkeys((*usd, *taken), 1.0), **LEVERAGE[cfg.get("exchange", "lighter")],
           **{c: x for c, x in (lev or {}).items() if x and x > 0}}
    where = title(cfg)
    own = {c: abs(taken.get(c, 0.0)) for c in usd}  # what is held of the same coin counts in that coin's own caps
    f = {c: max(0.0, cap - own[c]) / abs(v) if cap and abs(v) + own[c] > cap else 1.0 for c, v in usd.items()}
    notes = [f"Cut to your cap of ${cap:,.0f} per position."] if any(k < 1 for k in f.values()) else []
    for c in [c for c, v in usd.items() if abs(v) * f[c] + own[c] > lev[c] * bal]:
        f[c] = max(0.0, lev[c] * bal - own[c]) / abs(usd[c])
        notes.append(f"Cut {c} to {lev[c]:g} times your balance, the highest leverage {where} allows on it.")
    new = [c for c in usd if c not in COINS]
    room = max(0.0, NEW_ALL * bal - sum(abs(v) for c, v in taken.items() if c not in COINS))
    if new and (ask := sum(abs(usd[c]) * f[c] for c in new)) > room:
        f.update({c: f[c] * room / ask for c in new})
        notes.append(f"Cut to {NEW_ALL:g} times your balance, the most held of all markets outside the six coins together.")
    held = sum(abs(v) for v in taken.values())
    total = sum(abs(v) * f[c] for c, v in usd.items())
    if total and total > cfg["max_x"] * bal - held:  # only what is new is cut: what is held stays as it is
        k = max(0.0, cfg["max_x"] * bal - held) / total
        f = {c: x * k for c, x in f.items()}
        notes.append(f"Scaled down to your exposure cap of {cfg['max_x']:g} times the balance.")
    room = MARGIN_USE * bal - sum(abs(v) / lev[c] for c, v in taken.items())
    need = sum(abs(v) * f[c] / lev[c] for c, v in usd.items())  # each position's value over its market's leverage
    if need and need > room:
        k = max(0.0, room) / need
        f = {c: x * k for c, x in f.items()}
        notes.append(f"Scaled down so the margin {where} holds for all positions together stays within "
                     f"{MARGIN_USE:.0%} of your balance (a position's margin is its value divided by the highest "
                     f"leverage {where} allows on its market).")
    return f, notes


def example(cfg, bal: float) -> str:
    """The worked example: one entry at this balance, caps included, on a market the user follows."""
    slow, c = cfg.get("horizon", 1) > 1, next((x for x in COINS if x in cfg["coins"]), None)
    if slow and not c:
        return f"At horizon {cfg['horizon']} nothing is opened: our slow calls are on the six coins only, and you follow none of them."
    # a call the agent would open; a slow call is not measured
    conf = None if slow else max(EXAMPLE["confidence"], cfg["confidence_min"])
    stop = EXAMPLE_SLOW if slow else EXAMPLE["stop"]
    raw = entry_usd(cfg, bal, conf, stop)
    got = raw * fit({c or "": raw}, cfg, bal, lev=None if c else {"": 20.0})[0][c or ""]  # "": a market outside the six coins
    what = (f"a slow call whose trailing stop follows {stop:.0%} behind the price" if slow
            else f"a call at confidence {conf:.2f} with its stop loss {stop:.0%} away")
    return (f"With ${bal:,.0f}, {what} opens ${got:,.0f} of {NAMES[c] if c else 'such a market'}"
            + (f" (${raw:,.0f} before your caps)" if got < raw - 0.005 else "")
            + ("; if the call ends that far from your entry it loses" if slow else "; if that stop loss fills it loses")
            + f" ${got * stop:,.2f}, {got * stop / counted(cfg, bal):.2%} of the balance.")


def fmt(name: str, value) -> str:
    """One setting in plain words."""
    if name == "risk_per_trade":
        return f"{value:g}% of the balance at the stop loss"
    if name == "max_adds":
        return "never adds" if value == 0 else f"up to {value} add{'s' if value > 1 else ''} per call"
    if name == "add_at_loss":
        return "yes" if value else "no, never to a losing position"
    if name == "add_from_bps":
        return "never" if value >= ADD_NEVER else f"from {value:+g} bps of the average entry"
    if name == "add_by_confidence":
        return "on: the repeat's own confidence decides the add and its size" if value else "off"
    if name == "trail":
        return "on: the stop loss climbs once in profit and never moves back" if value else "off"
    if name == "max_position_usd":
        return "no cap" if value is None else f"${value:,.0f}"
    if name == "max_balance_usd":
        return "none (the whole account)" if value is None else f"${value:,.0f}"
    if name == "max_x":
        return f"{value:g} times your balance"
    if name == "daily_loss_frac":
        return f"{value:.0%}"
    if name == "stale_flat_min":
        return "off" if value is None else f"{value:g} minutes"
    if name == "coins":
        return ", ".join(value)
    if name == "confidence_min":
        return f"{value:.2f}"
    if name == "horizon":
        return f"{value} ({'scalper: our short-term calls' if value == 1 else 'slow: our slow calls'})"
    return str(value)


def horizon_words(cfg) -> str:
    """The horizon in plain words: which of our calls the agent follows, and how it holds them."""
    from fuze.follow import GUARD_FRAC
    h = cfg.get("horizon", 1)
    if h == 1:
        return ("Horizon: 1, scalper. The agent follows our short-term calls. Each is held under its take profit and "
                "stop loss, at the call's distances from your own average entry: the agent adds by your add rule "
                "when our algorithm repeats the call, moves its stop by your moving stop, turns when the call turns, "
                "and closes when the call ends.")
    return (f"Horizon: {h}, slow. The agent follows our slow calls, not the short-term ones: on the six coins, the side our slow trend "
            "rule holds for days to weeks; on other markets there are none. It opens one entry when a slow call is live, sized so that it "
            "loses about your risk per trade if the call ends its trailing stop's distance from your entry, and "
            "closes it when the call ends. The position rests under no take profit or stop loss of its own: the "
            f"emergency stop, {GUARD_FRAC:.0%} from the price, rests on the exchange for it. It does not add, and "
            "it has no moving stop, activity range, lowest confidence or wait."
            + ("" if any(c in COINS for c in cfg["coins"]) else " You follow none of the six coins, so at this horizon nothing is opened."))


def add_words(cfg) -> str:
    """The add rule in plain words."""
    if not cfg["max_adds"]:
        return "The agent never adds to a position."
    lo = cfg["add_from_bps"]
    if cfg["add_by_confidence"]:
        from fuze.follow import ADD_LEAST, ADD_TO_BPS
        return (f"When our algorithm makes a call again, the agent adds one entry if that repeat was measured at "
                f"{ADD_LEAST:.2f} or more and its position is at a loss or less than {ADD_TO_BPS:g} bps in profit from "
                "its own average entry. The add is sized by the repeat's own confidence, not the call's. Horizon 1 only. "
                "After an add the take profit and stop loss rest at the call's distances from the new average entry.")
    if lo >= ADD_NEVER and not cfg["add_at_loss"]:
        return "Your add rule allows none: neither at a loss nor in profit."
    when = ("only when its position is at a loss from its own average entry, never in profit" if lo >= ADD_NEVER
            else f"when its position is at a loss, or at least {lo:g} bps in profit from its own average entry"
            if cfg["add_at_loss"] else f"only when its position is at least {lo:g} bps in profit from its own "
                                       "average entry, never at a loss")
    gap = "" if lo >= ADD_NEVER else "; in between it adds nothing"
    after = "; ".join((["after an add in profit the stop loss is at least the new average entry"] if lo < ADD_NEVER
                       else []) + (["after an add at a loss the take profit and stop loss move out with the average"]
                                   if cfg["add_at_loss"] else []))
    return (f"When our algorithm makes a call again, the agent adds one entry, sized the same way, {when}{gap}. "
            f"Horizon 1 only. {after[0].upper() + after[1:]}.")


def trail_words(cfg) -> str:
    """The moving stop in plain words."""
    if not cfg["trail"]:
        return ("Moving stop: off. The stop loss stays at the call's distance from your average entry"
                + (" (at least that entry after an add in profit)." if cfg["add_from_bps"] < ADD_NEVER
                   and not cfg["add_by_confidence"] else "."))
    return ("Moving stop: on. Once a position is 50 bps in profit from its own average entry, its stop loss keeps "
            "25 bps of profit; at 80 bps it keeps 50; then every 30 bps further it keeps 30 more. It never moves "
            "back. A call opened in a busy, fast market (its activity and speed both 50 or more) has none: it keeps its "
            "take profit and stop loss. Horizon 1 only.")


def types_words(types: list) -> str:
    """What following a type of market means, in plain words; empty for none."""
    if not types:
        return ""
    return (f" Following {' and '.join(types)} means every market of {'that type' if len(types) == 1 else 'those types'} our signal carries, also one it starts to carry "
            f"later, without asking you again; all of them together at most {NEW_ALL:g} times your balance. They trade around "
            "the clock, and when the exchange behind one (for gold, oil or an index, say) opens again after a night or a "
            "weekend, the price can jump past a stop loss. What you hold "
            "yourself in such a market on this account is taken for the agent's and is closed, also in a market added later.")


def activity_words(cfg) -> str:
    """The activity range in plain words: when the agent opens."""
    lo, hi = cfg["activity_min"], cfg["activity_max"]
    if (lo, hi) == (0, 100):
        return "Activity allowed: any (0 to 100). The agent opens at any hour, busy or quiet."
    return (f"Activity allowed: {lo} to {hi}. A market's activity score says how busy it is now against its own "
            "last six days: 0 is its quietest hour, 100 its busiest. The agent opens or enlarges a position only "
            "while the market's score is in that range. Outside it, it keeps what it holds and still closes with the "
            "signal. The score says nothing about how likely a trade is to win."
            + (" Horizon 1 only: our slow calls are opened at any activity." if cfg.get("horizon", 1) > 1 else ""))


def confidence_words(cfg) -> str:
    """The lowest confidence in plain words: which of our short-term calls the agent opens."""
    lo = cfg["confidence_min"]
    if lo <= 0.5:
        return "Lowest confidence: 0.50. The agent opens our calls whatever their confidence."
    return (f"Lowest confidence: {lo:.2f}. A call's confidence is the chance that it wins, as our model measured it when "
            f"the call opened. The agent opens a call only at {lo:.2f} or more; what it holds is kept. The standard is "
            "0.51, about five calls a day on the six coins; 0.50 opens every call. Few calls are over 0.56 and almost none reach 0.60. "
            "In our test on the history of coins, calls at 0.53 or more did not win more often than those at 0.52."
            + (" Horizon 1 only: our slow calls are not measured." if cfg.get("horizon", 1) > 1 else ""))


def describe(cfg, bal: float) -> list:
    """The sizing and its limits in plain words, with the worked example at this balance."""
    r, cap, top = cfg["risk_per_trade"], cfg.get("max_position_usd"), cfg.get("max_balance_usd")
    slow = cfg.get("horizon", 1) > 1  # our slow calls: no stop loss, a trailing stop distance instead
    low = DEFAULTS["confidence_min"]
    return [f"Risk per trade: {r:g}%. An entry loses about {r:g}% of your balance "
            + ("if the call ends its trailing stop's distance from your entry" if slow else "if its stop loss fills")
            + ("" if slow else f", times a factor by the call's confidence: {r * conf_factor(low):g}% at {low:.2f} (the "
                               f"standard lowest confidence), {r * conf_factor(0.52):g}% at 0.52, {2 * r:g}% at 0.60 or "
                               f"more, and only {r * conf_factor(0.5):g}% at 0.50")
            + ". The signal carries no size: the agent sizes each entry from this, the call's "
            f"{'trailing stop' if slow else 'stop loss'} and your balance.",
            f"Adds per call: {fmt('max_adds', cfg['max_adds'])}. {add_words(cfg)}",
            trail_words(cfg),
            f"Largest position on one market: {fmt('max_position_usd', cap)}.",
            f"Most you hold across all markets: {cfg['max_x']:g} times your balance.",
            f"Daily loss stop: {cfg['daily_loss_frac']:.0%} of the balance in a UTC day closes everything.",
            *([f"Balance ceiling: ${top:,.0f}. The agent counts no more than this as your balance, whatever the "
               "account holds."] if top else []),
            horizon_words(cfg),
            f"Markets: {', '.join(cfg['coins'])}. Any other market is not opened, and what the agent holds of it is closed."
            + types_words([c for c in cfg["coins"] if c in TYPES]),
            activity_words(cfg),
            confidence_words(cfg),
            *([f"Short-term wait: {cfg['scalp_wait']:g}%. A call is opened only once the price has moved "
               f"{cfg['scalp_wait']:g}% against it from the call's price (a short after a bounce up, a long after a "
               "dip). A call that reaches its take profit or stop loss first is never opened. Horizon 1 only."]
              if cfg.get("scalp_wait") else []),
            example(cfg, bal)]


def raised(cur, new, bal: float) -> list:
    """Names of the settings whose change lets the agent take more risk. Anything listed needs the user's
    typed confirmation in a terminal; the MCP server refuses it outright."""
    up = [k for k in ("risk_per_trade", "max_adds", "max_x", "daily_loss_frac") if new[k] > cur[k]]
    if new["add_at_loss"] and not cur["add_at_loss"]:  # adds to a losing position too
        up.append("add_at_loss")
    if new["add_from_bps"] < cur["add_from_bps"]:  # adds sooner
        up.append("add_from_bps")
    if new["add_by_confidence"] != cur["add_by_confidence"]:  # either way it adds where it did not before
        up.append("add_by_confidence")
    if cur["trail"] and not new["trail"]:  # a position in profit may give it all back
        up.append("trail")
    for k in ("max_position_usd", "max_balance_usd", "stale_flat_min"):  # None (no cap, never) is the riskiest
        if cur.get(k) is not None and (new.get(k) is None or new[k] > cur[k]):
            up.append(k)
    if set(new["coins"]) - set(cur["coins"]):  # one more coin, or type of market, can be held
        up.append("coins")
    if new["activity_min"] < cur["activity_min"]:  # the agent then opens in quieter hours too
        up.append("activity_min")
    if new["activity_max"] > cur["activity_max"]:  # ... and in busier ones
        up.append("activity_max")
    if new["confidence_min"] < cur["confidence_min"]:  # ... and calls less likely to win
        up.append("confidence_min")
    if new.get("horizon", 1) > cur.get("horizon", 1):  # slow calls: held for days, under the emergency stop alone
        up.append("horizon")
    return up
