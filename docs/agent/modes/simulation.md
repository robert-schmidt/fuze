# Simulation

This page explains the default mode: a simulated account on your computer, with no exchange account, no key and no
money. It stands in for the exchange you chose (`fuze exchange`): its trading fee and highest leverage.

## What it simulates

| Item | How |
|---|---|
| Starting balance | $1,000 |
| Fills | At the signal's price, 0.01% worse (slippage) |
| Trading fee | The chosen exchange's for that market, on every fill: none on Lighter, 0.045% of the value for the six coins on Hyperliquid (the others: [Sizing](../sizing.md#each-market-on-each-exchange)) |
| Markets outside the six coins | Opened only when the exchange's public list says they can be traded there (see [Limits](../limits.md#other-markets-by-type)) |
| Take profit and stop loss | Checked against every price the signal shows; if both were crossed, it assumes the stop |
| Funding | Not simulated |
| Where it is kept | `~/.fuze/dry.json` (the account) and `~/.fuze/trades.jsonl` (every fill) |

## How it differs from real trading

It is kinder than an exchange: fills are at the signal's price, which is Lighter's (a real order may get a worse one,
and Hyperliquid quotes its own), there is no smallest order, no funding, and a stop fills at the first price the agent
sees past it, 0.01% worse, with no order book behind it. Use it to learn what the agent does, not to estimate what you
would earn.

## Starting over

To reset the simulated account, stop the agent and delete `~/.fuze/dry.json`; the next `fuze run` starts again from
$1,000. Your settings are kept.

## Moving on

When the agent's behaviour makes sense to you, the next step is [Testnet](testnet.md).
