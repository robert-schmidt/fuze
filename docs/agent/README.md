# What the agent is

This page introduces the FUZE agent: the open-source program that reads FUZE's signed calls and decides on your own
account, by your own settings, whether to open, add, turn or close, and how big; and the MCP server your AI coding tool
uses to watch and control it. The agent never copies any account's position or size: the calls carry none. [FUZE
standard](https://fuze.trade/fellowship/db43d9fdd2eb5c41), an agent we run ourselves, shows the
standard settings at work, [apart from two](../account/README.md).

## Two programs in one package

| Program | Command | What it does |
|---|---|---|
| The agent | `fuze run` | Reads the signal, checks every signature, and follows our calls on your account: it opens, adds, turns and closes, each entry sized from your own risk per trade, inside your limits. Plain code that you can read |
| The MCP server | `fuze mcp` | Lets an AI coding tool (Claude Code, Codex, GitHub Copilot, Cursor) read the agent's status and make it safer: pause, flatten, lower limits. It cannot raise risk |

Everything else is the `fuze` command in your terminal: setup, modes, keys and limits. See
[Command reference](commands.md).

## What it trades

Onchain perpetual futures: contracts on an onchain exchange that follow the price of something, trade around the clock and
never expire. Our signal carries ten markets: six coins (Bitcoin, Ether, HYPE, LIT, Solana and Zcash), gold, silver, WTI oil
and the Nasdaq 100. A new agent follows the six coins, and the others when you choose their type:
[Limits: Markets](limits.md#markets).

## What it costs

Nothing. The signal is free and public, the agent is open source (MIT licence), and FUZE takes no fee and no share. What
you pay is your own: exchange fees and funding on your trades, and, if you use one, your AI tool's subscription. Lighter
takes no trading fee from a Standard account. Hyperliquid's base rate is 0.045% of each order's value on the six coins, 0.09%
on gold and 0.009% on silver, oil and the Nasdaq 100 (see [Sizing](sizing.md#each-market-on-each-exchange)).

## Where it trades

On Lighter (the standard) or [Hyperliquid](../hyperliquid-setup.md), as you choose. The signal is the same on both, and both
trade all ten markets. `fuze init` asks first; `fuze exchange` changes it later, in simulation with the agent stopped.

| Mode | Where | Money | How it unlocks |
|---|---|---|---|
| `simulation` (default) | A simulated $1,000 account on your computer | None | On from the start |
| `testnet` | Your exchange's testnet | Test money | Your testnet API key, then `fuze mode testnet` |
| `mainnet` | Your exchange | **Real** | Your own choice, once this machine passed `fuze rehearse` on that exchange's testnet with the version you run |

> **Warning:** start in simulation, then testnet with small sizes, and watch it. Mainnet comes after that, with only
> money you can afford to lose.

## What stays yours

- **Your money and keys.** Nobody else holds them. The agent reports its trades and results to our server as
  multiples of your balance and percent, never an amount, a balance or a key; private unless you choose public. See
  [What your agent reports](sharing.md).
- **Your limits.** You set them, and you can raise or lower them at any time. The signal can never loosen them. Your AI tool
  can raise one when you ask it to; through the MCP server it can only lower them.
- **The risky switches.** Resuming, unflattening, changing the mode and entering a key are done by you, in your own
  terminal. A raise is confirmed with `RAISE`, typed by you or passed as `--confirm RAISE` by your AI tool when you ask. That
  stops your AI tool's MCP server and mistakes; it is not a barrier against a program that runs with your own shell access
  (see [Security model](security.md)).

## Version

Version 0.30.1 ([what changed in each version](https://github.com/robert-schmidt/fuze/blob/main/CHANGELOG.md)). It runs
on macOS and Linux, and on Windows inside WSL; its installer fetches Python (3.10 or newer) by itself. It is installed
from its repository, https://github.com/robert-schmidt/fuze: see [Install](start/install.md).

## Where to go next

- [How following works](following.md): what the agent does with each message.
- [Install](start/install.md) and [First run in simulation](start/first-run.md).
