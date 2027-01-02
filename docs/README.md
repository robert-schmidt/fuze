# FUZE

FUZE publishes signed trading calls on ten onchain markets: Bitcoin, Ether, HYPE, LIT, Solana, Zcash, gold, silver, WTI
oil and the Nasdaq 100. All ten are traded as onchain perpetual futures on Lighter and Hyperliquid, around the clock. A
perpetual future is a contract without an end date that follows a price. The list of markets changes over time; the
current one is on [The markets it carries](signal/README.md#the-markets-it-carries).

Each call is one market, long or short, with a confidence from 0.50 to 1, the price it opened at, the take profit and
stop loss it set then, and how many times our algorithm has made it; never an amount, and nothing of any account. These
are our short-term calls. On the six coins (Bitcoin, Ether, HYPE, LIT, Solana and Zcash) we also publish **slow calls**:
the side our slow trend rule holds, for days to weeks.

Our algorithm makes the calls, and each short-term call's own result, time-stamped in a Bitcoin block, is the public
record. Your agent reads each call and decides by your own settings whether to open, add, turn or close, how big, and
where its own take profit and stop loss rest. We also run agents of our own in public, on practice money, marked as run by
FUZE in the [FUZE Fellowship](https://fuze.trade/fellowship): FUZE standard has the standard settings, apart from two
exceptions, and twenty-six tests each have something set differently.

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
| The signal | Our calls, published every few seconds with a digital signature, free and public | [The signal](signal/README.md) |
| The track record | Where the calls come from, how each call's opening, end and result are time-stamped and kept, and how our own agents do on practice money | [The calls and our own agents](account/README.md), [The public record](record/README.md) |
| The agent | A small program on your computer that checks the signature and decides on each call on your own account, on Lighter or Hyperliquid. It sizes each entry from your own risk per trade, inside the limits you set, and follows our short-term calls or our slow calls (its horizon). It starts with the six coins; gold, silver, oil and the Nasdaq 100 it follows when you choose their type. An MCP server lets your AI coding tool watch it and make it safer; raising risk is your call, typed yourself or asked of your AI tool | [Part 2](agent/README.md) |

## What it costs

Nothing. The signal is free and public, the agent is open source (MIT licence), and FUZE takes no fee and no share of
anything. Exchange fees and funding on your own trades are your own: Hyperliquid takes a trading fee on every order,
Lighter takes none from a standard account.

## Who it is for

- People who are comfortable with a terminal and an AI coding tool, and want to see how a trading account works in
  the open: the rules, the tests that failed, the trades.
- People willing to start on a simulated account with no money, and to stay there until they understand what they see.

It is not for anyone looking for income, and not for money you need. FUZE gives no advice and knows nothing about your
situation.

## The risks, up front

- **The calls can lose, and so can you.** Your agent decides on our calls by your own settings, so your result is your
  own. When the calls lose, the ones your agent followed lose too.
- **Our own tests say the short-term trades lose a little after costs.** On three years of history of coins no short-term
  rule we tried beat trading costs. Only the slow trend made money in those tests, on the history its settings were
  chosen on; our slow calls carry it, and FUZE standard does not follow them. Past results promise nothing.
- **Gold, silver, oil and the Nasdaq 100 can jump.** The markets behind them close at night and on weekends. When they
  reopen, the price can jump past your stop loss.
- **Futures use leverage.** You can lose everything you put in, and faster than you expect.
- **Start small, in order.** Simulation first, then your exchange's testnet with small sizes; mainnet, with real
  money, is your own choice after that, and stays locked on each machine until that machine has passed the testnet
  rehearsal.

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
