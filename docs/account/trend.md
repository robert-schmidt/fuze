# The slow trend and our slow calls

Until 6 December 2026 the account held, beside the short-term trades, a slow position in each coin that followed the
direction of the last weeks to months: the trend book. Since that day our account holds no slow position. Since
18 December 2026 the signal carries the side that slow rule holds on each coin as our **slow calls**, which an agent
follows at horizon 10. This page says what a slow call is, what the slow position was, why it stopped, and what the
tests found.

## Our slow calls (since 18 December 2026)

A slow call is the side our slow trend rule holds on a coin. The rule looks at the coin's price against its price 14,
30 and 60 days before, on hourly prices, decides every 4 hours, and calls the side most of the three agree on. It is
the same rule for every coin. There is at most one slow call per coin, and it lasts days to weeks. It ends at the
first of:

- the trend turning, or going flat;
- the coin's trend being judged too choppy to trust;
- the price being 15% worse than the best price since the call opened: its trailing stop, checked every hour. After a
  trailing-stop end there is no new slow call on that side of the coin until the trend has turned.

A slow call carries its coin, its id, its side, its confidence (0.50: slow calls are not measured), the price it opened at, `stop` (0.15: how far
behind the best price its trailing stop follows) and when it opened. It has no take profit, no stop loss price and no
repeats. Starting or ending one raises the signal's revision. Every field is in
[the protocol](../PROTOCOL.md#slow-calls).

An agent at horizon 10 follows the slow calls instead of the short-term ones: one entry per call, sized so that it
loses your risk per trade if the call ends 15% from your entry, held under the emergency stop alone and closed when the
call ends. See [How following works](../agent/following.md#5-take-profit-stop-loss-and-your-horizon). Our own account
stays at horizon 1: it follows the short-term calls and holds no slow position.

## What it was

Every 4 hours, for Bitcoin, Ether, HYPE, LIT and Solana, one rule for every coin:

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
6 December 2026 our account holds no slow position. An agent follows one kind of call, never both, so nothing nets: at
horizon 1 the short-term calls, at horizon 10 the slow calls (see
[Limits: Horizon](../agent/limits.md#horizon)).

The slow positions held that day were closed. Agents of version 0.10.0 ignore the trend part of the signal; agents of
0.9.x close theirs, because the signal's trend part is 0 on every coin from that day.

## What is left of it

The direction is still worked out every 4 hours, as an input the AI and our algorithm read (the "slow trend" in their
snapshot), and since 18 December 2026 it is published as the slow calls above. Our own account holds no position by it.

## What the tests found

In our tests it was the only part of the account that made money. On April 2020 to November 2026, with costs and funding,
the five-coin book at 1 times the balance a coin, sized once and with the trailing stop, returned 90% a year, with a
worst drop of 60% and a worst day of -31%. It beat every placebo we tried on Bitcoin and Ether, but its lookbacks sit on
a peak of past results, over the last three years its result is not statistically solid, and on HYPE, LIT and Monero it
could not be told from luck. Details: [What the tests found](../research/findings.md).

On hourly prices from 2023 to 13 December 2026, the rule as the slow calls run it, held at three quarters of the
balance per coin on our five coins with the 15% trailing stop and 1 bp a fill, made about 134 percentage points of the
balance a year before funding. 2025 was about flat, almost all of the result came from longs, a third of its positions
won, and the worst month lost about 47 points. That is a test on the history the rule's settings were chosen on, so
the future will be worse than that. At the standard risk per trade of 2% an agent at horizon 10 holds about 13% of its
balance on a coin, under a fifth of the size in that test. History is not a forecast, and there is no promise of
profit.
