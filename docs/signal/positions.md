# Calls, not orders

This page explains the main design choices of the signal: it publishes our algorithm's calls, not orders, and nothing
of any account: no size, no entry.

## The problem with orders

If we published orders ("sell 0.02 BTC now"), a follower who started late, lost the connection for a minute, or missed
one message would hold the wrong position, and nothing would ever correct it. Every missed or repeated message would add
up.

## A call is self-correcting

We publish the **state** of each call: "our algorithm calls a short on Bitcoin, call 4411, confidence 0.54, at 90,950,
take profit 89,131, stop loss 92,769, made twice". A follower compares that with what it holds and acts on the
difference: a call it does not hold is opened, a higher `repeats` may be an add (by its own add rule), a new call on
the other side is a turn, a call that is gone is closed.
If it starts late, reconnects or misses messages, the next message brings it to the same calls. A repeated message
changes nothing. Our slow calls, on the six coins, work the same way: "the slow call on Solana is short, opened at 61.40,
its trailing stop 15%".

## No size at all

The signal carries no amount, no number of units, no multiple of a balance, no leverage and no entry of any account. A
size would tie a follower's money to an account's: how big it is, how much leverage it took, how it sized an add. Each
follower instead sizes from its own settings, its **risk per trade**: how much of its balance one entry loses if the
call's stop loss fills.

| The call | Follower | One entry |
|---|---|---|
| Bitcoin short, confidence 0.52, stop loss 2% away | $1,000 balance, risk per trade 2% | short $1,200 of Bitcoin; a full stop loss loses $24 |
| The same | $5,000 balance, risk per trade 2% | short $6,000; a full stop loss loses $120 |
| The same | $5,000 balance, risk per trade 0.5% | short $1,500; a full stop loss loses $30 |

It is the same on gold or the Nasdaq 100 as on Bitcoin. So any balance follows the same calls, whichever mode our own
account runs in (practice, test or real), and no account's dollar amounts are ever needed. See
[Sizing](../agent/sizing.md).

## The call travels with its bracket

Each market can have one call, with its price and the take profit and stop loss it set then, in Lighter's prices. So a
follower can place its own take profit and stop loss on its own exchange, at the call's distances from its own entry,
sized to what it holds, one pair per market, and stay protected even if its agent or our signal goes down. A follower at
[horizon](../agent/limits.md#horizon) 10 follows our slow calls instead, which have no bracket: it places no pair, and
its emergency stop, 20% from the price, rests on the exchange.

## Calls are followed whole

Each call is opened whole or not at all. The agent opens it when:

- its market is among those the user follows,
- its activity is in the user's range and its confidence at or over the user's lowest confidence,
- its stop loss and take profit pass the agent's checks,
- the price on the user's exchange is within 1% of the signal's (see [Hyperliquid](../hyperliquid-setup.md), whose prices
  are its own), and for a market outside the six coins the exchange
  [trades it well enough](../agent/limits.md#other-markets-by-type).

A repeat adds one entry by the user's add rule, up to the user's adds per call. The user's caps can make an entry smaller,
and an entry with too little room left beside what the agent holds is not taken at all. A call's confidence is the chance
that it wins, as our model measured it when the call opened; it also sets the size of an entry.

## Why a follower closes when the call ends

When a call ends, it leaves the signal, and the agent closes what it holds of it, at whatever size it holds; at
horizon 10 the same goes for a slow call. A position an agent before 0.16.0 opened at a horizon above 1 holds its own
pair until one end fills. Since the size is the agent's own, and fixed when
each entry is taken, closing never depends on any other account's position.
