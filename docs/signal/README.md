# The signal

This section explains what FUZE publishes: signed trading calls, every few seconds and at every change. It is free,
public and read-only: anyone can read it, nobody needs an account, and reading it sends us nothing.

Our algorithm makes the calls (see [The short-term calls](../account/short-term/README.md)), and each call's own
result, time-stamped, is the public record (see [The public record](../record/README.md)). Our own account is a public
example: it runs this same agent with the standard settings and follows the calls like any other agent. Your agent reads each call and decides by its own settings whether to open,
add, turn or close, how big, and where its own take profit and stop loss rest.

## In one paragraph

Every 5 seconds, and the moment anything changes, our signer publishes a small message: per coin (BTC, ETH, HYPE, LIT,
SOL, that is Solana, and ZEC, that is Zcash), our algorithm's call, if any: long or short, its confidence, the price it opened at, the
take profit and stop loss it set then, and how many times our algorithm has made it; our slow call on the coin, if
any: the side our slow trend rule holds, for days to weeks, with its 15% trailing stop; each coin's price; an activity
score for each coin; and a sentence saying the same in plain words. Each message is signed with a private key that never leaves our trading side.
Anyone can check the signature against the public key printed in these docs and built into the agent.

The signal does not know who follows it. It carries no size at all: no dollar amount, no number of coins, no multiple
of a balance, no leverage, no entry of any account, and nothing about any follower. The same message serves an agent with $50 and one with
$50,000, in simulation, on the test exchange or with real money. Each agent decides on its own whether to open, add,
turn or close, and how big each entry is, from its own balance and settings (see [Sizing](../agent/sizing.md)).
Separately, the agent reports its trades and results to our server, as multiples of its balance and percent; see
[What your agent reports](../agent/sharing.md).

## The confidence

Each call carries a confidence from 0.50 to 1: how sure our algorithm was when it last made the call. Your agent sizes
from it: an entry at 0.60 or more is twice an entry at 0.50, at the same risk per trade. Since 18 December 2026 every
call, slow calls included, carries 0.50: nothing in our tests ranks one call above another, so an entry risks exactly
your risk per trade.

The confidence is our call's own measure. It is not a probability of winning: nothing we measured says how likely a
trade is to win.

## The activity score

Each coin also carries an activity score from 0 to 100: how busy its market is now against its own last six days. 0
means its last hour was quieter than every one of those hours, 100 busier than every one. Each call carries the
activity its coin had when it opened. Your agent opens at any activity unless you choose an **activity allowed**,
for example from 30 to 100 to stay out of quiet hours (see [Limits](../agent/limits.md#activity-allowed)). Both fields
are optional: the server leaves them out when it does not know the value.

The activity score says how busy a market is. It does not say how likely a trade is to win; nothing we measured does.

## The speed score

Each call also carries a speed score from 0 to 100: how far its coin's price moved in the hour before the call opened,
against its own last six days. 0 means that hour moved less than every one of those hours, 100 more than every one. An
agent runs no moving stop on a call that opened with its activity and its speed both at 50 or more (see
[How following works](../agent/following.md#5-take-profit-stop-loss-and-your-horizon)). The field is optional too, and
like activity it does not say how likely a trade is to win.

## Where to read it

| Address | Returns |
|---|---|
| `https://fuze.trade/v5/signal` | The current message |
| `https://fuze.trade/v5/stream` | A live stream (Server-Sent Events): the current message at once, then every new one |
| `https://fuze.trade/v1/key` | The public key, for information only: never trust a key fetched from the server |
| `https://fuze.trade/v1/record` | Unsigned public numbers for the website: our algorithm's latest calls with their results and time stamps, the figures behind the real-money lock, and the balance figures |

Try it:

```sh
curl -s https://fuze.trade/v5/signal
```

Agent 0.14.0 and later read version 5. Version 4, which described our account's position on each call, was retired
on 12 December 2026; versions 1 to 3 before it. None of them is served any more: an agent before 0.14.0 must update
(see [Install: Updating](../agent/start/install.md#updating)).

## Pages

| Page | Covers |
|---|---|
| [Calls, not orders](positions.md) | Why we publish our algorithm's calls rather than orders, and nothing of any account |
| [Reading a message](reading.md) | Every field, with a live example |
| [Verifying a message yourself](verify.md) | Checking the signature in a few lines of Python |
| [Freshness and states](states.md) | How long a message is valid, and what live, flat and offline mean |
| [Protocol, version 5](../PROTOCOL.md) | The authoritative specification |
