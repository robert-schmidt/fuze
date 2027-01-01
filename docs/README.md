# FUZE

FUZE publishes signed trading calls on Bitcoin, Ether, HYPE, LIT, Solana (SOL) and Zcash (ZEC) perpetual futures. The
list of coins changes over time: some are added, some removed. Each call is one coin, long or short, with a confidence
from 0.50 to 1, the price it opened at, the take profit and stop loss it set then, and how many times our algorithm has
made it; never an amount, and nothing of any account. Since 18 December 2026 it also publishes our slow calls: per coin,
the side our slow trend rule holds, for days to weeks. This page says what FUZE is, who it is for, what can go wrong,
and how the rest of these docs are laid out.

Our algorithm makes the calls, a few times a day an AI model makes them instead (see [Who decides](account/short-term/who-decides.md)), and each call's own result, time-stamped in a Bitcoin block, is the public record. We
also run agents of our own in public, on practice money, marked as run by FUZE in the [FUZE Fellowship](https://fuze.trade/fellowship): one,
FUZE standard, has the standard settings, and twenty tests each have something set differently. Your agent reads each call and decides by your own settings whether to
open, add, turn or close, how big, and where its own take profit and stop loss rest.

The name stands for **F**utures signals, **U**ser-side, **Z**ero-custody **E**xecution: we publish the calls, your own
computer does the trading, and nobody but you holds your money or your keys.

## Vibe trading, in two honest sentences

You tell your AI coding tool (Claude Code, Codex, GitHub Copilot or Cursor), in plain words, "follow the FUZE signal,
risking 2% of my balance per trade", and it installs and sets up the agent for you. It does the setup and can explain
what the agent is doing; it does not make the trades win, and anything that raises your risk is typed by you, in your
own terminal, or asked of your AI tool.

## The three parts

| Part | What it is | Where |
|---|---|---|
| The signal | Our calls (side, confidence, the price it opened at, take profit, stop loss, how many times it was made; never a size), published every few seconds with a digital signature, free and public | [The signal](signal/README.md) |
| The track record | Where the calls come from and how their results are kept: our algorithm makes them on Bitcoin, Ether, HYPE, LIT, Solana (SOL) and Zcash (ZEC) perpetual futures, each with a take profit and stop loss fixed when it opens, and each call's opening and end are time-stamped. Our own agents run in public on practice money, one of them with the standard settings | [The calls and our own agents](account/README.md), [The public record](record/README.md) |
| The agent | A small program on your computer that checks the signature and decides on each call on your own account: it opens, adds, turns and closes, sizing each entry from your own risk per trade, inside the limits you set, on Lighter or Hyperliquid, as a scalper on our short-term calls or slow on our slow calls (its horizon). An MCP server lets your AI coding tool watch it and make it safer; raising risk is your call, typed yourself or asked of your AI tool | [Part 2](agent/README.md) |

## What it costs

Nothing. The signal is free and public, the agent is open source (MIT licence), and FUZE takes no fee and no share of
anything. Exchange fees and funding on your own trades are your own: Hyperliquid takes a trading fee on every order,
Lighter takes none from a standard account.

## Who it is for

- People who are comfortable with a terminal and an AI coding tool, and want to see how a trading account works in
  the open: every rule, every test that failed, every trade.
- People willing to start on a simulated account with no money, and to stay there until they understand what they see.

It is not for anyone looking for income, and not for money you need. FUZE gives no advice and knows nothing about your
situation.

## The risks, up front

- **The calls can lose, and so can you.** Your agent decides on our calls by your own settings, so your result is your
  own. When the calls lose, the ones your agent followed lose too.
- **Our own tests say the short-term trades lose a little after costs.** On three years of history no short-term rule
  we tried beat trading costs. Only the slow trend made money in those tests, on the history its settings were chosen
  on; the signal carries it as our slow calls since 18 December 2026, and FUZE standard, our own agent with the
  standard settings, does not follow them. Past
  results promise nothing.
- **Futures use leverage.** You can lose everything you put in, and faster than you expect.
- **Start small, in order.** Simulation first, then your exchange's testnet with small sizes; mainnet stays locked on
  each machine until that machine has passed the testnet rehearsal, and until FUZE's proven calls have made money after
  costs by more than luck explains.

The full list is on [Risks, plainly](risks.md). Read it before anything else.

## Where to start

- To understand what you would be following: [The signal](signal/README.md), then where the calls come from:
  [The calls and our own agents](account/README.md).
- To check the signal yourself: [Verifying a message yourself](signal/verify.md).
- To try the agent with no money: [Install](agent/start/install.md), then
  [First run in simulation](agent/start/first-run.md).
- To set up an exchange: [Lighter](lighter-setup.md) or [Hyperliquid](hyperliquid-setup.md).
- For the words used here: [Glossary](terms.md).

FUZE is not affiliated with Lighter, Hyperliquid, Anthropic or any exchange or AI tool named in these docs.

fuze.trade and this documentation site count their visits with Google Analytics. The agent itself contains no analytics:
what it sends is listed in [What your agent reports](agent/sharing.md).
