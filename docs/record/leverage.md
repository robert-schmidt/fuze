# Account leverage, margin and size

This page explains the three numbers that describe how much risk an account carries, with a worked example at the standard
settings.

## The words

| Term | Meaning | Example |
|---|---|---|
| Size (position value) | What a position is worth at today's price | $1,000 of Bitcoin |
| Margin | The part of the balance a position sets aside | $20 |
| Leverage (of a position) | Size divided by its margin | $1,000 / $20 = 50x |
| Account leverage | Everything the account holds, added up, divided by its balance | $2,000 of positions on $1,000 is 2x |

## Two different leverages

A position's leverage says how much margin it sets aside. Account leverage says how exposed the whole balance is. They
differ because all positions share one margin pool (cross margin) and the balance is much larger than any one
position's margin. A position's size comes from the risk per trade and the call's confidence, not from its leverage.

## Worked example

Two calls on a $1,000 balance, standard settings, each with its stop loss 2% from its price:

| | x | Size | Note |
|---|---|---|---|
| Bitcoin short, confidence 0.52 | -1.20 | $1,200 short | 50x on Lighter, so $24 of margin |
| Ether long, confidence 0.51 | 0.60 | $600 long | 50x, so $12 of margin |
| **Account leverage** | | **$1,800 / $1,000 = 1.8x** | within the standard exposure cap of 3x |

What a move does: if Bitcoin rose 2%, the Bitcoin short would lose about $24 (2.4% of the balance); its stop loss is there,
so it would close, losing about $24 plus costs. A third call at 0.52 arriving now would just fit in the $1,200 left under
the exposure cap; a fourth would not be opened, and nothing held would be cut for it. All markets outside the six coins
together have a cap of their own inside this one, 1 times the balance.

## Where to see them

- The signal carries no size and no leverage: only each call's side, confidence, price and levels (see
  [Reading a message](../signal/reading.md)).
- An agent reports each position as a multiple of its balance (x) and its results in percent; our own agents report
  the same way (see [What your agent reports](../agent/sharing.md)).
- **All the data** on [fuze.trade/calls](https://fuze.trade/calls#advanced) keeps the size, margin and leverage of our
  previous account's trades, until 12 December 2026.
