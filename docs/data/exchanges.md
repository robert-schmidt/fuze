# Exchange feeds

This page describes the market data our algorithm reads from exchanges: prices, trades, order books, funding and
liquidations. All of it is public; no account or key is needed to read it.

## Where the prices of the ten markets come from

| | The call's price, take profit and stop loss | The candles that trigger a call, and the slow trend | The chance of winning |
|---|---|---|---|
| The six coins | Lighter | Hyperliquid | Binance's futures candles |
| Gold, silver, WTI oil, the Nasdaq 100 | Lighter | Hyperliquid's builder exchange `xyz` | Binance's futures candles |

Each market has its own name on each exchange; the names on Lighter and Hyperliquid are on
[The markets it carries](../signal/README.md#the-markets-it-carries). **A name alone is not enough to know that two markets
are the same thing:** "SPX" is the S&P 500 on one exchange and a coin on another. So for the markets outside the six coins we
check once a day that it moves the same way on Lighter, Hyperliquid and Binance (a correlation of 0.95 or more, hour by
hour), and that the prices on Lighter and Hyperliquid are within 1% of each other.

## Lighter

Lighter is an onchain exchange for perpetual futures. It describes itself as "a zero-knowledge rollup on top of Ethereum
optimized for speed, throughput and scale that generates ZK proofs of all operations including order matching and
liquidations" (https://lighter.xyz). What it costs: [Why costs decide](../research/costs.md).

**The calls are priced on Lighter**, all ten markets: each call opens at Lighter's mid price (the middle of its best bid and
ask, from its public read-only stream), and its take profit and stop loss are watched on it. On gold, silver, oil and the
Nasdaq 100, when Lighter gives no fresh price for a moment, we use Hyperliquid's, moved by the last known difference between
the two.

A follower's agent trades on Lighter in its testnet and mainnet modes when Lighter is its exchange, the standard (see
[The three modes](../agent/modes/README.md)).

## Hyperliquid

Hyperliquid is an onchain exchange for perpetual futures, and our main source of market data. A follower's agent can also
trade on it: see [Hyperliquid account and API wallet](../hyperliquid-setup.md).

For the six coins:

| Data | What it is | Used for |
|---|---|---|
| Candles, 1 minute to 1 month | Open, high, low, close and volume per period | Triggers, price-action summaries, levels, the slow trend's returns and volatility |
| Order book near the price | Orders waiting to buy (bids) and sell (asks) | The book imbalance in the snapshot |
| Trades and mark price | Every trade, and the price used for margin and stop losses | Prices, flow, stale-data checks |
| Funding and premium | The hourly payment between longs and shorts, and the gap between the perpetual and its spot index | Part of the [look at all six coins](../account/short-term/algorithm.md#all-six-coins-at-once) |
| Open interest | The value of all open positions | Part of the same look |
| Candles of two other coins (Ether and Solana for Bitcoin; Bitcoin and Ether or Solana for the others) | Recent moves of other coins | Telling a market-wide move from the coin's own |
| S&P 500 and Nasdaq 100 perpetuals | Index perpetuals that trade around the clock | Part of the same look, and a check for sudden stock-market shocks |

Gold, silver, oil and the Nasdaq 100 are on `xyz`, a **builder exchange**: an exchange that another operator runs inside
Hyperliquid, with its own markets. We read closed candles there: 5-minute ones for the triggers and the last moves, hourly
ones for the slow trend. We also read the current price, as the stand-in when Lighter gives none. Order books, funding and liquidations of these four are not read.

## Binance, Bybit and OKX

These are three large futures exchanges, read through their public data. From Binance come the candles, with the share of
buyers in each, from which our model measures a call's chance of winning, on all ten markets. Of the Nasdaq 100 Binance has a
fund that follows the index, and that is what we read.

For the six coins also:

| Data | Used for |
|---|---|
| Taker trades (who crossed the spread to buy or sell) | Buying minus selling over 1 and 5 minutes, and the buyers' share |
| Liquidations (positions closed by force) | Liquidation totals over 1 and 15 minutes; a large wave against a side holds back a call on it |
| Long/short account ratios, open interest | Part of the [look at all six coins](../account/short-term/algorithm.md#all-six-coins-at-once) |
| Order books | The research tape |

Together with Hyperliquid these make the **positioning** block of the snapshot.

## How fresh

Streams update as trades happen. Ratios and open interest are polled about once a minute. Every value carries its age,
and stale data holds back new calls (see [Data sources](README.md#when-a-feed-fails)).
