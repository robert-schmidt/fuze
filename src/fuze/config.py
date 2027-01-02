"""Local settings in ~/.fuze (or $FUZE_HOME). Nothing in config.json is secret: the API key is kept apart (keys.py)."""

from __future__ import annotations

import json
import math
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

REPO = "https://github.com/robert-schmidt/fuze"  # the only place FUZE is installed from
EXCHANGES = {"lighter": "Lighter", "hyperliquid": "Hyperliquid"}  # the setting `exchange` -> its name in words
ADD_NEVER = 1000.0  # add_from_bps at its most: the agent never adds to a position in profit
DEFAULTS = {
    "server": "https://fuze.trade",
    # Where the agent trades: in testnet and mainnet the exchange its orders go to, in simulation the one whose fee and
    # highest leverage the simulated account uses. The signal is the same for both. Changed only in simulation
    # (`fuze exchange`), so nothing is ever left open on the other one.
    "exchange": "lighter",
    "mode": "simulation",  # "simulation" (no money), "testnet" (test money), "mainnet" (real money)
    "dry_balance": 1000.0,
    # How big a trade is (follow.entry_units, owner 2026-12-06): the share of the counted balance, in percent, that one
    # entry loses if its stop loss fills (on a slow call: if the call ends its trailing stop's distance away), times a
    # factor by the call's confidence (sizing.conf_factor: 0.25 at 0.50, 1.2 at 0.52, 2 at 0.60 and more). The signal
    # carries no size: each agent sizes its own trades from this. 2 since 0.22.0 (owner 2026-12-29), 1 before; a saved config.json keeps its own (OLD_RISK, load).
    "risk_per_trade": 2.0,
    # When our algorithm makes a call again (its repeats rise), the agent adds one entry to the position it holds on it,
    # up to this many adds (horizon 1 only): when that position is at a loss (add_at_loss) or at least add_from_bps in
    # profit from its own average entry; in between it adds nothing (follow.add_problem). Our account's rules.
    "max_adds": 3,   # owner 2026-12-11 ("same rules as ours"): 3 adds, so at most 4 entries, as our account
    "add_at_loss": True,
    # In place of those two (owner 2027-01-01): an add goes in when the repeat itself was measured at 0.50 or more,
    # at a loss or up to 100 bps in profit, sized by the repeat's own confidence. Our account's rule; off for everyone
    # else until they turn it on (on history better than adding at any loss, about even with never adding).
    "add_by_confidence": False,
    "add_from_bps": 1000.0,  # ADD_NEVER: never in profit (owner 2026-12-13, after a 4-year replay of 50,198 calls: adds
    # in profit lost, adds at a loss were about even; "loss adds only" passed its pre-registered test; 50 before 0.15.0)
    # The moving stop (follow.own_levels): once a position held at horizon 1 is 50 bps in profit from its own average
    # entry its stop loss keeps 25 bps of profit, at 80 it keeps 50, then 30 more every 30 bps; it never moves back.
    # Not on a call opened in a busy, fast market (follow.fast, 0.18.0).
    "trail": True,
    "max_position_usd": None,
    "max_x": 3.0,
    "max_balance_usd": None,  # the most of the account's balance the agent counts; None: all of it
    "daily_loss_frac": 0.1,
    "stale_flat_min": None,
    # The markets followed (`fuze limits --markets`; the name `coins` is older than the other markets and stays, as saved
    # files carry it): the coins, in COINS order; any other: held at 0
    "coins": ["BTC", "ETH", "HYPE", "LIT", "SOL", "ZEC"],
    # ... and a type in that list (protocol.TYPES, such as "commodity") follows every market of that type the signal
    # describes, also one it starts to describe later
    # When the agent opens: a coin's activity score (0 to 100: how busy its market is now against its own last six
    # days) must be from activity_min to activity_max. Outside it nothing is opened or enlarged on that coin; what is
    # held is kept and still closes with the signal. 0 and 100: at any activity (follow.outside).
    "activity_min": 0,
    "activity_max": 100,
    # The lowest confidence at which the agent opens a short-term call: since 31 December 2026 a call carries the chance
    # that it wins, as our model measured it when it opened. Our algorithm makes every call it finds (0.50 to 1)
    # and the agent takes those at this or more: 0.51 is about five a day, 0.50 every call. For a new setup (0.52 before 0.28.0): a saved
    # config that names none keeps opening every call (EVERY_CALL, in load). What is held is kept and added to whatever
    # it carries; our slow calls are not measured and always pass.
    "confidence_min": 0.51,
    # A short-term trade is opened only once the price has moved this many percent against it from the signal's entry
    # (a short waits for a bounce up, a long for a dip): a better price, fewer trades (follow.wait_check). 0: at once.
    "scalp_wait": 0.0,
    # Scalper or slow (follow.decide): 1 follows our short-term calls, each held at its distances from the agent's own
    # average entry, added to by the add rule and closed when the call ends. 10 follows our slow calls instead (the
    # side our slow trend rule holds on a coin, for days to weeks): one entry sized on the call's trailing stop
    # distance, under the emergency stop alone, closed when the call ends. 2 to 9, the in-between of agents before
    # 0.16.0, count as 10 (horizon()).
    "horizon": 1,
    "testnet_account": None,  # Lighter account index (public: it is in the explorer's address); set with `fuze keys`
    "testnet_key_index": 4,  # the API key's index on that account; Lighter keeps 0 to 3 for its own apps
    "mainnet_account": None,
    "mainnet_key_index": 4,
    "testnet_address": None,  # Hyperliquid: the address of the account (or sub-account) traded, public; the key stored
    "mainnet_address": None,  # for it is an API wallet's, which has another address (keys.py)
    "public": False,  # the agent reports either way (report.py); public: listed in the FUZE Fellowship on the site
    "handle": None,  # shown with a public agent: an X or GitHub profile link (report.handle), stored as rebuilt there
}
RANGES = {"risk_per_trade": (0.1, 10.0), "max_position_usd": (10.0, 1e6),
          "max_balance_usd": (10.0, 1e9),
          "max_x": (0.1, 25.0), "daily_loss_frac": (0.01, 0.5), "dry_balance": (10.0, 1e9),
          "stale_flat_min": (1.0, 10080.0), "scalp_wait": (0.0, 10.0), "add_from_bps": (0.0, 1000.0),
          "confidence_min": (0.5, 1.0)}
MAX_ADDS = 10
RETIRED = ("size_mode", "percent", "fixed_usd", "risk_allowed")  # agent 0.10.x and before (validate() migrates them)
# Every setting that sizes or bounds what the agent holds. A change to one reaches the running agent at its next step
# (follow.decide): a cap applies at once, risk_per_trade and the add rule to the next entry, the moving stop to the next
# step. Raising one needs RAISE typed at a terminal (sizing.raised). Coins, the activity range and the lowest confidence
# are here too: one more coin, a wider range of activity or a lower confidence lets the agent hold more. The horizon is
# not one (it says which of our calls are followed, the short-term or the slow ones, from the signal's next revision
# on), but raising it is a raise too.
LIMITS = ("risk_per_trade", "max_adds", "max_position_usd", "max_x", "max_balance_usd", "daily_loss_frac",
          "stale_flat_min", "coins", "activity_min", "activity_max", "confidence_min", "add_at_loss", "add_from_bps",
          "add_by_confidence", "trail")
LOCAL_HOSTS = ("localhost", "127.0.0.1")
MODES = ("simulation", "testnet", "mainnet")  # in order of how real the money is
NETS = ("testnet", "mainnet")
ADDRESS = re.compile(r"0x[0-9a-fA-F]{40}")


def home() -> Path:
    return Path(os.environ.get("FUZE_HOME") or Path.home() / ".fuze")


def title(cfg) -> str:
    """The chosen exchange's name in words."""
    return EXCHANGES[cfg.get("exchange", "lighter")]


def account(cfg, net: str):
    """The account the agent trades on this network of the chosen exchange: Lighter's account index, or the address of
    a Hyperliquid account. None when it is not set. Public either way."""
    return cfg[f"{net}_address" if cfg.get("exchange") == "hyperliquid" else f"{net}_account"]


def no_agent_here() -> str:
    """Empty when this FUZE folder has a config.json; otherwise why nothing here can reach an agent, in plain words."""
    h = home()
    if (h / "config.json").is_file():
        return ""
    how = ("FUZE_HOME is set to it" if os.environ.get("FUZE_HOME") else
           "FUZE_HOME is not set, so the default folder is used")
    return (f"No FUZE agent is set up in {h} (there is no config.json there; {how}). An agent you run uses the folder "
            "of the terminal it was started from. If this is an AI tool's MCP server, point it at the right folder: "
            "run `fuze mcp-config` in that terminal and paste what it prints into the tool's MCP settings, then "
            "restart the tool. If FUZE is not set up yet, run `fuze init`.")


def install_route() -> tuple[str, str, bool]:
    """How this copy of FUZE was installed: ("uv" | "pipx" | "checkout" | "pip", checkout folder, editable)."""
    import sys
    prefix = Path(sys.prefix)
    if (prefix / "uv-receipt.toml").is_file():
        return "uv", "", False
    if (prefix / "pipx_metadata.json").is_file():
        return "pipx", "", False
    try:  # PEP 610: pip records where a package came from; a local folder is a checkout
        from importlib.metadata import distribution
        info = json.loads(distribution("fuze-agent").read_text("direct_url.json") or "{}")
    except Exception:
        info = {}
    url = info.get("url") or ""
    if url.startswith("file://") and "dir_info" in info:
        from urllib.parse import unquote
        return "checkout", unquote(urlsplit(url).path), bool(info["dir_info"].get("editable"))
    return "pip", "", False


EXTRAS = ("mcp", *EXCHANGES)  # the optional parts; each has the name of the module it installs


def pip_hint(extra: str) -> str:
    """How to add an optional part, in the form that matches how FUZE was installed. Always from the repository,
    never by a bare package name (that name on the package index is not FUZE's)."""
    import importlib.util
    import shlex
    import sys
    want = set(extra.split(",")) | {x for x in EXTRAS if importlib.util.find_spec(x)}  # keep what is there
    extras = ",".join(x for x in EXTRAS if x in want)
    spec = f'"fuze-agent[{extras}] @ git+{REPO}"'
    route, folder, editable = install_route()
    if route == "uv":
        return f"run: uv tool install {spec}"
    if route == "pipx":
        return f"run: pipx install --force {spec}"
    if route == "checkout":
        return (f"in your FUZE checkout run: cd {shlex.quote(folder)} && {sys.executable} -m pip install "
                f"{'-e ' if editable else ''}'.[{extras}]'")
    return f"run: {sys.executable} -m pip install {spec}"


def ensure_home() -> Path:
    h = home()
    h.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(h, 0o700)
    return h


def atomic_write(path: Path, text: str) -> None:
    """Write a file in one step (temp file + rename), readable by the owner only."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def write_json(path: Path, data) -> None:
    atomic_write(path, json.dumps(data, indent=1, sort_keys=True))


def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def check_server(url) -> str:
    if not isinstance(url, str):
        raise ValueError("server must be text")
    u = urlsplit(url)
    local = u.hostname in LOCAL_HOSTS
    if u.scheme != "https" and not (u.scheme == "http" and local):
        raise ValueError("server must use https (plain http is allowed only for localhost)")
    if not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ("", "/"):
        raise ValueError("server must be a bare address such as https://fuze.trade")
    return url.rstrip("/")


def plain_number(v: float) -> str:
    """1000000 as 1,000,000 (never 1e+06), 0.01 as 0.01."""
    return f"{v:,.0f}" if float(v).is_integer() else f"{v:,g}"


def _number(name, value) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a number")
    lo, hi = RANGES[name]
    if not lo <= value <= hi:
        raise ValueError(f"{name} must be between {plain_number(lo)} and {plain_number(hi)}")
    return float(value)


def _whole(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def score(name: str, v) -> int:
    """A whole number from 0 to 100 (20.0 is taken as 20)."""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if not _whole(v) or not 0 <= v <= 100:
        raise ValueError(f"{name} must be a whole number from 0 to 100")
    return v


def horizon(v) -> int:
    """1 (scalper: our short-term calls) or 10 (slow: our slow calls). 2 to 9, the in-between of agents before
    0.16.0, count as 10."""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if not _whole(v) or not 1 <= v <= 10:
        raise ValueError("horizon must be 1 (scalper: our short-term calls) or 10 (slow: our slow calls)")
    return 1 if v == 1 else 10


def max_adds(v) -> int:
    """A whole number from 0 (never add) to MAX_ADDS."""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if not _whole(v) or not 0 <= v <= MAX_ADDS:
        raise ValueError(f"max_adds must be a whole number from 0 to {MAX_ADDS}")
    return v


def migrate(cfg: dict) -> dict:
    """A config.json written by agent 0.10.x or before: its sizing becomes risk_per_trade (0.11.0), scale to scale:
    `percent` 1 to 100 (standard 10) becomes 0.1 to 10 (the standard then 1), so the standard stayed the standard and
    the most the most; a fixed amount, or no sizing at all, takes OLD_RISK, 1%. It is not the same risk: a share of our
    position risked that share of what our entry risked at its stop (up to about 6% of our balance), so 10% risked up
    to about 0.6% where 1% now risks 1% to 2%. risk_allowed has no successor: the agent works out its own risk."""
    if not any(k in cfg for k in RETIRED + ("scale",)):
        return cfg
    cfg = dict(cfg)
    if "scale" in cfg:  # files written before sizing modes: scale 0.1 meant 10% of the balance
        scale = cfg.pop("scale")
        if isinstance(scale, bool) or not isinstance(scale, (int, float)):
            raise ValueError("scale must be a number")
        cfg.setdefault("percent", scale * 100)
    pct, mode = cfg.get("percent"), cfg.get("size_mode", "percent")
    if "risk_per_trade" not in cfg and mode == "percent" and isinstance(pct, (int, float)) and not isinstance(pct, bool):
        cfg["risk_per_trade"] = round(min(10.0, max(0.1, pct / 10)), 2)
    for k in RETIRED:
        cfg.pop(k, None)
    cfg.setdefault("risk_per_trade", OLD_RISK)
    return cfg


def coins(v) -> list:
    """A non-empty list of BTC, ETH, HYPE, LIT, SOL and ZEC, returned in that fixed order without repeats, then the types of
    other markets followed (protocol.TYPES)."""
    from fuze.protocol import COINS, TYPES
    if isinstance(v, str) or not isinstance(v, (list, tuple)) or not all(isinstance(c, str) for c in v):
        raise ValueError("markets must be a list such as [\"BTC\", \"ETH\"]")
    bad = [c for c in v if c not in COINS + TYPES]
    if bad:
        raise ValueError(f"markets must be among {', '.join(COINS)} or the types of other markets, "
                         f"{', '.join(TYPES)}, not {', '.join(sorted(set(bad)))}. Markets outside the six coins are "
                         "followed by their type: gold, silver and oil by commodity, the Nasdaq 100 by index")
    if not v:
        raise ValueError(f"markets needs at least one of {', '.join(COINS)}, or a type of other markets")
    return [c for c in COINS + TYPES if c in v]


def follows(cfg, coin: str, markets: dict) -> bool:
    """Whether the user follows it: one of COINS by its name, any other market by its type, one this release knows."""
    from fuze.protocol import COINS, TYPES
    if coin in COINS:
        return coin in cfg["coins"]
    kind = (markets.get(coin) or {}).get("type")
    return kind in TYPES and kind in cfg["coins"]


def shown(cfg, signal: dict) -> tuple:
    """(the signal without the calls and scores of markets outside COINS the user does not follow, how many calls that
    left out): for the status, where a user of the six coins has nothing to do with the others."""
    from fuze.protocol import COINS
    told = signal.get("markets") if isinstance(signal.get("markets"), dict) else {}

    def mine(c):
        return c in COINS or not isinstance(c, str) or follows(cfg, c, told)
    out, n = dict(signal), 0
    for part in ("calls", "slow"):
        if isinstance(signal.get(part), list):
            out[part] = [k for k in signal[part] if not isinstance(k, dict) or mine(k.get("coin"))]
            n += len(signal[part]) - len(out[part]) if part == ("slow" if cfg["horizon"] > 1 else "calls") else 0
    if isinstance(signal.get("activity"), dict):
        out["activity"] = {c: v for c, v in signal["activity"].items() if mine(c)}
    return out, n


def validate(cfg) -> dict:
    if not isinstance(cfg, dict):
        raise ValueError("config must be a JSON object")
    cfg = migrate(cfg)
    unknown = set(cfg) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"unknown config fields: {', '.join(sorted(unknown))}")
    out = {**DEFAULTS, **cfg}
    out["server"] = check_server(out["server"])
    if out["mode"] == "dry":  # the name before testnet and mainnet existed
        out["mode"] = "simulation"
    if out["mode"] not in MODES:
        raise ValueError('mode must be "simulation", "testnet" or "mainnet"')
    if out["exchange"] not in EXCHANGES:
        raise ValueError(f"exchange must be one of: {', '.join(EXCHANGES)}")
    for net in NETS:
        acct, idx, addr = out[f"{net}_account"], out[f"{net}_key_index"], out[f"{net}_address"]
        if addr is not None and not (isinstance(addr, str) and ADDRESS.fullmatch(addr)):
            raise ValueError(f"{net}_address must be your Hyperliquid account's address: 0x and 40 hexadecimal characters")
        out[f"{net}_address"] = addr and addr.lower()
        if acct is not None and not (_whole(acct) and 0 <= acct < 2**48):
            raise ValueError(f"{net}_account must be a whole number (your Lighter account index)")
        if not (_whole(idx) and 4 <= idx <= 254):
            raise ValueError(f"{net}_key_index must be a whole number from 4 to 254 "
                             "(Lighter keeps 0 to 3 for its own apps)")
    for name in ("dry_balance", "risk_per_trade", "max_x", "daily_loss_frac", "scalp_wait", "add_from_bps",
                 "confidence_min"):
        out[name] = _number(name, out[name])
    if round(out["confidence_min"], 2) != out["confidence_min"]:  # a call's confidence is shown and compared to two
        raise ValueError("confidence_min must have at most two decimals, such as 0.54")
    for name in ("max_position_usd", "max_balance_usd", "stale_flat_min"):
        if out[name] is not None:
            out[name] = _number(name, out[name])
    out["max_adds"] = max_adds(out["max_adds"])
    out["coins"] = coins(out["coins"])
    for name in ("activity_min", "activity_max"):
        out[name] = score(name, out[name])
    out["horizon"] = horizon(out["horizon"])
    if out["activity_min"] > out["activity_max"]:
        raise ValueError("activity_min must not be above activity_max")
    for name in ("public", "add_at_loss", "add_by_confidence", "trail"):
        if not isinstance(out[name], bool):
            raise ValueError(f"{name} must be true or false")
    if out["handle"] is not None:
        from fuze.report import handle
        h = handle(out["handle"])
        if not h:
            raise ValueError("handle must be an X or a GitHub profile link, like https://x.com/name or "
                             "https://github.com/name")
        out["handle"] = h["url"]
    return out


OLD_RISK = 1.0  # the standard risk per trade before 0.22.0: a saved config that names none keeps it, never the new one
EVERY_CALL = 0.5  # a saved config that names no lowest confidence (before 0.23.0) opened every call and keeps doing so
FOUR_COINS = ["BTC", "ETH", "HYPE", "LIT"]  # what 0.6.x followed when config.json named no coins
REPLACED = {"XMR": "SOL"}  # 0.13.0: FUZE no longer calls Monero; Solana takes its place (owner, 6 December 2026)


def load() -> dict:
    """A saved config without "coins" (written by 0.5.0, never saved again) keeps the four coins 0.6.x followed for
    it; only a brand-new config follows every coin of this version. A coin FUZE replaced becomes its successor in the
    saved list (Monero becomes Solana, once, never twice); a list without it is left as it is. A coin FUZE
    adds (Zcash, 0.19.0) joins a saved list only when the user confirms the raise (`fuze limits --coins all`)."""
    cfg = read_json(home() / "config.json")
    if cfg is None:
        return validate({})
    if isinstance(cfg, dict):  # an update never raises a user's risk, nor drops calls the agent opened before: a file
        cfg = {"risk_per_trade": OLD_RISK, "confidence_min": EVERY_CALL, **migrate(cfg)}  # that names none keeps the old
    if isinstance(cfg, dict) and "coins" not in cfg:
        cfg = {**cfg, "coins": FOUR_COINS}
    if isinstance(cfg, dict) and isinstance(cfg.get("coins"), list):
        new = [REPLACED.get(c, c) for c in cfg["coins"]]
        cfg = {**cfg, "coins": [c for i, c in enumerate(new) if c not in new[:i]]}
    return validate(cfg)


def save(cfg) -> dict:
    """The fields of 0.27.0 are written only once they are used: an agent of an earlier version that still runs refuses a
    file with a field it does not know, and would go on at its old limits after they were lowered."""
    cfg = validate(cfg)
    new = ("exchange", *(f"{n}_address" for n in NETS))
    write_json(ensure_home() / "config.json", {k: v for k, v in cfg.items() if k not in new or v != DEFAULTS[k]})
    return cfg


def current_balance(cfg) -> float:
    """The balance the agent last reported, or the simulated starting balance if it has not run yet."""
    try:
        bal = ((read_json(home() / "status.json") or {}).get("account") or {}).get("balance")
    except (ValueError, OSError, AttributeError):
        bal = None
    ok = isinstance(bal, (int, float)) and not isinstance(bal, bool) and math.isfinite(bal) and bal > 0
    return float(bal) if ok else cfg["dry_balance"]
