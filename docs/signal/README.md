# The signal

This section explains what FUZE publishes: signed trading calls, every few seconds and at every change. It is free,
public and read-only: anyone can read it, nobody needs an account, and reading it sends us nothing.

Our algorithm makes the calls, and a few times a day an AI model does (see [The short-term calls](../account/short-term/README.md)), and each call's own
result, time-stamped, is the public record (see [The public record](../record/README.md)). We also run
agents of our own in public, marked as run by FUZE in the [FUZE Fellowship](https://fuze.trade/fellowship). Your agent reads each call and decides by its own settings whether to open,
add, turn or close, how big, and where its own take profit and stop loss rest.

## In one paragraph

Every 5 seconds, and the moment anything changes, our signer publishes a small message: per coin (BTC, ETH, HYPE, LIT,
SOL, that is Solana, and ZEC, that is Zcash), our algorithm's call, if any: long or short, its confidence, the price it opened at, the
take profit and stop loss it set then, and how many times our algorithm has made it; our slow call on the coin, if
any: the side our slow trend rule holds, for days to weeks, with its 15% trailing stop; each coin's price; an activity
score for each coin; and a sentence saying the same in plain words. It may also carry other markets, each with what it is
and its name on each exchange (see [the protocol](../PROTOCOL.md#markets-the-message-describes)). Each message is signed with a private key that never leaves our trading side.
Anyone can check the signature against the public key printed in these docs and built into the agent.

The signal does not know who follows it. It carries no size at all: no dollar amount, no number of coins, no multiple
of a balance, no leverage, no entry of any account, and nothing about any follower. The same message serves an agent with $50 and one with
$50,000, in simulation, on the test exchange or with real money. Each agent decides on its own whether to open, add,
turn or close, and how big each entry is, from its own balance and settings (see [Sizing](../agent/sizing.md)).
Separately, the agent reports its trades and results to our server, as multiples of its balance and percent; see
[What your agent reports](../agent/sharing.md).

## The markets it carries

On 2 January 2027: the six coins (Bitcoin, Ether, HYPE, LIT, Solana and Zcash), and no market of another type. This is the
place where we list a new one, with its type and its date. An agent that follows a type says so when the signal carries no
market of it: "You follow commodity; our signal carries no such market now."

## The confidence

Each short-term call carries a confidence from 0.50 to 1: the chance that the call wins, as our model measures it when
the call opens, learned from six years of our algorithm's calls. A call wins when it ends in its own direction. With
take profit and stop loss both 2% away that is close to a coin flip: few calls are over 0.56 and almost none reach 0.60.
Our algorithm makes every call its rules find, about fifteen to twenty a day over the six coins; a call measured at 0.50
or under carries 0.50. The number is fixed for the call's `id` and is part of its time-stamped opening. Slow calls are
not measured and carry 0.50, as did the short-term calls opened from 18 to 30 December 2026.

Your agent decides which calls it takes: it opens a short-term call only at its lowest confidence or more, standard
0.51, about five a day.

One call is open per coin. A call at 0.51 or more ends an open call under 0.51 on its coin and takes its place with a
new `id`, on the same or the other side.

It is an estimate, not a promise: over any 100 calls the share won can be anywhere from about 45% to 59%.

Your agent sizes each entry from it: your risk per trade times 0.25 at 0.50, 0.6 at 0.51, 1.2 at 0.52, 1.4 at 0.54 and 2
at 0.60 or more, so an unsure call is a small trade. You set your
[lowest confidence](../agent/limits.md#lowest-confidence).

## The activity score

Each coin also carries an activity score from 0 to 100: how busy its market is now against its own last six days. 0
means its last hour was quieter than every one of those hours, 100 busier than every one. Each call carries the
activity its coin had when it opened. Your agent opens at any activity unless you choose an **activity allowed**,
for example from 30 to 100 to stay out of quiet hours (see [Limits](../agent/limits.md#activity-allowed)). Both fields
are optional: the server leaves them out when it does not know the value.

The activity score says how busy a market is. It does not say how likely a trade is to win.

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
