# Our previous account (25 November to 12 December 2026)

This page describes how our account traded until 12 December 2026, when a program of its own traded it and the signal
described its positions. Since then our algorithm's calls are kept on their own, with no money, and our account is
traded by FUZE standard, an agent we run ourselves (see [The calls and our own agents](README.md)). This account's trades
and their proofs stay in the public record as history. It held coins only: Bitcoin and Ether, from 28 November also HYPE, LIT
and Monero (XMR), whose place Solana took on 6 December.

## One position per coin

One process did all the trading, on one balance of practice money priced as Lighter (Lighter's own prices, no trading
fee, Lighter's short wait on market orders, stop losses on the mark price, hourly funding). Every second it read the
books and sent one market order for the difference between each coin's target and what the account held:

- each coin's target was that coin's short-term trade, and until 6 December 2026 also its
  [slow trend position](trend.md), added together. An exchange account holds one position per coin at one leverage, so
  the two netted: a short-term trade against the slow position only made it smaller, and its stop loss covered only
  part of what was held. That is why the slow position stopped on 6 December;
- the short-term trades of all coins together stayed under 12 times the balance.

## Its short-term rules

| Rule | Value |
|---|---|
| Size | each entry set aside a fixed share of the balance as margin |
| Leverage | from the confidence: Bitcoin and Ether 20x at 0.50 to 40x at 0.60 and above (30x at 0.55); HYPE 20x, LIT 5x, Solana 25x |
| Entries | up to 4, added on a same-side call when the position was at least 50 bps in profit, and from 11 December 2026 also at a loss |
| Take profit / stop loss | 150 / 100 bps from the average entry, set again after each add |
| Time limit | 8 hours after the last entry |
| Moving stop | from 27 November 2026: at 50 bps in profit the stop kept 25 bps, at 80 kept 50, then 30 more every 30 bps |
| Account limits | a daily loss stop, a flatten switch, an exposure cap, cross margin |

Each trade's take profit and stop loss rested as reduce-only orders sized to it; if they could not be placed, the trade
was closed.

## How it ended

Its last test period started with $1,000 of practice money on 27 November 2026 and ended at $1,645.52 on 12 December
2026, when the program was retired. Practice results cost nothing and promise nothing.
