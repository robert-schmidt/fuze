# The slow trend position

This page explains the trend book: the slow part of the account that holds Bitcoin, Ether, HYPE, LIT and Monero (XMR) for days,
following the direction of the last weeks to months. One rule decides all five coins. In our tests it is the only part that made
money.

## The rule

Every 4 hours (00:00, 04:00, 08:00 ... 20:00 UTC), for each coin:

1. **Direction.** Look at the coin's return over the last 14, 30 and 60 days. Each one is up (+1) or down (-1). The
   direction is their average: +1 (all up), -1 (all down), or +1/3 or -1/3 when they disagree.
2. **Size.** Since 1 December 2026 each coin uses 10% of the balance as margin at 10x leverage: a position worth 1 times
   the balance, on the side of the direction (long when it is above 0, short below). The size does not depend on how
   strong the direction is, on the coin's volatility or on market mood. With all five coins on, the trend book holds up
   to 5 times the balance.
3. **No pacing.** Until 1 December 2026 the size was the direction times 0.5 divided by the coin's annualised 30-day
   volatility (at most 2), split five ways and paced by the daily Fear & Greed index. That sizing is retired.
4. **Sized once.** Since 4 December 2026 a position is opened at that size and then left as it was opened: nothing is
   bought or sold while the side holds, so its entry is the price it was opened at. It changes when the side turns, when
   it closes, or if the balance falls so far that it is worth more than twice its size, when it is cut back. Before
   4 December the position was brought back to 1 times the balance every 4 hours, which sold more after a fall and
   bought back after a bounce, so the average entry drifted away from the opening price.
5. **A coin that snaps back holds nothing.** Once a day, at the first check after midnight UTC, each coin is measured the
   same way: over its last 730 days, did its moves over 2, 5, 10 and 20 days travel as far as single days would add up to,
   or did they tend to turn back? The measure is the average variance ratio at those four spans: 1 means neither, below 1
   the moves snap back, above 1 they continue. Below 0.85 the trend rule is held back on that coin: it holds no trend
   position there, and its slot stays as cash (the other coins keep their size). A coin with less than 730
   days of prices, or whose prices cannot be read that day, follows the rule as in steps 1 to 4. On 28 November 2026 this
   holds Monero back (0.805); Bitcoin (0.95) and Ether (1.01) trade, and HYPE and LIT do not yet have 730 days.

The direction rule and its lookbacks were frozen when it went live. They are not tuned to recent results.

## Worked example

Balance $1,000. Bitcoin is down over 14 and 30 days and up over 60, so the direction is -1/3: short. Margin 10% of the
balance is $100, at 10x a short worth $1,000 (x = -1) when it opens. If Bitcoin then falls 10%, the same units are worth
$900 and nothing is traded. Ether is up over all three, so it is long $1,000. Monero is held
back (step 5), so it holds nothing.

## What it is like to hold

- Positions last days to weeks, and their size in coins stays the same while they last.
- In history about one position in four made money; a few large ones carried the result.
- At this size the swings are large. On April 2020 to November 2026, with costs and funding, the five-coin book at 1 times
  the balance a coin, sized once and with the trailing stop below, returned 90% a year, with a worst drop of 60% and a
  worst day of -31%. Re-sized every 4 hours, as it was before 4 December 2026, the same history returned 73% a year with
  a worst drop of 67%; without the trailing stop 27.5% a year with a worst drop of 96%. The earlier volatility sizing
  returned 28.9% a year, with a worst drop of 13%.
- It needs to be judged over months, not days.

## What the tests found, and what they do not say

The rule beat every placebo we tried (shifted, flipped and random versions) on Bitcoin and Ether, with costs and funding
included, and it also made money on a stretch of history that was never looked at while building it. But the lookback
lengths sit on a peak of past results, Bitcoin and Ether were chosen after another coin failed, and over the last three
years the result is not statistically solid. HYPE and LIT joined on 28 November 2026, each coin now getting a quarter
of the book: their history is short (HYPE 22 months, LIT 9), and on it the rule's result on each cannot be told from
luck. Monero joined the same evening, and each coin now gets a fifth of the book. On Monero's almost seven years of
prices this rule lost about 9% a year, and its timing did no better than chance. No coin gets a rule of its own. We then tested 53
ways to let each coin's numbers adapt to its own history, 31 with the same numbers for every coin and 22 fitted coin by
coin: none beat the rule. Fitting coin by coin did worse than borrowing another coin's numbers. The least bad form is
step 5, holding back a coin whose moves snap back, and it was added on 28 November 2026: on our five coins in 2024 to 2026
it returned about the same as the rule (60% a year either way, worst drop 23% against 25%) and on 18 coins we do not trade
a little less. It is a brake on a coin the rule does not suit, not a gain. With five coins the Bitcoin and Ether parts are two fifths of the size they had with two
coins. History is not a forecast. Details: [What the tests found](../research/findings.md).

We also tested giving the rule a stop of its own: a stop that follows the price 2 to 5 daily ranges behind, a breakout
version of the rule, adding in steps, and cutting the size after losses. Chosen on 2020 to 2023 and judged on 2024 to
2026, none beat the rule as it is. The rule returned 65% a year in the first period and 50% in the second, with a
worst drop of 29% in both; the best following stop returned 37% and 40%. That was at the earlier volatility
sizing. At 1 times the balance a coin a 15% trailing stop did help, see [In the account](#in-the-account).

## In the account

The trend book is one of the [two books](README.md). How its position combines with the short-term trades is on
[How the two books become one account](netting.md). The trend part has no take profit. It has one exit
besides the rule: a trailing stop. Once an hour the price is compared with the best price since the position opened;
15% worse closes it, and the coin stays out on that side until a 4-hour decision shows it flat or the other way. In a
pre-registered test of 23 exits (take profits from 10% to 50%, trailing stops from 10% to 30%, stop losses and a
half-size rule after a drop), chosen on 2020 to 2023 and checked on 2024 to November 2026, this one did best. No take
profit fixed the worst drop. On the exchange it rests under an emergency stop, about 20% from the price, which is moved as the
price moves and fills only when nothing is there to move it. See
[the emergency stop](../agent/following.md#6-the-emergency-stop).
