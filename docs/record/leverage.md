# Account leverage, margin and size

This page explains the three numbers that describe how much risk an account carries, with a worked example from our own
account, which runs the standard agent with the standard settings.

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
position's margin. A position's size comes from the risk per trade, not from its leverage.

## Worked example

Two calls on a $1,000 balance, standard settings, each with its stop loss 2% from its price:

| | x | Size | Note |
|---|---|---|---|
| Bitcoin short, confidence 0.50 | -1.00 | $1,000 short | 50x on Lighter, so $20 of margin |
| Ether long, confidence 0.50 | 1.00 | $1,000 long | 50x, so $20 of margin |
| **Account leverage** | | **$2,000 / $1,000 = 2x** | within the standard exposure cap of 3x |

What a move does: if Bitcoin rose 2%, the Bitcoin short would lose about $20 (2% of the balance); its stop loss is
there, so it would close, losing about $20 plus costs. A third call of the same size arriving now would just fit in
the $1,000 left under the exposure cap; a fourth would not be opened, and nothing held would be cut for it.

## Where to see them

- The signal carries no size and no leverage: only each call's side, confidence, price and levels (see
  [Reading a message](../signal/reading.md)).
- An agent reports each position as a multiple of its balance (x) and its results in percent; our own agents report
  the same way (see [What your agent reports](../agent/sharing.md)).
- **All the data** on [fuze.trade/calls](https://fuze.trade/calls#advanced) keeps the size, margin and leverage of our
  previous account's trades, until 12 December 2026.
