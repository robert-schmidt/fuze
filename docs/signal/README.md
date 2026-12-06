# The signal

This section explains what FUZE publishes: signed trading calls, every few seconds and at every change. It is free,
public and read-only: anyone can read it, nobody needs an account, and reading it sends us nothing.

Our algorithm and an AI make the calls (see [The short-term trades](../account/short-term/README.md)). Every call is
traded first on our own account, so each one has a public, time-stamped result: the account is the calls' track
record, not a position to copy (see [The public record](../record/README.md)). Your agent reads each call and decides by
its own settings whether to open, add, turn or close, and how big.

## In one paragraph

Every 5 seconds, and the moment anything changes, our signer publishes a small message: per coin (BTC, ETH, HYPE, LIT
and XMR, that is Monero), our call, if any: long or short, its confidence, how many entries it has,
its average entry, its take profit and its stop loss; each coin's price; an activity score for each coin; and a
sentence saying the same in plain words. Each message is signed with a private key that never leaves our trading side.
Anyone can check the signature against the public key printed in these docs and built into the agent.

The signal does not know who follows it. It carries no size at all: no dollar amount, no number of coins, no multiple
of our balance, no leverage, and nothing about any follower. The same message serves an agent with $50 and one with
$50,000, in simulation, on the test exchange or with real money. Each agent decides on its own whether to open, add,
turn or close, and how big each entry is, from its own balance and settings (see [Sizing](../agent/sizing.md)).
Separately, the agent reports its trades and results to our server, as multiples of its balance and percent; see
[What your agent reports](../agent/sharing.md).

## The confidence

Each call carries a confidence from 0.50 to 1: how sure the call that opened it, or last added to it, was. Our own
account takes more leverage on a surer call (20 times at 0.50, up to 40 times at 0.60 and above), and your agent sizes
the same way: an entry at 0.60 or more is twice an entry at 0.50, at the same risk per trade.

The confidence is our call's own measure. It is not a probability of winning: nothing we measured says how likely a
trade is to win.

## The activity score

Each coin also carries an activity score from 0 to 100: how busy its market is now against its own last six days. 0
means its last hour was quieter than every one of those hours, 100 busier than every one. Each call carries the
activity its coin had when it opened. Your agent opens at any activity unless you choose an **activity allowed**,
for example from 30 to 100 to stay out of quiet hours (see [Limits](../agent/limits.md#activity-allowed)). Both fields
are optional: the server leaves them out when it does not know the value.

The activity score says how busy a market is. It does not say how likely a trade is to win; nothing we measured does.

## Where to read it

| Address | Returns |
|---|---|
| `https://fuze.trade/v4/signal` | The current message |
| `https://fuze.trade/v4/stream` | A live stream (Server-Sent Events): the current message at once, then every new one |
| `https://fuze.trade/v1/key` | The public key, for information only: never trust a key fetched from the server |
| `https://fuze.trade/v1/record` | Unsigned public numbers for the website: balance, test period, balance curve, the short-term trades with their entries and time stamps |

Try it:

```sh
curl -s https://fuze.trade/v4/signal
```

Agent 0.11.0 and later read version 4. Versions 1 to 3, which published our position as a multiple of our balance, are
no longer served; an agent of 0.10.x or earlier needs the update (see [Install](../agent/start/install.md)).

## Pages

| Page | Covers |
|---|---|
| [Calls, not orders](positions.md) | Why we publish the calls the account holds rather than its orders, and no size |
| [Reading a message](reading.md) | Every field, with a live example |
| [Verifying a message yourself](verify.md) | Checking the signature in a few lines of Python |
| [Freshness and states](states.md) | How long a message is valid, and what live, flat and offline mean |
| [Protocol, version 4](../PROTOCOL.md) | The authoritative specification |
