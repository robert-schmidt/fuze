# The slow trend position

This page explains the trend book: the slow part of the account that holds Bitcoin, Ether, HYPE, LIT and Monero (XMR) for days,
following the direction of the last weeks to months. One rule decides all five coins. In our tests it is the only part that made
money.

## The rule

Every 4 hours (00:00, 04:00, 08:00 ... 20:00 UTC), for each coin:

1. **Direction.** Look at the coin's return over the last 14, 30 and 60 days. Each one is up (+1) or down (-1). The
   direction is their average: +1 (all up), -1 (all down), or +1/3 or -1/3 when they disagree.
2. **Size.** The position is the direction times a volatility adjustment: 0.5 divided by the coin's annualised 30-day
   volatility, at most 2. Calm markets get larger positions, wild ones smaller. The result is split five ways, one
   fifth for each coin.
3. **Mood.** The size is then paced by the daily Fear & Greed index (0 to 100). In extreme fear (below 25) longs are
   1.5 times larger and shorts half the size; in extreme greed (above 75) shorts are 1.5 times larger and longs half.
   In between, nothing changes.
4. **Only meaningful changes.** The account moves to the new size only when the change is at least 5% of the balance,
   or the side flips.
5. **A coin that snaps back holds nothing.** Once a day, at the first check after midnight UTC, each coin is measured the
   same way: over its last 730 days, did its moves over 2, 5, 10 and 20 days travel as far as single days would add up to,
   or did they tend to turn back? The measure is the average variance ratio at those four spans: 1 means neither, below 1
   the moves snap back, above 1 they continue. Below 0.85 the trend rule is held back on that coin: it holds no trend
   position there, and its fifth of the size stays as cash (the other coins keep their fifth). A coin with less than 730
   days of prices, or whose prices cannot be read that day, follows the rule as in steps 1 to 4. On 28 November 2026 this
   holds Monero back (0.805); Bitcoin (0.95) and Ether (1.01) trade, and HYPE and LIT do not yet have 730 days.

The rule and its settings were frozen when it went live. They are not tuned to recent results.

## Worked example

Balance $1,000. Bitcoin is down over 14, 30 and 60 days, so the direction is -1. Its 30-day volatility is 50% a year,
so the adjustment is 0.5 / 0.5 = 1. Split over five coins: -1 times 1 divided by 5 = -0.2, a short worth $200. The Fear &
Greed index is 20 (extreme fear), so the short is halved: -0.1, a short worth $100.

## What it is like to hold

- Positions last days (about five on average in history) and change size every 4 hours.
- In history about one position in four made money; a few large ones carried the result.
- It went through drops of about 30% and long stretches below its previous high. It needs to be judged over months,
  not days.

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
worst drop of 29% in both; the best following stop returned 37% and 40%. So the rule keeps no stop of its own.

## In the account

The trend book is one of the [two books](README.md). How its position combines with the short-term trades is on
[How the two books become one account](netting.md). The trend part has no take profit or stop loss: the rule above
is its only exit. On the exchange it rests under an emergency stop, about 20% from the price, which is moved as the
price moves and fills only when nothing is there to move it. See
[the emergency stop](../agent/following.md#6-the-emergency-stop).
