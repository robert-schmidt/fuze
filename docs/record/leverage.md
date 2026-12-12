# Account leverage, margin and size

This page explains the three numbers that describe how much risk an account carries, with a worked example from our own
account, which runs the standard agent with the standard settings.

## The words

| Term | Meaning | Example |
|---|---|---|
| Size (position value) | What a position is worth at today's price | $1,500 of Bitcoin |
| Margin | The part of the balance a position sets aside | $30 |
| Leverage (of a position) | Size divided by its margin | $1,500 / $30 = 50x |
| Account leverage | Everything the account holds, added up, divided by its balance | $2,500 of positions on $1,000 is 2.5x |

## Two different leverages

A position's leverage says how much margin it sets aside. Account leverage says how exposed the whole balance is. They
differ because all positions share one margin pool (cross margin) and the balance is much larger than any one
position's margin. A position's size comes from the risk per trade, not from its leverage.

## Worked example

Two calls on a $1,000 balance, standard settings, each with its stop loss 1% from its price:

| | x | Size | Note |
|---|---|---|---|
| Bitcoin short, confidence 0.55 | -1.50 | $1,500 short | 50x on Lighter, so $30 of margin |
| Ether long, confidence 0.50 | 1.00 | $1,000 long | 50x, so $20 of margin |
| **Account leverage** | | **$2,500 / $1,000 = 2.5x** | within the standard exposure cap of 3x |

What a move does: if Bitcoin rose 1%, the Bitcoin short would lose about $15 (1.5% of the balance); its stop loss is
there, so it would close, losing about $15 plus costs.

## Where to see them

- The signal carries no size and no leverage: only each call's side, confidence, price and levels (see
  [Reading a message](../signal/reading.md)).
- An agent reports each position as a multiple of its balance (x) and its results in percent; our own account reports
  the same way (see [What your agent reports](../agent/sharing.md)).
- The Advanced view on fuze.trade keeps the size, margin and leverage of our previous account's trades, until
  12 December 2026.
