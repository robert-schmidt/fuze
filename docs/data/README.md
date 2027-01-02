# Data sources

This section lists the data the account reads, what each source is used for, and how often it refreshes. Every source
is public; the account uses no paid or private data feed.

## At a glance

| Source | What we read | Used for | Refresh |
|---|---|---|---|
| Hyperliquid | For each of the six coins: order book, trades, mark price, funding, open interest and candles from 1 minute to 1 month; candles of two other coins for comparison; S&P 500 and Nasdaq-100 index perpetuals | Triggers, price action, the market snapshot, the slow trend, the S&P shock check | Live stream; candles every minute |
| Lighter | Best bid and ask for every coin called (public read-only stream) | The calls' prices: where each opens, and when its take profit or stop loss is touched | Live |
| Binance, Bybit, OKX | Futures trades, liquidations, order books, long/short ratios, open interest | The positioning block of the snapshot, the liquidation halt, the research tape | Live stream; ratios every minute |
| Cboe | The VIX volatility index (15-minute delayed quotes) | Macro context in the snapshot | Off since 18 December 2026 |
| Economic calendar | This week's scheduled releases and their impact | The "release within 10 minutes" halt | Every 30 minutes |
| Fear & Greed index | The daily crypto market mood (0 to 100) | Context; it paced the slow trend position until 6 December 2026 | Daily |
| Coinbase, an ETF flow tracker, Deribit | Coinbase's price premium, daily Bitcoin ETF flows, large option trades | A daily flow label: display and context only | 5 minutes / hourly / daily |
| Polymarket | Bitcoin 5-minute up/down market odds and its reference price | Logged for research until 18 December 2026 | Off |
| Hyperliquid account data | Positions and liquidation prices of larger accounts | The liquidation map, a research recording | About 90 minutes a round |

Details: [Exchange feeds](exchanges.md), [Market context](context.md), [Research recorders](recorders.md).

## What decides a trade, and what is only context

These inputs can change what our algorithm calls:

- **Short-term calls**: the trigger candle and its shape, the slow trend, the 1-hour, 4-hour and 1-day structure, an
  economic release within 10 minutes, stale data, and liquidations against the trade. When our algorithm
  [looks at all six coins at once](../account/short-term/algorithm.md#all-six-coins-at-once), it also weighs daily,
  4-hour and 1-hour candles, recent price moves and volatility, funding and the premium, open interest, positioning, how
  the coin behaved over one to two years and how its last calls ended, US stock index futures, whether US stocks are open
  and the next economic release.
- **Slow trend** (an input of the short-term calls, and since 18 December 2026 the side of our slow calls; our account
  holds no slow position since 6 December 2026): Hyperliquid's hourly candles, for the 14, 30 and 60-day returns.

Everything else is shown, logged and tested. Most of it was tested as a trading signal and failed; see
[What the tests found](../research/findings.md).

## When a feed fails

Each feed carries its age. Book or flow data older than about 10 seconds, or candles older than about 3 minutes, count
as stale, and stale data halts new short-term entries. A dead context feed (prediction market, daily flows) never blocks
trading; it is simply missing.
