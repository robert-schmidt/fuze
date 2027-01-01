# Our own algorithm

This page describes the hand-written algorithm that makes most of our calls. It is the AI's playbook cut down to what our measurements support. The rules have no fitted weights; the
chance that each call wins is learned (below). Since 11 December 2026 it makes the calls FUZE
publishes; since 1 January 2027 an AI model makes some of them, a few times a day ([Who decides](who-decides.md)).

## Why it exists

The AI's calls were measured and found to add nothing over simple rules (see [What the AI is shown and asked](ai.md)).
So we wrote the rules down. The algorithm answers in under a millisecond, costs nothing to run, and gives the same
answer to the same snapshot every time, which makes it testable on years of history.

## The rules, in words

| Question | Rule | Why |
|---|---|---|
| Which side | The slow trend's side. If the slow trend is unknown: the side that at least two of the 1-hour, 4-hour and 1-day structures point to, with none pointing the other way. Otherwise no trade | The slow trend is the only input that beat a coin flip in 2023 to 2026 |
| When to enter | A busy candle **with** the trend that kept most of its move (closed in the trend-side half of its range), or a candle of either colour **pushed back with the trend** from a new 1-hour extreme (a rejected spike) | This is where the AI traded too |
| Burst | A busy candle **against** the trend that kept its move is traded its own way when the last 24 hours, the last hour and the last 15 minutes all moved that way too. Its take profit, stop loss and end are those of any other call (until 27 December 2026: a nearer stop loss, and out after an hour at a loss) | Since 11 December 2026 the last 24 hours must agree: on 8 coins from 2023 to 2026, the bursts against the day's move lost in every period and on every coin |
| When to wait | A spike against the trend that held without the day, the hour and the 15 minutes behind it, a with-trend candle pushed back from its own new extreme, or a with-trend candle that gave most of its move back | |
| Halt | An economic release within 10 minutes, stale data, or $1 million or more of liquidations against the trade in the last minute | The AI's danger list, where it can be stated as a number |
| Open call | The same side again: the call's `repeats` rises by one, its levels and end stay (each agent decides from its own add rule whether to add). The other side: ignored. A call at 0.51 or more takes the place of an open call under 0.51 | Reversing measured about 13 bps worse than holding |
| Stop and target | Names no levels, so the default bracket applies: stop and target both 2% from the call's price | Named levels pulled the stop toward the price and closed winners early |
| Confidence | The chance of winning our model measures when the call opens, 0.50 at the least | See [The chance of winning](#the-chance-of-winning) |

It also writes a market read in plain words (trend, how many timeframes agree, the day's move, the share of buyers in
the last candle), like the AI's mood summary.

## The chance of winning

Since 31 December 2026 a model, learned from six years of our algorithm's calls, measures for each new call the chance
that it wins: that it ends in its own direction. With take profit and stop loss both 2% away that is close to a coin
flip. Every call the rules find is made, about fifteen to twenty a day over the six coins; few are over 0.56 and almost
none reach 0.60. The number is the call's confidence, fixed for its `id` and part of its time-stamped opening; at 0.50
or under it is carried as 0.50. Each agent takes the calls at its lowest confidence or more: the standard, 0.51, is
about five a day. Slow calls are not measured.

The same model measures the calls of the AI: the chance is that of the side it names. What the AI says about its own
chances is kept and graded, and not used. Since 1 January 2027 a second, small number is learned from comparing the two
(see [In shadow](../../research/shadow.md#what-our-algorithm-learns-from-the-ai)); it can move a chance by 0.02 at most.

In a test on history since 2022, on five of our coins, calls at 0.51 or more won 52.2% and all calls 50.2%. A test on history is no promise. Over any 100 calls the share won
can be anywhere from about 45% to 59%.

## An example

The slow trend reads -1 (down). A 5-minute candle closes down on 2.4 times the average volume and near its low. The
algorithm answers: short, "Down candle on 2.4x volume with the slow trend, closed near its low: short.
Stop 200 bps, target 200 bps from the entry." If the model puts its chance of winning at 0.54, the call opens
with confidence 0.54, and the standard agent opens it.

If instead the candle had spiked up and held, it waits. If it had spiked up to a new 1-hour high and been pushed back
down, it shorts: a rejected spike with the trend.

## What it is not

- Not a discovery. On three years of history it loses after costs at Hyperliquid's fees (about -9 bps per dollar
  traded) and is close to zero at Lighter's costs (no trading fee on a standard account, only the spread). See [What the tests found](../../research/findings.md).
- Not tuned. Filters get added only when a history test or the live scorecard shows they win, and none has.
- Not secret logic hidden behind the words above: this table is how it answers. After an answer the
  server opens no call while another coin opened one on the same side less than 15 minutes earlier, and a coin pauses
  for a short time after a stop loss or three losing calls in a row. A call at 0.51 or more is held back only by what
  other such calls did.
