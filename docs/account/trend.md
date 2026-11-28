# The slow trend position

This page explains the trend book: the slow part of the account. It holds Bitcoin, Ether, HYPE and LIT for days, following the
direction of the last weeks to months. On Monero (XMR) it holds a reversal position instead: after an unusually large day it takes
the other side for one day, otherwise it holds nothing (see [Monero: the reversal rule](#monero-the-reversal-rule)). In our tests it is
the only part that made money.

## The rule

Every 4 hours (00:00, 04:00, 08:00 ... 20:00 UTC), for Bitcoin, Ether, HYPE and LIT:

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
prices this rule lost about 9% a year, and its timing did no better than chance, so Monero takes the reversal rule
below. With five coins the Bitcoin and Ether parts are two fifths of the size they had with two coins. History is not a forecast. Details: [What the tests found](../research/findings.md).

We also tested giving the rule a stop of its own: a stop that follows the price 2 to 5 daily ranges behind, a breakout
version of the rule, adding in steps, and cutting the size after losses. Chosen on 2020 to 2023 and judged on 2024 to
2026, none beat the rule as it is. The rule returned 65% a year in the first period and 50% in the second, with a
worst drop of 29% in both; the best following stop returned 37% and 40%. So the rule keeps no stop of its own.

## Monero: the reversal rule

Monero does not trend the way the other coins do. After a large move it has tended to turn back, so the trend rule
lost on it in every form we tried. Its part of the book is a reversal position:

1. **Once a day.** At the first check after midnight UTC, look at the day that just ended: Monero's move over those 24
   hours, compared with a usual day's move (worked out from the last 30 days of hourly prices).
2. **Side.** When the day moved more than a usual day, take the other side: long after a large fall, short after a
   large rise. Otherwise hold nothing.
3. **Size.** As a full-strength trend coin: 0.5 divided by the 30-day volatility, at most 2, one fifth of the book.
   Market mood does not change it.
4. **Held for one day.** The checks every 4 hours keep that position. The next day's check decides again: it may keep
   the side, turn it, or close it. A position that closes or turns is never held back by the 5% rule above.

**Worked example.** Balance $1,000. Monero's usual day moves about 4.6%, and the day that just ended fell 7%. That is
more than a usual day, so the account goes long for the next day. Its 30-day volatility is 88% a year: 0.5 / 0.88 =
0.57, and a fifth of that is 0.11: a long worth about $114.

**What the tests found.** On 2024 to 2026, years the rule was not chosen on, it made about 22% a year on Monero alone,
with a worst drop of 38%: +64% in 2024, -11% in 2025 and +22% in 2026 so far. Its long side made the money; its short
side about broke even. With it the whole book made about 78% a year over those years, against 80% without Monero and
60% with the trend rule on Monero, with smaller swings. It beat 97% of 200 shuffled timings, still made money when
decided 4 hours late or at several times Lighter's costs, and lost on nine other coins we tried it on, Bitcoin and Ether
among them. Its weak points: the idea came from looking at Monero's whole history; its ten best days carry it (without
them it loses about 8% a year); the likely range over 2024 to 2026 runs from a 5% loss to a 57% gain a year; and on
2018 to 2020 prices, never used, it made 10% a year with a 25% loss in 2019. It holds a position on about one day in
five. History is not a forecast.

## In the account

The trend book is one of the [two books](README.md). How its position combines with the short-term trades is on
[How the two books become one account](netting.md). The trend part has no take profit or stop loss: the rule above
is its only exit. On the exchange it rests under an emergency stop, about 20% from the price, which is moved as the
price moves and fills only when nothing is there to move it. See
[the emergency stop](../agent/following.md#6-the-emergency-stop).
