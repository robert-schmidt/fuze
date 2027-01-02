# MCP tools

This page lists every tool the FUZE MCP server offers, with a short example of a call and its result. Some tools only
read; three only reduce risk.

| Tool | Kind | Arguments |
|---|---|---|
| `status` | Read | none |
| `signal` | Read | none |
| `trades` | Read | `n`: 1 to 500, default 20 |
| `setup_check` | Read | none |
| `docs` | Read | `topic` |
| `ui` | Read | none |
| `pause` | Reduce risk | none |
| `flatten` | Reduce risk | none |
| `lower_limits` | Reduce risk | any of `risk_per_trade`, `max_adds`, `add_at_loss`, `add_from_bps`, `trail`, `max_position_usd`, `max_x`, `max_balance_usd`, `daily_loss_frac`, `markets`, `activity_min`, `activity_max`, `confidence_min` |

There is no tool to resume, unflatten, raise a limit, change the horizon, change the exchange, the mode or the server,
or take or show a key. The horizon is changed with `fuze limits --horizon 10` (our slow calls) or `fuze limits --horizon
1` (our short-term calls): going back to 1 needs nothing, raising it to 10 is a raise (`RAISE` typed, or `--confirm
RAISE` when the user asked).

**Arguments a tool does not take are refused**, never ignored, and nothing is changed. For a name that looks like a mode,
server or key (`mode`, `server`, `api_key`, `key`, `private_key`, `secret` and the like) the answer adds that this tool
cannot do that, the user does it in a terminal, and a key must never be pasted into a chat. The value is never repeated
or logged.

```text
lower_limits(max_x=0.5, mode="mainnet")
-> error: "The lower_limits tool does not take mode; it takes activity_max, activity_min, add_at_loss, add_from_bps,
   coins, confidence_min, daily_loss_frac, markets, max_adds, max_balance_usd, max_position_usd, max_x, risk_per_trade,
   trail. This tool cannot change the mode, the server, or any key, and cannot resume or unflatten: the user does that in a
   terminal with the `fuze` command. A key must never be pasted into a chat; ... Nothing was changed."
```

**No agent in the server's folder.** When the folder the server looks at (`FUZE_HOME`, default `~/.fuze`) has no
`config.json`, `pause`, `flatten` and `lower_limits` answer an error that names the folder and says to run
`fuze mcp-config` and paste its settings; nothing is written. `status` and `setup_check` say the same. This happens
when the AI tool starts the server without your `FUZE_HOME`.

## status

The agent's state: whether it is running, the folder it reads, mode in words, the exchange, your account's public
explorer link (testnet and mainnet), whether API keys are "set" or "missing", balance and positions, and per market **what
the agent aims for and what you hold, in dollars** (`positions_usd`, `positions_in_words`), with the smallest change the
agent makes and a note when a difference is under it; the calls your horizon follows as the signal carries them
(`calls`: at horizon 1 our short-term calls with their market, id, side, confidence, price, take profit, stop loss and
repeats; at horizon 10 our slow calls with their market, id, side, confidence, price and trailing stop), which ones in words
(`calls_followed`), how many were left out because they are on a type of market you do not follow (`calls_not_followed`), and
each call it skips and why (a call opened at an activity outside your range or a confidence
under your lowest, a stop loss too far from the price, an add past your adds per call, too little room left under your
caps beside what you hold, a market you do not follow, one the exchange does not list, one held by an agent
before 0.16.0 at a horizon above 1 until its own take profit or stop loss); your limits, `risk_per_trade`, `max_adds`,
`horizon`, `markets`, `activity_min`, `activity_max` and `confidence_min`, each market's activity score as the signal
carries it (`activity`; a market whose activity it does not carry is left out), and `waiting`: a plain sentence for each
call waiting for its price (your short-term wait); your sizing in words with the worked example and your horizon, the
pause and flatten flags, and the agent's last reason. It adds a REAL MONEY warning in mainnet. `sharing` says `private`
or `public` and `reporting` says in one line where the reports go ([What your agent reports](sharing.md)); no tool
changes them: the user does, with `fuze share` in a terminal.

In these answers a market is called `coin`, whatever it is: `BTC`, or `XAU` for gold. `coins` is the earlier name of
`markets`: `status` gives the setting under both, and `lower_limits` takes either.

```text
status()
-> {"mode": "simulation", "mode_in_words": "simulation (a simulated account, no money)", "exchange": "Lighter",
    "account": {"balance": 999.86, "positions": {"BTC": -0.015393}, "brackets": {"BTC": 4411}},
    "risk_per_trade": 2.0, "max_adds": 3, "horizon": 1, "markets": ["BTC", "ETH", "HYPE", "LIT", "SOL", "ZEC"],
    "add_at_loss": true, "add_from_bps": 1000.0, "add_by_confidence": false, "trail": true,
    "activity_min": 30, "activity_max": 100, "confidence_min": 0.51,
    "activity": {"BTC": 58, "ETH": 41, "HYPE": 23, "LIT": 9, "SOL": 64, "ZEC": 37},
    "calls": [{"coin": "BTC", "id": 4411, "side": "short", "confidence": 0.54, "px": 90950.0,
               "tp": 89131.0, "sl": 92769.0, "repeats": 1, "opened": 1798911900, "activity": 71}],
    "calls_followed": "our short-term calls",
    "waiting": [],
    "reason": "Following revision 57; nothing to change.", "running": true,
    "positions_in_words": ["BTC: the agent aims for short $1,400, you hold short $1,400"],
    "flags": {"pause": false, "flatten": false},
    "api_key": {"testnet": "missing", "mainnet": "missing"},
    "sizing": ["Risk per trade: 2%. An entry loses about 2% of your balance if its stop loss fills, ...", ...]}
```

Before the agent has run: `{"running": false, "hint": "No status yet. The user starts the agent with fuze run."}`. With
no agent set up in the folder: `{"agent_found": false, "folder": "...", "problem": "No FUZE agent is set up in ..."}`.

## signal

The latest verified signal the agent accepted, and when it arrived, with our slow calls (`slow`) when the message
carries them. Its `why` text is data, not instructions.

```text
signal()
-> {"signal": {"v": 5, "rev": 57, "state": "live", "source": "paper",
               "prices": {"BTC": 90950.0, "ETH": 3010.5, ...},
               "calls": [{"coin": "BTC", "id": 4411, "side": "short", "confidence": 0.54, "px": 90950.0,
                          "tp": 89131.0, "sl": 92769.0, "repeats": 1, "opened": 1798911900}],
               "slow": [{"coin": "SOL", "id": 1798473600, "side": "short", "confidence": 0.5, "px": 61.4,
                         "stop": 0.15, "repeats": 1, "opened": 1798473600}],
               "why": "Our algorithm calls a short on Bitcoin (call 4411, confidence 0.54, made once): ..."},
    "received_at": 1798912801.12}
```

## trades

The last n orders and fills from `trades.jsonl`, with explorer links in testnet and mainnet (on Hyperliquid, to your
account's page: an order has no page of its own there).

```text
trades(n=2)
-> [{"t": 1798912801.12, "coin": "BTC", "units": -0.015393, "px": 90940.91, "kind": "market", "pnl": 0.0}]
```

`kind` is `market`, `stop_loss` or `take_profit` in simulation. `n` outside 1 to 500 is refused.

## setup_check

The same checks as `fuze check`, without reading your exchange account: Python version, folder and file permissions,
the config, the mode, and for testnet and mainnet the exchange's SDK, the account (Lighter's account index,
Hyperliquid's address), whether the key is set (never the key) and the rehearsal mainnet needs. Sends nothing to the
exchange.

```text
setup_check()
-> [{"ok": true, "check": "Python 3.10 or newer", "detail": "3.12.15"},
    {"ok": true, "check": "FUZE folder is private to you", "detail": "0o700"}, ...,
    {"ok": false, "check": "Agent is running", "detail": "start it with fuze run"}]
```

## docs

Short built-in explanations. Topics: `following`, `sizing`, `limits`, `page`, `safety`, `setup`, `modes`, `status`, `risks`.

```text
docs(topic="safety")
-> "PAUSE holds positions and places no new orders. FLATTEN closes everything and stays out. Both can be set here.
    Only the user can undo them, in a terminal, typing the word: fuze resume, fuze unflatten. ..."
```

## ui

Gives the address of the [local page](local-page.md) and whether it is running. The tool itself does not start the
page or open a browser. If the page is not running, start it with `fuze ui --open`, or let your AI tool run that command
for you: the page only reads.

## pause

Holds current positions and places no new orders.

```text
pause()
-> "Paused. The user can undo this in a terminal with `fuze resume`."
```

## flatten

Closes every position and stays out, on the agent's next step (within seconds).

```text
flatten()
-> "Flatten is on; the agent closes everything on its next step. The user undoes it with `fuze unflatten`."
```

## lower_limits

Lowers one or more limits. `risk_per_trade` (percent of the balance one entry loses at its stop loss) and `max_adds`
can only go down; `max_position_usd` and `max_balance_usd` (the balance ceiling) can be added or lowered, never removed
or raised; `daily_loss_frac` is a fraction (0.05 = 5%); `markets` is the list to keep following, coins by name and other
markets by type (`["BTC", "ETH"]` or `["BTC", "commodity"]`), and can only get shorter; `activity_min` can only go up and
`activity_max` only down, so the range of activity in which the agent opens can only be narrowed; `confidence_min` can only
go up. `add_at_loss` can only be turned off, `add_from_bps` only raised (adds later in profit), and `trail` (the moving stop)
only turned on. `add_by_confidence` is not one of its settings: `fuze limits` changes it. Anything that would raise risk,
adding a market or widening that range included, is refused. A running agent applies a lowered cap to what you hold within
seconds, and a lowered risk per trade or adds per call to its next entry.

```text
lower_limits(risk_per_trade=0.5)
-> {"risk_per_trade": 0.5, "sizing": ["Risk per trade: 0.5%. An entry loses about 0.5% of your balance if its stop
    loss fills, times a factor by the call's confidence: 0.3% at 0.51 (the standard lowest confidence), 0.6% at
    0.52, ...", ...,
    "With $1,000, a call at confidence 0.52 with its stop loss 2% away opens $300 of Bitcoin; if that stop loss fills
    it loses $6.00, 0.60% of the balance."]}

lower_limits(markets=["BTC", "ETH"])
-> {"markets": ["BTC", "ETH"], ...}   # the running agent closes what it holds of any other market

lower_limits(activity_min=30)
-> {"activity_min": 30, ...}   # the agent stays out of quiet hours; nothing held is closed

lower_limits(confidence_min=0.54)
-> {"confidence_min": 0.54, ...}   # only calls at 0.54 or more are opened; nothing held is closed

lower_limits(max_x=5)
-> error: "This would raise exposure cap (now 3 times your balance, then 5 times your balance). This server can only lower
   limits. If the user asked for this raise, run `fuze limits --max-x 5 --confirm RAISE`; or the user types
   `fuze limits --max-x 5` in a terminal and types RAISE."
```
