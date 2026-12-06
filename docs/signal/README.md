# The signal

This section explains what FUZE publishes: the account's position, signed, every few seconds and at every change. It
is free, public and read-only: anyone can read it, nobody needs an account, and reading it sends us nothing.

## In one paragraph

Every 5 seconds, and the moment anything changes, our signer publishes a small message: per coin (BTC, ETH, HYPE, LIT
and XMR, that is Monero), what the account holds as a multiple of its balance, the price it was computed at, the
short-term trade behind it (at most one per coin) with its take profit, stop loss and risk score, an activity score for
each coin, and a sentence saying the same in plain words. Each coin also carries a trend part, kept for version 3: since
6 December 2026 the account holds no slow trend position, so it is 0 with score 0 on every coin. Each message is signed with a private key that never leaves
our trading side. Anyone can check the signature against the public key printed in these docs and built into the agent.

The signal does not know who follows it. It carries no dollar amount, no number of coins and nothing about any
follower: only multiples of our own balance, and prices. The same message serves an agent with $50 and one with
$50,000, in simulation, on the test exchange or with real money. Each agent turns the multiple into its own size from
its own balance and its own limits. Separately, the agent reports its trades and results to our server, as
multiples of its balance and percent; see [What your agent reports](../agent/sharing.md).

## The risk score

Each short-term trade carries a score from 0 to 100: how much of our balance that trade can lose on a bad day, in
tenths of a percent. A score of 20 means 2% of the balance. Your agent works out the score at your horizon (ours at
horizon 1, more at a slower horizon, whose stop is further away) and follows a trade whole when that score is at or under
your **risk allowed** (standard 60), and skips it whole above it (see [Limits](../agent/limits.md#risk-allowed)).

The score orders how much a trade can lose. It does not say how likely a trade is to win; nothing we measured does.

## The activity score

Each coin also carries an activity score from 0 to 100: how busy its market is now against its own last six days. 0
means its last hour was quieter than every one of those hours, 100 busier than every one. Each short-term trade carries
the activity its coin had when it opened. Your agent opens at any activity unless you choose an **activity allowed**,
for example from 30 to 100 to stay out of quiet hours (see [Limits](../agent/limits.md#activity-allowed)). Both fields
are optional: an agent that does not know them ignores them.

The activity score says how busy a market is. It does not say how likely a trade is to win; nothing we measured does.

## Where to read it

| Address | Returns |
|---|---|
| `https://fuze.trade/v3/signal` | The current message |
| `https://fuze.trade/v3/stream` | A live stream (Server-Sent Events): the current message at once, then every new one |
| `https://fuze.trade/v1/key` | The public key, for information only: never trust a key fetched from the server |
| `https://fuze.trade/v1/record` | Unsigned public numbers for the website: balance, test period, balance curve, the short-term trades with their entries and time stamps |

Try it:

```sh
curl -s https://fuze.trade/v3/signal
```

Agent 0.7.0 reads version 3. Version 2 (`/v2/signal`, `/v2/stream`: Bitcoin, Ether, HYPE and LIT) is still served,
unchanged, for agents 0.6.x, and version 1 (`/v1/signal`, `/v1/stream`: Bitcoin and Ether only, no scores) for agents
0.4.x and 0.5.0. Version 3 adds Monero and one rule: an agent ignores a coin it does not know instead of refusing the
message, so a coin added later needs a newer agent, not a new version. Agent 0.8.0 also reads the optional activity
score; agents 0.7.x ignore it.

## Pages

| Page | Covers |
|---|---|
| [Positions, not orders](positions.md) | Why we publish what the account holds rather than what it trades |
| [Reading a message](reading.md) | Every field, with a live example |
| [Verifying a message yourself](verify.md) | Checking the signature in a few lines of Python |
| [Freshness and states](states.md) | How long a message is valid, and what live, flat and offline mean |
| [Protocol, version 3](../PROTOCOL.md) | The authoritative specification |
