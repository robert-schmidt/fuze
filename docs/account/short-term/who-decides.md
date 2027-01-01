# Who decides: the side-by-side test

This page explains how the AI and our algorithm share the work, and how the two are compared. Every answer is kept.

## The switch

Since 1 January 2027 both make calls. Our algorithm answers every busy candle. When it names a side on a coin that has no
open call, the AI is asked about all six coins at once, at most once every two hours, and each coin without an open call
takes the AI's side. Between two questions, and when the AI gives no answer, our algorithm's side is the call. The record
says for each call who made it. See [What the AI is shown and asked](ai.md).

From 11 December 2026 until then our algorithm made every call and the AI was paused. Before that the AI's calls traded our previous account and the algorithm answered
each trigger beside it. Test periods and their names are in the public record (`period.name` in `/v1/record`, see
[Balance and test periods](../../record/balance.md)), and the change history gives the date of every switch.

## How the two are compared

Each time the AI answers, its side and our algorithm's side are written down for every coin, also where a call is open
and nothing new can start. Both are then graded by the rule of our calls: 2% take profit, 2% stop loss, 24 hours. Our
algorithm learns from the result (see [In shadow](../../research/shadow.md#what-our-algorithm-learns-from-the-ai)).

In November and December 2026 the one that did not decide traded a second practice wallet with the same rules, bracket
and sizing.

**All the data** on [fuze.trade/calls](https://fuze.trade/calls#a-ab) shows the score of both, and the answers
side by side for each Bitcoin trigger (time, price, what was open, what each one said, and the result of each).

## What the comparison has shown so far

- **The AI's 2,093 answers from 25 November to 11 December 2026, graded by the rule of today's calls**: with one open
  call per coin, the AI's calls won 47% and our algorithm's 52%. The gap is within luck.
- **One week in replay** (10 to 16 November 2026, Bitcoin falling from about 74,000 to 64,000): the algorithm's wallet
  ended higher than the AI's. Shorting every trigger did as well as either; buying every trigger lost almost the whole
  wallet. The week shows the rules handle a trend at least as well as the AI. It does not show either one finds good
  trades.
- **Three years of history**, which only the algorithm can be replayed on: it loses after costs at Hyperliquid's fees
  and is close to zero at Lighter's.
- **Live, 16 to 24 November 2026**: every position was a short in a falling market, and both wallets made and lost their
  money on the trend.

## What it can and cannot show

A few weeks side by side will show whether the AI's choice of candles and levels adds anything over plain rules. It
cannot show a profit that three years of history do not. See [What the tests found](../../research/findings.md).
