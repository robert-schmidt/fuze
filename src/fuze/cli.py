"""The `fuze` command. Raising risk, resume, unflatten, the mode and the keys exist only here, never in the MCP
server."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import shlex
import sys
import time
from pathlib import Path

from fuze import __version__, config, keys, modes, report
from fuze.checks import setup_report
from fuze.protocol import COINS, TYPES, TYPES_SAY, label
from fuze.sizing import LABELS, NEW_ALL, counted, describe, example, fmt, raised, types_words


UNDO = {"PAUSE": ("resume", "The agent follows the signal again: it may open or add to positions at once."),
        "FLATTEN": ("unflatten", "The agent follows the signal again: it may open positions at once.")}


def _undo_flag(name: str) -> int:
    """resume / unflatten: like raising risk, only by you at a terminal, typed."""
    word, what = UNDO[name]
    if not (config.home() / name).exists():
        print(f"{name} is off.")
        return 0
    if not sys.stdin.isatty():
        print(f"`fuze {word}` needs you at a terminal; refusing because input is not a terminal. {name} stays on.")
        return 2
    print(what)
    if input(f"Type {word.upper()} to confirm: ").strip() != word.upper():
        print(f"Not changed: {name} stays on.")
        return 1
    print(_flag(name, False))
    return 0


def _flag(name: str, on: bool) -> str:
    path = config.ensure_home() / name
    if on:
        path.touch(mode=0o600, exist_ok=True)
    else:
        path.unlink(missing_ok=True)
    return f"{name} is {'on' if on else 'off'}."


def _num(text: str) -> float:
    try:
        return float(text.replace(",", "").strip().lstrip("$").rstrip("%"))
    except ValueError:
        raise ValueError(f"{text!r} is not a number") from None


def _whole(text: str, what: str) -> int:
    v = _num(text)
    if not v.is_integer():
        raise ValueError(f"{what} is a whole number" + (" from 0 to 100" if what == "activity" else ""))
    return int(v)


def _on(text: str, what: str) -> bool:
    """on / off (also yes / no, true / false) as True / False."""
    t = text.strip().lower()
    if t in ("on", "yes", "true"):
        return True
    if t in ("off", "no", "false"):
        return False
    raise ValueError(f"{what} is on or off")


def _cap(text: str):
    return None if text.strip().lower() in ("none", "off", "no") else _num(text)


def _loss(value: float) -> float:
    if not 1 <= value <= 50:
        raise ValueError("the daily loss stop is in percent of the balance, from 1 to 50 (10 means 10%)")
    return value / 100


def _coins(text: str) -> list:
    """BTC,ETH, "all" (the six) or "all,commodity" as the setting `coins`; commas or spaces between them, any case."""
    words = [w.lower() if w.lower() in TYPES else w.upper() for w in text.replace(",", " ").split()]
    return config.coins([c for w in words for c in (COINS if w == "ALL" else (w,))])


def _asked(args) -> dict:
    """The config fields given as flags (to `fuze init` or `fuze limits`)."""
    out = {k: getattr(args, k) for k in ("risk_per_trade", "max_adds", "max_x", "activity_min", "activity_max",
                                         "confidence_min", "scalp_wait", "horizon", "add_from_bps")
           if getattr(args, k, None) is not None}
    for k in ("add_at_loss", "add_by_confidence", "trail"):
        if getattr(args, k, None) is not None:
            out[k] = _on(getattr(args, k), k)
    if args.coins is not None:
        out["coins"] = _coins(args.coins)
    if args.max_position_usd is not None:
        out["max_position_usd"] = _cap(args.max_position_usd)
    if args.max_balance_usd is not None:
        out["max_balance_usd"] = _cap(args.max_balance_usd)
    if args.daily_loss is not None:
        out["daily_loss_frac"] = _loss(args.daily_loss)
    if getattr(args, "stale_flat_min", None) is not None:
        out["stale_flat_min"] = None if args.stale_flat_min == "off" else _num(args.stale_flat_min)
    return out


def _show(cfg, bal: float) -> None:
    for line in describe(cfg, bal):
        print("  " + line)


def _confirm_raise(cur, new, up, bal: float, confirm: str | None = None) -> int:
    """0 when the raise is confirmed: RAISE typed at a terminal, or `--confirm RAISE` on the command line (owner
    2026-11-30: the user may have their AI tool raise a limit when they ask for it). Otherwise the exit code to return.
    Nothing is saved here."""
    print("You are RAISING: " + "; ".join(f"{LABELS[k]} {fmt(k, cur[k])} -> {fmt(k, new[k])}" for k in up))
    print("After the change: " + example(new, bal))
    if more := [c for c in new["coins"] if c in TYPES and c not in cur["coins"]]:
        print(types_words(more).strip() + (" If your Lighter API key may trade only chosen markets, add these to it."
                                           if new["exchange"] == "lighter" else ""))
    print("This lets the agent take more risk with your money.")
    if confirm is not None:
        if confirm != "RAISE":
            print("Not changed: --confirm takes the word RAISE.")
            return 1
        print("Confirmed with --confirm RAISE.")
        return 0
    if not sys.stdin.isatty():
        print("Raising risk needs RAISE, and input is not a terminal: type it at one, or add --confirm RAISE to the command. Nothing was changed.")
        return 2
    if input("Type RAISE to confirm: ").strip() != "RAISE":
        print("Not changed.")
        return 1
    return 0


def cmd_limits(args) -> int:
    cfg = config.load()
    bal = config.current_balance(cfg)
    asked = _asked(args)
    if not asked:
        print(f"Sizing and limits (balance ${bal:,.2f}):")
        _show(cfg, bal)
        print(f"  Close everything after no live signal for: {fmt('stale_flat_min', cfg['stale_flat_min'])}.")
        print("Change with `fuze limits --risk-per-trade 0.5` and the like (see `fuze limits -h`). Lowering applies at once; "
              "raising asks you to type RAISE (or add --confirm RAISE).")
        return 0
    new = config.validate({**cfg, **asked})
    up = raised(cfg, new, bal)
    if up and (code := _confirm_raise(cfg, new, up, bal, args.confirm)):
        return code
    config.save(new)
    print("Saved. " + " ".join(f"{LABELS[k][0].upper() + LABELS[k][1:]}: {fmt(k, new[k])}." for k in asked))
    _show(new, bal)
    _warn_too_small(new, bal)
    ran = (config.read_json(config.home() / "status.json") or {}).get("version", __version__)
    if _agent_running() and ran != __version__:  # updated, but the old program still runs: it refuses settings it does not know
        print(f"The agent that is running is version {ran}, this command is {__version__}: it may ignore this change. Stop it "
              "(Ctrl+C in its terminal) and start it again with `fuze run`. What it holds stays as it is.")
    elif _agent_running():
        print("The running agent applies the caps within seconds, the rest from its next entry."
              + (" The new horizon from the signal's next revision: what is held on the calls it no longer follows is "
                 "closed then." if new["horizon"] != cfg["horizon"] else ""))
    return 0


def _agent_running() -> bool:
    s = config.read_json(config.home() / "status.json") or {}
    return isinstance(s.get("t"), (int, float)) and time.time() - s["t"] < 30


def _warn_too_small(cfg, bal: float) -> None:
    """Say so when, at the current signal, these settings ask for changes the agent never makes (under its band)."""
    from fuze.follow import asked_usd, min_change
    sig = (config.read_json(config.home() / "status.json") or {}).get("signal")
    asked = {c: v for c, v in asked_usd(sig, cfg, bal).items() if abs(v) >= 0.005}
    tol = min_change(counted(cfg, bal))
    if asked and all(abs(v) < tol for v in asked.values()):
        print("Warning: at the current signal this asks for " + ", ".join(f"{label(c)} ${abs(v):,.0f}" for c, v in
                                                                         asked.items())
              + f", each under ${tol:,.0f}, the smallest change the agent makes (the larger of $10 and 2% of your "
              "balance). Nothing would be opened at this size.")


def _lock():
    """The agent's lock on this FUZE folder, or None when an agent holds it. Close the file to release it."""
    import fcntl

    f = open(os.open(config.ensure_home() / "agent.lock", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return None


def _plain(e) -> str:
    from fuze.agent import _plain as plain
    return plain(e)


def _venue(cfg, mode=None):
    from fuze.venue import open_venue
    return open_venue({**cfg, "mode": mode or cfg["mode"]}, config.ensure_home())


BANNER = {"simulation": "simulated account, no real money, as on {}",
          "testnet": "{} TESTNET, test money",
          "mainnet": "{} MAINNET: REAL MONEY"}


def cmd_run(args) -> int:
    cfg = config.load()
    if args.mode and args.mode != cfg["mode"]:
        print(f"`fuze run` trades in the mode set in your settings: {modes.name(cfg)}. To change it, run "
              f"`fuze mode {args.mode}` in a terminal.")
        return 2
    missing = modes.blockers(cfg)
    if missing:
        print(f"Cannot start in {modes.name(cfg)}:")
        for m in missing:
            print("  - " + m)
        return 2
    from fuze.agent import Agent, setup_logging
    lock = _lock()  # one agent per FUZE folder: two would trade twice
    if not lock:
        print("Another agent is already running on this FUZE folder.")
        return 2
    try:
        ex = _venue(cfg)
    except Exception as e:
        print(f"Cannot start in {modes.name(cfg)}: {_plain(e)}")
        return 2
    setup_logging()
    link = ex.link()
    print(f"FUZE agent ({BANNER[cfg['mode']].format(config.title(cfg))})" + (f", account {link}" if link else "") + ". Ctrl+C to stop.")
    if getattr(ex, "absent", None):
        print(f"{config.title(cfg)} {cfg['mode']} has no {' or '.join(ex.absent)} market for it: the agent does not trade "
              f"{' or '.join(ex.absent)} there.")
    print(report.status_line(cfg))
    try:  # reporting never stops the agent from starting
        rep = report.Reporter(cfg)
        if rep.problem:
            print(f"Reports are not sent: {rep.problem}")
    except Exception as e:
        rep = None
        print(f"Reports are not sent ({_plain(e)}).")
    try:
        Agent(exchange=ex, reporter=rep).run()
    except KeyboardInterrupt:
        print("Stopped. Positions stay as they are" + (
            " (on the exchange the scalp part keeps its take profit and stop loss, and the rest of each position its "
            "emergency stop)." if ex.live else ". The simulated account checks its take profit, stop loss and "
            "emergency stops only while the agent runs."))
    finally:
        if rep:
            rep.close()  # a few seconds for the last report (the agent stopped) to go out
    return 0


def _mode_lines(cfg, status=None) -> list:
    mode, status = cfg["mode"], status or {}
    out = [f"Mode: {modes.name(cfg)}", f"Exchange: {config.title(cfg)}"]
    if mode != "simulation":
        from fuze.venue import account_link
        link = account_link(mode, config.account(cfg, mode))
        out.append(f"{config.title(cfg)} {mode} account: {link or 'not set (`fuze keys ' + mode + '`)'}; API key "
                   f"{keys.state(mode, cfg['exchange'])}")
    if status.get("note"):
        out.append(status["note"])
    return out


def cmd_status(args) -> int:
    from fuze.follow import describe_compare, from_status, refused
    s = config.read_json(config.home() / "status.json")
    if not s:
        print("No status yet. Start the agent with `fuze run`.")
        return 1
    cfg = config.load()
    a, (sig, left) = s.get("account") or {}, config.shown(cfg, s.get("signal") or {})
    for line in _mode_lines(cfg, s):
        print(line)
    print(report.status_line(cfg))
    if s.get("mode") != cfg["mode"]:
        print(f"The agent last ran in {s.get('mode')}; restart it to trade in {cfg['mode']}.")
    age = time.time() - s["t"] if isinstance(s.get("t"), (int, float)) else None
    print("Agent: " + ("running" if age is not None and age < 30 else "NOT running (start it with `fuze run`)")
          + (f", last step {age:,.0f} s ago" if age is not None else ""))
    bal, top = a.get("balance") or 0, cfg["max_balance_usd"]
    print(f"Balance: ${bal:,.2f}" + (f". The agent counts ${top:,.0f} of it, your balance ceiling; the rest of the "
                                     "account still stands behind its positions." if top and bal > top else ""))
    rows, tol = from_status(s)
    if rows:
        print("Positions (what the agent aims for at your settings, and what you hold):")
        for line in describe_compare(rows, tol):
            print("  " + line)
    else:
        held = {c: u for c, u in (a.get("positions") or {}).items() if u}
        print("Positions: " + (", ".join(f"{label(c)} {u:+g}" for c, u in held.items()) or "none"))
    for line in (s.get("waiting") or {}).values() if isinstance(s.get("waiting"), dict) else ():
        print("  Waiting: " + str(line))  # a call waiting for its price (scalp_wait, follow.decide)
    told, px = (sig.get(f) if isinstance(sig.get(f), dict) else {} for f in ("markets", "prices"))
    mem, now = config.read_json(config.home() / "state.json", {}) or {}, time.time()
    live = age is not None and age < 30 and (sig.get("expires") or 0) > now and sig.get("state") == "live"
    for c, i in [(k.get("coin"), k.get("id")) for k in (sig.get("slow" if cfg["horizon"] > 1 else "calls") or [])
                 if isinstance(k, dict)] if live else ():
        why = ("less than half of its entry fit under your caps beside what you held when it was called"
               if (mem.get("passed") or {}).get(c) == i else
               "our signal has it on hold" if (told.get(c) or {}).get("hold") else refused(c, px.get(c), a))
        if why and config.follows(cfg, c, told) and not (a.get("positions") or {}).get(c) and (mem.get("done") or {}).get(c) != i:
            print(f"  Not opened: {label(c)}: {why}.")
    stops = {c: g for c, g in (a.get("guards") or {}).items() if isinstance(g, dict)
             and all(isinstance(g.get(k), (int, float)) and not isinstance(g.get(k), bool) for k in ("units", "stop"))}
    num = (int, float)
    pairs = {c: p for c, p in (s.get("protected") or {}).items() if isinstance(p, dict) and all(
        isinstance(p.get(k), num) and not isinstance(p.get(k), bool) for k in ("units", "tp", "sl"))}
    if pairs:
        print("Take profit and stop loss (each call held): "
              + ", ".join(f"{label(c)} {p['units']:+g}, take profit {p['tp']:,.2f}, stop loss {p['sl']:,.2f}"
                          + (f" (opened at horizon {p['h']} by an agent before 0.16.0: held until one of them fills)"
                             if p.get("h", 1) > 1 else "")
                          for c, p in pairs.items()))
    if stops:
        print("Emergency stops (for what has no take profit or stop loss of its own): "
              + ", ".join(f"{label(c)} {g['units']:+g} at {g['stop']:,.2f}" for c, g in stops.items()))
    if sig:
        src = modes.SOURCE_NAMES.get(sig.get("source"), sig.get("source"))
        print(f"Signal: revision {sig['rev']}, {sig['state']}; our own account trades {src}. Why (data from the server): "
              f"{sig['why']}")
        if cfg["horizon"] > 1:  # the agent follows our slow calls instead of the short-term ones (follow.for_horizon)
            slow = [f"{label(k['coin'])} {k['side']} (slow call {k['id']}, opened at {k['px']:,.6g}, its trailing stop "
                    f"{k['stop'] * 100:g}% behind its best price)" for k in sig.get("slow") or []
                    if isinstance(k, dict) and all(isinstance(k.get(f), num) for f in ("id", "px", "stop"))
                    and k.get("coin") and k.get("side")]
            print("Our slow calls, the ones your horizon follows: " + ((", ".join(slow) or "none") if isinstance(
                sig.get("slow"), list) else "this message carries none, so the agent holds what it has and opens "
                                            "nothing new."))
        else:
            calls = [f"{label(k['coin'])} {k['side']} (call {k['id']}, confidence {k['confidence']:.2f}, made "
                     f"{'once' if k['repeats'] == 1 else str(k['repeats']) + ' times'})" for k in sig.get("calls") or []
                     if isinstance(k, dict) and all(k.get(f) is not None for f in ("coin", "side", "id", "confidence",
                                                                                   "repeats"))]
            print("Our calls: " + (", ".join(calls) or "none")
                  + f". You allow confidence {cfg['confidence_min']:.2f} or more.")
        if left:
            print(f"Our calls on types of market you do not follow: {left}, left out here (`fuze limits --markets` adds a type).")
        busy = [f"{label(c)} {v}" for c, v in (sig.get("activity") or {}).items() if isinstance(v, int)]
        if busy:
            print("Activity now (0 is a market's quietest hour of its last six days, 100 its busiest): "
                  + ", ".join(busy) + f". You allow {cfg['activity_min']} to {cfg['activity_max']}.")
    else:
        print("Signal: none received yet")
    print(f"Last step: {s.get('reason')}")
    flags = s.get("flags") or {}
    print(f"Pause: {'ON (undo with `fuze resume`)' if flags.get('pause') else 'off'}. "
          f"Flatten: {'ON (undo with `fuze unflatten`)' if flags.get('flatten') else 'off'}.")
    print("Sizing:")
    _show(cfg, a.get("balance") or cfg["dry_balance"])
    return 0


def cmd_ui(args) -> int:
    from fuze.ui import serve
    return serve(args.port, args.open)


def cmd_check(args) -> int:
    report = setup_report(read_account=True)
    for r in report:
        print(f"[{'ok' if r['ok'] else 'NO'}] {r['check']}" + (f": {r['detail']}" if r["detail"] else ""))
    return 0 if all(r["ok"] for r in report) else 1


# --- modes and keys: terminal only --------------------------------------------------------------------------------

def _guide(cfg) -> str:
    return f"https://docs.fuze.trade/{cfg['exchange']}-setup.html"


def _keys_prompt(cfg, net: str, account=None, key_index=None) -> dict:
    """Ask the account and the key (hidden) for `net` of the chosen exchange. Returns the config with them saved."""
    if cfg["exchange"] == "hyperliquid":
        return _wallet_prompt(cfg, net, account)
    cur_a, cur_k = cfg[f"{net}_account"], cfg[f"{net}_key_index"]
    if account is None:
        text = input(f"Lighter {net} account index{f' [{cur_a}]' if cur_a is not None else ''}: ").strip()
        account = int(text) if text else cur_a
    if key_index is None:
        text = input(f"API key index on that account (4 to 254) [{cur_k}]: ").strip()
        key_index = int(text) if text else cur_k
    if account is None:
        raise ValueError("an account index is needed (https://docs.fuze.trade/lighter-setup.html says where to find it)")
    new = config.validate({**cfg, f"{net}_account": account, f"{net}_key_index": key_index})
    print(f"Paste the API private key for index {key_index}. It is not shown and is never printed or logged. "
          "Never your wallet's private key or recovery phrase.")
    keep = " (Enter keeps the stored one)" if keys.state(net) == "set" else ""
    secret = getpass.getpass(f"Lighter {net} API private key{keep}: ")
    if secret.strip():
        secret = keys.clean(secret)  # a wrong key saves nothing, the account index included
        if keys.old(secret):
            print(keys.OLD_NOTE.format(net=net))
        else:  # a wallet's private key has the same length: only a key Lighter knows on this account is stored
            from fuze.lighter_venue import confirm
            try:
                confirm(net, account, key_index, secret)
            except (RuntimeError, OSError) as e:
                raise ValueError(f"{e} Nothing was saved. If what you pasted is your wallet's private key, do not use "
                                 "it here: FUZE needs the API key you registered on Lighter.") from None
    return _keep_key(new, net, secret)


def _keep_key(new, net: str, secret: str) -> dict:
    """Save the account, and the checked key when one was typed. Never another account than the one traded now."""
    ex, cur = new["exchange"], config.load()
    if net == cur["mode"] and config.account(new, net) != config.account(cur, net):
        raise ValueError(f"You trade in {net} on account {config.account(cur, net)}: to follow on another one, leave it "
                         "first with `fuze mode simulation` (it checks that nothing is open), then change the account. "
                         "Nothing was saved.")
    config.save(new)
    if secret.strip():
        print(f"Key stored in {keys.save(net, secret, ex)}.")
    elif keys.state(net, ex) != "set":
        print("No key given; none is stored.")
    return new


def _wallet_prompt(cfg, net: str, address=None) -> dict:
    """Hyperliquid: the account's address (public) and the private key of an API wallet it approved (hidden). Only a key
    that Hyperliquid shows as an API wallet of that account is stored, so never the account's own."""
    cur = cfg[f"{net}_address"]
    if address is None:
        address = input(f"Your Hyperliquid {net} account address, 0x and 40 characters: the wallet you connect there, "
                        f"not the API wallet{f' [{cur}]' if cur else ''}: ").strip() or cur
    if address is None:
        raise ValueError(f"an account address is needed ({_guide(cfg)} says where to find it)")
    new = config.validate({**cfg, f"{net}_address": address})
    stored = keys.state(net, "hyperliquid") == "set" and new[f"{net}_address"] == cur
    print("Paste the API wallet's private key, from Hyperliquid's API page. It is not shown and is never printed or "
          "logged. Never your own wallet's private key or recovery phrase.")
    secret = getpass.getpass(f"Hyperliquid {net} API wallet private key{' (Enter keeps the stored one)' if stored else ''}: ")
    if not secret.strip() and not stored:
        raise ValueError("no key given. Nothing was saved.")
    if secret.strip():
        secret = keys.clean(secret, "hyperliquid")
        from fuze.hyperliquid_venue import confirm
        try:
            confirm(net, new[f"{net}_address"], secret)
        except (RuntimeError, OSError) as e:
            raise ValueError(f"{e} Nothing was saved.") from None
    return _keep_key(new, net, secret)


def cmd_keys(args) -> int:
    cfg = config.load()
    ex, where = cfg["exchange"], config.title(cfg)
    if not args.net:
        from fuze.venue import account_link
        for net in config.NETS:
            acct = config.account(cfg, net)
            print(f"{where} {net}: account {'not set' if acct is None else acct}, "
                  + (f"key index {cfg[f'{net}_key_index']}, API key " if ex == "lighter" else "API wallet key ")
                  + keys.state(net, ex) + (f", {account_link(net, acct)}" if acct is not None else ""))
        print("Set with `fuze keys testnet` (or mainnet) in a terminal. The key is typed there, hidden, never as an "
              "argument and never in a chat.")
        return 0
    net = args.net
    if not sys.stdin.isatty():
        print("Keys are typed by you at a terminal; refusing because input is not a terminal. Nothing was changed.")
        return 2
    lock = _lock() if net == cfg["mode"] else None
    if net == cfg["mode"] and not lock:
        print(f"The agent is running in {net}. Stop it first, then change its {net} account or key.")
        return 2
    try:
        if args.delete:
            if net == cfg["mode"]:
                print(f"You trade in {net}: leave it first with `fuze mode simulation`, then delete its key.")
                return 2
            keys.delete(net, ex)
            print(f"The {where} {net} API key is deleted from this machine. It still works on {where} until you "
                  f"{'replace' if ex == 'lighter' else 'remove'} it there ({_guide(cfg)}).")
            return 0
        account = args.account
        if account is not None and ex == "lighter":
            account = _whole(account, "the account index")
        if net == cfg["mode"] and account is not None and str(account).lower() != str(config.account(cfg, net)):
            print(f"You trade in {net}: to follow on another account, leave it first with `fuze mode simulation` "
                  "(it checks that nothing is open), then change the account.")
            return 2
        _keys_prompt(cfg, net, account, args.key_index)
        print("`fuze check` reads the account with it (it sends no order).")
        return 0
    finally:
        if lock:
            lock.close()


def _held(a) -> bool:
    """Also true when a part of the exchange has not answered yet: what is held there cannot be seen, so it counts as held."""
    return (bool(a["brackets"] or a.get("guards")) or any(abs(v) > 1e-12 for v in a["positions"].values())
            or any((a.get("unread") or {}).values()))


def _close_first(cfg, cur: str, a, why="A mode change never strands a position.") -> int:
    """Something is open in `cur` and has to be closed first (a mode change never strands a position; the rehearsal
    needs an empty account). The simulated account closes it by itself; on an exchange you type CLOSE and it is closed
    with market orders now. 0 once nothing is open."""
    ex = _venue(cfg, cur)
    if cur != "simulation":
        print(f"Positions are open in {cur}: {a['positions']}. {why}\n"
              "Type CLOSE to close them now with market orders and cancel their open orders. Anything else leaves "
              "them as they are.")
        if input("Type CLOSE to close them: ").strip() != "CLOSE":
            print("Nothing was changed. You can also close them with `fuze flatten` and `fuze run`, then change "
                  "the mode.")
            return 2
    try:
        ex.flatten()
        for _ in range(10):
            a = ex.account(fresh=True)
            if not _held(a):
                break
            time.sleep(1.0)
    except Exception as e:
        print(f"Closing did not go through ({_plain(e)}). Nothing was changed; check the account: {ex.link()}")
        return 2
    if _held(a):
        print("Not everything closed" + (" (the simulated account has no price yet: run `fuze run` once first)"
                                         if cur == "simulation" else f": {a['positions']}. Check {ex.link()}")
              + ". Nothing was changed.")
        return 2
    print("Closed: your simulated positions, in the simulated account." if cur == "simulation"
          else f"Closed: nothing is open in {cur} now.")
    return 0


def switch_mode(cfg, target: str) -> int:
    """Change the mode. Terminal only, agent stopped, nothing open in the current mode, the new one ready; moving
    toward real money asks for RAISE, and mainnet also for the phrase."""
    cur = cfg["mode"]
    if target == cur:
        print(f"Already in {modes.name(cfg, cur)}.")
        return 0
    if not sys.stdin.isatty():
        print("Changing the mode needs you at a terminal; refusing because input is not a terminal. "
              "Nothing was changed.")
        return 2
    lock = _lock()
    if not lock:
        print("The agent is running on this FUZE folder. Stop it first (Ctrl+C in its terminal), then change the mode.")
        return 2
    try:
        missing = modes.blockers(cfg, target)
        if missing:
            print(f"{modes.name(cfg, target)} is not ready:")
            for m in missing:
                print("  - " + m)
            print("`fuze go-live` walks you through these, one step at a time.")
            return 2
        if target == "mainnet" and (why := _confirm_rehearsal(cfg)):
            print(f"{modes.name(cfg, target)} stays locked: {why}. Nothing was changed.")
            return 2
        try:
            a = _venue(cfg).account(fresh=True)
        except Exception as e:
            print(f"Could not read your {cur} account to check that nothing is open there ({_plain(e)}).")
            if modes.RANK[target] > modes.RANK[cur]:
                print("Nothing was changed.")
                return 2
            from fuze.venue import account_link
            print(f"Check it yourself on {account_link(cur, config.account(cfg, cur))}. If it holds no position and no "
                  "open order, type CLOSED to leave it.")
            if input("Type CLOSED to confirm: ").strip() != "CLOSED":
                print("Not changed.")
                return 1
            a = {"positions": {}, "brackets": {}}
        if _held(a) and (code := _close_first(cfg, cur, a)):
            return code
        bal = config.current_balance(cfg)
        if target != "simulation":
            try:
                ex = _venue(cfg, target)
                t = ex.account(fresh=True)
            except Exception as e:
                print(f"Could not read your {target} account ({_plain(e)}). Nothing was changed.")
                return 2
            print(f"{config.title(cfg)} {target} account {config.account(cfg, target)}: balance ${t['balance']:,.2f}. "
                  f"{ex.link()}")
            if _held(t) or t.get("others"):
                print("That account already holds positions or orders that FUZE did not open. Give FUZE an account of "
                      f"its own ({_guide(cfg)}), or close them on {config.title(cfg)} first. Nothing was changed.")
                return 2
            bal = t["balance"] or bal
            if target == "mainnet":
                cfg = _ceiling(cfg, t["balance"])
        print("Your sizing on that balance (change it later with `fuze limits`):")
        _show(cfg, bal)
        if modes.RANK[target] > modes.RANK[cur]:
            print(f"You are moving toward real money: {modes.name(cfg, cur)} -> {modes.name(cfg, target)}.")
            if target == "mainnet":
                print("The rehearsal on testnet passed on this machine. On mainnet you can lose everything you put on "
                      "this account. Keep only what you can lose there. Past results of our calls "
                      "(fuze.trade/calls) promise no profit.")
                if not cfg["max_balance_usd"]:
                    print("No balance ceiling: money you add to this account later makes the positions bigger.")
            if input("Type RAISE to confirm: ").strip() != "RAISE":
                print("Not changed.")
                return 1
            if target == "mainnet" and input(f"Type {modes.PHRASE} to trade real money: ").strip() != modes.PHRASE:
                print("Not changed.")
                return 1
        config.save({**cfg, "mode": target})
        for name in ("state.json", "pending.json"):  # notes about the old account mean nothing on the new one
            (config.home() / name).unlink(missing_ok=True)
        print(f"Mode: {modes.name(cfg, target)}. Start the agent with `fuze run`.")
        if (config.home() / "FLATTEN").exists():
            print("FLATTEN is on: the agent opens nothing until you run `fuze unflatten`.")
        return 0
    finally:
        lock.close()


def _ceiling(cfg, held: float) -> dict:
    """Before real money: the balance ceiling. Asked until one is set (an amount, or `all`), then remembered."""
    print("Everything on this account stands behind the agent's positions and can be lost, whatever your limits say. "
          "Safest is an account of its own, a new wallet or a sub-account, that holds only the money you want to "
          "trade.")
    top = cfg["max_balance_usd"]
    if top is not None:
        print(f"Your balance ceiling is ${top:,.0f}"
              + (": the agent counts that much of it. The rest is still at risk; move it out for a hard limit."
                 if held > top else "."))
        return cfg
    while True:
        text = input("How many dollars of this account may the agent count as your balance? "
                     "Type an amount, or all: ").strip().lower()
        if text == "all":
            return cfg
        try:
            return config.validate({**cfg, "max_balance_usd": _num(text)})
        except ValueError as e:
            print(f"  {e}")


def _confirm_rehearsal(cfg) -> str:
    """Ask the exchange's testnet to confirm the rehearsal record (reads only). Empty when confirmed."""
    where = config.title(cfg)
    print(f"Asking {where} testnet to confirm your rehearsal's orders (reads only, sends nothing) ...")
    try:
        client = _connect(cfg, "testnet")
    except Exception as e:
        return f"could not open {where} testnet with your testnet key to confirm the rehearsal ({_plain(e)})"
    try:
        why = modes.confirm_on_testnet(cfg, client)
    finally:
        close = getattr(client, "close", None)
        if close:
            close()
    if not why:
        print(f"Confirmed by {where} testnet: the rehearsal's orders were sent from your testnet account"
              + (" with your key." if cfg["exchange"] == "lighter" else "."))
    return why


def _connect(cfg, net: str):
    """The chosen exchange's raw client with the stored key."""
    if cfg["exchange"] == "hyperliquid":
        from fuze import hyperliquid_venue as venue
    else:
        from fuze import lighter_venue as venue
    return venue.connect(cfg, net)


# --- what the agent reports: public or private, terminal only --------------------------------------------------------

def _share_show(cfg) -> int:
    print(f"What this agent reports to {cfg['server']}, signed with a key it made on this computer:")
    for line in report.SENT:
        print("  - " + line)
    print(report.PUBLIC_ADDS)
    print(report.NEVER)
    print("There is no switch to turn reporting off. The code that sends it is open: src/fuze/report.py.")
    try:
        aid = report.agent_id(report.load_key(config.ensure_home()))
    except report.KeyProblem as e:
        print(f"Reports are not sent: {e}")
        return 1
    if cfg["public"]:
        print(f"This agent is PUBLIC, id {aid}" + (f", shown with {cfg['handle']}" if cfg["handle"] else "")
              + f". Its page: {report.PAGE}{aid}")
    else:
        print(f"This agent is private (only FUZE sees its reports), id {aid}.")
    print("Change it with `fuze share public` or `fuze share private` in a terminal. `fuze share prove` proves your "
          "GitHub handle or your Lighter account.")
    return 0


def _hello_now(cfg) -> int:
    """Send a hello at once and say what the server answered. The setting is saved either way."""
    rep = report.Reporter(cfg, start=False)
    if rep.problem:
        print(f"Not sent: {rep.problem}")
        return 1
    st, ans = rep.send_hello()
    if st != 200:
        print(f"The server did not take it now ({ans.get('error') or f'answer {st}'}). A running agent sends it with "
              "its next report.")
        return 0
    if not cfg["public"]:
        print("The server has it: private, only FUZE sees this agent's reports.")
        return 0
    print(f"The server lists this agent publicly: {report.PAGE}{rep.id}")
    h = ans.get("handle") if isinstance(ans.get("handle"), dict) else None
    if h:
        github = h.get("kind") == "github"
        print(f"Handle {h.get('url')}: " + ("verified." if h.get("verified") else
                                          "not verified yet (`fuze share prove` shows how)." if github else
                                          "shown as you typed it (an X profile cannot be checked here)."))
    return 0


def _share_prove(cfg) -> int:
    if not cfg["public"]:
        print("Proofs are for a public agent: run `fuze share public` first.")
        return 2
    rep = report.Reporter(cfg, start=False)
    if rep.problem:
        print(f"Not sent: {rep.problem}")
        return 1
    h, did = report.handle(cfg["handle"]) if cfg["handle"] else None, False
    if h and h["kind"] == "github":
        print(f"To prove that {h['url']} is yours: on https://gist.github.com, signed in as {h['name']}, create a "
              f"public gist whose description is fuze-{rep.id} (any file name, any text).")
        input("Press Enter once the gist is there: ")
        st, ans = rep.send_hello()
        ok = st == 200 and isinstance(ans.get("handle"), dict) and ans["handle"].get("verified")
        print("GitHub confirmed it: the handle is shown as verified." if ok else
              f"Not confirmed ({ans.get('error') or 'GitHub did not show that gist'}). The server asks GitHub at most "
              "4 times an hour; try again in a while.")
        did = True
    elif h:
        print(f"{h['url']} is an X profile: it cannot be checked here and is shown as you typed it.")
    if cfg["mode"] not in config.NETS or cfg["exchange"] != "lighter":
        # ponytail: only a Lighter account can be shown; Hyperliquid has no read-only token to prove one with. Add a
        # message signed by the API wallet, checked with `userRole` on the server, when someone asks for it
        if not did and not h:
            print("Nothing to prove: no handle is set (`fuze share public --handle LINK`), and only the account of an "
                  "agent that trades on Lighter (testnet or mainnet) can be shown.")
        return 0
    net = cfg["mode"]
    acct = cfg[f"{net}_account"]
    print(f"To show your Lighter {net} account {acct} with the agent, the agent asks Lighter's library for a read-only "
          "token that lasts one minute and sends it to the FUZE server once. The server uses it to ask Lighter one "
          "question, whether this agent holds a key of that account, and never stores it.")
    if input("Type YES to send it: ").strip() != "YES":
        print("Nothing was sent.")
        return 1
    try:
        client = _connect(cfg, net)
    except Exception as e:
        print(f"Could not open Lighter {net} with your key ({_plain(e)}). Nothing was sent.")
        return 2
    try:
        st, ans = rep.prove(client, net, acct)
    except Exception as e:
        st, ans = 0, {"error": _plain(e)}
    finally:
        close = getattr(client, "close", None)
        if close:
            close()
    if st == 200 and ans.get("wallet"):
        print(f"Lighter confirmed it: account {acct} is now shown with the agent.")
        return 0
    print(f"Not shown: {ans.get('error') or 'Lighter did not confirm the token'}.")
    return 1


def cmd_share(args) -> int:
    """`fuze share`: what is sent. public, private and prove only at a terminal: an AI tool must not make a user
    public (the MCP server has no tool for it)."""
    cfg = config.load()
    if not args.what:
        return _share_show(cfg)
    if not sys.stdin.isatty():
        print(f"`fuze share {args.what}` needs you at a terminal; refusing because input is not a terminal. Nothing "
              "was changed.")
        return 2
    if args.what == "prove":
        return _share_prove(cfg)
    if args.what == "private":
        cfg = config.save({**cfg, "public": False, "handle": None})
        print("Saved: this agent is private. It still reports its trades and results; only FUZE sees them, and they count in the combined figures on fuze.trade, where no single agent can be told apart.")
        return _hello_now(cfg)
    link = args.handle if args.handle is not None else _ask_link()
    cfg = config.save({**cfg, "public": True, "handle": link or None})
    print("Saved: this agent is public" + (f", shown with {cfg['handle']}" if cfg["handle"] else "") + ".")
    return _hello_now(cfg)


def cmd_mode(args) -> int:
    cfg = config.load()
    if args.target:
        return switch_mode(cfg, args.target)
    for line in _mode_lines(cfg, config.read_json(config.home() / "status.json") or {}):
        print(line)
    if cfg["mode"] != "mainnet":
        why = modes.rehearsal_problem(cfg["exchange"])
        print("Testnet rehearsal: " + ("recorded as passed on this machine with this version (`fuze mode mainnet` "
                                       f"asks {config.title(cfg)} testnet to confirm it)" if not why else why))
    print("Change with `fuze mode simulation|testnet|mainnet` in a terminal. Moving toward real money asks you to "
          f"type RAISE (and {modes.PHRASE} for mainnet); mainnet needs the testnet rehearsal first. `fuze go-live` "
          "walks you through all of it, one step at a time.")
    return 0


def cmd_exchange(args) -> int:
    """Show or change the exchange. Only in simulation with the agent stopped: nothing is ever left open on the other
    exchange, and real or test money needs that exchange's own account, key and rehearsal."""
    cfg = config.load()
    if not args.name:
        print(f"Exchange: {config.title(cfg)}. Change it in simulation with `fuze exchange {'|'.join(config.EXCHANGES)}`. "
              "The signal is the same on both; " + FEES)
        return 0
    if args.name == cfg["exchange"]:
        print(f"Already on {config.title(cfg)}.")
        return 0
    if cfg["mode"] != "simulation":
        print(f"You trade in {modes.name(cfg)}: leave it first with `fuze mode simulation` (it checks that nothing is "
              "open there), then change the exchange. Nothing was changed.")
        return 2
    lock = _lock()
    if not lock:
        print("The agent is running on this FUZE folder. Stop it first (Ctrl+C in its terminal), then change the "
              "exchange. Nothing was changed.")
        return 2
    try:
        cfg = config.save({**cfg, "exchange": args.name})
        (config.home() / "status.json").unlink(missing_ok=True)  # the other exchange's balance and positions
    finally:
        lock.close()
    print(f"Exchange: {config.title(cfg)}. Your settings stay as they are; the simulated account now uses its trading "
          f"fee and highest leverage. Test or real money there: {_guide(cfg)}, then `fuze go-live`.")
    return 0


def cmd_rehearse(args) -> int:
    cfg = config.load()
    if not sys.stdin.isatty():
        print("The rehearsal needs you at a terminal; refusing because input is not a terminal.")
        return 2
    missing = [m for m in modes.blockers(cfg, "testnet")]
    if missing:
        print("Testnet is not ready:")
        for m in missing:
            print("  - " + m)
        return 2
    lock = _lock()
    if not lock:
        print("The agent is running on this FUZE folder. Stop it first, then rehearse.")
        return 2
    try:
        try:
            ex = _venue(cfg, "testnet")
            a = ex.account(fresh=True)
        except Exception as e:
            print(f"Could not read your testnet account ({_plain(e)}).")
            return 2
        print(f"Rehearsal on {config.title(cfg)} testnet account {config.account(cfg, 'testnet')} (balance ${a['balance']:,.2f}), "
              f"{ex.link()}:\n  open a small Bitcoin position, place the emergency stop for one half and a take profit "
              "and stop loss for the other, cancel them, close it. Each step is confirmed by reading the account. "
              "Test money only.")
        if input("Type yes to send these test orders: ").strip().lower() != "yes":
            print("Nothing was sent.")
            return 1
        rec = modes.rehearse(ex)
        config.ensure_home()
        config.write_json(modes.rehearsal_file(cfg["exchange"]), rec)
        print("Rehearsal " + ("PASSED: mainnet can be chosen on this machine with this version (`fuze mode mainnet`)."
                              if rec["ok"] else f"FAILED: mainnet stays locked. See {_guide(cfg)}."))
        return 0 if rec["ok"] else 1
    finally:
        lock.close()


APP = {"testnet": "https://testnet.app.lighter.xyz", "mainnet": "https://app.lighter.xyz"}
HYPERLIQUID_APP = {"testnet": "https://app.hyperliquid-testnet.xyz", "mainnet": "https://app.hyperliquid.xyz"}


def _live_account(cfg, net: str):
    """One step of `fuze go-live`: the exchange's account and API key for `net`, asked only when missing, then read
    back. Returns (config, balance), or (config, None) when the exchange does not accept them."""
    where, missing = config.title(cfg), config.account(cfg, net) is None or keys.state(net, cfg["exchange"]) != "set"
    if missing and cfg["exchange"] == "hyperliquid":
        app = HYPERLIQUID_APP[net]
        print(f"  1. Open {app} and connect a wallet only you control"
              + (f", a wallet app and not an email login. Test money: {app}/drip gives 1,000 test USDC, only to an "
                 "address that made a deposit on Hyperliquid's mainnet before." if net == "testnet" else
                 ". Best is a new wallet used for nothing else, holding only the amount you want to trade and can "
                 "afford to lose completely: an API wallet cannot be restricted to some markets."))
        print(f"  2. Open {app}/API with that wallet connected: type a name (fuze), press Generate, then Authorize API "
              "Wallet. The window shows the API wallet's private key once: copy it. Set the days valid to the most "
              "(180), then authorize. Your wallet signs it.")
        print("  3. Type your wallet's address and the API wallet's private key here. The key is hidden as you type, "
              "stored on this computer only, and never shown again. It can trade for your account and cannot withdraw. "
              "Never type your wallet's own key or recovery phrase anywhere.")
        cfg = _keys_prompt(cfg, net)
    elif missing:
        print(f"  1. Open {APP[net]} and connect a wallet only you control."
              + (" Open the account panel (your address, top right) and press Request Funds: the account is created "
                 "with test money." if net == "testnet" else
                 " Best is a wallet used for nothing else, funded with only the amount you want to trade. Or, on the "
                 "wallet you have, make a sub-account for FUZE (Sub-accounts, New Sub-Account) and transfer into it "
                 "only that amount. Either way, only money you can afford to lose completely."))
        print(f"  2. Open {APP[net]}/apikeys with that account selected, press Generate API key, choose index 4, "
              "leave Maker only off" + ("" if net == "testnet" else ", and restrict the key to the markets "
                                        "you follow: the six coins (BTC, ETH, HYPE, LIT, SOL, ZEC), and the other markets "
                                        "of each type you follow") + ". Your wallet signs it.")
        print("  3. The page shows the private key once, and your account index. Type both here. The key is hidden "
              "as you type, stored on this computer only, and never shown again. Never type your wallet's own key "
              "or recovery phrase anywhere.")
        cfg = _keys_prompt(cfg, net)
    try:
        ex = _venue(cfg, net)
        a = ex.account(fresh=True)
    except Exception as e:
        print(f"{where} {net} does not accept this account and key together ({_plain(e)}). "
              f"Run `fuze keys {net}` to type them again, then `fuze go-live`.")
        return cfg, None
    print(f"{where} {net} account {config.account(cfg, net)}: balance ${a['balance']:,.2f}. {ex.link()}")
    return cfg, a["balance"]


def cmd_go_live(args) -> int:
    """The guided way from simulation to real money. It only runs the same steps as `fuze keys`, `fuze rehearse` and
    `fuze mode`, in order, and skips what is already done: stop at any question and run it again to carry on."""
    cfg = config.load()
    if not sys.stdin.isatty():
        print("`fuze go-live` asks you questions and takes your keys at a terminal; refusing because input is not a "
              "terminal. Nothing was changed.")
        return 2
    if cfg["mode"] == "mainnet":
        print(f"You already trade real money ({config.title(cfg)} mainnet). `fuze status` shows what the agent holds; "
              "`fuze mode simulation` goes back to the simulated account.")
        return 0
    if _agent_running():
        print("The agent is running on this FUZE folder. Stop it first (Ctrl+C in its terminal), then run "
              "`fuze go-live` again.")
        return 2
    where = config.title(cfg)
    if not modes.sdk_installed(cfg["exchange"]):
        print(f"Trading on {where} needs one more part, {where}'s own signing library: "
              + config.pip_hint("mcp," + cfg["exchange"]) + "\nThen run `fuze go-live` again.")
        return 2
    print("Real money, in four steps. Steps you have done are skipped; you can stop at any question and run "
          "`fuze go-live` again.\n"
          "The signal is the same in every mode, and your keys and the rehearsal are remembered: once this is done, "
          "`fuze mode simulation` and `fuze mode mainnet` move you back and forth.\n")
    print(report.DISCLOSURE + f" This agent is {'public' if cfg['public'] else 'private'}.\n")
    print(f"Step 1 of 4: an account on {where}'s test exchange (test money). Another exchange: `fuze exchange`.")
    cfg, bal = _live_account(cfg, "testnet")
    if bal is None:
        return 2
    print("\nStep 2 of 4: the rehearsal. The agent sends its whole set of orders once on the test exchange and "
          "checks each on the account.")
    if modes.rehearsal_problem(cfg["exchange"]):
        held = _venue(cfg, "testnet").account(fresh=True)
        if _held(held) and (code := _close_first(cfg, "testnet", held, "The rehearsal needs an empty account.")):
            return code
        if code := cmd_rehearse(args):
            print("Real money stays locked until the rehearsal passes. Run `fuze go-live` again to retry.")
            return code
    else:
        print("Passed on this computer with this version.")
    cfg = config.load()
    if cfg["mode"] == "simulation":
        print("\nYou can follow on the test exchange for a while first and watch every order there (recommended), "
              "or carry on to real money now.")
        if input("Type testnet to follow with test money first, or mainnet to carry on: ").strip().lower() != "mainnet":
            code = switch_mode(cfg, "testnet")
            if not code:
                print("When you have watched it work, `fuze go-live` carries on with real money.")
            return code
    print(f"\nStep 3 of 4: your {where} account for real money.\n"
          "You can lose everything on the account the agent trades. Give it an account of its own, a new wallet or "
          "a sub-account, that holds only the money you want to trade and can afford to lose completely.")
    cfg, bal = _live_account(cfg, "mainnet")
    if bal is None:
        return 2
    print("\nStep 4 of 4: the switch. Your sizing is shown on that balance; you confirm by typing RAISE and "
          f"{modes.PHRASE}.")
    return switch_mode(cfg, "mainnet")


FEES = ("Lighter takes no trading fee from a standard account; Hyperliquid takes about 0.045% of each order's value on the six "
        "coins, 0.09% to open and close, at its base rate. On other markets its fee differs: the agent says so when opening and "
        "closing one costs more than 0.1%.")


def _ask_exchange(default: str) -> str:
    print("The signal is the same on every exchange. " + FEES)
    while True:
        text = input(f"Where do you want to trade: lighter or hyperliquid? [{default}]: ").strip().lower()
        name = text or default
        if name in config.EXCHANGES:
            return name
        print("  answer lighter or hyperliquid")


def _ask_mode(default: str) -> str:
    while True:
        text = input(f"With which money: simulation (no money), testnet (test money) or mainnet (real "
                     f"money)? [{default}]: ").strip().lower()
        if not text:
            return default
        if text in config.MODES:
            return text
        print("  answer simulation, testnet or mainnet")


def _interview(cfg) -> dict:
    """One short question per sizing setting, on a terminal. Enter keeps the value in [brackets]."""
    print("Scalper or slow, and how big should your positions be? Press Enter to keep the value in [brackets].")

    def ask(question, shown, field):
        nonlocal cfg
        while True:
            text = input(f"{question} [{shown}]: ").strip()
            if not text:
                return
            try:
                cfg = config.validate({**cfg, **field(text)})
                return
            except ValueError as e:
                print(f"  {e}")

    ask("Scalper or slow? Horizon 1 or 10. 1, the scalper: the agent follows our short-term calls, each held under its "
        "take profit and stop loss from your own average entry; it adds by your add rule when the call is made again, "
        "turns when the call turns and closes when it ends. 10, slow: the agent follows our slow calls instead, the "
        "side our slow trend rule holds for days to weeks, on the six coins only: one entry each, sized on the call's trailing "
        "stop, under the emergency stop alone, closed when the call ends.", f"{cfg['horizon']}",
        lambda t: {"horizon": _whole(t, "horizon")})
    ask("Risk per trade: how much of your balance may one entry lose if its stop loss fills, in percent (0.1 to 10, "
        "standard 2)? The signal carries no size: the agent sizes each entry from this and the call's stop loss. A "
        "call at confidence 0.51, the standard lowest confidence, risks 0.6 times this, one at 0.52 1.2 times, one at "
        "0.60 or more twice, one at 0.50 a quarter.",
        f"{cfg['risk_per_trade']:g}",
        lambda t: {"risk_per_trade": _num(t)})
    ask("Adds per call: when our algorithm makes a call again, the agent adds one entry to its position, up to this "
        "many (0 to 10, standard 3, so at most 4 entries; 0 never adds; horizon 1 only), by your add rule: standard "
        "only at a loss from its own average entry (change with --add-at-loss and --add-from-bps)", f"{cfg['max_adds']}",
        lambda t: {"max_adds": _whole(t, "max_adds")})
    cap = cfg["max_position_usd"]
    ask("Largest position on one market, in dollars, or none", "none" if cap is None else f"{cap:g}",
        lambda t: {"max_position_usd": _cap(t)})
    ask("Most you hold across all markets, as a multiple of your balance (0.1 to 25)", f"{cfg['max_x']:g}",
        lambda t: {"max_x": _num(t)})
    ask("Daily loss stop, in percent of the balance (1 to 50)", f"{cfg['daily_loss_frac'] * 100:g}",
        lambda t: {"daily_loss_frac": _loss(_num(t))})
    ask(f"Which markets should the agent follow? Type all for the six coins, the standard: {', '.join(COINS)}. Or name only "
        "the ones you want, such as BTC,ETH. Our signal also carries other markets, and you follow those by type: "
        f"{TYPES_SAY}. A type means every market of it that our signal carries, also one it starts to carry later, and all of "
        f"these markets together are held at no more than {NEW_ALL:g} times your balance. For the six coins with gold, silver, "
        "oil and the Nasdaq 100, type all,commodity,index", ",".join(cfg["coins"]),
        lambda t: {"coins": _coins(t)})
    ask("Lowest activity at which the agent opens? 0 to 100, standard 0 (any hour). A market's activity score says how "
        "busy it is now against its own last six days: 0 is its quietest hour, 100 its busiest. 30 keeps the "
        "agent from opening in the quietest hours.", f"{cfg['activity_min']}",
        lambda t: {"activity_min": _whole(t, "activity")})
    ask("Highest activity at which the agent opens? 0 to 100, standard 100 (any hour)", f"{cfg['activity_max']}",
        lambda t: {"activity_max": _whole(t, "activity")})
    ask("Lowest confidence at which the agent opens a call? 0.50 to 1, standard 0.51 (about five calls a day on the six coins); 0.50 "
        "opens every call. A call's confidence is the chance that it wins, as our model measured it when the call "
        "opened. Few calls are over 0.56 and almost none reach 0.60; in our test on the history of coins, calls at 0.53 or more did "
        "not win more often than those at 0.52.", fmt("confidence_min", cfg["confidence_min"]),
        lambda t: {"confidence_min": _num(t)})
    return cfg


def _ask_link() -> str | None:
    """The handle shown with a public agent: an X or GitHub profile link, asked until it is one or Enter is pressed."""
    while True:
        text = input("Your X or GitHub profile link, shown with the agent (Enter for none): ").strip()
        if not text or report.handle(text):
            return text or None
        print("  That is not an X or GitHub profile link. It looks like https://x.com/name or https://github.com/name.")


def _ask_sharing(cfg) -> dict:
    """The disclosure, then public or private (private unless the user types yes)."""
    print(report.DISCLOSURE)
    while True:
        text = input("Show this agent publicly in the FUZE Fellowship? (yes/no) [no]: ").strip().lower()
        if text in ("", "n", "no"):
            return {**cfg, "public": False, "handle": None}
        if text in ("y", "yes"):
            return config.validate({**cfg, "public": True, "handle": _ask_link()})
        print("  answer yes or no")


def cmd_init(args) -> int:
    path = config.ensure_home() / "config.json"
    asked = _asked(args)
    if path.exists() and not args.force:
        print(f"{path} already exists; leaving it as it is. See or change your sizing with `fuze limits`, "
              "the mode with `fuze mode`, or start over with `fuze init --force`.")
        return 1 if asked or args.mode or args.exchange else 0
    was = config.DEFAULTS["exchange"]
    if path.exists():
        try:
            live, was = (config.load()[k] for k in ("mode", "exchange"))
        except (ValueError, OSError):
            live = "simulation"
        if live != "simulation":
            print(f"Your settings trade in {live}. Leave it first with `fuze mode simulation` (it checks that nothing "
                  "is open there), then `fuze init --force`.")
            return 2
    ask = sys.stdin.isatty() and not args.yes
    asked["exchange"] = args.exchange or (_ask_exchange(was) if ask else was)  # the first question; --force keeps it
    if path.exists() and asked["exchange"] != was:  # as `fuze exchange`: never under a running agent
        if not (lock := _lock()):
            print("The agent is running on this FUZE folder. Stop it first (Ctrl+C in its terminal), then change the "
                  "exchange. Nothing was changed.")
            return 2
        lock.close()
    new = config.validate({**config.DEFAULTS, **asked})  # a new config is saved in simulation; see the mode below
    target = args.mode or (_ask_mode("simulation") if ask else "simulation")
    if ask:
        new = _ask_sharing(_interview(new))
    print(f"Your sizing, shown on a ${new['dry_balance']:,.0f} balance:")
    _show(new, new["dry_balance"])
    up = []
    if path.exists():  # --force: replacing your config may not raise risk without you typing RAISE
        try:
            cur = config.load()
        except (ValueError, OSError):
            cur = config.validate({})
        up = raised(cur, new, config.current_balance(cur))
    if up:
        if code := _confirm_raise(cur, new, up, new["dry_balance"], args.confirm):
            return code
    elif ask and input("Save this? [Y/n] ").strip().lower() not in ("", "y", "yes"):
        print("Not saved.")
        return 1
    try:  # the account settings of both exchanges survive a --force, and so does public or private when it was not asked
        keep = config.load() if path.exists() else {}
    except (ValueError, OSError):
        keep = {}
    new = config.save({**new, **{k: v for k, v in keep.items()
                                 if k.startswith(config.NETS) or (not ask and k in ("public", "handle"))}})
    if new["exchange"] != was:
        (config.home() / "status.json").unlink(missing_ok=True)  # as `fuze exchange`
    print(f"Wrote {path} (simulation: simulated account, no real money; exchange: {config.title(new)}). Change the "
          "sizing later with `fuze limits`, the mode with `fuze mode`, the exchange with `fuze exchange`.")
    if not ask:
        print(report.DISCLOSURE + f" This agent is {'public' if new['public'] else 'private'}.")
    if target != "simulation":
        if not sys.stdin.isatty():
            print(f"Changing the mode to {target} needs you at a terminal: run "
                  f"`fuze {'go-live' if target == 'mainnet' else 'mode testnet'}` there.")
            return 2
        if target == "mainnet":  # real money: the same steps in the same order as `fuze go-live`
            return cmd_go_live(args)
        if config.account(new, target) is None or keys.state(target, new["exchange"]) != "set":
            print(f"{config.title(new)} {target} needs your account and an API key ({_guide(new)}).")
            new = _keys_prompt(new, target)
        return switch_mode(new, target)
    print("Next: `fuze run` in its own terminal, then `fuze status`.")
    return 0


# tools whose settings take the same {"mcpServers": ...} JSON as Cursor: name -> the tool and where it keeps that JSON
SAME_JSON = {
    "gemini": "Gemini CLI: ~/.gemini/settings.json",
    "antigravity": "Antigravity (IDE and CLI): ~/.gemini/config/mcp_config.json",
    "devin": "Devin Desktop (formerly Windsurf) and Devin CLI: ~/.config/devin/mcp_config.json",
    "cline": "Cline: its MCP Servers panel, Configure, Configure MCP Servers (cline_mcp_settings.json)",
    "claude-desktop": "Claude Desktop: Settings, Developer, Edit Config (claude_desktop_config.json); then quit the app "
                      "and open it again",
    "jetbrains": "JetBrains AI Assistant: Settings | Tools | AI Assistant | Model Context Protocol (MCP). "
                 "Junie: ~/.junie/mcp/mcp.json",
    "kiro": "Kiro: ~/.kiro/settings/mcp.json",
}
TOOLS = ("claude-code", "codex", "copilot", "vscode", "cursor", "opencode", "zed", *SAME_JSON)


def fuze_command() -> list:
    """The command that starts this very fuze, as an absolute path: AI tools start MCP servers without your PATH."""
    argv0 = Path(sys.argv[0])
    if argv0.name in ("fuze", "fuze.exe"):
        found = argv0 if argv0.is_absolute() or os.sep in str(argv0) else None
        import shutil
        path = found or shutil.which(str(argv0))
        if path:
            return [os.path.abspath(path)]
    return [sys.executable, "-m", "fuze"]


def mcp_config(tool: str | None = None) -> str:
    """Ready-to-paste MCP settings: the absolute command and FUZE_HOME, which AI tools do not inherit."""
    cmd, home = fuze_command(), str(config.home().resolve())
    args, env = cmd[1:] + ["mcp"], {"FUZE_HOME": home}
    server = {"type": "stdio", "command": cmd[0], "args": args, "env": env}
    shell = " ".join(shlex.quote(x) for x in cmd + ["mcp"])
    q = shlex.quote(f"FUZE_HOME={home}")
    toml = "\n".join(["[mcp_servers.fuze]", f"command = {json.dumps(cmd[0])}", f"args = {json.dumps(args)}",
                      f"env = {{ FUZE_HOME = {json.dumps(home)} }}"])
    same = json.dumps({"mcpServers": {"fuze": server}}, indent=2)
    parts = {
        "claude-code": ("Claude Code: run this once (or put the JSON in a project's .mcp.json)",
                        f"claude mcp add fuze --scope user -e {q} -- {shell}\n\n"
                        + json.dumps({"mcpServers": {"fuze": server}}, indent=2)),
        "codex": ("Codex: run this once, or add the TOML to ~/.codex/config.toml",
                  f"codex mcp add fuze --env {q} -- {shell}\n\n{toml}"),
        "copilot": ("GitHub Copilot CLI, and Copilot in VS Code: ~/.copilot/mcp-config.json, or a workspace .mcp.json",
                    json.dumps({"mcpServers": {"fuze": {**server, "tools": ["*"]}}}, indent=2)),
        "vscode": ("VS Code with Copilot, the editor's own format: run this once, or put the second JSON in "
                   ".vscode/mcp.json in your workspace",
                   "code --add-mcp " + shlex.quote(json.dumps({"name": "fuze", **server})) + "\n\n"
                   + json.dumps({"servers": {"fuze": server}}, indent=2)),
        "cursor": ("Cursor: ~/.cursor/mcp.json (every project) or .cursor/mcp.json (one project)", same),
        "opencode": ("OpenCode: run this once (without --global: this project only)",
                     f"opencode mcp add --global --env {q} fuze -- {shell}"),
        "zed": ("Zed: in its settings file (command `zed: open settings file`)",
                json.dumps({"context_servers": {"fuze": {"command": cmd[0], "args": args, "env": env}}}, indent=2)),
        **{name: (where, same) for name, where in SAME_JSON.items()},
    }
    out = [f"# FUZE MCP server settings. Command: {shell}", f"# FUZE folder (FUZE_HOME): {home}"]
    if (why := config.no_agent_here()):
        out.append("# WARNING: " + why)
    out.append("# The server can only read and reduce risk. After adding it, restart the tool and ask for the FUZE "
               "status: it must show your mode and balance.")
    out.append("# In a settings file that already has content, add the \"fuze\" entry next to the others; do not "
               "replace the file.")
    for name in ([tool] if tool else [t for t in TOOLS if t not in SAME_JSON]):
        title, text = parts[name]
        out += ["", f"## {title}", text]
    if not tool:  # the same JSON as Cursor's, printed once: `--tool NAME` prints one of them on its own
        out += ["", "## The same JSON as Cursor's goes into (`fuze mcp-config --tool NAME` prints one):"]
        out += [f"- {name}: {where}" for name, where in SAME_JSON.items()]
    return "\n".join(out)


def cmd_mcp_config(args) -> int:
    print(mcp_config(args.tool))
    return 0


def _sizing_args(p) -> None:
    p.add_argument("--risk-per-trade", dest="risk_per_trade", type=float,
                   help="0.1 to 10 (standard 2), in percent: what one entry loses if its stop loss fills, times "
                        "a factor by the call's confidence (0.25 at 0.50, 1.2 at 0.52, 2 at 0.60 or more); the agent sizes each "
                        "entry from it")
    p.add_argument("--max-adds", dest="max_adds", type=int,
                   help="0 to 10 (standard 3, so at most 4 entries): when our algorithm makes a call again, the agent adds one entry to its "
                        "position, by the add rule below, up to this many (horizon 1 only); 0 never adds")
    p.add_argument("--add-at-loss", dest="add_at_loss", metavar="on|off",
                   help="on (standard) or off: an add may go into a position at a loss")
    p.add_argument("--add-from-bps", dest="add_from_bps", type=float,
                   help="0 to 1000 (standard 1000: never in profit): an add goes into a position in profit only once "
                        "it is this many bps (hundredths of a percent) from its own average entry; nothing is added in "
                        "between; 1000 never adds in profit")
    p.add_argument("--add-by-confidence", dest="add_by_confidence", metavar="on|off",
                   help="on or off (standard): in place of the two above, an add goes in when the repeat itself was "
                        "measured at 0.50 or more, at a loss or less than 100 bps in profit, sized by the repeat's own "
                        "confidence")
    p.add_argument("--trail", metavar="on|off",
                   help="on (standard) or off: the moving stop. Once a position is 50 bps in profit from its own "
                        "average entry its stop loss keeps 25 bps, at 80 it keeps 50, then 30 more every 30 bps; "
                        "not on a call opened in a busy, fast market (its activity and speed both 50 or more)")
    p.add_argument("--max-position-usd", dest="max_position_usd",
                   help='largest position on one market in dollars, or "off"')
    p.add_argument("--max-x", dest="max_x", type=float, help="most you hold across all markets, times your balance")
    p.add_argument("--max-balance-usd", dest="max_balance_usd",
                   help='balance ceiling: the most of the account the agent counts as your balance, or "off"')
    p.add_argument("--daily-loss", dest="daily_loss", type=float, help="daily loss stop in percent, 1 to 50")
    which = p.add_mutually_exclusive_group()  # one setting, two names: giving both is an error
    which.add_argument("--markets", dest="coins", metavar="LIST",
                       help=f'the markets to follow: coins among {", ".join(COINS)} ("BTC,ETH", or "all" for the six, the '
                            f'standard), and other markets by type: {TYPES_SAY}. "all,commodity,index" follows the six coins, '
                            'gold, silver, oil and the Nasdaq 100. A type includes every market of it the signal carries '
                            f'later; all of them together hold at most {NEW_ALL:g} times your balance')
    which.add_argument("--coins", dest="coins", metavar="LIST", help="the same as --markets, its earlier name")
    p.add_argument("--activity-min", dest="activity_min", type=int,
                   help="0 to 100 (standard 0): the agent opens a call only when its market's activity score was at "
                        "or above this when we opened it; 0 is the market's quietest hour of its last six days, 100 its "
                        "busiest (horizon 1 only)")
    p.add_argument("--activity-max", dest="activity_max", type=int,
                   help="0 to 100 (standard 100): ... and at or under this")
    p.add_argument("--confidence-min", dest="confidence_min", type=float,
                   help="0.50 to 1, at most two decimals (standard 0.51; 0.50: every call): the agent opens a call "
                        "only when "
                        "its confidence, the chance that it wins as our model measured it when it opened, is this or "
                        "more; few calls are over 0.56 (horizon 1 only)")
    p.add_argument("--horizon", type=int,
                   help="1 or 10 (standard 1): 1 is the scalper, following our short-term calls (each held under its "
                        "own take profit and stop loss from your average entry, added to by your add rule, turned and "
                        "closed with the call); 10 is slow, following our slow calls instead (on the six coins only: one entry each, sized on "
                        "the call's trailing stop, under the emergency stop alone, closed when the call ends). From "
                        "the signal's next revision, what is held on the calls it no longer follows is closed")
    p.add_argument("--scalp-wait", dest="scalp_wait", type=float,
                   help="0 to 10 (standard 0), in percent: open a call only once the price has moved this far "
                        "against it from the call's price (a short after a bounce up); 0 opens at once (horizon 1 "
                        "only)")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="fuze", description="Follow the FUZE signal on onchain markets (six coins, "
                                                         "and others such as gold, oil and the Nasdaq 100), on Lighter or "
                                                         "Hyperliquid: simulation, testnet or mainnet.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    init = sub.add_parser("init", help=f"create {config.home()} and set how big your positions are")
    _sizing_args(init)
    init.add_argument("--exchange", choices=config.EXCHANGES, help="where to trade (default lighter); the signal is the "
                                                                   "same on both")
    init.add_argument("--yes", action="store_true", help="ask no questions; use the flags and the safe defaults")
    init.add_argument("--confirm", metavar="RAISE", help="with --force: confirm a raise without a terminal: --confirm RAISE")
    init.add_argument("--force", action="store_true", help="replace an existing config.json")
    init.add_argument("--mode", choices=config.MODES, help="with which money (default simulation); testnet and "
                                                           "mainnet ask you to confirm at a terminal, and mainnet "
                                                           "leads through the steps of `fuze go-live`")
    run = sub.add_parser("run", help="run the agent in the mode set with `fuze mode`")
    run.add_argument("--mode", choices=config.MODES, help="refuse to start unless this is the mode in your settings")
    mode = sub.add_parser("mode", help="show or change the mode: simulation, testnet, mainnet (terminal only)")
    mode.add_argument("target", nargs="?", choices=config.MODES)
    xp = sub.add_parser("exchange", help="show or change where the agent trades: lighter or hyperliquid (in simulation)")
    xp.add_argument("name", nargs="?", choices=config.EXCHANGES)
    kp = sub.add_parser("keys", help="set the exchange account and API key for testnet or mainnet (typed, hidden)")
    kp.add_argument("net", nargs="?", choices=config.NETS)
    kp.add_argument("--account", help="your Lighter account index, or your Hyperliquid account's address (public)")
    kp.add_argument("--key-index", dest="key_index", type=int, help="the API key's index, 4 to 254 (Lighter only)")
    kp.add_argument("--delete", action="store_true", help="delete the stored key from this machine")
    sub.add_parser("rehearse", help="the testnet rehearsal that unlocks mainnet on this machine (test orders)")
    sub.add_parser("go-live", help="from simulation to real money, one guided step at a time (terminal only): test "
                                   "account and key, rehearsal, real account and key, the switch")
    sub.add_parser("status", help="what the agent holds and why")
    for name, text in (("pause", "hold, no new orders"), ("resume", "undo pause (terminal only, type RESUME)"),
                       ("flatten", "close everything and stay out"),
                       ("unflatten", "undo flatten (terminal only, type UNFLATTEN)")):
        sub.add_parser(name, help=text)
    lim = sub.add_parser("limits", help="show or change your sizing and limits (raising asks you to type RAISE)")
    _sizing_args(lim)
    lim.add_argument("--confirm", metavar="RAISE", help="confirm a raise without a terminal: --confirm RAISE")
    lim.add_argument("--stale-flat-min", dest="stale_flat_min", help='minutes, or "off"')
    sub.add_parser("check", help="check the local setup")
    sh = sub.add_parser("share", help="what the agent reports to the FUZE server; public or private (terminal only)")
    sh.add_argument("what", nargs="?", choices=("public", "private", "prove"),
                    help="public: listed in the FUZE Fellowship; private: only FUZE sees the reports; prove: your "
                         "GitHub handle or Lighter account")
    sh.add_argument("--handle", help="with public: your X or GitHub profile link")
    from fuze.ui import PORT
    ui = sub.add_parser("ui", help=f"a read-only page about the agent, on this computer only (http://127.0.0.1:{PORT})")
    ui.add_argument("--port", type=int, default=PORT, help=f"port on 127.0.0.1 (default {PORT})")
    ui.add_argument("--open", action="store_true", help="open it in your browser")
    sub.add_parser("mcp", help="start the MCP server (for AI coding tools)")
    mc = sub.add_parser("mcp-config", help="print the MCP settings for Claude Code, Codex, Copilot / VS Code, Cursor and other AI tools, "
                                           "with this fuze's full path and this FUZE folder")
    mc.add_argument("--tool", choices=TOOLS, help="print only this tool's settings")
    args = p.parse_args(argv)
    try:
        if args.cmd == "mcp":
            try:
                from fuze.mcp_server import main as mcp_main
            except ImportError:
                sys.exit("The MCP server needs one extra package: " + config.pip_hint("mcp"))
            mcp_main()
            return 0
        if args.cmd in ("pause", "flatten"):
            if (why := config.no_agent_here()):
                print("Note: " + why)
            print(_flag(args.cmd.upper(), True))
            return 0
        if args.cmd in ("resume", "unflatten"):
            return _undo_flag({"resume": "PAUSE", "unflatten": "FLATTEN"}[args.cmd])
        return {"init": cmd_init, "run": cmd_run, "status": cmd_status, "check": cmd_check,
                "limits": cmd_limits, "mode": cmd_mode, "keys": cmd_keys, "exchange": cmd_exchange, "rehearse": cmd_rehearse, "go-live": cmd_go_live,
                "ui": cmd_ui, "mcp-config": cmd_mcp_config, "share": cmd_share}[args.cmd](args)
    except ValueError as e:
        print(f"Error: {e}")
        return 2
    except EOFError:  # Ctrl+D at a question
        print("\nNothing was changed.")
        return 1
