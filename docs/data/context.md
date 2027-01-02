# Market context

This page describes the other data we read: the economic calendar, stock-market and volatility indices, market mood, and a
few daily flow readings. The economic calendar can change a call on every market; the US stock index futures and the US
stock-market session can change one on the six coins; the rest cannot.

## Can change a call

| Source | What it is | How it is used |
|---|---|---|
| Economic calendar (a public weekly feed of scheduled releases) | Dates, times and expected impact of releases such as US inflation or jobs data | On every market no call opens, and none is made again, from 15 minutes before to 15 minutes after a US release rated high impact. Releases rated lower, such as the weekly report on US oil stocks, hold nothing back. On the six coins the next release is part of the [look at all six coins](../account/short-term/algorithm.md#all-six-coins-at-once) |
| US stock index futures (S&P 500 and Nasdaq 100) | How the US stock market moves, also at night | Part of the same look |
| US stock-market session | Whether US stocks are open, closed, or only futures trade | Part of the same look |

## Context only

| Source | What it is | Status |
|---|---|---|
| Fear & Greed index (alternative.me) | A daily 0 to 100 reading of crypto market mood | Paced the [slow trend](../account/trend.md) position until 6 December 2026; it changes no trade and no slow call |
| VIX (Cboe, 15-minute delayed) | Expected volatility of the S&P 500 | Off since 18 December 2026; part of the snapshot before |
| Coinbase premium | Bitcoin's price on Coinbase against Binance, over the US session | Part of a daily flow label |
| Bitcoin ETF net flows (from a public tracker, published under a CC BY 4.0 licence) | Money in and out of US Bitcoin ETFs | Part of a daily flow label |
| Large option trades on Deribit | Block trades in Bitcoin options | Part of a daily flow label |
| Polymarket | Odds on whether Bitcoin is up or down at the end of each 5-minute window | Off since 18 December 2026; logged for research before |

## Why the flow label changes no trade

The daily flow label had no predictive value in our tests: 0 of 51 direction tests on large-trade data and 0 of 38
forward tests on ETF data passed. Flows follow the price, and most of the data arrives hours to a day after the fact. It
stays as a label for reading the day.

Polymarket's odds were also tested: the market's own prices were better calibrated than our estimate, and trading rules
built on the difference lost on fresh data.
