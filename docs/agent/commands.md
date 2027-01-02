# Command reference

This page lists every `fuze` command with its options, as printed by `fuze --help` in version 0.30.1. Commands marked
"terminal only" refuse to run when input is not a terminal.

| Command | What it does | Terminal only |
|---|---|---|
| `fuze init` | Create the FUZE folder and set how big your positions are | Asks questions at a terminal; `--yes` takes flags and safe defaults |
| `fuze run` | Run the agent in the mode set with `fuze mode` | |
| `fuze status` | What the agent holds and why: per market, what the agent aims for and what you hold, in dollars; the calls your horizon follows (at 1 our calls: side, call number, confidence, repeats; at 10 our slow calls: side, call number, the price it opened at, its trailing stop); each market's activity score; each call it skips or waits for and why; a line for each take profit and stop loss pair (marked when an agent before 0.16.0 opened it at a horizon above 1) and each emergency stop | |
| `fuze check` | Check the local setup; in testnet or mainnet also reads your account (no order) | |
| `fuze limits` | Show or change your sizing and limits | Raising asks you to type `RAISE`, or takes `--confirm RAISE` |
| `fuze pause` / `fuze resume` | Hold with no new orders / undo | Undoing: yes, type `RESUME` |
| `fuze flatten` / `fuze unflatten` | Close everything and stay out / undo | Undoing: yes, type `UNFLATTEN` |
| `fuze mode` | Show or change the mode | Changing: yes |
| `fuze exchange` | Show or change where the agent trades: `lighter` or `hyperliquid` (in simulation) | |
| `fuze keys` | Set the exchange account and API key for testnet or mainnet | Yes, the key is typed hidden |
| `fuze rehearse` | The testnet rehearsal that unlocks mainnet on this machine | Yes |
| `fuze go-live` | From simulation to real money, one guided step at a time: test account and key, rehearsal, real account and key, the switch | Yes |
| `fuze share` | What the agent reports to the FUZE server, whether it is public, its id and its page | |
| `fuze share public` / `fuze share private` | List the agent in the FUZE Fellowship with your handle / only FUZE sees the reports | Yes |
| `fuze share prove` | Prove your GitHub handle and, on testnet or mainnet on Lighter, your Lighter account | Yes, type `YES` before the Lighter token is sent |
| `fuze ui` | A read-only page about the agent on this computer. Options `--port`, `--open` | |
| `fuze mcp` | Start the MCP server for AI coding tools | |
| `fuze mcp-config` | Print the MCP settings for Claude Code, Codex, Copilot / VS Code, Cursor and other AI tools, with this `fuze`'s full path and your `FUZE_HOME`. Option `--tool` | |
| `fuze --version` | Print the version | |

## fuze init

```text
fuze init [--risk-per-trade RISK_PER_TRADE] [--max-adds MAX_ADDS]
          [--add-at-loss on|off] [--add-from-bps ADD_FROM_BPS]
          [--add-by-confidence on|off] [--trail on|off]
          [--max-position-usd MAX_POSITION_USD] [--max-x MAX_X]
          [--max-balance-usd MAX_BALANCE_USD] [--daily-loss DAILY_LOSS]
          [--markets LIST | --coins LIST] [--activity-min ACTIVITY_MIN]
          [--activity-max ACTIVITY_MAX]
          [--confidence-min CONFIDENCE_MIN] [--horizon HORIZON]
          [--scalp-wait SCALP_WAIT] [--exchange {lighter,hyperliquid}]
          [--yes] [--confirm RAISE] [--force]
          [--mode {simulation,testnet,mainnet}]
```

| Option | Meaning |
|---|---|
| `--risk-per-trade` | 0.1 to 10 percent, standard 2: what one entry loses if its stop loss fills, times a factor by the call's confidence (0.25 at 0.50, 1.2 at 0.52, 2 at 0.60 or more); the agent sizes each entry from it (see [Sizing](sizing.md)) |
| `--max-adds` | 0 to 10, standard 3 (at most 4 entries): when our algorithm makes a call again, the agent may add one entry, by the add rule below, up to this many (horizon 1 only); 0 never adds |
| `--add-at-loss` | on or off, standard on: an add may go into a position below its own average entry |
| `--add-from-bps` | 0 to 1,000, standard 1,000 (never in profit): an add goes into a position in profit only from this many bps from its own average entry; nothing in between |
| `--add-by-confidence` | on or off, standard off: in place of the two above, an add goes in when the repeat itself was measured at 0.50 or more, at a loss or less than 100 bps in profit, sized by the repeat's own confidence (see [Sizing: Adds](sizing.md#adds)) |
| `--trail` | on or off, standard on: the moving stop. Once 50 bps in profit from its own average entry the stop loss keeps 25 bps, at 80 keeps 50, then 30 more every 30 bps; never back. Not on a call opened in a busy, fast market (its activity and speed both 50 or more) |
| `--max-position-usd` | Largest position on one market in dollars, or `off` |
| `--max-x` | Most you hold across all markets, times your balance |
| `--max-balance-usd` | Balance ceiling: the most of the account the agent counts as your balance, or `off` |
| `--daily-loss` | Daily loss stop in percent, 1 to 50 |
| `--markets` | The markets to follow: coins among BTC, ETH, HYPE, LIT, SOL, ZEC (`BTC,ETH`, or `all` for the six, the standard), and other markets by type: `commodity` (such as gold, silver and oil), `index` (such as the Nasdaq 100), `stock`, `fx` (currencies) and `crypto` (other coins). `all,commodity,index` follows the six coins, gold, silver, oil and the Nasdaq 100. A type includes every market of it the signal carries later; all of them together hold at most 1 times your balance (see [Limits: Markets](limits.md#markets)). `--coins` is the earlier name of this option and still works; give one of the two |
| `--activity-min` | 0 to 100, standard 0: the agent opens a call only when its market's activity score was at or above this when we opened it (see [Limits](limits.md#activity-allowed)) |
| `--activity-max` | 0 to 100, standard 100: ... and at or under this; not under `--activity-min` |
| `--confidence-min` | 0.50 to 1, at most two decimals, standard 0.51 (0.50: every call): the agent opens a short-term call only when its confidence is this or more (see [Limits](limits.md#lowest-confidence)) |
| `--scalp-wait` | 0 to 10 percent, standard 0: open a call only once the price has moved this far against it from the call's price (see [Limits](limits.md#the-short-term-wait)) |
| `--horizon` | 1 or 10, standard 1: 1 is the scalper, following our short-term calls (each held at its distances from your own average entry, added to by your add rule, turned and closed with the call); 10 is slow, following our slow calls instead (on the six coins only: one entry each, sized on the call's trailing stop, under the emergency stop alone, closed when the call ends). 2 to 9 count as 10 (see [Limits](limits.md#horizon)) |
| `--exchange` | Where to trade, `lighter` (default) or `hyperliquid`; the signal is the same on both. `--force` without it keeps the saved one |
| `--yes` | Ask no questions; use the flags and the safe defaults. With `--mode testnet` or `mainnet` at a terminal, the steps to that mode still ask |
| `--confirm RAISE` | Confirms a raise without typing it, when you asked your AI tool to make it |
| `--force` | Replace an existing config (raising anything asks you to type `RAISE`, or takes `--confirm RAISE`) |
| `--mode` | With which money (default simulation); testnet and mainnet ask you to confirm at a terminal, and mainnet leads through the steps of `fuze go-live` |

At a terminal it first asks "Where do you want to trade: lighter or hyperliquid?" (Enter keeps lighter), then "With
which money: simulation (no money), testnet (test money) or mainnet (real money)?" (Enter keeps simulation). Then the
sizing: "Scalper or slow? Horizon 1 or 10." with what 1 and 10 mean (Enter keeps 1), then "Risk
per trade: how much of your balance may one entry lose if its stop loss fills, in percent (0.1 to 10, standard 2)?",
the adds per call, the cap per position, the exposure cap, the daily loss stop, "Which markets should the agent follow?"
(Enter keeps the six coins; `all,commodity,index` adds gold, silver, oil and the Nasdaq 100), two questions for the activity
allowed: "Lowest activity at which the agent opens?" and "Highest activity at which the agent opens?" (Enter keeps 0 and
100: the agent opens at any activity), and "Lowest confidence at which the agent opens a call?" (Enter keeps 0.51, about
five calls a day on the six coins; 0.50 opens every call).

It never replaces an existing config without `--force`, and without a terminal it always saves `simulation`, on Lighter
unless `--exchange` says otherwise. It says
what the agent reports to the FUZE server and, at a terminal, asks "Show this agent publicly in the FUZE Fellowship?
(yes/no) [no]" and then for your X or GitHub link. With `--yes` it asks nothing and the agent stays private (or keeps
what you chose before, with `--force`).

Example: `fuze init --yes --risk-per-trade 0.5 --max-position-usd 300 --max-x 2 --daily-loss 5`

## fuze run

```text
fuze run [--mode {simulation,testnet,mainnet}]
```

`--mode` makes it refuse to start unless that is the mode in your settings: a guard, not a switch. One agent per FUZE
folder; a second one refuses to start. Ctrl+C stops it and leaves positions as they are. At start it says in one line
that it reports its trades and results to the FUZE server, private or public (see `fuze share`).

## fuze limits

```text
fuze limits [--risk-per-trade RISK_PER_TRADE] [--max-adds MAX_ADDS]
            [--add-at-loss on|off] [--add-from-bps ADD_FROM_BPS]
            [--add-by-confidence on|off] [--trail on|off]
            [--max-position-usd MAX_POSITION_USD] [--max-x MAX_X]
            [--max-balance-usd MAX_BALANCE_USD] [--daily-loss DAILY_LOSS]
            [--markets LIST | --coins LIST] [--activity-min ACTIVITY_MIN]
            [--activity-max ACTIVITY_MAX]
            [--confidence-min CONFIDENCE_MIN] [--horizon HORIZON]
            [--scalp-wait SCALP_WAIT] [--confirm RAISE]
            [--stale-flat-min STALE_FLAT_MIN]
```

With no options it shows your sizing with the worked example at your current balance. `--stale-flat-min` takes minutes
or `off`. Raising `--risk-per-trade`, `--max-adds` or `--horizon`, adding a coin or a type to `--markets`, lowering
`--activity-min`, raising `--activity-max` or lowering `--confidence-min` counts as raising.

`fuze limits --markets all,commodity,index` follows gold, silver, oil and the Nasdaq 100 beside the six coins, and
`fuze limits --markets all` goes back to the six: what is held of the others is then closed.
`fuze limits --confidence-min 0.54` follows only calls at 0.54 or more, `fuze limits --activity-min 30` keeps the agent out
of quiet hours, `fuze limits --activity-max 40` opens only in quiet hours; narrowing applies at once.
`fuze limits --horizon 10` makes the agent follow our slow calls instead of the short-term ones (it asks you to
type `RAISE`; `fuze limits --horizon 1` goes back and does not): from the signal's next revision, what it holds on the
calls it no longer follows is closed. A running agent cuts what you hold to a lowered cap within seconds (a position
an agent before 0.16.0 opened at a horizon above 1 stays as it was opened); a raised cap only leaves more room for the
next entries; a changed risk per trade or adds per call applies to its next entry; raising asks you to type `RAISE`
first. It warns when the sizing you chose can never open anything on the calls in the signal now (every
change under the larger of $10 and 2% of your balance).

## fuze mode

```text
fuze mode [{simulation,testnet,mainnet}]
```

With no argument: the mode, the account link and key state, and whether a passed rehearsal is recorded. With one:
switches, with the agent stopped and nothing open; toward real money it asks for `RAISE` (and `REAL MONEY` for mainnet).
`fuze mode mainnet` first asks the exchange's testnet to confirm the rehearsal record (reads only), then shows your
account's balance and asks for a balance ceiling when none is set. See
[The rehearsal and the mainnet lock](modes/rehearsal.md).

## fuze exchange

```text
fuze exchange [{lighter,hyperliquid}]
```

With no argument: the exchange the agent trades on, and the exchanges' trading fees. With one: changes it, only in
simulation and with the agent stopped, so nothing is left open on the other one. Your settings stay; the simulated
account then uses that exchange's trading fee and highest leverage. It needs no terminal: an AI tool may run it in
simulation when you ask. Test or real money there needs that exchange's own account, key and rehearsal.

## fuze keys

```text
fuze keys [--account ACCOUNT] [--key-index KEY_INDEX] [--delete] [{testnet,mainnet}]
```

It works on the chosen exchange. With no argument: shows the account, on Lighter the key index, and "set" or "missing"
for each network. With a network it asks, on Lighter, the account index, key index (4 to 254) and the key, hidden; a key
has 64 hexadecimal characters (80 for one of Lighter's older keys). On Hyperliquid it asks your account's address and
the private key of an API wallet that account approved (64 hexadecimal characters). Anything else is refused and nothing
is saved. A 64-character key is saved only once the exchange confirms it is an API key of that account, because a
wallet's private key has the same length; on Hyperliquid the account's own key is refused. `--delete` removes the stored
key from this machine (it still works on the exchange until you replace or remove it there). See [Keys](keys.md).

## fuze rehearse

Opens a small Bitcoin position on the chosen exchange's testnet (twice the smallest position), places the emergency stop
for one half and a take profit and stop loss for the other, cancels them and closes it, confirming each step by reading
the account, and records each order's transaction hash (Hyperliquid: client order id). Asks you to type `yes` first. See
[The rehearsal and the mainnet lock](modes/rehearsal.md).

## fuze go-live

The guided way from simulation to real money. It runs the same steps as `fuze keys`, `fuze rehearse` and `fuze mode`,
in order, on the chosen exchange, and says at each one what to do there:

1. An account on the exchange's testnet and a key for it (typed hidden), then it reads the account back.
2. The rehearsal, if this computer has not passed it with this version.
3. A choice: follow on the test exchange first (recommended), or carry on. Run `fuze go-live` again later to carry on.
4. Your account for real money and its key, read back the same way.
5. The switch, confirmed by typing `RAISE` and `REAL MONEY`.

`fuze init` leads through the same steps when you answer `mainnet` to its question about the money. Steps already done
are skipped, so you can stop at any question and run it again. Terminal only: it never runs through
the MCP server or an AI tool. Your keys, account numbers or addresses and the rehearsal stay on this computer, so afterwards
`fuze mode simulation` and `fuze mode mainnet` move you back and forth with nothing typed again but the confirmations.

## fuze share

```text
fuze share [{public,private,prove}] [--handle HANDLE]
```

Without a word it prints exactly what the agent sends in each kind of report, what public adds, what is never sent,
whether this agent is public, its id, and when public its page `https://fuze.trade/fellowship/<id>`.

| Word | What it does |
|---|---|
| `public` | Lists the agent in the FUZE Fellowship. Asks for your X or GitHub profile link (Enter for none), or takes `--handle LINK`. Sends a hello at once and prints the server's answer |
| `private` | Only FUZE sees the reports again; the server removes your handle and account number |
| `prove` | For a GitHub handle: shows the gist to create (description `fuze-<id>`), then asks the server to check it. On testnet or mainnet on Lighter (a Hyperliquid account cannot be shown, and its address is never sent): explains the read-only Lighter token, asks you to type `YES`, sends it once and says whether the account is now shown |

All three words refuse when input is not a terminal; the MCP server has no tool for them. There is no word that turns
reporting off. See [What your agent reports](sharing.md).

## fuze resume, fuze unflatten

Undo `fuze pause` and `fuze flatten`. Like raising a limit, they refuse when input is not a terminal and ask you to type
`RESUME` or `UNFLATTEN`: the agent then follows the signal again and may open positions at once.

## fuze mcp-config

```text
fuze mcp-config [--tool {claude-code,codex,copilot,vscode,cursor,opencode,zed,gemini,antigravity,devin,cline,claude-desktop,jetbrains,kiro}]
```

Prints ready-to-paste MCP settings for each AI tool: the full path of the `fuze` you ran it with (AI tools do not use
your PATH) and `FUZE_HOME` set to your FUZE folder (AI tools pass a filtered environment), plus the one-line
`claude mcp add ...` and `codex mcp add ...` forms. Run it the way you run the agent, with the same `FUZE_HOME`. It warns
when that folder has no agent set up. See [Using it from an AI coding tool](ai-tools/README.md).

## Environment variables

| Variable | Effect |
|---|---|
| `FUZE_HOME` | Use this folder instead of `~/.fuze` |
| `FUZE_NO_KEYRING=1` | Keep the API key in a private file instead of the OS keyring |

## Exit codes

0 when it did what you asked, 1 when you declined or a check failed, 2 when it refused (for example, not a terminal, or
the agent is running).
