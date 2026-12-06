# FUZE signal protocol, version 3

This page is the authoritative specification of the signal. For the same thing in plain words, see
[The signal](signal/README.md); to check a message yourself, see [Verifying a message yourself](signal/verify.md).

FUZE publishes **the position its own account holds**, signed. It does not publish orders. An agent that starts late,
reconnects, or misses a message still arrives at the same position.

Version 3 covers five coins, BTC, ETH, HYPE, LIT and XMR (Monero), and splits each coin's position into parts that
carry a **risk score**. Its payload has version 2's fields and rules, with one more rule: an agent does not refuse a
message because it names a coin the agent does not know; it checks that coin like any other and then ignores it (see
[Coins an agent does not know](#coins-an-agent-does-not-know)). So a new coin needs a new agent to be traded, never a
new version of the protocol. Agent 0.7.0 and later read version 3 only. Versions 1 and 2 are still served, unchanged,
for older agents (see [Older versions](#older-versions) below).

Since 29 November 2026 a version 3 message may also carry an **activity score**: on each coin, how busy its market is
now, and on each short-term trade, how busy its coin's market was when the trade opened. These are two optional fields,
not a new version: an agent that does not know them ignores them (see
[What the activity score means](#what-the-activity-score-means)). Agent 0.8.0 reads them.

**Since 6 December 2026 `trend.x` is 0 and `trend.score` is 0 on every coin.** Our account no longer holds a slow trend
part: an exchange account holds one position per coin at one leverage, so the slow part and the short-term trades only
netted against each other (see [The slow trend position](account/trend.md)). Each coin's `x` is now its scalp's `x`, or
0. The `trend` field stays because version 3 requires it, and every rule below holds unchanged; this is not a new
version. Agents 0.9.x close the slow parts they held when they read it; agent 0.10.0 ignores the trend part and follows
the scalps at the user's horizon (see [How an agent uses it](#how-an-agent-uses-it)).

Reading the signal sends nothing: these endpoints take no input. The agent reports its trades and results on a
separate endpoint, signed with a key of its own, never with a key, a balance or a dollar amount; see
[What your agent reports](agent/sharing.md). Nothing in a report reaches the signal or the signer.

## Endpoints (HTTPS, GET only)

| Path | Returns |
|---|---|
| `/v3/signal` | the current envelope |
| `/v3/stream` | Server-Sent Events: the current envelope at once, then each new one (`id:` is `seq`). A stream is closed after an hour; reconnect |
| `/v1/key` | `{"kid", "public_key"}`, for information only. **Agents must not trust it**: the key is pinned in the agent's source |
| `/v1/record` | unsigned public numbers for the website (balance, test period) |

Version 3 is signed with the same key and `kid` as versions 1 and 2. The v1, v2 and v3 messages made in the same tick
have the same `seq`, `rev`, `ts` and `expires`.

## Envelope

```json
{"payload": "<compact JSON text>", "sig": "<base64 Ed25519 signature over exactly the bytes of payload>", "kid": "k1"}
```

The signature covers the payload **text**. Verify first, parse after. Never re-serialise before verifying.

## Payload

```json
{"v": 3, "seq": 812, "rev": 57, "ts": 1795860000.123, "expires": 1795860060.123,
 "source": "paper", "state": "live",
 "targets": {
   "BTC":  {"x": -0.4712, "px": 90950.0, "trend": {"x": 0.0, "score": 0}, "activity": 58},
   "ETH":  {"x": 0.0,     "px": 3010.5,  "trend": {"x": 0.0, "score": 0}, "activity": 41},
   "HYPE": {"x": 0.0,     "px": 34.12,   "trend": {"x": 0.0, "score": 0}, "activity": 23},
   "LIT":  {"x": 0.3012,  "px": 2.59,    "trend": {"x": 0.0, "score": 0}, "activity": 9},
   "XMR":  {"x": 0.0,     "px": 416.25,  "trend": {"x": 0.0, "score": 0}, "activity": 64}},
 "scalps": [{"coin": "BTC", "x": -0.4712, "tp": 90500.0, "sl": 91400.0, "id": 4411, "score": 5, "activity": 71,
             "lev": 20, "entry": 90950.0},
            {"coin": "LIT", "x": 0.3012, "tp": 2.64, "sl": 2.564, "id": 4412, "score": 7, "activity": 9,
             "lev": 5, "entry": 2.59}],
 "why": "We hold short 0.47 times the balance on Bitcoin, ..."}
```

| Field | Meaning |
|---|---|
| `v` | protocol version: `3`. Ignore a message whose `v` you do not know |
| `seq` | rises by one with every signed message, heartbeats included. For spotting gaps; it may restart if the signer is rebuilt, so it is not the replay guard |
| `rev` | rises only when our position, a stop loss / take profit, or `state` changed. **Act on a new `rev`**, not on every message: `x` drifts with the price while our position does not. `px` and a coin's `activity` change without a new `rev` |
| `ts`, `expires` | unix seconds. `ts` rises with every message and **is the replay guard**. A message is valid until `expires` (60 s after `ts`); a heartbeat comes every 5 s |
| `source` | the account we trade: `paper` (practice money), `testnet`, `mainnet`. Independent of the follower's own mode: since `x` is a ratio, a follower in any mode (simulation, testnet, mainnet) can follow any source; an agent should say so when its mode risks more real money than the source |
| `state` | `live`: follow `targets`. `flat`: we closed everything and are staying out; close and stay out. `offline`: we have no fresh reading; hold what you have, open nothing new |
| `targets` | one entry per coin, keyed by its symbol: BTC, ETH, HYPE, LIT, XMR. A coin is present when the server has its price |
| `targets[coin].x` | the whole position on that coin, divided by our balance. Negative is short. `0` means none |
| `targets[coin].px` | the price `x` was computed at. While the coin has a short-term trade it is in Lighter's prices, the same prices as that trade's `tp` and `sl` |
| `targets[coin].trend` | `{"x", "score"}`: the part of the coin's position with no take profit and stop loss of its own (the slow trend part). It carries the emergency stop only. Since 6 December 2026 it is `{"x": 0.0, "score": 0}` on every coin. Optional `id`: a whole number that changes only when the server changes its slow part (opens, closes, turns or cuts it). While it and the side are the same, hold the units you gave the part: `trend.x` also moves with the price and the server's balance |
| `targets[coin].activity` | optional: a whole number from 0 to 100, how busy the coin's market is now against its own last six days (see [What the activity score means](#what-the-activity-score-means)). It moves with the hour and makes no new `rev`, as `px` does not. Left out when the server does not know it |
| `scalps` | the short-term trades: a list, possibly empty, at most one per coin. Each is the part of that coin's position with its own take profit `tp` and stop loss `sl` (prices on Lighter, where our account trades: the levels our own account rests there), with its `x`, its `id` (a new one for every new trade) and its `score`. `lev` (the leverage the trade was opened with) is for people reading the page; `entry` (its average entry price, optional) is where a follower's `scalp_wait` is measured from; a follower sizes from `x` alone |
| `scalps[i].activity` | optional: the activity its coin had when that short-term trade opened. Fixed for its `id`, like its `score`: later adds never change it. Left out when the server does not know it, for example for a trade that opened before the score existed |
| `why` | the same thing in plain words |

## Rules

An agent refuses a message that breaks any of these, as it refuses a message with a bad signature.

- `seq`, `rev`: whole numbers from 0. `ts`, `expires`: finite, `expires` after `ts` and at most 60 s after it.
  `source` and `state`: one of the values above. `why`: text of at most 2,000 characters.
- `targets`: at most 32 coins, each named by 1 to 20 ASCII letters and digits (BTC, ETH, HYPE, LIT, XMR today). Each
  has `x` (from -50 to 50), `px` (more than 0) and `trend: {"x", "score"}`, with an optional `id` (a whole number) in `trend`. `state: "live"` needs at least one target,
  counting coins the agent does not know.
- `scalps`: a list, possibly empty, **at most one per coin**, each coin present in `targets`. Each has `coin`, `x` (not
  0, the same sign as the coin's `x`, `|x|` not larger than the coin's `|x|` + 0.000001), `tp` and `sl` (more than 0),
  `id` (a whole number) and `score`.
- `trend.x` is the coin's `x` less that coin's scalp `x` (or less 0 when the coin has no scalp), within 0.001.
- `score`: a whole number from 0 to 100. A part with `x == 0` has score 0. A scalp's score is **fixed for its `id`**: it
  is set when the trade opens and never changed by later adds. A trend part's score changes only when the trend book
  decides (every 4 hours), not with the price.
- `activity`, on a target or on a scalp: optional. When it is present it is a whole number from 0 to 100, or the
  message is refused. A scalp's activity is **fixed for its `id`**, like its score. A target's activity moves with the
  hour and makes no new `rev`.

These rules hold for every coin in the message, known to the agent or not: a message with one malformed coin is
refused whole.

## Coins an agent does not know

The one rule version 3 adds. A coin in `targets` that is not among the coins the agent trades is not a reason to refuse
the message. The agent checks it with every rule above (its name, its target, its trend part, its scalp), so a
malformed message is still refused whole. Then it ignores that coin: it is left out of what the agent follows, the agent
wants 0 of it and never opens it, and its scalp is ignored with it. The agent says so once per coin while it runs, for
example: "The signal names DOGE, which this agent does not know; it is ignored. A newer agent may trade it." A live
message whose coins are all unknown to the agent is valid: that agent then wants 0 of every coin it knows.

In this repository, `clean()` in `src/fuze/protocol.py` returns the message without those coins and names them in
`ignored`, in the order the message gives them; the agent logs each name the first time it sees it.

## What a score means

How much of our balance the part can lose on a bad day, in tenths of a percent, capped at 100. A score of 20 means 2% of
the balance.

- A short-term trade: `round(10 × |x at open| × 103 / 100)`, that is 10.3 times its multiple at open. The 103 is a stop
  at most 1% from the entry (100 basis points, the widest stop the rules allow) plus 3 for costs.
- A trend part: `round(78.5 × |x| × yearly volatility)`, taken from the trend book's own decision, so it moves only
  every 4 hours. Since 6 December 2026 every trend part is 0 and scores 0.

**The score orders how much a part can lose. It does not say how likely a part is to win; nothing we measured does.**
A low score is not a sign of a good trade, and a high score is not a sign of a bad one.

## What the activity score means

How busy a coin's market is now, compared with its own last six days. Exactly: the share, in percent, of the coin's
closed hours in about the last six days (its hourly candles) that traded fewer dollars than its last hour. Its last
hour is the twelve five-minute slots before the current one; a slot with no trade counts as 0. It is measured on the
coin's futures market.

- 0 means the last hour was quieter than every one of those hours; 100 means it was busier than every one.
- Each coin is ranked against its own hours only, so a quiet coin and a busy coin both use the whole range. The
  calculation is the same for every coin.
- It moves as the hour goes on and makes no new `rev`.
- A short-term trade carries the activity its coin had when the trade opened, fixed for its `id`.
- The server leaves the field out when it does not know the value: a coin with under three days of hourly history, a
  coin whose last measurement is more than 15 minutes old, or a trade that opened before the score existed.

**The activity score says how busy a market is. It does not say how likely a trade is to win; nothing we measured
does.** Nothing we measured says that trading in busy hours or in quiet hours does better. Choosing when the agent
opens is the user's choice.

## How an agent uses it

This is how agent 0.10.0 uses it. Each agent has five settings for this: `horizon` (a whole number from 1, the scalper,
to 10, slow; standard 1), `risk_allowed` (0 to 100, standard 60), `coins` (a list among BTC, ETH, HYPE, LIT, XMR,
standard all five), and the activity allowed, `activity_min` and `activity_max` (whole numbers from 0 to 100, standard
0 and 100, `activity_min` not above `activity_max`). From the horizon `h` it takes a bracket factor
`m = 10^((h-1)/9)` and a size share `f = m^-0.3`: 1 and 1 at horizon 1, 10 and 0.5 at horizon 10. A scalp's score at the
horizon is `min(100, round(score × m × f))`. For each coin:

- not known to the agent: ignored, as above; the agent wants 0 of it and never opens it.
- not in `coins`: the agent wants 0 of it. It never opens it, closes what it holds of it, and ignores its scalp.
- in `coins`: the trend part is ignored. `want = scalp.x × f` if there is a scalp, its score at the horizon is at most
  `risk_allowed`, and `activity_min <= scalp.activity <= activity_max`; otherwise 0. A scalp is followed whole or
  skipped whole.

What the agent does with a scalp it follows:

- Its `tp` and `sl` must pass the agent's checks: `sl` on the losing side of the price and at most 1.5% from it, `tp` on
  the winning side. Otherwise it is not opened.
- At horizon 1 the agent rests the scalp's own `tp` and `sl` on the exchange, moves them when the signal does, follows
  the scalp's adds, and closes it when the signal does.
- Above horizon 1 the agent opens on the scalp at `f` of the size and rests its own `tp` and `sl`, each `m` times as far
  from the price at which it opens as the scalp's (and at most half the price away). It holds that position until one
  of them fills: later revisions of the scalp (adds, moved levels, its close) and the next scalp on that coin do not
  change it. A position keeps the horizon it opened at. A `flat` state, removing the coin from `coins`, and the agent's
  own daily loss stop, `stale_flat_min` and flatten close it.
- Anything a pair does not cover (a slow part an older agent held, a few units within the pair's slack) carries the
  emergency stop.

The activity allowed decides when the agent opens:

- From 0 to 100 (the standard), the agent opens at any activity, known or not.
- With a narrower range, a scalp is followed whole when the activity it opened at is inside the range and skipped
  whole otherwise. This is decided once, like the risk rule, and it never flips while the trade is open. A scalp whose
  `activity` the message does not carry is skipped.
- The activity score never closes anything: it decides only whether a scalp is opened.

Then the agent's own limits apply exactly as before: share of balance or fixed amount, cap per position, exposure cap,
balance ceiling, daily loss stop and the smallest order. Positions held above horizon 1 count first against the
exposure cap and are not resized by it. Our own account takes every scalp, at every activity: it is the source, and an
agent at horizon 1 with a risk allowed of 100 and an activity allowed from 0 to 100 does the same.

Agents 0.8.0 to 0.9.x take the trend part too, as `want = (trend.x if trend.score <= risk_allowed else 0) + (scalp.x
...)`; with every trend part at 0 since 6 December 2026, that adds nothing and they close what they held of it.

## What an agent must check, in this order

1. `kid` is a key pinned in its own source, and `sig` verifies over `payload` with that key.
2. `v == 3`.
3. `ts` is greater than the last `ts` it accepted (kept on disk, so a restart does not reset it).
4. `now < expires`, and `ts` is not more than 30 s in the future.

The agent also checks every rule above and drops a signed message that breaks one. It keeps only the fields named here.
A replayed message is at most 60 s old and never newer than one already accepted, so it cannot move a follower back to
an earlier position.

Anything that fails is dropped without acting. With no valid message for 60 s the agent treats the signal as `offline`.

## Following

A follower's position value for a coin is `want × percent/100 × its own balance` (a share of its balance) or
`want × fixed_usd` (a fixed amount), then cut to its own cap per position and exposure cap; units = value / price. The
limits are local and the signal cannot loosen them. A follower must not hold a constant dollar size regardless of `x`:
when a short-term trade closes, `x` goes to 0, and such a follower would never exit. Each trade should rest under its
own stop loss and take profit **on the exchange**, so it stays protected when the agent or the signal is down.

## Older versions

The server still serves versions 1 and 2, unchanged, beside version 3, signed in the same tick with the same key:

| Version | Paths | Coins | Read by |
|---|---|---|---|
| 3 | `/v3/signal`, `/v3/stream` | BTC, ETH, HYPE, LIT, XMR; any coin an agent does not know is ignored. May carry the optional activity score | agent 0.7.0 and later (0.8.0 also reads the activity score; 0.7.x ignores it) |
| 2 | `/v2/signal`, `/v2/stream` | BTC, ETH, HYPE, LIT only (a coin outside them refuses the message) | agents 0.6.x |
| 1 | `/v1/signal`, `/v1/stream` | BTC and ETH only, one `scalp` (on Bitcoin, or `null`) instead of `scalps`, no scores | agents 0.4.x and 0.5.0 |

Version 2 is version 3 without XMR and without the rule for coins an agent does not know. Each agent reads one version
only. Agent 0.7.0 refuses a version 1 or 2 message and says why: "a version 2 message: this agent reads version 3 of the
signal (/v3/signal)" (or "a version 1 message: ..."). Agents 0.6.x read version 2, agents 0.4.x and 0.5.0 version 1,
and they keep working; they never see Monero.

The activity score is two optional fields of version 3, not a new version. Agents 0.7.x keep only the fields they know,
so they ignore it and keep working. Agent 0.8.0 reads it. Versions 1 and 2 are byte for byte unchanged and never carry
it.

## Test vectors

`tests/vectors.json`, signed with a published test key (the Ed25519 private key whose 32 bytes are 0, 1, 2, ... 31):

- `valid`: three version 3 envelopes. A position on all five coins with a Bitcoin short-term trade, a heartbeat with the
  same `rev`, and `rev` 2 with that short-term trade closed;
- `tampered`: the first one with its payload changed after signing;
- `unknown_coin`: a valid version 3 envelope that also names DOGE, with a target and a short-term trade. It is accepted
  and DOGE is ignored;
- `activity`: a valid version 3 envelope that carries the activity score on two coins and on their short-term trades,
  and none on the other three coins;
- `v2`, `v1`: the version 2 and version 1 envelopes that earlier releases tested with. This agent refuses them.

Never pin the test key in a release.

## Signing key

| kid | Ed25519 public key (base64) |
|---|---|
| `k1` | `4YwkvSXI90nvycvuDte8h9N1ULf00v+PM95Yj3+8iNU=` |

A new key is announced in a release of this repository, never over the API.
