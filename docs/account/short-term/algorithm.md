# Our algorithm

This page describes our algorithm: the rules it uses on a busy candle on any of the ten markets, its look at all six
coins at once, how the chance that each call wins is measured, and what holds a call back. The rules have no fitted
weights; the chance is learned (below).

## Why rules

The rules are the part of our playbook that our measurements support, written down. They answer in under a
millisecond, cost nothing to run, and give the same answer to the same snapshot every time, which makes them testable
on years of history.

## The rules, in words

| Question | Rule | Why |
|---|---|---|
| Which side | The slow trend's side. If the slow trend is unknown: the side that at least two of the 1-hour, 4-hour and 1-day structures point to, with none pointing the other way. Otherwise no trade | The slow trend is the only input that beat a coin flip in 2023 to 2026, on coins |
| When to enter | A busy candle **with** the trend that kept most of its move (closed in the trend-side half of its range), or a candle of either colour **pushed back with the trend** from a new 1-hour extreme (a rejected spike) | The candle picks the moment, the trend picks the side |
| Burst | A busy candle **against** the trend that kept its move is traded its own way when the last 24 hours, the last hour and the last 15 minutes all moved that way too. Its take profit, stop loss and end are those of any other call (until 27 December 2026: a nearer stop loss, and out after an hour at a loss) | Since 11 December 2026 the last 24 hours must agree: on 8 coins from 2023 to 2026, the bursts against the day's move lost in every period and on every coin |
| When to wait | A spike against the trend that held without the day, the hour and the 15 minutes behind it, a with-trend candle pushed back from its own new extreme, or a with-trend candle that gave most of its move back | |
| Halt | A US economic release of high impact less than 15 minutes away, before or after it; stale data; on the six coins $1 million or more of liquidations against the trade in the last minute | Moments when a new entry is dangerous, each stated as a number |
| Open call | The same side again: the call's `repeats` rises by one (on an open call at 0.51 or more, only when the new answer is at 0.51 or more too), its levels and end stay. The other side: ignored. A call at 0.51 or more takes the place of an open call under 0.51 | Reversing measured about 13 bps worse than holding |
| Stop and target | Names no levels, so the default bracket applies: stop and target both 2% from the call's price | Named levels pulled the stop toward the price and closed winners early |
| Confidence | The chance of winning our model measures when the call opens, 0.50 at the least | See [The chance of winning](#the-chance-of-winning) |

It also writes a market read in plain words: the trend, how many timeframes agree, the day's move and the share of
buyers in the last candle.

## All six coins at once

Since 1 January 2027 our algorithm also looks at all six coins together, at most once every two hours: when the rules
name a side on a coin that has no open call. It names a side for each coin, and every coin without an open call opens
that side as its call, at the price then, with the same take profit, stop loss and end as any other call. When the look
gives no side, the rules' side is the call. For a coin that has an open call the side is only graded: it adds no repeat
and does not take that call's place.

This look weighs more than the table above: for each coin 60 days of daily candles, 4-hour and 1-hour candles, the price
action on five timeframes, the slow trend, funding, open interest, positioning and how its last calls ended, and for all
of them the US stock index futures and the next economic release. So a side it names can differ from the table's, and
several coins can open a call at the same moment.

The tests on history in these docs replay the rules in the table, not this look. Whether it calls better than they do is
measured live.

## On gold, silver, oil and the Nasdaq 100

These four carry our calls since 2 January 2027, by the rules in the table, with the same take profit, stop loss and end,
and with the chance of winning measured by the same model. What is different:

- **Closed candles are all the rules read there:** 5-minute candles for the trigger and the last moves, hourly ones for the
  slow trend. On the six coins these alone gave the same side on 99.5% of 4,940 answers. Liquidations are not read, and
  without a known slow trend there is no call.
- **No look at all six coins at once, and no slow calls.**
- **The calls go on at night and on weekends,** while the exchange behind the market is closed. When it reopens the price
  can jump past the stop loss: see [Risks](../../risks.md#gold-silver-oil-and-the-nasdaq-100).
- **The pause around US economic releases is the same,** and counts releases rated as high impact only. The weekly report
  on US oil stocks is rated low, so calls on oil go on through it.
- **One bet per call holds among markets of one type:** a call on gold can hold back one on silver or oil, not one on the
  Nasdaq 100 or on a coin.

## The chance of winning

Since 31 December 2026 a model, learned from six years of our algorithm's calls on coins, measures for each new call the
chance that it wins: that it ends in its own direction. With take profit and stop loss both 2% away that is close to a
coin flip. Every call our algorithm finds is made; few are over 0.56 and almost none reach 0.60. The number is the call's
confidence, fixed for its `id` and part of its time-stamped opening; at 0.50 or under it is carried as 0.50. Each agent
takes the calls at its lowest confidence or more: the standard, 0.51, is about five a day on the six coins. Slow calls are
not measured.

The look at all six coins can move that chance a little. Every side it names is graded by the rule of our calls, and
from the results one small number is learned: how much more, or less, often those sides win than the model measured.
For four hours after a look, the chance of a new call on the side it named moves by that number, and of one on the other
side by as much the other way. The number started at zero and can never move a chance by more than 0.02.

In a test on history since 2022, on five of our coins, calls at 0.51 or more won 52.2% and all calls 50.2%. A test on
history is no promise. Over any 100 calls the share won can easily be anywhere from about 42% to 62%.

## An example

The slow trend reads -1 (down). A 5-minute candle closes down on 2.4 times the average volume and near its low. The
rules answer: short, "Down candle on 2.4x volume with the slow trend, closed near its low: short.
Stop 200 bps, target 200 bps from the entry." If the model puts its chance of winning at 0.54, the call opens
with confidence 0.54, and the standard agent opens it.

If instead the candle had spiked up and held, the rules wait. If it had spiked up to a new 1-hour high and been pushed back
down, they short: a rejected spike with the trend.

## What holds a call back

- **One bet per call.** No call opens while another market opened one on the same side less than 15 minutes earlier: one
  answer that picks several markets the same way is one bet. On the 98 trades from 28 November to 2 December 2026, 14 of 21
  such groups all won or all lost together. The six coins are one group, commodities another, stock indices a third. A call
  at 0.51 or more is held back only by another such call, and the calls of a look at all six coins are not held back.
- **The halts in the table.** They hold back every call, those of a look at all six coins too, and a repeat as well.

## What it is not

- Not a discovery. On three years of history of coins its rules lose after costs at Hyperliquid's fees (about -9 bps per
  dollar traded) and come out close to zero at Lighter's costs (no trading fee on a standard account, only the spread).
  See [What the tests found](../../research/findings.md).
- Not tuned. A filter gets added to the rules only when a history test or the live scorecard shows that it helps.
