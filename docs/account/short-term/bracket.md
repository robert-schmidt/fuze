# The bracket: take profit, stop loss, time limit

This page explains how every call ends. A **bracket** is the pair of exit levels set around a call the moment it opens:
a take profit above (for a long) and a stop loss below, or the other way round for a short.

## The exits

| Exit | What ends the call | Distance |
|---|---|---|
| **Take profit** | Lighter's mid price touches a target in its favour | 1.5% (150 bps) from the call's price |
| **Stop loss** | Lighter's mid price touches a level against it | 1% (100 bps) from the call's price, and never more; a burst's at 0.8 of the distance |
| **Time limit** | Neither has been touched | 8 hours after the call opened |
| **Burst exit** | A burst (a call against the slow trend) is losing | 60 minutes after it opened, checked once |

Whichever comes first ends the call, as does our manual stop. The **call's price** (`px`) is Lighter's mid price when
it opened. The take profit and stop loss are fixed from it for the call's whole life: a repeat of the call changes
neither them nor its end, and they never move.

## Worked example

A short call opens at 60,000 with the default bracket:

- take profit at 59,100 (1.5% below),
- stop loss at 60,600 (1% above), or 60,480 for a burst (0.8%),
- ended at the mid price after 8 hours if the price is still between the two.

Its result is 150 bps at the take profit, -100 bps at the stop loss, or the move from 60,000 to the price at its end.

## When the decider names levels

The AI may name a stop level (the level whose loss proves it wrong) and a target level (where it expects the price to
go). The code then:

1. puts the stop a few bps beyond the named level and the take profit a few bps in front of its target level;
2. keeps the stop between 60 and 100 bps from the price, and the target between 100 and 400 bps;
3. never lets the stop sit more than 1% from the call's price;
4. uses the default distance for a level that is missing or on the wrong side of the price.

Our algorithm names no levels, so its calls always use the default bracket.

## Each agent's own bracket

A call's levels are measured from its price; an agent holds its own entries. At horizon 1 an agent rests its own take
profit and stop loss at the call's distances from its own average entry, and closes when the call ends. With the moving
stop on (the standard), once its position is 50 bps in profit its stop loss keeps 25 bps, at 80 bps it keeps 50, then
30 more every 30 bps, and it never moves back; a call opened in a busy, fast market has no moving stop. At horizon 10 an agent follows our slow calls instead, which have no
bracket: their own 15% trailing stop ends them, and the agent's emergency stop rests on the exchange. See
[How following works](../../agent/following.md#5-take-profit-stop-loss-and-your-horizon).

What the moving stop costs: in our tests on 2023 to 2026 it did not add money. A trade earned 0.5 to 1.5 bps less on
average, because some trades that would have reached their take profit are closed on the way. What it changes is how
trades end: 59% of them closed in profit instead of 43%.

Since agent 0.18.0 (25 December 2026) the moving stop does not run on a call that opened in a busy, fast market: its
coin's activity and speed both 50 or more, which is about half of the calls. There the moving stop closed many trades
early that went on to their take profit. The standard agent replayed on six years of our algorithm's calls (January 2021
to December 2026), five coins on one account, the test written down before it ran:

| | Moving stop on every call | None on a call opened in a busy, fast market |
|---|---|---|
| Result, percent of the balance summed over the six years | -1,261 | -825, about a third less lost |
| Trades closed in profit | 60% | 48% |
| Worst day | -14.3% | -16.5% |

It lost less in each of the four periods tested. It wins less often, its worst day is a little deeper, and both ways lose
over the six years. Taking the moving stop off a random half of the calls instead gained about two thirds as much, so
most of the gain comes from having less moving stop at all.

## Why the stop is never beyond 1%

At high leverage a position is liquidated after a move not much larger than that: by our own rough arithmetic, a 40x
Bitcoin position held on its own (isolated margin) on Lighter would start to be liquidated after a move of about 1.3%
against it, since Lighter's maintenance margin for Bitcoin is 1.2%
(https://docs.lighter.xyz/trading/contract-specifications.md). It is also a rule we keep on purpose: cut losses short.
An agent does not open a call whose stop loss is more than 1.5% from its price.

## Why these distances

- A 1.5% / 1% bracket with an 8-hour limit was the only bracket in our tests that was not clearly negative at
  Lighter's costs (no trading fee on a standard account, only the spread) when trading on the side of the slow trend. It is still not positive.
- Of about 70 exit variants tested on 70,000 busy candles, none beat it per trade; stops and targets at chart levels
  did not either. See [What the tests found](../../research/findings.md).
- A high win rate on its own is not an edge: a 0.2% take profit with a 0.8% stop wins 70% of the time and still lost
  about 8 bps a trade after costs.

## In the signal

Each call carries its price, take profit and stop loss (`px`, `tp`, `sl`), fixed for its `id`, in Lighter's prices. An
agent places its own pair on its own exchange, so its position stays protected even when the agent or the signal is
down. See [Protocol, version 5](../../PROTOCOL.md).
