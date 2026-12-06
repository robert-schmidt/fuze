# Calls, not orders

This page explains the main design choices of the signal: it publishes the calls the account holds, not the orders it
sends, and it publishes no size.

## The problem with orders

If we published orders ("sell 0.02 BTC now"), a follower who started late, lost the connection for a minute, or missed
one message would hold the wrong position, and nothing would ever correct it. Every missed or repeated message would add
up.

## A call is self-correcting

We publish the **state** of each call: "we hold a short on Bitcoin, call 4411, confidence 0.55, two entries, take
profit 90,500, stop loss 91,400". A follower compares that with what it holds and acts on the difference: a call it
does not hold is opened, more entries is an add, a new call on the other side is a turn, a call that is gone is closed.
If it starts late, reconnects or misses messages, the next message brings it to the same calls. A repeated message
changes nothing.

## No size at all

The signal carries no amount, no number of coins, no multiple of our balance and no leverage. A size would tie a
follower's money to ours: how big our account is, how much leverage it took, how it sized an add. Each follower instead
sizes from its own settings, its **risk per trade**: how much of its balance one entry loses if the call's stop loss
fills.

| The call | Follower | One entry |
|---|---|---|
| Bitcoin short, confidence 0.55, stop loss 1% away | $1,000 balance, risk per trade 1% | short $1,500 of Bitcoin; a full stop loss loses $15 |
| The same | $5,000 balance, risk per trade 1% | short $7,500; a full stop loss loses $75 |
| The same | $5,000 balance, risk per trade 0.5% | short $3,750; a full stop loss loses $37.50 |

So any balance can follow any of our accounts (practice, test or real), and the account's own dollar amounts are never
needed. See [Sizing](../agent/sizing.md).

## The call travels with its bracket

Each coin can have one call, with its take profit and stop loss as prices, in our account's prices. So a follower can
place a take profit and stop loss on its own exchange, sized to what it holds, one pair per coin, and stay protected
even if its agent or our signal goes down. A follower at a slower [horizon](../agent/limits.md#horizon) places its pair
further out, at a smaller size, and holds the position until one of them fills.

## Calls are followed whole

Each call is opened whole or not at all: the agent opens it when its coin is among the user's coins, its activity is in
the user's range, and its stop loss and take profit pass the agent's checks. Our adds are followed up to the user's adds
per call. The agent never takes half a call. The confidence says how sure our call was, not how likely it is to win.

## Why a follower closes when we close

When our account closes a call, it leaves the signal. An agent at horizon 1 closes what it holds of it, at whatever size
it holds; an agent at a slower horizon holds its own pair until one end fills. Since the size is the agent's own, and
fixed when each entry is taken, closing never depends on how big our position was.
