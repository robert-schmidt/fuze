# The bracket: take profit, stop loss, time limit

This page explains how every short-term call ends, on all ten markets alike. A **bracket** is the pair of exit levels set
around a call the moment it opens: a take profit above (for a long) and a stop loss below, or the other way round for a
short.

## The exits

| Exit | What ends the call | Distance |
|---|---|---|
| **Take profit** | Lighter's mid price touches a target in its favour | 2% (200 bps) from the call's price |
| **Stop loss** | Lighter's mid price touches a level against it | 2% (200 bps) from the call's price |
| **Time limit** | Neither has been touched | 24 hours after the call opened |

Whichever comes first ends the call, as does our manual stop. A call under 0.51 also ends when a call at 0.51 or more
takes its place on the market. The **call's price** (`px`) is Lighter's mid price when it opened. The take profit and stop
loss are fixed from it for the call's whole life: a repeat of the call changes neither them nor its end, and they never
move.

Where a market usually moves less than 2% in a day, most calls end by time. In our replay of up to 387 days that was 68% of
the calls on gold and 72% on a Nasdaq 100 fund, against 23% on silver, 24% on oil and 28% on Bitcoin. On those four
markets the price can also jump past a level when the exchange behind them reopens; a stop loss then ends the call at the
price of that moment, a take profit at its level ([Risks](../../risks.md#gold-silver-oil-and-the-nasdaq-100)).

Until 27 December 2026 the take profit was 1.5% away, the stop loss 1% and the time limit 8 hours, and a burst (a call
against the slow trend) had its stop loss at 0.8% and ended after 60 minutes if it was losing then. A call that was open
at the change keeps the levels and the end it opened with.

## Worked example

A short call opens at 60,000 with the default bracket:

- take profit at 58,800 (2% below),
- stop loss at 61,200 (2% above),
- ended at the mid price after 24 hours if the price is still between the two.

Its result is 200 bps at the take profit, -200 bps at the stop loss, or the move from 60,000 to the price at its end.

## Named levels, until 11 December 2026

Until 11 December 2026 a trade could name a stop level (the level whose loss proves it wrong) and a target level (where
the price was expected to go). The code then:

1. put the stop a few bps beyond the named level and the take profit a few bps in front of its target level;
2. kept the stop between 60 and 100 bps from the price, and the target between 100 and 400 bps;
3. never let the stop sit more than 1% from the call's price;
4. used the default distance for a level that is missing or on the wrong side of the price.

Since then no call names levels: each one uses the bracket above.

## Each agent's own bracket

A call's levels are measured from its price; an agent holds its own entries. At horizon 1 an agent rests its own take
profit and stop loss at the call's distances from its own average entry, and closes when the call ends. With the
moving stop on (the standard), once its position is 50 bps in profit its stop loss keeps 25 bps, at 80 bps it keeps
50, then 30 more every 30 bps, and it never moves back; a call opened in a busy, fast market has no moving stop. At
horizon 10 an agent follows our slow calls instead, which have no bracket: their own 15% trailing stop ends them, and
the agent's emergency stop rests on the exchange. See [How following
works](../../agent/following.md#5-take-profit-stop-loss-and-your-horizon).

What the moving stop costs: in our tests on coins, 2023 to 2026, it did not add money. A trade earned 0.5 to 1.5 bps less on
average, because some trades that would have reached their take profit are closed on the way. What it changes is how
trades end: 59% of them closed in profit instead of 43%.

Since agent 0.18.0 (25 December 2026) the moving stop does not run on a call that opened in a busy, fast market: its
market's activity and speed both 50 or more, which was about half of the calls on coins. There the moving stop closed
many trades early that went on to their take profit. The standard agent replayed on six years of our algorithm's calls
(January 2021 to December 2026), five coins on one account, the test written down before it ran:

| | Moving stop on every call | None on a call opened in a busy, fast market |
|---|---|---|
| Result, percent of the balance summed over the six years | -1,261 | -825, about a third less lost |
| Trades closed in profit | 60% | 48% |
| Worst day | -14.3% | -16.5% |

It lost less in each of the four periods tested. It wins less often, its worst day is a little deeper, and both ways lose
over the six years. Taking the moving stop off a random half of the calls instead gained about two thirds as much, so
most of the gain comes from having less moving stop at all.

## Why these distances

Until 27 December 2026 a stop loss was never more than 1% away. We tested 180 combinations of take profit, stop loss and
time limit on 77,615 of our algorithm's calls, January 2021 to December 2026, on 8 coins, the test written down before it
ran:

| | 1.5% / 1% / 8 hours, burst rules | 2% / 2% / 24 hours |
|---|---|---|
| Calls won | 37.3% | 50.4% |
| Average result a call, after 2 bps for costs | -1.7 bps | +0.5 bps |
| The standard agent on five coins, percent of the balance summed over the six years | -825 | +13 |
| Its worst day | -17.5% | -13.9% |

- It did better than the old distances in each of the four periods tested, by more than luck explains.
- It is not a profit: +0.5 bps a call is zero within luck, and we picked these distances on the same years we tested them
  on. About two thirds of the agent's gain is lower costs, from trading a third as much.
- **Summed percentages are not what a balance does.** A real balance compounds, and large swings eat it: with the same
  results the standard agent's balance ends 84% down after the six years (its worst fall 96%), not 13% up. An agent that
  only opens each call and holds it to its end, with no adds and no moving stop, ends 7% up with a worst fall of 81%; at
  twice the size it ends 95% down. These runs leave out the agent's daily loss stop.
- **At a higher risk per trade.** Those runs risked 1% a trade, the standard until 29 December 2026. At today's 2%, with
  the same exposure cap of 3, the standard agent ends 83% down, about the same, but its swings are far larger: 125 days
  cost 10% of the balance or more instead of 22, and its worst fall is 98%. With the cap raised to 6 as well, or at a 10%
  risk with a cap of 10, almost nothing of the balance is left.
- The share of calls won follows the distances, not the calls: the opposite side of every call won as often. A 0.5%
  take profit with a 2% stop loss won over 75% of the time and lost more money.
- Of about 70 exit variants tested before on 70,000 busy candles, none beat a fixed bracket; stops and targets at chart
  levels did not either. See [What the tests found](../../research/findings.md).

These runs took every call. The standard agent opens those whose chance of winning is 0.51 or more
(see [The chance of winning](algorithm.md#the-chance-of-winning)).

An entry loses the same at a stop 2% away as at one 1% away: the agent sizes it on that distance, so it is half as large.
An agent does not open a call whose stop loss is more than 2.5% from its price; before agent 0.21.0 the limit was 1.5%,
so an older agent opens none of the calls made since the change.

## In the signal

Each call carries its price, take profit and stop loss (`px`, `tp`, `sl`), fixed for its `id`, in Lighter's prices. An
agent places its own pair on its own exchange, so its position stays protected even when the agent or the signal is
down. See [Protocol, version 5](../../PROTOCOL.md).
