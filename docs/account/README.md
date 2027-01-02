# The calls and our own agents

This page explains where FUZE's calls come from, how each one opens and ends, and what our own agents do with them.
Our algorithm makes the calls. The signal publishes them, never anything of any account, and each follower's agent decides
by its own settings. We run agents of our own in public, which follow the calls like any other agent.

## What the calls are on

The calls are on **onchain perpetual futures** ("perps"). A perpetual future is a contract that tracks a market's price
with no expiry date. You can hold it **long** (you gain when the price rises) or **short** (you gain when it falls), and
with **leverage**: a position larger than the money set aside for it.

| Markets | Short-term calls | [Slow calls](trend.md) |
|---|---|---|
| The six coins: Bitcoin (BTC), Ether (ETH), HYPE, LIT, Solana (SOL), Zcash (ZEC) | yes | yes |
| Gold (XAU), silver (XAG), WTI oil (WTI): commodities | yes, since 2 January 2027 | no |
| The Nasdaq 100 (US100): a stock index | yes, since 2 January 2027 | no |

The list changes over time: [The markets it carries](../signal/README.md#the-markets-it-carries) has the current one.

## How a call opens, repeats and ends

Our server keeps the calls since 12 December 2026, with no money. The same rules hold on every market:

- **Open.** On each busy 5-minute candle our algorithm answers long, short or skip for that market. A side opens a call
  when the market has no open call, at Lighter's mid price then (the call's price, `px`). Its take profit and stop loss are
  both 2% from that price. The chance that it wins, as our model measures it, is its confidence, and each agent takes the
  calls at its lowest confidence or more.
- **Repeat.** Each later call on the same side adds 1 to the call's `repeats`, and changes neither its levels nor its
  end; on an open call at 0.51 or more, a less sure answer does not count. A call on the other side is ignored.
- **End.** At the first of: Lighter's mid price touching its take profit or stop loss; 24 hours after it opened; our
  manual stop; a call at 0.51 or more taking the place of an open call under 0.51 on the same market, at the price of that
  moment.

The details, and what holds a call back, are in [The short-term calls](short-term/README.md). On the six coins our
algorithm also [looks at all six at once](short-term/algorithm.md#all-six-coins-at-once), at most once every two hours.

Each call's opening and end are time-stamped in a Bitcoin block with OpenTimestamps. Its result is its own, in percent
from its price to where it ended: it won when it ended above its price for a long, below it for a short. Which calls the
public win rate counts is on [The public record](../record/README.md).

On the six coins the signal also carries our **slow calls**: the side our slow trend rule holds, for days to weeks,
ended by the trend turning or by a 15% trailing stop. An agent follows them at horizon 10, instead of the short-term
calls, and opens nothing on other markets then. See [The slow trend and our slow calls](trend.md).

## Our own agents

We run agents of our own on practice money, and all of them are in the
[FUZE Fellowship](https://fuze.trade/fellowship), marked as run by FUZE. They have no page or figures of their own
anywhere else: what you see of them is what any public agent shows, plus their balance in practice dollars, which no other
agent reports. Each name ends in where the agent trades: **(LIT)** on Lighter, **(HYPE)** on Hyperliquid. These are the
exchanges, not the coins LIT and HYPE. In simulation that means the exchange's trading fee and its leverage limits, at the
signal's prices. They run on the server that signs the signal, so each message reaches them a few milliseconds sooner than
it reaches you.

**Tests 21 to 26 follow only the markets outside the six coins**: gold, silver, WTI oil and the Nasdaq 100. All the others
follow the six coins or some of these, so their results say nothing about our calls on those four markets. Every call, on
every market, is in [the record of the calls](../record/README.md).

- **[FUZE standard](https://fuze.trade/fellowship/db43d9fdd2eb5c41)** trades what these docs call *our own account*.
  It runs the agent, version 0.30.1, with the standard settings below, except two: it was set up before the lowest
  confidence existed and opens every call, and since 1 January 2027 it adds by the repeat's own confidence. $1,000
  simulated from 12 December 2026, at the signal's prices.
- **FUZE test 1 to 10** (since 25 December 2026) run the same agent with something set differently: a lower or a higher
  risk, fewer coins, no adds, no moving stop, only busy or only quiet markets, a wait for a better price, the slow calls.
  Their results are there to be compared with FUZE standard's.
- **FUZE test 11: calls only** (since 29 December 2026) opens each short-term call once and holds it to the call's
  take profit, stop loss or end: no adds, no moving stop. It risks 1% a trade, times the factor for the call's
  confidence, so a position is 0.3 times its balance at 0.51 and 0.6 times at 0.52, and it holds at most five times
  its balance. To set yours the same way:
  `fuze limits --risk-per-trade 1 --max-adds 0 --trail off --max-x 5`.
- **FUZE test 12: surer calls only** (since 31 December 2026) opens a short-term call only at a confidence of 0.52 or
  more. Until 1 January 2027 it asked for 0.53, which no call had reached since we began to measure them on 31
  December, so it had opened none. It differs from test 13 in that one setting.
- **FUZE test 13: new agent settings** (since 31 December 2026) has every setting a new agent starts with, so it opens
  the calls at a confidence of 0.51 or more, about five a day (0.52 until the standard changed on 1 January 2027). It
  shows what an agent set up today does.
- **FUZE test 14: tuned settings** (since 1 January 2027) opens the calls at a confidence of 0.51 or more, about five
  a day, once each, and holds them to the call's take profit, stop loss or end: no adds, no moving stop. Risk per
  trade and exposure are the standard ones. These settings did best in a replay of our calls since 2022; the test
  shows whether they do so live. To set yours the same way:
  `fuze limits --confidence-min 0.51 --max-adds 0 --trail off`.
- **FUZE test 15 to 20 (HYPE)** (since 1 January 2027) trade on Hyperliquid. They take up the six tests with the best
  results of their first week: high risk, Bitcoin only, never adds, no moving stop, no Bitcoin and no Ether, calls
  only. Hyperliquid's fee, about 0.09% to open and close, is taken off their results. They open every call, at any
  confidence. For their first 40 minutes they asked for 0.53 or more, which no call had reached since we began to
  measure them on 31 December, so they had opened none. In a replay of our calls since 2022, Hyperliquid's fee makes
  all six lose when they open every call, so **expect them to lose**: they show what the fee does live.
- **FUZE test 21 to 26** (since 2 January 2027) follow only our calls on gold, silver, WTI oil and the Nasdaq 100, and hold
  at most 1 times their balance in them together, as every agent does. Test 21 has the settings a new agent starts with,
  except for its markets; test 22 opens every call; test 23 opens every call once, small (0.5% a trade), with no adds and
  no moving stop; test 24 follows the commodities alone, test 25 the index alone; test 26 is test 21 on Hyperliquid, whose
  fee there is about 0.18% to open and close in gold and 0.02% in the others. To follow these markets alone with yours:
  `fuze limits --markets commodity,index`. Six weeks bring too few calls to show a profit or its absence.
- **The short-term calls they follow changed on 27 December 2026**: take profit and stop loss 2% away, before 1.5% and
  1%. No balance was reset, so each result spans both rules (test 10 follows the slow calls, which did not change).
- **Their risk per trade went up on 29 December 2026**: 2% for FUZE standard and tests 3 to 10 (1% before), and 10%
  for test 2, the high risk (3% before). Test 1, the low risk, stays at 0.25%, and test 11 at 1%. No balance was reset.
- **Three that have stopped** stay in the list with their results, each named with the day it stopped.

Their trades are reported and time-stamped like any agent's (see [What your agent reports](../agent/sharing.md) and
[Proof of results](../record/proofs.md#an-agents-simulation-trades)).

The standard settings, which FUZE standard runs with two exceptions, the lowest confidence and the add rule:

| Setting | Standard value |
|---|---|
| Risk per trade | 2% of the balance (1% until 29 December 2026) |
| Adds per call | up to 3, so at most 4 entries |
| Add rule | only at a loss from its own average entry, never in profit. FUZE standard since 1 January 2027: when the repeat itself is measured at 0.50 or more, at a loss or less than 100 bps in profit, sized by the repeat's confidence ([Repeats and adding](short-term/adding.md)) |
| Moving stop | on, except on a call opened in a busy, fast market |
| Exposure cap | 3 times the balance |
| Daily loss stop | 10% of the balance in a UTC day |
| Horizon | 1, the scalper: our short-term calls |
| Lowest confidence | 0.51 for a new agent: about five calls a day. FUZE standard and tests 1 to 11 are at 0.50: every call, as every agent set up before version 0.24.0. Test 12 is at 0.52, tests 13 and 14 at 0.51, tests 15 to 20 at 0.50 |
| Markets | the six coins |

How it sizes each entry, when it adds, where it rests its own take profit and stop loss and how its moving stop climbs
is what every agent does: see [How following works](../agent/following.md), [Sizing](../agent/sizing.md) and
[Limits and safety switches](../agent/limits.md). An agent's result is not the calls' result: it enters at its own prices,
adds by its add rule, moves its own stop, and closes when a call ends.

## A picture with numbers

Our algorithm calls a short on Bitcoin at 60,000, confidence 0.52: take profit 58,800, stop loss 61,200. Our account,
with $1,000 and the standard risk per trade, opens one entry of $1,200 short (2% of $1,000 over the 2% stop distance, times
1.2 for confidence 0.52): a full stop loss would cost it $24. If our algorithm makes the call again, measured at 0.50
or more, while that short is at a loss or less than 1% in profit, it adds one more entry, sized by the repeat's
confidence; its own take profit and stop loss are then measured from its new average entry, while the call's stay
where they are. When the call ends, it closes what it still holds. The signal carries the call, never the $1,000. A
follower at another balance or risk holds the same call at its own size.

## Our previous account (25 November to 12 December 2026)

Until 12 December 2026 our account was traded by a program of its own, and the signal described that account's
positions. Its last test period started with $1,000 of practice money on 27 November 2026 and ended at $1,645.52 on 12
December. Its trades and their proofs stay in the record as history. How it traded, and how it held a slow trend position
beside the short-term trades until 6 December: [Our previous account](netting.md).

## What makes money, and what does not

Be clear about this before reading further: in our tests over three years of history of coins, the short-term trades lose
a little after costs. The slow trend was the only part that made money, in tests on the history its settings were
chosen on; our slow calls carry it, and our own account does not follow them. On gold, silver, oil and the Nasdaq 100
[our tests](../research/findings.md#gold-silver-oil-and-stock-indices) could not tell the result from zero. The
short-term calls keep running for practice and learning. See [Testing ideas before they go live](../research/README.md) and
[Why the short trades still run](../research/why-scalp.md).
