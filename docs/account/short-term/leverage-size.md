# Size and leverage

This page explains why a call has no size, and how an agent, ours included, decides how big its position on a call is.

## A call has no size

A call carries its side, its confidence, its price and its take profit and stop loss: no amount, no leverage, no
multiple of any balance. The same call serves an agent with $50 and one with $50,000. Each agent sizes it from its own
settings, and FUZE standard, an agent we run ourselves, does the same with the standard settings, [apart from
two](../README.md).

## How an agent sizes an entry

```
entry value = risk per trade × balance ÷ distance to the stop loss × confidence factor
```

The distance to the stop loss is the call's, from its price to its stop loss (never counted under 0.5%). The confidence
factor makes an unsure call small: 0.25 at confidence 0.50, 0.6 at 0.51, 1.2 at 0.52, then slowly up to 2 at 0.60. A full
stop loss on one entry costs the risk per trade times that factor.

With the standard settings (risk per trade 2%, horizon 1) on a $1,000 balance, a call with its stop loss 2% away, as our
calls have since 27 December 2026:

| Confidence | Entry | If its stop loss fills |
|---|---|---|
| 0.50 (measured at 0.50 or under, or not measured) | $250 (x = 0.25) | loses $5, 0.5% of the balance |
| 0.51 (the standard lowest confidence) | $600 (x = 0.6) | loses $12, 1.2% |
| 0.52 | $1,200 (x = 1.2) | loses $24, 2.4% |
| 0.54 | $1,400 (x = 1.4) | loses $28, 2.8% |
| 0.60 or more | $2,000 (x = 2.0) | loses $40, 4% |

A stop loss 1% away, as our calls had before, gives twice the entry ($2,400 at 0.52) and loses the same at its stop. An
agent at horizon 10 sizes an entry on one of our slow calls, which are not measured (factor 1), on the call's 15% trailing
stop: $133.33 (x = 0.13), which loses $20 if the call ends 15% from its entry.

With all 3 standard adds a position on one call would hold 4 entries, but all markets together stay within the exposure
cap, 3 times the balance as standard: with the stop loss 2% away and a confidence of 0.52 to 0.56 that is room for about
two entries, on one market or several. Gold, silver, oil, the Nasdaq 100 and any other market outside the six coins are held
together at no more than 1 times the balance, inside that cap. A call or an add that finds less than half of its room is
not taken. The caps, the worked examples and the other settings are on [Sizing](../../agent/sizing.md).

## Leverage

An agent sets each market to the highest leverage its exchange allows there, in cross margin, and keeps the margin of
all its positions together within 90% of its balance. The highest leverage of each market on each exchange is in
[Sizing](../../agent/sizing.md#each-market-on-each-exchange): on Lighter from 5 times on LIT to 50 on Bitcoin and Ether. It
decides how much of the balance a position holds as margin, not how big the position is: at 50 times, $1,000 of Bitcoin
holds $20.

Until 12 December 2026 our previous account sized differently: a fixed share of its balance as margin on each entry, at
a leverage from the confidence (see [Our previous account](../netting.md)).

## Sizing is always a share of the balance

There is no dollar amount in a call and no dollar limit in the standard settings: every limit is a share of the
balance. A larger balance trades larger positions, a smaller one smaller.
