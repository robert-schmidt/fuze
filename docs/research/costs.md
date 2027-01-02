# Why costs decide

This page explains why trading costs, not cleverness, decide whether short-term trading makes or loses money, and what
moving to an exchange with no trading fee does and does not change.

## Before costs, about nothing

Across all the short-term tests, the gross result (before costs) is close to zero: between about -2 and +2 bps a trade.
Nearly all of these tests are on coins. Short-term direction is mostly noise. Whatever the costs are, they become the result.

## What a round trip costs

| Exchange | Fees | Spread and slippage | Typical round trip |
|---|---|---|---|
| Hyperliquid, the six coins (taker in, stop out) | About 4.5 bps a side | About 1 bps, more on a stop in a fast market | About 10 bps on a take profit, 11 to 13 bps on a stop |
| Lighter, standard account, the six coins | 0 | About 0.3 to 0.4 bps a side | About 0.6 to 0.8 bps, plus 1 to 2 bps when an order fires right after a sharp move |

On gold, silver, oil and the Nasdaq 100 the fee is different, on 2 January 2027:

| Exchange | Silver, oil, the Nasdaq 100 | Gold |
|---|---|---|
| Lighter, standard account | 0 | 0 |
| Hyperliquid (its builder exchange `xyz`) | 0.9 bps a side, 1.8 to open and close | 9 bps a side, 18 to open and close |

**Gold on Hyperliquid:** in our test on coins, calls at 0.51 or more earned about 6 to 8 bps before costs. A fee of 18 bps
takes more than that, and the 9 bps on the six coins take about all of it. At night and on weekends the spread on these
four can be wider, because fewer people trade them.

## A worked example

A position of $1,500 that closes at its stop pays roughly:

- on Hyperliquid: 12 bps of $1,500, about $1.80, on top of the loss itself;
- on Lighter: about 1 bps, about $0.15.

Over hundreds of trades with a gross result of zero, the first loses steadily and the second comes out about even.

## What a zero-fee exchange changes

It turns a loss of about 8 bps a trade into about zero. It does not create an edge. This is why the calls are priced on
Lighter and why Lighter is the agent's standard exchange: costs matter, and they are the one thing we can lower for sure.

On Hyperliquid the agent pays the fee at both ends: FUZE's take profit there fills at once, like its stop loss. See
[Hyperliquid account and API wallet](../hyperliquid-setup.md#before-you-choose-it).

## Lighter's catches

- Regular orders pay no fee; TWAP, advanced orders and RFQ cost 1 bp, and funding and the spread are paid as on any
  exchange (https://docs.lighter.xyz/trading/trading-fees.md). FUZE sends regular orders only.
- A standard account's taker orders wait about 0.3 seconds; paying market makers do not.
- Lighter's terms exclude residents of several countries and can change without notice.
- A standard account has published limits: 60 requests a rolling minute, orders included; 40 transactions a minute
  by default; at most 250 open orders (30 per market) and 50 stop and take-profit orders waiting for
  their trigger (10 per market). Heavy use can hit them (https://docs.lighter.xyz/developers/reference/rate-limits.md).

## Funding

Perpetual futures pay or receive **funding** every hour: a small payment between longs and shorts that keeps the price
near the spot price. It matters little to a trade held minutes, and more to a position held for days.
