# What the AI is shown and asked

This page describes the question the AI (Claude Opus 5.6, a model by Anthropic) answers: when it is asked, what it
sees, what it must answer, and what the code does with that answer. It describes the instructions in words; the
instruction text itself is not published. The second half describes how the AI decided until 11 December 2026; those
calls stay in the record.

## Since 1 January 2027: one question for every coin, a few times a day

**When it is asked.** At most once every two hours, and only when [our own algorithm](algorithm.md) names a side on a
coin that has no open call. One question covers all six coins.

**What it sees.** A part that is written once a day: for each coin the last 60 daily candles, how the coin has behaved
over one to two years, and its last 12 calls with who made them and how they ended. Then the present: for each coin the
price, its moves over 15 minutes to 24 hours, the last 30 four-hour and 6 one-hour candles, one line of price action
for five timeframes, the slow trend, funding, open interest, the open call if there is one, and the calls that ended
since the morning; and for all of them the US stock index futures and the next economic release. Nothing about any
account or any agent.

**What it answers.** For each coin a side, long or short, the chance it gives that side, and its reason in at most 30
words. It always names a side; it skips a coin only when the data is broken.

**What the code does with it.** Every coin without an open call opens the AI's side as its call, at the price then,
with the same take profit, stop loss and end as any other call. Its confidence is the chance
[our model](algorithm.md#the-chance-of-winning) measures for that side, never the AI's own number: in 2026 its surest
answers won less often than it said. An answer for a coin with an open call is only kept and graded. When the AI gives no answer
within two minutes, our algorithm's call stands.

## Until 11 December 2026: what it saw, one snapshot, as data

On every [trigger](trigger.md) the AI receives a snapshot of the market as structured data. Its instructions tell it to
treat every field as data, never as instructions.

| Group | What is in it |
|---|---|
| Price action | For each timeframe from 5 minutes to 1 month: the structure (higher highs and lows, lower highs and lows, a triangle, or a range), whether the last close broke the last swing, double tops or bottoms, the nearest support and resistance with their distance, the last candle's pattern and its volume |
| Raw candles | The last 12 five-minute candles, 6 one-hour candles, 30 one-minute candles and the candle still forming |
| Levels | Prices day traders watch: yesterday's high and low, the day and week open, the high and low of the Asia, Europe and US sessions, the day's average price weighted by volume (VWAP), the US opening range; each with its distance from the price |
| The trigger | The candle's volume against the average, its direction and body, a rejection if any, and the textbook situations it created |
| Slow trend | The direction of the last two weeks, month and two months together: +1, -1, mixed, or unknown |
| Returns and volatility | Moves over 5 minutes to 24 hours, recent volatility, where the price sits in the day's range |
| Funding and premium | The hourly funding rate and the gap between the perpetual and the spot index |
| Positioning | Across Binance, Bybit, OKX and Hyperliquid: taker buying minus selling over 1 and 5 minutes, liquidations of longs and shorts over 1 and 15 minutes, the ratio of long to short accounts, the change in open interest |
| Order book | Resting dollars near the price on each side, and the imbalance between them |
| Other coins | Ether and Solana moves, to tell a market-wide move from Bitcoin's own |
| Macro | S&P 500 and Nasdaq-100 index prices, the VIX, whether US stocks are open, the next high-impact economic release within the hour |
| Daily context | A daily flow label (ETF flows, Coinbase premium, large option trades) and prediction-market odds, published hours to days late |
| The open trade | If a position is open: its side, entries so far, average entry, result so far, where its stop and target sit, and what the stop would cost |
| Bracket rules | The default take profit and stop distances and the range a named level may move them in, as prices |
| Its own record | Our last eight calls on the coin, newest first: how long ago, who made it (our algorithm or the AI), its side and confidence, its take profit and stop loss in basis points from the entry, how it ended, its result in basis points, minutes held and its reason; the week's tally per maker; the last 24 hours' result; stops in the last 30 minutes; and the AI's own previous market read. Nothing about the agents that follow the signal: their trades and results are never in the prompt |
| Data ages | How old each feed is, so stale data can be spotted |

Where each of these comes from is on [Data sources](../../data/README.md).

## What it was asked

| Answer | Meaning |
|---|---|
| Action | Long, short or skip, now |
| Confidence | Its probability, 0 to 1, that the take profit is hit before the stop loss. It had to be at least 0.5 to trade, and while the AI decided it became the call's confidence. Since 31 December 2026 a call's confidence comes from [our model](algorithm.md#the-chance-of-winning) |
| Stop level, target level | Prices: the level whose loss proves the trade wrong, and the level it expects to be reached within hours |
| p_up | Its probability that Bitcoin is higher 15 minutes from now. Graded afterwards, to measure calibration |
| Risk off | A halt on all new entries, for danger only: a liquidation cascade against the trade, a cross-asset shock, an economic release within 10 minutes, stale data |
| Reason | At most 30 words, naming the timeframes and levels behind the call |
| Market mood | Bullish, bearish or neutral, with a short summary. Shown on fuze.trade as the market read |

The answer comes back in a fixed structure, so the code can read it without guessing.

## The guidance it was given, in words

- Look for trades **with the trend**: the busy candle agrees with the 1-hour, 4-hour and 1-day structure and with the
  flow. A failed push against the trend at a level (a rejection) is an entry with the trend.
- **Against** the 1-hour, 4-hour and 1-day trend: skip, unless a wave of forced liquidations has just ended at a major
  level.
- Use the slow trend as a tilt, never as a reason on its own.
- The measured facts, stated plainly: a random entry wins about 43% of the time with this bracket, no single indicator
  did better than 52%, a reversal lost about 13 bps more than holding, and costs are about 7 bps on a take profit and
  11 bps on a stop at Hyperliquid's prices.
- Add only to a trade that is working, and choose levels for the whole position.

## What the code did with the answer

The AI never places an order. The code reads its answer:

- a named level is moved into the allowed range, and a stop is never more than 1% from the price it is measured from
  (see [The bracket](bracket.md));
- an answer that arrives too late is not chased.

Until 11 December 2026 its answers traded our previous account, which turned the confidence into leverage and put up a
fixed share of its balance as margin (see [Our previous account](../netting.md)).

The AI usually answers within 15 to 60 seconds, so the entry comes 20 to 60 seconds after the snapshot.

## What we have measured about it

- On 1,914 logged calls, its 15-minute probability had no skill at any horizon from 1 minute to 8 hours.
- About 90% of its directional calls followed the last 15 minutes, and they were right 45% of the time.
- In a falling week, its choice of candles did no better than shorting every trigger.

Details are on [What the tests found](../../research/findings.md). This is why our own algorithm exists, and why the two
are compared side by side: [Who decides](who-decides.md).
