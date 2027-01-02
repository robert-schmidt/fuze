"""The agent loop: read the signal, check it, decide, trade on the venue (simulated, Lighter or Hyperliquid), write status.json.

One code path for every mode. The order step follows these rules on every venue:
  - the account read decides: after every order the account is read back before anything else is done;
  - an order that did not fill (or filled in part) is never followed by a blind second one: the step stops, and the
    next try comes after MISS_WAIT_S, sized from a new account read (outside COINS later each time after several that close
    and do not go through: _nobody);
  - an order in flight is written to pending.json before it is sent, so a restart reads the account first and never
    sends it again;
  - reductions are reduce-only and every market order has a worst price (venue.SLIP_ADD / SLIP_REDUCE);
  - each short-term call the agent holds (horizon 1) rests under its own take profit and stop loss on the venue (one
    pair per coin), sized to the position, never larger than it nor on the other side of it, set from the average entry
    the venue shows after the order (follow.own_levels); re-placed when its size or levels change or it is
    PAIR_AGE_S old (Lighter lets an order rest 28 days) and cancelled before any order that closes or turns it; if the
    venue does not show them after placing, it is closed;
  - an order that opens or adds on an exchange first sets its market to the highest leverage it allows, cross margin
    (lighter_venue, hyperliquid_venue); if the exchange refuses that, no order is sent and only that coin waits MISS_WAIT_S;
  - a position on one of our slow calls (horizon 10) has no pair of its own; a position an agent before 0.16.0
    opened at a horizon above 1 keeps the wider pair it rests under and is held until one end fills;
  - anything held that no pair covers (a position on a slow call, a slow part an older agent opened, a piece added by
    hand) rests under an emergency stop on the venue, far from the price (follow.guard_plan): it is moved with the
    price while a live signal is followed and stays where it is when the agent is off or the signal is gone, so a
    position nobody is watching has an order behind it.
"""

from __future__ import annotations

import http.client
import json
import logging
import os
import re
import ssl
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from fuze import __version__
from fuze.config import EXCHANGES, LIMITS, ensure_home, follows, load, read_json, write_json
from fuze.follow import GUARD_AGE_S, GUARD_FRAC, PAIR_SLACK, STALE_S, decide, guard_plan, migrate, min_change, own_levels, utc_day
from fuze.protocol import COINS, NAMES, PATHS, PINNED, TYPES, Guard, call_of, label
from fuze.sizing import LEVERAGE, counted
from fuze.venue import LeverageRefused, open_venue

log = logging.getLogger("fuze")
MAX_LINE = 65_536
POLL_S = 2.0
MISS_WAIT_S = 60.0  # after an order that did not fill in full: wait this long before the next try
CLOSES = 3  # outside COINS, after this many orders in a row that close a position and do not go through, twice as long each ...
CLOSE_WAIT_S = 900.0  # ... time, up to this
INFLIGHT_WAIT_S = 10.0  # an order found in pending.json at a start: read the account only this long after it was sent
READS = 3  # read-backs after an order, settle_s apart, before calling it not (fully) filled
HEX = re.compile(r"(?:0x)?[0-9a-fA-F]{32,}")
BEAT_S = 300.0  # a beat report (result, positions as multiples of the balance, state) this often
COSTLY = 0.001  # a market outside COINS that costs more than this share of its value to open and close: the user is told
PARTLY = ("Our last message had a mistake on a market outside the six coins, so it was read for the six coins alone: nothing is "
          "opened on the others until the next good one.")
PAIR_AGE_S = GUARD_AGE_S  # a take profit / stop loss pair is placed again after 14 days, like the emergency stop


class ScrubHex(logging.Filter):
    """Replaces long hex strings (what private keys and signatures look like) in every log line."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg, record.args = HEX.sub("[hex removed]", record.getMessage()), None
        return True


def setup_logging(level=logging.INFO) -> None:
    handler = logging.StreamHandler()
    handler.addFilter(ScrubHex())
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(level)
    log.propagate = False  # Lighter's SDK sets up the root logger: without this every line prints twice, once unscrubbed


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # a redirect could downgrade to http or leave our server
        return None


def opener() -> urllib.request.OpenerDirector:
    ctx = ssl.create_default_context()  # certificate and host name checks always on
    return urllib.request.build_opener(_NoRedirect, urllib.request.HTTPSHandler(context=ctx))


NET_ERRORS = (OSError, urllib.error.URLError, http.client.HTTPException, ValueError)


class Agent:
    def __init__(self, cfg=None, home: Path | None = None, keys=PINNED, clock=time.time, exchange=None,
                 sleep=time.sleep, reporter=None):
        self.home = Path(home) if home else ensure_home()
        self.fixed_cfg, self.cfg = cfg is not None, cfg or load()
        self.server, self.clock, self.sleep, self.mode = self.cfg["server"], clock, sleep, self.cfg["mode"]
        self.guard = Guard(self.home / "guard.json", keys)
        self.ex = exchange or open_venue(self.cfg, self.home, clock)
        self.where = EXCHANGES[getattr(self.ex, "exchange", "lighter")]
        self.memory = migrate(read_json(self.home / "state.json", {}) or {})  # 0.5.0's one pair -> one per coin
        if self.memory.get("mode", "simulation") != self.mode:  # notes about another account mean nothing here
            self.memory = {}
        self.memory.update(rev=None, mode=self.mode)  # act on the first signal after a start
        self.pending = read_json(self.home / "pending.json")  # an order sent just before the agent stopped
        # what was held when the last run ended (read). Outside COINS a position that is being closed is `set` to 0 until somebody
        # takes that order: what its pair (a slow call: its emergency stop) is for is held
        m = self.memory
        self.held0 = {**{c: p["units"] for part in ("guards", "prots") for c, p in (m.get(part) or {}).items()
                         if c not in COINS and c not in (m.get("back") or {})}, **{c: u for c, u in (m.get("set") or {}).items() if u}}
        self.unsure = None  # a market whose opening order may have filled: its exchange does not answer (settle)
        # markets outside COINS on which something may be held that no read of this run has shown yet: held when the last run
        # ended, or an order sent since (read)
        self.maybe = ({c for c, u in self.held0.items() if u} | {(self.pending or {}).get("coin")}) - {None, *COINS}
        self.signal = self.received_at = self.last_error = self.last_reason = None
        self.acct, self.notes = None, []
        self.started = clock()  # for `fuze ui`: running since
        self.http = opener()
        self.headers = {"User-Agent": f"fuze-agent/{__version__}"}
        # reporting (report.Reporter, or None): it only queues, and every call to it is wrapped in _report
        self.reporter, self.said, self.beat_at, self.read_ok = reporter, None, None, False
        self.rev_seen, self.order, self.sig_px, self.flags, self.parts = (None, None), None, {}, {}, {}
        self.moved = {}  # markets outside COINS described anew while they were held: why they are not opened (learn)
        self.unknown_said = set()  # coins the signal named that this agent does not know, said once per run
        self.partly = self.lack = ""  # said in the status note: a mistake in our last message; a type our signal does not carry
        # a coin whose order the exchange refused, with nothing filled: its next try (in memory only), so the other
        # coins carry on; and the coins whose refused market was already explained in the log this run
        self.aside, self.aside_said = {}, set()
        self.guard_aside, self.costs = {}, {}  # the same for a market's emergency stop; what was said of a market's costs
        self.shut = {}  # market outside COINS -> (orders in a row that close it and did not go through, the next not before, slow)
        self.acted = False  # an order or a cancel was sent in this step

    # --- network -----------------------------------------------------------------------------
    def stream(self, stop: threading.Event):
        """Yield each `data:` event of the signal's stream (PATHS[1]) as text."""
        req = urllib.request.Request(self.server + PATHS[1], headers={**self.headers, "Accept": "text/event-stream"})
        with self.http.open(req, timeout=20) as r:
            data = []
            while not stop.is_set():
                raw = r.readline(MAX_LINE + 1)
                if not raw:
                    return
                if len(raw) > MAX_LINE or sum(map(len, data)) > MAX_LINE:
                    raise ValueError("stream line too long")
                line = raw.decode("utf-8").rstrip("\r\n")
                if line.startswith("data:"):
                    data.append(line[5:].removeprefix(" "))
                elif not line and data:
                    yield "\n".join(data)
                    data = []

    def poll(self) -> None:
        req = urllib.request.Request(self.server + PATHS[0], headers=self.headers)
        try:
            with self.http.open(req, timeout=10) as r:
                body = r.read(MAX_LINE + 1)
            if len(body) > MAX_LINE:
                raise ValueError("response too large")
            self.handle(body.decode("utf-8"))
        except NET_ERRORS as e:
            if str(e) != self.last_error:  # say it once, not every 2 seconds
                log.warning("Could not read the signal: %s", e)
                self.last_error = str(e)
            self.tick()

    def run(self, stop: threading.Event | None = None) -> None:
        stop = stop or threading.Event()
        failures = 0
        try:
            while not stop.is_set():
                try:
                    for text in self.stream(stop):
                        failures = 0
                        self.handle(text)
                except NET_ERRORS as e:
                    log.warning("Stream unavailable (%s); polling every %g seconds.", e, POLL_S)
                failures += 1
                until = time.monotonic() + min(60, 2 ** failures)
                while not stop.is_set() and time.monotonic() < until:
                    self.poll()
                    stop.wait(POLL_S)
        except KeyboardInterrupt:  # Ctrl+C: a clean stop
            self._report("bye")
            raise
        self._report("bye")

    # --- one step ------------------------------------------------------------------------------
    def handle(self, text: str) -> None:
        try:
            env = json.loads(text)
        except ValueError:
            env = None
        msg = self.guard.accept(env, self.clock())
        if msg:
            self.signal, self.received_at, self.last_error = msg, self.clock(), None
            was, self.partly = self.partly, PARTLY if msg.get("partly") else ""
            if self.partly and not was:
                log.warning("%s", PARTLY)
            if msg.get("rev") != self.rev_seen[0]:  # for the trade report: how late an order came after its revision
                self.rev_seen = (msg.get("rev"), self.received_at)
            told = msg.get("markets") or {}  # the price of one on hold may be the very reason: the simulator does not use it
            self.ex.mark({c: p for c, p in msg["prices"].items() if not (told.get(c) or {}).get("hold")})
            for c, d in told.items():
                if d["type"] not in TYPES and c not in self.unknown_said:
                    self.unknown_said.add(c)
                    log.info("The signal describes %s as a market of the type %s, which this agent does not know; it is "
                             "ignored. A newer agent may trade it.", c, d["type"])
            for c in msg.get("ignored") or []:
                if c not in self.unknown_said:
                    self.unknown_said.add(c)
                    log.info("The signal names %s, which this agent does not know; it is ignored. A newer agent may "
                             "trade it.", c)
        elif self.guard.why:  # no reason: the message we already have, again
            log.info("Dropped a message: %s.", self.guard.why)
        self.tick()

    def learn(self) -> None:
        """The markets outside COINS the user follows, as the signal describes them, kept in markets.json: after a restart a
        position on one is seen before the first message. What a name stands for never changes while it is held: another
        description waits until the position is closed, and nothing is opened on it meanwhile. A market whose exchange does not
        answer may be held, so it stays known until it does. A message that describes none changes nothing."""
        known, m, here = self.ex.extra, self.memory, self.ex.exchange
        told = {c: {x: v for x, v in d.items() if x != "hold"} for c, d in ((self.signal or {}).get("markets") or {}).items()}
        held = (self.acct or {}).get("positions") or {}
        busy = {c for c in known if self.acct is None or held.get(c) or any(
            c in (x or {}) for x in (self.acct.get("unread"), m.get("calls"), m.get("prots")))}
        self.moved = {c: "our signal now describes it as another market" for c in busy & told.keys()
                      if any(told[c].get(x) != known[c].get(x) for x in ("type", here))}
        taken = {known[c].get(here) for c in busy} - {None}  # a new name for a market that is held waits too
        new = {c: d for c, d in (told or known).items() if c not in busy and follows(self.cfg, c, {c: d}) and d.get(here) not in taken}
        new.update({c: known[c] if c in self.moved else told.get(c, known[c]) for c in busy})
        if new != known:
            write_json(self.home / "markets.json", new)
            log.info("Markets followed beside the six coins: %s.", "; ".join(
                f"{label(c)}, type {d['type']}, {'named ' + d[here] if d.get(here) else 'not'} on {self.where}" for c, d in sorted(new.items())) or "none")
            self.ex.learn(new)
        self.guard.known = tuple(new)
        said, self.costs = self.costs, {c: f"Opening and closing {label(c)} costs {2 * self.ex.taker(c):.2%} of the position's value on "
                                           f"{self.where}." for c in new if 2 * self.ex.taker(c) > COSTLY}
        for c in self.costs.keys() - said.keys():
            log.info("%s", self.costs[c])
        if self.signal and self.signal["state"] == "live" and not self.partly:
            none = [t for t in self.cfg["coins"] if t in TYPES and t not in {d["type"] for d in told.values()}]
            was, self.lack = self.lack, f"You follow {' and '.join(none)}; our signal carries no such market now." if none else ""
            if self.lack and self.lack != was:
                log.info("%s", self.lack)

    def read(self, fresh: bool = True) -> dict:
        """The account as the exchange shows it. What rests on a market whose exchange does not answer now is as the memory has
        it, and what is held there too when it has not answered since the start (but for our own orders since): so nothing is
        taken for closed (follow.decide then leaves it as it is)."""
        m = self.memory
        self.ex.loose = self.loose()
        a = self.ex.account(fresh=fresh)
        self.maybe &= set(a.get("unread") or ())
        if unread := a.get("unread"):
            a = {**a, **{part: dict(a[part]) for part in ("positions", "brackets", "guards")}}  # the exchange keeps its own
            for c, never in unread.items():
                if never and abs(units := a["positions"].pop(c, 0.0) + self.held0.get(c, 0.0)) > 1e-9:
                    a["positions"][c] = units
                for part, was in (("brackets", ((m.get("prots") or {}).get(c) or {}).get("id")), ("guards", (m.get("guards") or {}).get(c))):
                    if was:
                        a[part][c] = was
        return a

    def loose(self) -> set:
        """The markets outside COINS that hold something, or may (self.maybe), with no take profit and stop loss seen to rest for it
        (a slow call: no emergency stop). An exchange that does not answer is asked again sooner while it has one."""
        a, calls, prots = self.acct or {}, self.memory.get("calls") or {}, self.memory.get("prots") or {}
        pairs, stops = a.get("brackets") or {}, a.get("guards") or {}
        return self.maybe | {c for c, u in (a.get("positions") or {}).items() if u and c not in COINS and not (
            c in prots and pairs.get(c) == prots[c]["id"] or (calls.get(c) or {}).get("slow") and c in stops)}

    def say(self, reason: str) -> None:
        if reason != self.last_reason:
            log.info("%s", reason)
            self.last_reason = reason

    def tick(self) -> None:
        now = self.clock()
        if not self.fixed_cfg:
            try:
                # changed limits (lowered, or raised by the user at a terminal) reach decide() on this step, which
                # resizes the held position to them; see follow.decide
                self.cfg = {**load(), "server": self.server, "mode": self.mode}
            except (ValueError, OSError) as e:
                log.error("config.json is not valid (%s); keeping the last good limits.", e)
        self.learn()
        flags = {"pause": (self.home / "PAUSE").exists(), "flatten": (self.home / "FLATTEN").exists()}
        self.flags = flags
        said = (self.mode, *(self.cfg.get(k) for k in LIMITS), self.cfg.get("horizon"), self.cfg.get("public"),
                self.cfg.get("handle"))
        if said != self.said:  # at start, and when a setting or the sharing changes
            self.said = said
            self._report("hello", self.cfg)
        reason = self.step(now, flags)
        self.say(reason)
        if self.read_ok and (self.beat_at is None or now - self.beat_at >= BEAT_S):
            self.beat_at = now
            self._beat(now, flags)
        write_json(self.home / "state.json", self.memory)
        src = (self.signal or {}).get("source")
        from fuze.modes import realer_note
        write_json(self.home / "status.json", {
            "t": now, "pid": os.getpid(), "version": __version__, "mode": self.mode, "server": self.server,
            "account_link": self.ex.link(),
            "note": " ".join(filter(None, [realer_note(self.mode, src, self.where) if src else "", self.partly, self.lack,
                                          *self.costs.values()])),
            "reason": reason, "flags": flags, "account": self.acct, "signal": self.signal,
            "received_at": self.received_at, "last_drop": self.guard.why, "pending": self.pending,
            "limits": {k: self.cfg[k] for k in LIMITS}, "started": self.started, "book": self.book(),
            "protected": self.memory.get("prots") or {}, "day": self.memory.get("day"),
            "day_start": self.memory.get("day_start"), "stopped_day": self.memory.get("stopped_day"),
            "wanted": self.memory.get("wanted"), "min_change_usd": self.memory.get("min_change"),
            "waiting": self.memory.get("waiting") or {}})

    def book(self) -> dict:
        """Entry and mark price per held coin, for `fuze ui`. Never stops a step."""
        try:
            return self.ex.book() or {}
        except Exception:
            return {}

    def entries(self) -> dict:
        """Each held coin's average entry as the venue showed it at its last read: where the agent's own take profit and
        stop loss are measured from (follow.own_levels), and what a fill is measured against (_found_fills)."""
        return {c: b["entry"] for c, b in self.book().items()
                if isinstance(b, dict) and isinstance(b.get("entry"), (int, float)) and b["entry"] > 0}

    def step(self, now: float, flags: dict) -> str:
        """Read the account, settle an order left in flight, decide, trade. Returns the reason in plain words."""
        self.read_ok, prev = False, self.acct
        try:
            if self.pending and now - self.pending["t"] < INFLIGHT_WAIT_S:
                return ("An order sent just before the agent stopped may still be settling: waiting, then reading "
                        "the account.")
            self.acct = self.read(fresh=bool(self.pending))
            if self.pending:
                self.settle(self.acct, now)
            else:
                self._found_fills(prev)
        except Exception as e:
            return f"Could not read the account ({_plain(e)}): no orders until it can be read."
        self.read_ok = True
        if now < self.memory.get("retry_at", 0):
            return (f"An order did not fill in full; the next try is in {self.memory['retry_at'] - now:.0f} s, "
                    "sized from a new account read.")
        cfg = self.cfg
        d = decide(self.signal, self.received_at, now, {**self.acct, "entries": self.entries(), "known": self.ex.extra,
                                                         "blocked": {**(self.acct.get("blocked") or {}), **self.moved}},
                   cfg, flags, self.memory)
        self.memory, self.notes, self.acted = d.memory, [], False
        if d.act:
            try:
                self.apply(d, now)
            except Exception as e:  # the next step reads the account and starts from what it shows
                log.error("Order step stopped: %s", _plain(e))
                self.notes.append(f"The order step stopped ({_plain(e)}); the next step starts from the account.")
            try:
                if self.acted:  # else the account is as it was read above
                    self.acct = self.read()
            except Exception as e:
                self.notes.append(f"Could not read the account after the orders ({_plain(e)}).")
            if self.memory.get("rev") is None:  # everything is being closed: what cannot be seen is never called closed
                self.notes += [f"{label(c)}: its exchange does not answer; what you hold of it could not be closed yet."
                               for c in sorted(self.acct.get("unread") or {}) if self.acct["positions"].get(c)]
        try:
            self.keep_guards(now, flags)
        except Exception as e:  # the next step tries again
            log.error("Emergency stop: %s", _plain(e))
            self.memory["guard_retry"] = now + MISS_WAIT_S
            self.notes.append(f"The emergency stop could not be set ({_plain(e)}); the next try is in "
                              f"{MISS_WAIT_S:g} s.")
        # each coin's average entry at the end of the step: what a take profit or stop loss that fills before the next
        # read is measured against (_found_fills), also across a restart
        self.memory["entries"] = self.entries()
        return " ".join([d.reason] + self.notes)

    def keep_guards(self, now: float, flags: dict) -> None:
        """The emergency stop of every coin (follow.guard_plan): placed, resized, moved with the price or removed."""
        m, ex, acct = self.memory, self.ex, self.acct
        if now < m.get("guard_retry", 0) or self.pending:
            return
        resting, mine = acct.get("guards") or {}, dict(m.get("guards") or {})

        def gone(c):  # we placed it and the exchange no longer shows it
            g = mine.pop(c)
            log.warning("The %s emergency stop at %g is no longer on the exchange: it filled, expired or was "
                        "cancelled there. With a live signal the position is brought back to what it asks for.",
                        label(c), g["stop"])
            self.notes.append(f"The {label(c)} emergency stop at {g['stop']:,.2f} is no longer on the exchange (it filled, "
                              "expired or was cancelled there).")

        for c in [c for c in mine if c not in resting]:
            gone(c)
        following = m.get("live_at") == now and not flags.get("pause") and not flags.get("flatten")
        prots, shown, placed = m.get("prots") or {}, acct.get("brackets") or {}, {}

        def keep(c):
            px, held = ex.price(c), acct["positions"].get(c, 0.0)
            if not px:
                return
            p = prots.get(c)  # the coin's own pair covers what it holds only while the exchange shows it
            covered = p["units"] if p and shown.get(c) == p["id"] else 0.0
            what, g = guard_plan(held, covered, px, resting.get(c), now, following,
                                 min_change(counted(self.cfg, acct["balance"])) / px)
            if what == "place":
                g["units"] = ex.round(c, g["units"])
                if not ex.tradable(c, g["units"], px):  # under the exchange's smallest order: nothing can rest
                    what = "remove" if c in resting else "none"
            if what == "remove":
                if not ex.unguard(c) and c in mine:  # nothing left to close, and the stop went by itself: it filled
                    gone(c)
                mine.pop(c, None)
            elif what == "place":
                ex.guard(c, g["units"], g["stop"], g["ref"])
                placed[c] = g

        for c in COINS:
            keep(c)
        for c in ex.extra:  # a fault on one of these never leaves another position without its emergency stop
            if now < self.guard_aside.get(c, 0) or c in (acct.get("unread") or {}):
                continue
            try:
                keep(c)
            except Exception as e:
                self.guard_aside[c] = now + MISS_WAIT_S
                log.error("The %s emergency stop: %s; the next try is in %g s.", label(c), _plain(e), MISS_WAIT_S)
                self.notes.append(f"The {label(c)} emergency stop could not be set ({_plain(e)}); the next try is in {MISS_WAIT_S:g} s.")
        m["guards"] = mine
        if not placed:
            return
        self.sleep(ex.settle_s)
        self.acct = self.read()
        for c, g in placed.items():
            shown = (self.acct.get("guards") or {}).get(c)
            if shown:
                m["guards"][c] = shown
                log.info("Emergency stop for %+.6f %s at %g, %.0f%% from the price: it rests on the exchange for the "
                         "part of the position with no take profit or stop loss of its own.", g["units"], c,
                         shown["stop"], GUARD_FRAC * 100)
            else:
                if c in COINS:
                    m["guard_retry"] = now + MISS_WAIT_S
                else:
                    self.guard_aside[c] = now + MISS_WAIT_S
                log.error("The %s emergency stop is not on the exchange after placing it; the next try is in %g s.",
                          label(c), MISS_WAIT_S)
                self.notes.append(f"The {label(c)} emergency stop is not on the exchange after placing it; the next try is "
                                  f"in {MISS_WAIT_S:g} s.")

    # --- orders: the same path for the simulated account and every exchange ----------------
    def read_back(self, coin: str, before: float, units: float) -> dict:
        """Read the account after an order, up to READS times, until the position moved by the full amount."""
        for i in range(READS):
            self.sleep(self.ex.settle_s)
            acct = self.read()
            got = acct["positions"].get(coin, 0.0) - before
            if abs(got - units) <= max(1e-9, 0.001 * abs(units)) or not self.ex.live:
                break
        self.acct = acct
        return acct

    def settle(self, acct: dict, now: float, refused: Exception | None = None) -> bool:
        """What the account shows about the order in pending.json. True if it filled in full. refused: the exchange
        answered the order with an error (not a lost connection); if the account then shows nothing of it, only that
        coin waits (self.aside) and the other coins carry on."""
        p, self.pending = self.pending, None
        (self.home / "pending.json").unlink(missing_ok=True)
        got = acct["positions"].get(p["coin"], 0.0) - p["before"]
        full = abs(got - p["units"]) <= max(1e-9, 0.001 * abs(p["units"]))
        if abs(got) > 1e-12:
            self.shut.pop(p["coin"], None)
            if p["coin"] not in COINS and not p["reduce_only"] and (cur := (self.memory.get("calls") or {}).get(p["coin"])):
                cur["on"] = True  # seen on the account (follow.decide)
            self._report_fill(p, got)
        what = "filled" if full else "filled in part" if got * p["units"] > 0 else "did not fill"
        never = (acct.get("unread") or {}).get(p["coin"])  # None: its exchange answers
        # an order that opens, whose answer was lost, on an exchange that now does not say what is held there: it may have
        # filled. So its take profit and stop loss are placed at once for all of it (protect: reduce-only, refused if it did
        # not), and it does not wait when the exchange answers again
        self.unsure = p["coin"] if never is not None and refused is None and abs(got) <= 1e-12 and not p["reduce_only"] \
            and (never or not p.get("tx")) else None
        if self.unsure:
            what = "is not known to have filled"
        if self.ex.live:
            with open(os.open(self.home / "trades.jsonl", os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600), "a", encoding="utf-8") as f:
                f.write(json.dumps({"t": now, "mode": self.mode, "coin": p["coin"], "asked": p["units"],
                                    "units": round(got, 12), "worst": p["worst"], "reduce_only": p["reduce_only"],
                                    "kind": "market", "result": what, "tx": p.get("tx"),
                                    "link": self.ex.tx_link(p.get("tx"))}) + "\n")
        if not full and refused is not None and abs(got) <= 1e-12:
            self._set_aside(p, refused, now)
        elif self.unsure:
            self.notes.append(f"The {label(p['coin'])} order {what}: its exchange does not answer now.")
            log.warning("%s order for %+.6f %s: its exchange does not answer now.", label(p["coin"]), p["units"], what)
        elif not full:
            wait = MISS_WAIT_S
            if p["coin"] in COINS:
                self.memory["retry_at"] = now + MISS_WAIT_S
            else:  # a market that is shut, or thin at night, never holds up the six coins
                self.aside[p["coin"]] = now + MISS_WAIT_S
                if abs(got) <= 1e-12 and p.get("tx"):  # without an answer to it nobody knows whether anybody trades there
                    wait = self._nobody(p, now)
            self.notes.append(f"The {label(p['coin'])} order {what} (asked {p['units']:+.6f}, the account shows "
                              f"{got:+.6f}); no further orders now, the next try in {wait:g} s.")
            log.warning("%s order for %+.6f %s; the account shows %+.6f. Next try in %g s, from a new account read.",
                        label(p["coin"]), p["units"], what, got, wait)
        return full

    def _nobody(self, p: dict, now: float) -> float:
        """Nothing of an order outside COINS filled: how long until the next one. A market can be shut for a weekend, and each try
        to close takes the take profit and stop loss away for a moment: from the CLOSES-th in a row the wait doubles, up to
        CLOSE_WAIT_S (until()). Not while everything is being closed, nor without a pair to put back."""
        c = p["coin"]
        n, _, slow = self.shut.get(c, (0, 0.0, (self.order or {}).get("part") == "trend"))
        if c in COINS or not p["reduce_only"] or self.memory.get("rev") is None or not (
                slow or c in (self.memory.get("back") or {})):
            return MISS_WAIT_S
        n += 1
        wait = min(CLOSE_WAIT_S, MISS_WAIT_S * 2 ** min(9, max(0, n + 1 - CLOSES)))
        self.shut[c] = (n, now + wait, slow)
        if n == CLOSES:
            log.warning("%s: %d orders in a row to close it did not go through. The tries now come further apart, up to %g "
                        "minutes; what you hold of it stays under its %s meanwhile.", label(c), CLOSES, CLOSE_WAIT_S / 60,
                        "emergency stop" if slow else "take profit and stop loss")
        return wait

    def until(self, c: str, want: float, px) -> float:
        """Before when no order closes this market, after several did not go through (_nobody): only while what is held rests
        under its take profit and stop loss (a slow call: its emergency stop), the price is not past that stop loss, which then
        did not fill, and no call waits for that close: one on the other side here, or one that needs the room (`late`). 0: no
        such wait."""
        n, later, slow = self.shut.get(c, (0, 0.0, False))
        held, pair = self.acct["positions"].get(c, 0.0), (self.memory.get("prots") or {}).get(c)
        # nothing to close any more, or a call waits for it: the next time counts from the start
        if not n or self.memory.get("late") or held * want < 0 or held * (want - held) >= 0:
            self.shut.pop(c, None)
            return 0.0
        rests = pair and (self.acct.get("brackets") or {}).get(c) == pair["id"] or slow and c in (self.acct.get("guards") or {})
        return later if rests and not (pair and px and (px - pair["sl"]) * pair["units"] < 0) else 0.0

    def _set_aside(self, p: dict, e: Exception, now: float) -> None:
        """The exchange refused an order on one coin and nothing of it filled: that coin waits MISS_WAIT_S, the others
        carry on. An order that reduces or closes is tried again after the wait and reported every time."""
        c = p["coin"]
        self.aside[c] = now + MISS_WAIT_S
        if isinstance(e, LeverageRefused):  # no order was sent: the market's leverage could not be set first
            why = HEX.sub("[hex removed]", str(e))  # whole: it says what to change there (the exchange's part is cut)
            if c not in self.aside_said:
                self.aside_said.add(c)
                log.error("%s The other markets carry on; %s is tried again every %g s.", why, label(c), MISS_WAIT_S)
            self.notes.append(f"{why} The other markets carry on.")
            return
        wait = self._nobody(p, now)
        if "too far from oracle" in str(e):  # Hyperliquid's answer past a builder market's price limit: nothing is wrong with the key
            self.notes.append(f"{label(c)} is at its price limit on {self.where} and nobody trades within it: the order did not go "
                              f"through, the next try is in {wait:g} s.")
            return
        if p["reduce_only"]:
            log.error("%s refused the order that reduces or closes the %s position (%s); it is tried again in "
                      "%g s. Check that your API key may trade the %s market.", self.where, label(c), _plain(e), wait,
                      NAMES[c])
            self.notes.append(f"{self.where} refused the order that reduces the {NAMES[c]} position ({_plain(e)}); the next "
                              f"try is in {wait:g} s.")
            return
        if c not in self.aside_said:
            self.aside_said.add(c)
            log.error("%s refused the %s order (%s). The other markets carry on; %s is tried again every %g s. "
                      + ("Check the list of markets your Lighter API key may trade: it may not include %s."
                         if self.where == "Lighter" else "Check on Hyperliquid's API page that your API wallet is "
                         "still approved (one lasts at most 180 days) and that the account can trade %s."),
                      self.where, label(c), _plain(e), label(c), MISS_WAIT_S, NAMES[c])
        self.notes.append(f"{self.where} refused the {NAMES[c]} order ({_plain(e)}); the other markets carry on.")

    def send(self, coin: str, units: float, ref: float, reduce_only: bool, part=None, risk=None) -> bool:
        """One market order, read back. True if it filled in full. part / risk: "scalp" and what the position this
        order makes loses at its stop loss, in percent of the balance, for the trade report only."""
        held = self.acct["positions"].get(coin, 0.0)
        worst = self.ex.worst(ref, units, reduce_only)
        self.unsure = None
        self.pending = {"t": self.clock(), "coin": coin, "units": units, "before": held, "worst": worst,
                        "reduce_only": reduce_only, "ref": ref}
        self.order = {"t": self.pending["t"], "book": self.book(), "balance": self.acct.get("balance"), "part": part,
                      "risk": risk}
        write_json(self.home / "pending.json", self.pending)  # before sending: a restart must not send it again
        self.acted = True
        if coin not in COINS and not reduce_only:
            self.maybe.add(coin)
        refused = None
        try:
            self.pending["tx"] = self.ex.market(coin, units, ref, worst, reduce_only)
            write_json(self.home / "pending.json", self.pending)
        except LeverageRefused as e:  # refused before the order: nothing was sent, nothing to read back
            p, self.pending = self.pending, None
            (self.home / "pending.json").unlink(missing_ok=True)
            self._set_aside(p, e, self.clock())
            return False
        except Exception as e:  # it may still have reached the exchange: the account read decides
            log.error("%s order: %s (the account read decides whether it went through)", label(coin), _plain(e))
            # an answer, not a lost connection (a time-out is an OSError): settle may set only this coin aside
            refused = None if isinstance(e, (OSError, http.client.HTTPException)) else e
        return self.settle(self.read_back(coin, held, units), self.clock(), refused)

    def trade(self, coin: str, want: float, ref) -> bool:
        """Bring one coin to `want` units. False when an order did not fill in full (the step stops there)."""
        held = self.acct["positions"].get(coin, 0.0)
        if abs(want - held) < 1e-12:
            return True
        if not ref:
            self.notes.append(f"No {label(coin)} price to set a worst price with: that order waits.")
            return True
        legs = [(-held, True), (want, False)] if held and want and held * want < 0 else \
            [(want - held, abs(want) < abs(held) and held * want >= 0)]  # a flip: close first, then open
        for units, reduce in legs:
            units = -held if reduce and abs(want) < 1e-12 or reduce and abs(units) > abs(held) else units
            units = self.ex.round(coin, units)
            if not self.ex.tradable(coin, units, ref):
                self.notes.append(f"The {label(coin)} change of {units:+.6f} is under the exchange's smallest order: skipped.")
                # what is held is what was set: else every step takes the difference for drift and places the pair again
                self.memory["set"] = {**self.memory.get("set", {}), coin: held}
                return True
            part, risk = self.parts.get(coin) or (None, None)
            if not self.send(coin, units, ref, reduce, part=part, risk=risk):
                return False
            held = self.acct["positions"].get(coin, 0.0)
            if abs(held) < 1e-12 and coin not in (self.acct.get("guards") or {}):
                (self.memory.get("guards") or {}).pop(coin, None)  # it went with the position we closed: it did not fill
        return True

    def apply(self, d, now: float) -> None:
        """Coin by coin, the coins with a call first (the urgent part): cancel the coin's take profit / stop
        loss when it changes or ends, trade the coin, then place its pair. So a pair is always cancelled before any
        order on its coin, and a new call waits for its pair only as long as its own trade takes. An order
        that does not fill in full ends the step there: what is held of that coin is protected, and the coins not
        reached keep what rests on them until the next try, sized from a new account read. Except an order the
        exchange refused with nothing filled: that coin is set aside for MISS_WAIT_S and the other coins carry on.
        COINS come before every other market, and whatever goes wrong on one of those sets only that one aside. When
        everything is being closed (FLATTEN, the daily loss stop, a flat or lost signal), a coin that cannot be closed now
        never keeps the next one open."""
        m, ex, want = self.memory, self.ex, dict(d.targets)
        # the signal's own prices, for the trade report: d.px are the exchange's where it gives its own
        self.sig_px, self.parts = {**d.px, **((self.signal or {}).get("prices") or {})}, dict(d.parts or {})
        brackets = {}
        for c, b in (d.brackets or {}).items():
            b = {**b, "units": ex.round(c, b["units"])}
            if ex.tradable(c, b["units"], d.px.get(c)):
                brackets[c] = b
                continue
            if abs(want[c] - self.acct["positions"].get(c, 0.0)) > 1e-12:  # too small to rest under its own stop loss
                want[c] -= d.brackets[c]["units"]
                m["set"] = {**m.get("set", {}), c: want[c]}
            self.notes.append(f"The {NAMES[c]} call is not opened: it is under the exchange's smallest "
                              "order, so it could not rest under its own stop loss.")
        prots, closing, bad = m.setdefault("prots", {}), m.get("rev") is None, None  # no revision: decide closes everything
        back = m.get("back") or {}  # outside COINS: the pair of a market whose orders are not through yet, in case they stop

        def put_back(c) -> None:
            """A close outside COINS that found nobody (the market can be shut for a weekend), or a step there that stopped
            halfway: what is still held rests under its take profit and stop loss again until the next try."""
            pair, held = back.get(c), self.acct["positions"].get(c, 0.0)
            if pair and not held and (self.acct.get("unread") or {}).get(c):
                return  # not answered since the start: the pair is kept until what is held there is known
            if pair and held * pair["units"] > 0:
                self.protect(self.relevel({**pair, "units": held}), d.px.get(c) or ex.price(c))
                if c not in prots and self.acct["positions"].get(c) and c in (self.acct.get("unread") or {}):
                    self.aside[c] = now + MISS_WAIT_S  # not taken, and its exchange does not answer: tried again then
                    return
            back.pop(c, None)

        def bring(c) -> bool:
            placed, br, held = prots.get(c), brackets.get(c), self.acct["positions"].get(c, 0.0)
            if c not in COINS and (pair := br or placed or (m.get("lost") or {}).get(c)):
                back[c] = pair
                m["back"] = back
                (m.get("lost") or {}).pop(c, None)
            if (placed and (not br or not _same(br, placed))) or (abs(want[c]) < 1e-12 and abs(held) > 1e-12):
                if c not in COINS:  # forgotten first: a cancel whose answer is lost may have gone through
                    prots.pop(c, None)
                self.acted = True
                ex.cancel(c)  # whatever pair rests on this coin, before any order on it
                prots.pop(c, None)
            ref = d.px.get(c) or ex.price(c)
            filled = self.trade(c, want[c], ref)
            if br:
                self.protect(self.relevel(br), ref)
                if c not in prots and self.acct["positions"].get(c) and c in (self.acct.get("unread") or {}):
                    return filled  # not taken, and its exchange does not answer: the pair is kept for when it does
                back.pop(c, None)
            put_back(c)
            return filled

        for c in sorted({**back, **want}, key=lambda c: (c not in COINS, c not in brackets)):
            later = self.until(c, want[c], d.px.get(c)) if c in want and c not in COINS and not closing else 0.0
            waits = now < max(later, self.aside.get(c, 0))  # refused a moment ago: what rests on it stays until its next try
            if c not in want:  # left as it is now, but its pair was cancelled before: that one is placed again
                if waits:
                    continue
                waits = True
            elif waits:
                if later > self.aside.get(c, 0):
                    self.notes.append(f"{label(c)}: the last {self.shut[c][0]} orders to close it did not go through; the next try is at "
                                      f"{time.strftime('%H:%M', time.gmtime(later))} UTC.")
                else:
                    self.notes.append(f"The {NAMES[c]} orders wait {self.aside[c] - now:.0f} s: " + (
                        f"{self.where} refused the last one." if c in COINS else "the last one did not go through."))
                if c not in COINS and c in brackets:  # only its orders wait: what is held rests under its pair at once
                    back[c] = brackets[c]
                    m["back"] = back
                if c not in back:
                    continue
            try:
                filled = put_back(c) if waits else bring(c)
            except Exception as e:
                if self.pending or c in COINS and not closing:
                    raise  # the next step settles an order in flight first, from a new account read
                if c in COINS:
                    bad = bad or e
                    continue
                self.aside[c] = now + MISS_WAIT_S
                log.error("The %s orders stopped: %s. The other markets carry on; the next try is in %g s.", label(c), _plain(e), MISS_WAIT_S)
                self.notes.append(f"The {label(c)} orders stopped ({_plain(e)}); the next try is in {MISS_WAIT_S:g} s. The other markets "
                                  "carry on.")
                continue
            if not filled and self.aside.get(c, 0) <= now and not closing and c in COINS:
                break  # not filled in full: no further orders now
        if not back:
            m.pop("back", None)
        if bad:
            raise bad

    def relevel(self, br: dict) -> dict:
        """A call held at horizon 1 rests at its own levels from the average entry the venue shows now, after this
        step's order: decide() set them from the price before it (follow.own_levels; the moving stop it kept)."""
        c = br["coin"]
        cur, k, e = (self.memory.get("calls") or {}).get(c), call_of(self.signal, c), self.entries().get(c)
        if br.get("h", 1) > 1 or not (cur and k and e and k["id"] == br["id"] == cur["id"]):
            return br
        tp, sl, _ = own_levels(k, cur, e)
        return {**br, "tp": tp, "sl": sl}

    def protect(self, br: dict, ref) -> None:
        """Rest the coin's take profit and stop loss for its call: at most what is held, only on the side held.
        If the exchange does not show them after placing, the position is closed: it may not stay open unprotected."""
        m, ex, c = self.memory, self.ex, br["coin"]
        held = br["units"] if c == self.unsure and c in (self.acct.get("unread") or {}) else self.acct["positions"].get(c, 0.0)
        units = ex.round(c, min(abs(br["units"]), abs(held)) * (1 if br["units"] > 0 else -1)) \
            if held * br["units"] > 0 else 0.0
        if not units:
            return
        want, prots = {**br, "units": units}, m.setdefault("prots", {})
        placed = prots.get(c)
        if placed is not None:
            placed.setdefault("t", self.clock())  # an earlier agent kept no time: its age counts from now
        # Lighter lets a resting order live 28 days (the SDK's default): the pair is placed again after PAIR_AGE_S,
        # or a position held that long would lose it and be taken for one that closed at its take profit or stop loss
        aged = placed is not None and self.clock() - placed["t"] >= PAIR_AGE_S
        if placed and not aged and _same(want, placed) and (self.acct.get("brackets") or {}).get(c) == placed["id"]:
            return
        if c not in COINS:  # as in apply()
            prots.pop(c, None)
        self.acted = True
        ex.cancel(c)  # whatever rests on this coin; the pair is placed fresh
        prots.pop(c, None)
        sent = True
        try:
            ex.protect(c, units, br["tp"], br["sl"], br["id"])
        except Exception as e:
            sent = False
            log.error("Take profit / stop loss for %s: %s", label(c), _plain(e))
        self.sleep(ex.settle_s)
        self.acct = self.read()
        unread = c in (self.acct.get("unread") or {})
        if unread and not sent:  # nothing is closed on an old answer: once the exchange answers, they are placed again for
            return  # what is then held without them (follow.decide, `bare`)
        if unread or (self.acct.get("brackets") or {}).get(c) == br["id"]:
            prots[c] = {**want, "t": self.clock()}
            log.info("Protected %s %+.6f (call %s): take profit %g, stop loss %g.", label(c), units, br["id"], br["tp"], br["sl"])
            return
        log.error("The take profit / stop loss for %s are not on the exchange: closing the position.", label(c))
        ex.cancel(c)
        m["done"] = {**(m.get("done") or {}), c: br["id"]}  # over here: still held at a later step, it is closed there
        self.shut.pop(c, None)  # nothing rests for it: tried every MISS_WAIT_S
        closed = self.send(c, -units, ref, True, part="scalp", risk=br.get("risk"))
        if closed:
            m["set"] = {**m.get("set", {}), c: self.acct["positions"].get(c, 0.0)}
        elif c not in COINS:  # nobody took that order either: the pair is placed again after the next one that finds nobody
            m["lost"] = {**(m.get("lost") or {}), c: br}
        self.notes.append(f"The {NAMES[c]} take profit and stop loss could not be placed, so the position was closed."
                          if closed else f"The {NAMES[c]} take profit and stop loss could not be placed, and the order "
                          "that closes the position did not go through yet: it is tried again.")

    # --- reporting (report.py): every call is wrapped; nothing here may stop, delay or change a step ----------------
    def _report(self, what: str, *args, **kw) -> None:
        if self.reporter is None:
            return
        try:
            getattr(self.reporter, what)(*args, **kw)
        except Exception as e:
            log.debug("Report not queued: %s", type(e).__name__)

    def _prices(self) -> dict:
        """Prices for the reports, without a request: the exchange's mark from the last account read, else its own price
        where it gives one, else the signal's."""
        px = {**((self.signal or {}).get("prices") or {}), **((self.acct or {}).get("prices") or {})}
        for c, b in self.book().items():
            if isinstance(b, dict) and isinstance(b.get("mark"), (int, float)) and b["mark"] > 0:
                px[c] = b["mark"]
        return px

    def _snap(self) -> tuple:
        a = self.acct or {}
        return a.get("balance"), dict(a.get("positions") or {}), self._prices()

    def _held(self) -> dict:
        """Each position's average entry, the take profit and stop loss resting for it, and the exchange's leverage:
        what a public agent's page shows beside its size (report.beat)."""
        a, prots = self.acct or {}, self.memory.get("prots") or {}
        rest, lev = a.get("brackets") or {}, {**LEVERAGE[self.cfg["exchange"]], **(a.get("leverage") or {})}
        return {c: {"entry": e, "lev": lev.get(c), **({k: prots[c].get(k) for k in ("tp", "sl")}
                                                     if c in prots and rest.get(c) == prots[c].get("id") else {})}
                for c, e in self.entries().items()}

    def _beat(self, now: float, flags: dict) -> None:
        if self.reporter is None:
            return
        try:
            sig = self.signal
            fresh = bool(sig and self.received_at is not None and now < sig["expires"]
                         and now - self.received_at <= STALE_S and sig["state"] != "offline")
            state = ("flat" if flags.get("flatten") else "daily_stop" if self.memory.get("stopped_day") == utc_day(now)
                     else "paused" if flags.get("pause") else "no_signal" if not fresh
                     else "flat" if sig["state"] == "flat" else "following")
            self._report("beat", *self._snap(), state, self._held())
        except Exception as e:
            log.debug("Report not queued: %s", type(e).__name__)

    def _report_fill(self, p: dict, got: float) -> None:
        """One order of ours that filled (in full or in part): why, its size as a multiple of the balance, its price."""
        if self.reporter is None:
            return
        try:
            c, before = p["coin"], p["before"]
            after = before + got
            ctx = self.order if self.order and self.order.get("t") == p["t"] else {}
            why = ("open" if abs(before) < 1e-12 else "add" if before * got > 0 else
                   ("flatten" if self.flags.get("flatten") else "close") if abs(after) <= 1e-9 * max(1.0, abs(before))
                   else "reduce")
            b0, b1 = (ctx.get("book") or {}).get(c) or {}, self.book().get(c) or {}
            ref = p.get("ref") or b1.get("mark")
            px, filled = ref, False  # filled: px is the real fill; else it is the price the order was sent at
            e0 = b0.get("entry") if before else 0.0
            if why in ("open", "add") and ref and b1.get("entry") and e0 is not None:  # the fill, from the new entry
                fill = (b1["entry"] * after - e0 * before) / got
                if abs(fill / ref - 1) < 0.1:
                    px, filled = fill, True
            done = self._fill_px(c, "market")  # the real fill, when the venue knows it: the result is what the account got
            if done and why in ("reduce", "close", "flatten"):
                px = done
            bal = ctx.get("balance") or (self.acct or {}).get("balance")
            if not px or not bal or bal <= 0:
                return
            result = (-got * (px - e0) - self._fees(c, got, px)) / bal * 100 if why in ("reduce", "close", "flatten") and e0 else None
            rev = (self.signal or {}).get("rev") if ctx else None
            late = p["t"] - self.rev_seen[1] if rev is not None and rev == self.rev_seen[0] else None
            self._report("trade", c, "buy" if got > 0 else "sell", why, abs(got) * px / bal, px,
                         # no real fill price: no ref, so the server measures no distance from the signal's price
                         ref=self.sig_px.get(c) if ctx and filled else None, rev=rev, late=late, part=ctx.get("part"),
                         risk=ctx.get("risk"), result=result, snap=self._snap())
        except Exception as e:
            log.debug("Report not queued: %s", type(e).__name__)

    def _fees(self, coin: str, units: float, px: float) -> float:
        """What the exchange took to open and close this much, at its base rate (Lighter: nothing)."""
        return 2 * self.ex.taker(coin) * abs(units) * px

    def _fill_px(self, coin: str, kind: str) -> float | None:
        """The venue's own price for its last fill of this kind on the coin (the simulator knows it; a stop fills past
        its trigger), else None: the result is then measured at the order's price or the pair's level."""
        try:
            px = self.ex.fill(coin, kind)
            return px if isinstance(px, (int, float)) and px > 0 else None
        except Exception:
            return None

    def _found_fills(self, prev) -> None:
        """A take profit, stop loss or emergency stop that filled on the exchange since the last step: the order was
        resting at the last read, is gone now, and the position shrank by about its size. One that was cancelled on the
        exchange (the position did not move) is no trade. Its result is measured from the coin's average entry at the
        end of the last step. On the first step after a start the last read is what the memory kept (what was set, the
        pairs placed), so a fill while the agent was off is reported too."""
        if self.reporter is None:
            return
        try:
            m, acct, px = self.memory, self.acct, self._prices()
            prev = prev or {"balance": acct.get("balance"), "positions": m.get("set") or {}, "guards": m.get("guards"),
                            "brackets": {c: p["id"] for c, p in (m.get("prots") or {}).items()}}
            bal, h0, h1 = prev.get("balance"), prev.get("positions") or {}, acct.get("positions") or {}
            entry = m.get("entries") or {}
            found = []
            was, shown = prev.get("brackets") or {}, acct.get("brackets") or {}
            for c, pr in (m.get("prots") or {}).items():
                if was.get(c) == pr["id"] and shown.get(c) != pr["id"]:
                    u, now = pr["units"], px.get(c)
                    long = u > 0
                    a = 1 - LEVEL_SLACK if long else 1 + LEVEL_SLACK  # a long's take profit from a little below, its stop from above
                    why = "close" if not now else ("tp" if (now >= pr["tp"] * a if long else now <= pr["tp"] * a) else
                                                   "sl" if (now <= pr["sl"] / a if long else now >= pr["sl"] / a) else "close")
                    at = self._fill_px(c, {"tp": "take_profit", "sl": "stop_loss"}.get(why, "stop_loss"))
                    found.append((c, u, at or {"tp": pr["tp"], "sl": pr["sl"]}.get(why, now), why, "scalp", pr.get("risk")))
            for c, g in (m.get("guards") or {}).items():
                if c in (prev.get("guards") or {}) and c not in (acct.get("guards") or {}):
                    found.append((c, g["units"], self._fill_px(c, "emergency_stop") or g["stop"], "stop", None, None))
            for c, u, at, why, part, risk in found:
                moved = (h0.get(c, 0.0) - h1.get(c, 0.0)) * (1 if u > 0 else -1)  # how much the position shrank
                if at and bal and bal > 0 and moved >= 0.5 * abs(u):
                    q = min(abs(u), moved) * (1 if u > 0 else -1)  # the units closed, signed as held
                    result = (q * (at - entry[c]) - self._fees(c, q, at)) / bal * 100 if entry.get(c) else None
                    self._report("trade", c, "sell" if u > 0 else "buy", why, abs(q) * at / bal, at,
                                 part=part, risk=risk, result=result, snap=self._snap())
        except Exception as e:
            log.debug("Report not queued: %s", type(e).__name__)


LEVEL_SLACK = 0.0005  # a fill is named by its level from this near: the order rests at a rounded price, read a moment later


def _same(a: dict, b: dict) -> bool:
    """The same pair: coin, take profit, stop loss and id, and the size within PAIR_SLACK. The size wanted moves with the
    price at every revision (x times the balance over the price) and the held size can be a step under it; replacing
    the pair for that left it cancelled for a moment at every revision. What it leaves out rests under the emergency
    stop (follow.guard_plan)."""
    return ((a["coin"], a["tp"], a["sl"], a["id"]) == (b["coin"], b["tp"], b["sl"], b["id"])
            and abs(a["units"] - b["units"]) <= PAIR_SLACK * abs(b["units"]) + 1e-12)


def _plain(e: Exception) -> str:
    """An error in a few words, with anything that looks like a key or signature removed."""
    return HEX.sub("[hex removed]", str(e) or type(e).__name__)[:200]
