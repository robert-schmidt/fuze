# The signal

This section explains what FUZE publishes: signed trading calls on onchain markets, every few seconds and at every
change. It is free, public and read-only: anyone can read it, nobody needs an account, and reading it sends us nothing.

Our algorithm makes the calls (see [The short-term calls](../account/short-term/README.md)), and each call's own
result, time-stamped, is the public record (see [The public record](../record/README.md)). Your agent reads each call
and decides by its own settings whether to open, add, turn or close, how big, and where its own take profit and stop
loss rest. We run agents of our own in public too, marked as run by FUZE in the
[FUZE Fellowship](https://fuze.trade/fellowship).

## In one paragraph

Every 5 seconds, and the moment anything changes, our signer publishes a small message. It carries, per market:

- our algorithm's **call**, if one is open: long or short, its confidence, the price it opened at, the take profit and
  stop loss it set then, and how many times our algorithm has made it;
- on the six coins, our **slow call**, if one is open: the side our slow trend rule holds, for days to weeks, with its
  15% trailing stop;
- the market's **price**, and when the server knows it an **activity score**;
- for each market outside the six coins, **what it is** and its name on each exchange (see
  [the protocol](../PROTOCOL.md#markets-the-message-describes)).

A sentence says the same in plain words. Each message is signed with a private key that never leaves our trading side.
Anyone can check the signature against the public key printed in these docs and built into the agent.

The signal does not know who follows it. It carries no size at all: no dollar amount, no number of units, no multiple
of a balance, no leverage, no entry of any account, and nothing about any follower. The same message serves an agent
with $50 and one with $50,000, in simulation, on the test exchange or with real money. Each agent sizes its entries from
its own balance and settings (see [Sizing](../agent/sizing.md)). Separately, the agent reports its trades and results to
our server, as multiples of its balance and percent; see [What your agent reports](../agent/sharing.md).

## The markets it carries

Ten markets on 2 January 2027. This is the place where we list a new one, with its type and its date.

| Market | In the signal | Type | On Lighter | On Hyperliquid | In the signal since |
|---|---|---|---|---|---|
| Bitcoin | `BTC` | one of the six coins | BTC | BTC | 25 November 2026 |
| Ether | `ETH` | one of the six coins | ETH | ETH | 25 November 2026 |
| HYPE | `HYPE` | one of the six coins | HYPE | HYPE | 28 November 2026 |
| LIT | `LIT` | one of the six coins | LIT | LIT | 28 November 2026 |
| Solana | `SOL` | one of the six coins | SOL | SOL | 6 December 2026 |
| Zcash | `ZEC` | one of the six coins | ZEC | ZEC | 25 December 2026 |
| Gold | `XAU` | `commodity` | XAU | xyz:GOLD | 2 January 2027 |
| Silver | `XAG` | `commodity` | XAG | xyz:SILVER | 2 January 2027 |
| WTI oil | `WTI` | `commodity` | WTI | xyz:CL | 2 January 2027 |
| Nasdaq 100 | `US100` | `index` | US100 | xyz:XYZ100 | 2 January 2027 |

Solana took the place of Monero (XMR), which the signal carried from 28 November to 6 December 2026.

**The same rules on every market.** Our algorithm calls long or short, take profit and stop loss are 2% from the price,
and a call ends at whichever comes first, or after 24 hours. At most one call is open per market. Slow calls are on the
six coins only.

**An agent follows the six coins at first.** The others it follows by their type, when its user chooses the type: see
[Limits: Markets](../agent/limits.md#markets).

**They are onchain perpetual futures:** contracts without an end date that follow the price of a coin, a commodity or an
index, traded on the onchain exchanges Lighter and Hyperliquid (there the four others are on a builder exchange named
`xyz`). They trade around the clock.

- **The market behind one of the four others closes** at night and on weekends: the exchange where gold, oil or stocks are
  traded. The onchain market goes on meanwhile. When the one behind it reopens, the price can jump, past a stop loss too.
- **WTI oil moves from one futures contract to the next every month.** The exchanges move the price over about five days.

What trading each of them costs is on [Sizing](../agent/sizing.md#each-market-on-each-exchange).

## The confidence

Each short-term call carries a confidence from 0.50 to 1: the chance that the call wins, as our model measures it when
the call opens. A call wins when it ends in its own direction. With take profit and stop loss both 2% away that is close
to a coin flip: few calls are over 0.56 and almost none reach 0.60.

The model learned from six years of our algorithm's calls on coins. The same model measures the calls on gold, silver, oil
and the Nasdaq 100.

Our algorithm makes every call it finds: about fifteen to twenty a day over the six coins, and about seven more on the
four others. A call measured at 0.50 or under carries 0.50. The number is fixed for the call's `id` and is part of its
time-stamped opening. Slow calls are not measured and carry 0.50, as did the short-term calls opened from 18 to 30
December 2026.

Your agent decides which calls it takes: it opens a short-term call only at its
[lowest confidence](../agent/limits.md#lowest-confidence) or more. The standard is 0.51, about five a day on the six
coins. A call counts in our win rate at 0.51 or more, whatever the market.

One call is open per market. A call at 0.51 or more ends an open call under 0.51 on its market and takes its place with a
new `id`, on the same or the other side.

It is an estimate, not a promise: over any 100 calls the share won can easily be anywhere from about 42% to 62%.

Your agent sizes each entry from it: your risk per trade times 0.25 at 0.50, 0.6 at 0.51, 1.2 at 0.52, 1.4 at 0.54 and 2
at 0.60 or more, so an unsure call is a small trade.

## The activity score

A market can carry an activity score from 0 to 100: how busy it is now against its own last six days. 0 means its last
hour was quieter than every one of those hours, 100 busier than every one. A call carries the activity its market had when
it opened. Your agent opens at any activity unless you choose an **activity allowed**, for example from 30 to 100 to stay
out of quiet hours (see [Limits](../agent/limits.md#activity-allowed)). Both fields are optional: the server leaves them
out when it does not know the value.

The activity score says how busy a market is. It does not say how likely a trade is to win.

## The speed score

A call can also carry a speed score from 0 to 100: how far its market's price moved in the hour before the call opened,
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
| `https://fuze.trade/v1/record` | Unsigned public numbers for the website: our algorithm's latest calls with their results and time stamps, their average after costs, and the balance figures |

Try it:

```sh
curl -s https://fuze.trade/v5/signal
```

Agent 0.14.0 and later read version 5, the only one served. An older agent must update (see
[Install: Updating](../agent/start/install.md#updating)). What versions 1 to 4 published is in
[the protocol](../PROTOCOL.md#earlier-versions).

## Pages

| Page | Covers |
|---|---|
| [Calls, not orders](positions.md) | Why we publish our algorithm's calls rather than orders, and nothing of any account |
| [Reading a message](reading.md) | Every field, with an example |
| [Verifying a message yourself](verify.md) | Checking the signature in a few lines of Python |
| [Freshness and states](states.md) | How long a message is valid, and what live, flat and offline mean |
| [Protocol, version 5](../PROTOCOL.md) | The authoritative specification |
