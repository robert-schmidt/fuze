# One position per coin

This page explains how the short-term trades become orders on one account, and what protects them.

## One target per coin

One process does all the trading. Every second it reads the short-term trades:

- **Each coin's target** (Bitcoin, Ether, HYPE, LIT, Monero) = that coin's short-term trade, when one is open, and 0
  otherwise. The short-term trades of all coins together stay under 12 times the balance: a new trade or add gets the
  room that is left, whole, in part or not at all, and an open trade is never cut.

The trades are sized on the account's own balance, so the account holds each one at exactly the size the rules gave it,
from entry to exit.

## When it sends an order

It sends one market order for the difference between the target and what the account holds, at once, when a trade
opens, adds or ends.

## Until 6 December 2026: two books on one coin

Until 6 December 2026 the account also held a [slow trend position](trend.md) on each coin, and the target was the sum
of the two. An exchange account holds one position per coin at one leverage (checked in Lighter's documentation that
day), so the two netted: a short-term trade against the slow position only made it smaller, and its take profit and stop
loss covered only what the account then held on the trade's side. The slow part had no take profit or stop loss of its
own, only an emergency stop far from the price. Since that day the slow position is closed and not held again; every
position on the account is a short-term trade under its own take profit and stop loss.

## Protection

- **Every trade** gets a take profit and stop loss of its own, sized to it and resting on the exchange as reduce-only
  orders (orders that can only shrink a position).
- If those orders cannot be placed, the trade is closed.
- If the position shrinks by the trade without an order from us, the exchange's stop or target filled: that trade is
  over and is not reopened.
- An entry seen more than 30 seconds after the rules made it is not chased.

## Account-wide limits

- A **daily loss stop**: if the balance falls by a set share since the start of the UTC day, everything closes and
  nothing new opens until the next day.
- A **flatten switch**: close everything and stay out.
- An **exposure cap**: the total of all coins is capped at a multiple of the balance. All positions share one margin
  pool (cross margin).

## Example

Balance $1,000. A short-term short of $1,290 on Bitcoin opens. The account sends one order to sell $1,290 of Bitcoin,
then places a take profit and stop loss for those $1,290. When either fills, the account is flat in Bitcoin.

## This is what the signal publishes

The signal is this one account: per coin, what it holds as a multiple of the balance, with each trade's take profit and
stop loss. See [The signal](../signal/README.md).
