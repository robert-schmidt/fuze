# The slow trend position (until 6 December 2026)

Until 6 December 2026 the account held, beside the short-term trades, a slow position in each coin that followed the
direction of the last weeks to months: the trend book. Since that day the account holds no slow position. This page
says what it was, why it stopped, and what is left of it.

## What it was

Every 4 hours, for Bitcoin, Ether, HYPE, LIT and Monero, one rule for every coin:

- **Direction:** the coin's return over the last 14, 30 and 60 days, each up (+1) or down (-1), averaged.
- **Size:** from 1 December 2026, 10% of the balance as margin at 10x: a position worth 1 times the balance, long above
  0, short below. From 4 December it was opened at that size and then held as opened.
- **Exits:** none of its own in the signal. It closed or turned when the trends turned, or after a 15% trailing stop
  (from 2 December); on the exchange it rested under an emergency stop about 20% from the price.
- **Held back:** a coin whose moves tend to snap back (its average variance ratio over 730 days under 0.85) held
  nothing; on 28 November 2026 that was Monero.

## Why it stopped

An exchange account holds one position per coin, at one leverage per coin (Lighter's documentation, checked on
6 December 2026: one signed position per market on an account, leverage set per market for the whole account). The slow
position and the short-term trades therefore netted on each coin: a short-term trade against the slow position only
shrank it, its stop loss covered only part of what the account held, and both sets of figures were hard to follow. Since
6 December 2026 the account holds the short-term trades alone, and each follower chooses how slow it is in its own
agent, with its [horizon](../agent/following.md#5-take-profit-stop-loss-and-your-horizon).

The slow positions held that day were closed. Agents of version 0.10.0 ignore the trend part of the signal; agents of
0.9.x close theirs, because the signal's trend part is 0 on every coin from that day.

## What is left of it

The direction is still worked out every 4 hours, as an input the AI and our algorithm read (the "slow trend" in their
snapshot). It holds no position and makes no orders.

## What the tests found

In our tests it was the only part of the account that made money. On April 2020 to November 2026, with costs and funding,
the five-coin book at 1 times the balance a coin, sized once and with the trailing stop, returned 90% a year, with a
worst drop of 60% and a worst day of -31%. It beat every placebo we tried on Bitcoin and Ether, but its lookbacks sit on
a peak of past results, over the last three years its result is not statistically solid, and on HYPE, LIT and Monero it
could not be told from luck. Details: [What the tests found](../research/findings.md). History is not a forecast.
