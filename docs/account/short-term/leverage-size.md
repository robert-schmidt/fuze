# Size and leverage

This page explains why a call has no size, and how an agent, ours included, decides how big its position on
a call is.

## A call has no size

A call carries its side, its confidence, its price and its take profit and stop loss: no amount, no leverage, no
multiple of any balance. The same call serves an agent with $50 and one with $50,000. Each agent sizes it from its own
settings, and FUZE standard, an agent we run ourselves, does the same with the standard settings.

## How an agent sizes an entry

```
entry value = risk per trade × balance ÷ distance to the stop loss × confidence factor
```

The distance to the stop loss is the call's, from its price to its stop loss (never counted under 0.5%). The confidence
factor is 1 at confidence 0.50, rising in a straight line to 2 at 0.60 and above. So a full stop loss on one entry
costs the risk per trade at confidence 0.50, 1.2 times that at 0.52, and up to twice that on a surer call.

With the standard settings (risk per trade 2%, horizon 1) on a $1,000 balance, a call with its stop loss 2% away, as our calls have since 27 December 2026:

| Confidence | Entry | If its stop loss fills |
|---|---|---|
| 0.50 (slow calls, and calls opened before 31 December 2026) | $1,000 (x = 1.0) | loses $20, 2% of the balance |
| 0.52 (the lowest our algorithm makes a call at) | $1,200 (x = 1.2) | loses $24, 2.4% |
| 0.54 | $1,400 (x = 1.4) | loses $28, 2.8% |
| 0.60 or more | $2,000 (x = 2.0) | loses $40, 4% |

A stop loss 1% away, as our calls had before, gives twice the entry ($2,400 at 0.52) and loses the same at its stop. An agent at horizon 10
sizes an entry on one of our slow calls the same way, on the call's 15% trailing stop: $133.33 (x = 0.13), which loses
$20 if the call ends 15% from its entry.

With all 3 standard adds a position on one call would hold 4 entries, but all coins together stay within the exposure
cap, 3 times the balance as standard: with the stop loss 2% away and a confidence of 0.52 to 0.56 that is room for
about two entries, on one coin or several. A call or an add that finds less than half of its room is not taken. The caps, the worked examples and the other settings are on
[Sizing](../../agent/sizing.md).

## Leverage

On Lighter an agent sets each market to the highest leverage Lighter allows there, in cross margin, and keeps the
margin of all its positions together within 90% of its balance (on 25 December 2026: Bitcoin and Ether 50 times, HYPE
20, LIT 5, Solana 25, Zcash 20). The leverage decides how much of the balance a position holds as margin, not how big it is: at
50 times, $1,000 of Bitcoin holds $20. See [Sizing: Leverage and margin on Lighter](../../agent/sizing.md#leverage-and-margin-on-lighter).

Until 12 December 2026 our previous account sized differently: a fixed share of its balance as margin on each entry, at
a leverage from the confidence (see [Our previous account](../netting.md)).

## Sizing is always a share of the balance

There is no dollar amount in a call and no dollar limit in the standard settings: every limit is a share of the
balance. A larger balance trades larger positions, a smaller one smaller.
