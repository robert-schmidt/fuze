# Who decides: the side-by-side test

This page explains how the AI and our algorithm share the work: one makes the calls, the other can answer the same
candles on a second practice wallet, and every answer is kept.

## The switch

Which of the two makes the calls is a setting. Since 11 December 2026 our algorithm makes every call and the AI is
paused, so nothing answers alongside. Before that the AI's calls traded our previous account and the algorithm answered
each trigger beside it. Test periods and their names are in the public record (`period.name` in `/v1/record`, see
[Balance and test periods](../../record/balance.md)), and the change history gives the date of every switch.

## The second wallet

While both run, the one that does not decide still trades: its answers run a second practice wallet with the same rules, the same
bracket and the same sizing. Both start level. So the comparison is not only "which call was right" but "which wallet
ended higher", with every cost counted.

**All the data** on [fuze.trade/account](https://fuze.trade/account#a-ab) shows the answers from when both were asked,
side by side for each trigger (time, price, what was open, what each one said, and the result of each) and a score of
how often each would have reached the take profit first.

## What the comparison has shown so far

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
