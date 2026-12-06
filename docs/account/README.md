# The account

This page explains where FUZE's calls come from and how their results are kept. Our algorithm and an AI make the
calls; every call is traded first on our own account (one balance, short-term trades, one position per coin), so each
one has a public, time-stamped result. The account is the calls' track record, not a position to copy: the signal
publishes the calls, never the account's sizes, and each follower's agent decides by its own settings.

## What the account trades

The account trades **perpetual futures** ("perps") on Bitcoin (BTC), Ether (ETH), HYPE, LIT and Monero (XMR). A
perpetual future is a contract that tracks the coin's price with no expiry date. You can hold it **long** (you gain when
the price rises) or **short** (you gain when it falls), and with **leverage**: a position larger than the money set
aside for it.

Today the account trades **practice money** (also called paper money) priced as Lighter, our main exchange, would price
it: Lighter's own prices, no trading fee (Lighter's standard account), the short wait Lighter puts on every market
order, stop losses that fire on the mark price, and hourly funding. No order reaches an exchange. The public record
says which money the account trades; see [The public record](../record/README.md).

## Short-term trades, one position per coin

| Holds | Decided by | Changes |
|---|---|---|
| [Short-term trades](short-term/README.md): Bitcoin, Ether, HYPE, LIT and Monero, at most one trade per coin, minutes to hours, each with its own take profit and stop loss | On each busy 5-minute candle, an AI (Claude Opus) reads the market and answers long, short or skip; one call answers every coin whose candle was busy at that close, and our own hand-written algorithm answers when the AI gives none | When a trade opens, adds, or ends at its take profit, stop loss or time limit |

The account holds exactly these trades: one position per coin, nothing else. How it sends their orders and protects them
is on [One position per coin](netting.md).

Since 6 December 2026 the account holds no slow trend position. Until then a second set of rules, the
[trend book](trend.md), held each coin for days, and the account added the two together on each coin. An exchange
account holds one position per coin at one leverage (Lighter's documentation: one signed position per market on an
account, and the leverage is set per market for the whole account, not per order). So a short-term trade against the
slow position only shrank it, its stop loss covered only part of what the account held, and the figures of both were
hard to read. Now the account holds the short-term trades alone, and each follower chooses in its own agent how slow it
wants to be: its [horizon](../agent/following.md#5-take-profit-stop-loss-and-your-horizon), from 1 (scalper) to 10
(slow).

The trend book's direction is still worked out every 4 hours. It is one of the inputs the AI and our algorithm read
(the "slow trend" in their snapshot); it holds no position.

## A picture with numbers

With a $1,000 balance: a short-term short on Bitcoin opens at $1,290 (x = -1.29), at 26x leverage, with its own take
profit and stop loss. The account holds short $1,290 of Bitcoin and nothing on the other coins. The signal publishes
the call (Bitcoin, short, its confidence, one entry, its take profit and stop loss), never the $1,290. A follower at
horizon 1 holds the same call at the size its own risk per trade gives; a follower at a higher horizon opens it smaller,
with its own take profit and stop loss further out.

## What makes money, and what does not

Be clear about this before reading further: in our tests over three years of history, the short-term trades lose a
little after costs. The slow trend was the only part that made money, and the account no longer holds it since
6 December 2026. The short-term trades keep running for practice and learning. See
[Testing ideas before they go live](../research/README.md) and [Why the short trades still run](../research/why-scalp.md).
