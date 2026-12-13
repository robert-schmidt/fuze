# FUZE signal protocol, version 5

This page is the authoritative specification of the signal. For the same thing in plain words, see
[The signal](signal/README.md); to check a message yourself, see [Verifying a message yourself](signal/verify.md).

FUZE publishes **signed trading calls** made by our algorithm: per coin, long or short, how sure it is (the
confidence), the price the call opened at, the take profit and stop loss it set then, how many times our algorithm has
made the call, and each coin's price. The signal carries **nothing of any account**: no size, no amount, no multiple
of a balance, no leverage, no entry of ours. Each agent decides everything else from its own settings: whether to
open, how much to put on, when to add, where its own take profit and stop loss rest, when to turn and close. Our own
account is a public example: it runs this same agent with the standard settings and follows the calls like any other
agent. The signal does not publish orders
either: an agent that starts late, reconnects, or misses a message still sees the same calls.

Version 5 (11 December 2026) replaces version 4, which described our account's position on each call (its entries,
its average entry and its take profit and stop loss as they moved). Agent 0.14.0 and later read version 5 and refuse
an earlier version in plain words. Version 4 was retired on 12 December 2026: agents before 0.14.0 must update (see
[Earlier versions](#earlier-versions)).

Reading the signal sends nothing: these endpoints take no input. The agent reports its trades and results on a
separate endpoint, signed with a key of its own, never with a key, a balance or a dollar amount; see
[What your agent reports](agent/sharing.md). Nothing in a report reaches the signal or the signer, and nothing about any
agent is in the signal.

## Endpoints (HTTPS, GET only)

| Path | Returns |
|---|---|
| `/v5/signal` | the current envelope |
| `/v5/stream` | Server-Sent Events: the current envelope at once, then each new one (`id:` is `seq`). A stream is closed after an hour; reconnect |
| `/v1/key` | `{"kid", "public_key"}`, for information only. **Agents must not trust it**: the key is pinned in the agent's source |
| `/v1/record` | unsigned public numbers for the website: our algorithm's latest calls with their results and proofs, the count behind the real-money lock, and the balance figures |

## Envelope

```json
{"payload": "<compact JSON text>", "sig": "<base64 Ed25519 signature over exactly the bytes of payload>", "kid": "k1"}
```

The signature covers the payload **text**. Verify first, parse after. Never re-serialise before verifying. A payload
is at most 16,384 bytes.

## Payload

The first message of the test vectors (`tests/vectors.json`):

```json
{"v": 5, "seq": 1, "rev": 1, "ts": 1000.0, "expires": 1060.0, "source": "paper", "state": "live",
 "prices": {"BTC": 60000.0, "ETH": 2000.0},
 "calls": [{"coin": "BTC", "id": 7, "side": "short", "confidence": 0.55, "px": 60000.0,
            "tp": 59400.0, "sl": 60420.0, "repeats": 1, "opened": 990}],
 "why": "Our algorithm calls a short on Bitcoin (call 7, confidence 0.55, made once): take profit 59,400, stop loss 60,420."}
```

A live message carries a price on every coin the server has one for, and may carry the activity score:

```json
{"v": 5, "seq": 812, "rev": 57, "ts": 1795860000.123, "expires": 1795860060.123, "source": "paper", "state": "live",
 "prices": {"BTC": 90850.0, "ETH": 3010.5, "HYPE": 34.12, "LIT": 2.59, "SOL": 59.01},
 "activity": {"BTC": 58, "ETH": 41, "HYPE": 23, "LIT": 9, "SOL": 64},
 "calls": [{"coin": "BTC", "id": 4411, "side": "short", "confidence": 0.55, "px": 90950.0,
            "tp": 90500.0, "sl": 91400.0, "repeats": 2, "opened": 1795859100, "activity": 71},
           {"coin": "LIT", "id": 4412, "side": "long", "confidence": 0.6, "px": 2.59,
            "tp": 2.64, "sl": 2.564, "repeats": 1, "opened": 1795859700, "activity": 9}],
 "why": "Our algorithm calls a short on Bitcoin (call 4411, confidence 0.55, made twice): take profit 90,500, stop loss 91,400; a long on LIT (call 4412, confidence 0.60, made once): take profit 2.64, stop loss 2.564."}
```

| Field | Meaning |
|---|---|
| `v` | protocol version: `5`. Ignore a message whose `v` you do not know |
| `seq` | rises by one with every signed message, heartbeats included. For spotting gaps; it may restart if the signer is rebuilt, so it is not the replay guard |
| `rev` | rises only when a call opens, is made again (its `repeats` rises), or ends, or when `state` or `source` changes. **Act on a new `rev`**, not on every message. `prices` and `activity` change without a new `rev` |
| `ts`, `expires` | unix seconds. `ts` rises with every message and **is the replay guard**. A message is valid until `expires` (60 s after `ts`); a heartbeat comes every 5 s |
| `source` | the mode our own account, the public example, runs in: `paper` (practice money), `testnet`, `mainnet`. The calls are the same in every mode, and since the signal carries no size, a follower in any mode (simulation, testnet, mainnet) can follow them; an agent should say so when its mode risks more real money than the source |
| `state` | `live`: follow `calls`. `flat`: we stopped the calls by hand and are staying out (an emergency stop); close and stay out. `offline`: the server has no fresh calls or prices; hold what you have, open nothing new |
| `prices` | one price per coin, keyed by its symbol (BTC, ETH, HYPE, LIT, SOL), in Lighter's prices, the prices the calls' levels are set in. A coin is present when the server has its price; an `offline` message may carry none |
| `activity` | optional: per coin, a whole number from 0 to 100, how busy the coin's market is now against its own last six days (see [What the activity score means](#what-the-activity-score-means)). It moves with the hour and makes no new `rev`. A coin is left out when the server does not know it |
| `calls` | the calls open now: a list, possibly empty, at most one per coin |
| `calls[i].coin` | the coin's symbol, one that has a price in `prices` |
| `calls[i].id` | a whole number, new for every call. The same `id` with a higher `repeats` is the same call made again |
| `calls[i].side` | `long` or `short` |
| `calls[i].confidence` | from 0.5 to 1: how sure our algorithm was when it last made the call. It is not a probability of winning |
| `calls[i].px` | the price when the call opened. Fixed for its `id` |
| `calls[i].tp`, `calls[i].sl` | the take profit and stop loss the call set when it opened, as prices measured from `px`. Fixed for its `id`: they never move. An agent rests its own at the same distances from its own average entry |
| `calls[i].repeats` | how many times our algorithm has made the call: 1 when it opens, one more each time it makes the same call again while it is open |
| `calls[i].opened` | unix seconds, when the call opened |
| `calls[i].activity` | optional: the activity its coin had when the call opened, fixed for its `id`. Left out when the server does not know it |
| `why` | the same thing in plain words |

A call opens when our algorithm calls a side on a coin that has no open call, at Lighter's mid price then (`px`). Its
take profit and stop loss are set from `px` and fixed for its whole life: take profit 150 bps and stop loss 100 bps
from `px`, the stop never more than 1% away; a burst (a call against the slow trend) has its stop loss at 0.8 of that
distance. Each later call on the same side adds 1 to `repeats` and changes neither its levels nor its end. A call on
the other side is ignored: a call is never reversed. A call ends at the first of:

- Lighter's mid price touching its take profit or its stop loss;
- 8 hours after it opened;
- for a burst, 60 minutes after it opened, if it is losing then;
- our manual stop (`state: "flat"`).

When it ends, it leaves `calls` with a new `rev`. No account's position opens or ends a call. Each call's opening and
end are time-stamped with OpenTimestamps, and its own result, in percent from `px` to where it ended, is what the
public record and the real-money lock count (see [Proof of results](record/proofs.md)).

## Rules

An agent refuses a message that breaks any of these, as it refuses a message with a bad signature.

- `seq`, `rev`: whole numbers from 0 (under 2^53). `ts`, `expires`: finite numbers from 0, `expires` after `ts` and at
  most 60 s after it. `source` and `state`: one of the values above. `why`: text of at most 2,000 characters; the agent
  drops characters that are not printable.
- `prices`: an object of at most 32 coins, each named by 1 to 20 ASCII letters and digits, each price a finite number
  above 0 and at most 1,000,000,000. `state: "live"` needs at least one price, counting coins the agent does not know.
- `activity`: optional; an object of at most 32 coins, each one present in `prices`, each value a whole number from 0
  to 100.
- `calls`: a list of at most 32, **at most one per coin**, each coin present in `prices`. Each call has `id` (a whole
  number), `side` (`long` or `short`), `confidence` (from 0.5 to 1), `px`, `tp` and `sl` (prices, by the same rule as
  `prices`), `repeats` (a whole number from 1 to 1,000) and `opened` (a finite number from 0); `activity` is optional
  and, when present, a whole number from 0 to 100.
- A call's take profit is on its winning side of `px` and its stop loss on its losing side: on a long `sl < px < tp`,
  on a short `tp < px < sl`.
- `state: "flat"` and `state: "offline"` carry no call.

These rules hold for every coin in the message, known to the agent or not: a message with one malformed coin is
refused whole.

## Coins an agent does not know

A coin in `prices` that is not among the coins the agent trades is not a reason to refuse the message. The agent checks
it with every rule above (its name, its price, its activity, its call), so a malformed message is still refused whole.
Then it ignores that coin: it is left out of what the agent follows, the agent wants 0 of it and never opens it, and its
call is ignored with it. The agent says so once per coin while it runs, for example: "The signal names DOGE, which this
agent does not know; it is ignored. A newer agent may trade it." A live message whose coins are all unknown to the agent
is valid: that agent then wants 0 of every coin it knows. So a new coin needs a new agent to be traded, never a new
version of the protocol.

In this repository, `clean()` in `src/fuze/protocol.py` returns the message without those coins and names them in
`ignored`, in the order the message gives them; the agent logs each name the first time it sees it.

## What the activity score means

How busy a coin's market is now, compared with its own last six days. Exactly: the share, in percent, of the coin's
closed hours in about the last six days (its hourly candles) that traded fewer dollars than its last hour. Its last
hour is the twelve five-minute slots before the current one; a slot with no trade counts as 0. It is measured on the
coin's futures market.

- 0 means the last hour was quieter than every one of those hours; 100 means it was busier than every one.
- Each coin is ranked against its own hours only, so a quiet coin and a busy coin both use the whole range. The
  calculation is the same for every coin.
- It moves as the hour goes on and makes no new `rev`.
- A call carries the activity its coin had when the call opened, fixed for its `id`.
- The server leaves the field out when it does not know the value: a coin with under three days of hourly history, a
  coin whose last measurement is more than 15 minutes old, or a call that opened before the score existed.

**The activity score says how busy a market is. It does not say how likely a trade is to win; nothing we measured
does.** Nothing we measured says that trading in busy hours or in quiet hours does better. Choosing when the agent
opens is the user's choice.

## How an agent uses it

This is how agent 0.15.1 uses it. Everything about the follower's money is decided in the agent, from its own settings:
`risk_per_trade` (0.1 to 10, in percent of its balance, standard 1), `max_adds` (0 to 10, standard 3, so at most 4 entries), the add rule
(`add_at_loss`, standard on, and `add_from_bps`, 0 to 1,000, standard 1,000: never in profit), the moving stop (`trail`, standard on),
`horizon` (1, the scalper, to 10, slow; standard 1), `coins` (among BTC, ETH, HYPE, LIT, SOL, standard all five), the
activity allowed (`activity_min` and `activity_max`, 0 to 100, standard 0 and 100) and its caps. The standard settings
are the rules our own account runs.

For each coin:

- **not known to the agent:** ignored, as above; the agent wants 0 of it and never opens it.
- **not in `coins`:** the agent wants 0 of it: it never opens it, closes what it holds of it, and ignores its call.
- **a call the agent does not hold:** opened with one entry, when its activity is inside the activity allowed (with the
  standard range, always), the price is still between its `tp` and `sl`, and its `sl` is at most 1.5% from its `px`.
  A call that already closed at the agent's own take profit or stop loss is never opened again. An agent that first
  sees a call made several times opens one entry.
- **the call it holds, with a higher `repeats`:** our algorithm made it again. At horizon 1 the agent adds one entry
  when it has fewer than `max_adds` adds on the call, the price is still between the call's `tp` and `sl`, and its own
  position is at a loss (with `add_at_loss` on) or at least `add_from_bps` in profit from its own average entry. In
  between it adds nothing. Several repeats between two of its steps count as one.
- **a call with a new `id`:** the old call ended. At horizon 1 the agent takes the new call as it opens: on the other
  side that is a turn (cancel the take profit and stop loss, close with a reduce-only order, then open one entry of the
  new side).
- **no call:** at horizon 1 the agent closes what it held of the coin's call.

One entry is sized `risk_per_trade/100 × balance ÷ max(0.005, stop distance) × confidence factor × size factor`, where
the stop distance at horizon 1 is the call's own, `|sl / px − 1|`, the confidence factor rises in a straight line from
1 at confidence 0.50 to 2 at 0.60 and above, and the size factor is `f` below. So a full stop loss on one entry costs
`risk_per_trade` percent of the balance at confidence 0.50 and horizon 1. A position is the sum of its entries, each
fixed when taken. Then the agent's caps apply: cap per position, the highest leverage Lighter allows on each coin's
market (from Lighter's market list; on 6 December 2026 BTC and ETH 50, HYPE 20, LIT 5, SOL 25), the exposure cap
`max_x` across coins, the margin of all positions together (each one's value over that leverage) within 90% of the
balance, the balance ceiling, the daily loss stop and the smallest order. On Lighter the agent sets each market to
that leverage, cross margin, before it opens there.

At horizon 1 the agent rests its own take profit and stop loss for the whole position at the call's distances from its
own average entry, as the exchange shows it: `entry × tp / px` and `entry × sl / px`. After an add at a loss both move
out with the average; after an add in profit (only with `add_from_bps` under 1,000) its stop loss is at least the new
average entry. With `trail` on, the
moving stop: once the position is 50 bps in profit from its own average entry its stop loss keeps 25 bps of profit,
at 80 bps it keeps 50, then every 30 bps further it keeps 30 more, and it never moves back. The agent places the pair
again only when its levels change.

From the horizon `h` it takes a bracket factor `m = 10^((h-1)/9)` and a size factor `f = m^-0.3`: 1 and 1 at horizon
1, 10 and 0.5 at horizon 10. Above horizon 1 the agent opens at `f` of the size and rests its own `tp` and `sl`, each
`m` times as far from the call's `px` as the call's (and at most half the price away); the stop distance it sizes on is
then the one from the price to its own `sl`, divided by `m`. It holds that position until one of them fills, and never
adds: later revisions of the call (repeats, its end) and the next call on that coin do not change it. A position
keeps the horizon it opened at. A `flat` state, removing the coin from `coins`, and the agent's own daily loss stop,
`stale_flat_min` and flatten close it. Anything a pair does not cover carries the agent's emergency stop, 20% from the
price.

## What an agent must check, in this order

1. `kid` is a key pinned in its own source, and `sig` verifies over `payload` with that key.
2. `v == 5`.
3. `ts` is greater than the last `ts` it accepted (kept on disk, so a restart does not reset it).
4. `now < expires`, and `ts` is not more than 30 s in the future.

The agent also checks every rule above and drops a signed message that breaks one. It keeps only the fields named here.
A replayed message is at most 60 s old and never newer than one already accepted, so it cannot move a follower back to
an earlier call.

Anything that fails is dropped without acting. With no valid message for 60 s the agent treats the signal as `offline`.

## Earlier versions

| Version | Paths | What it published | Read by |
|---|---|---|---|
| 4 | `/v4/signal`, `/v4/stream` (no longer served since 12 December 2026) | our account's calls: side, confidence, its entries, its average entry and its levels as they moved, prices; no size | agents 0.11.0 to 0.13.x |
| 3 | `/v3/signal`, `/v3/stream` (no longer served) | our position on five coins as a multiple of our balance, its short-term trades with risk scores | agents 0.7.0 to 0.10.x |
| 2 | `/v2/signal`, `/v2/stream` (no longer served) | version 3 without Monero | agents 0.6.x |
| 1 | `/v1/signal`, `/v1/stream` (no longer served) | Bitcoin and Ether only, one short-term trade | agents 0.4.x and 0.5.0 |

Agent 0.14.0 refuses a message of versions 1 to 4 and says why: "a version 4 message: this agent reads version 5 of
the signal (/v5/signal)". An agent before 0.14.0 gets no message of its version (the old paths answer 404): it holds
what it has and opens nothing new until it is updated (with `stale_flat_min` set, it closes everything after that many
minutes). Update it with the command on [Install: Updating](agent/start/install.md#updating). Its
settings file loads unchanged, with the add rule and the moving stop at their standard values (see
[Sizing: Settings from an earlier agent](agent/sizing.md#settings-from-an-earlier-agent)). A position it holds on a call
that is still open stays open: the first version 5 message adds nothing and trades nothing, and the agent places that
position's take profit and stop loss again at the call's distances from its own average entry.

## Test vectors

`tests/vectors.json`, signed with a published test key (the Ed25519 private key whose 32 bytes are 0, 1, 2, ... 31):

- `valid`: three version 5 envelopes. A live message with a Bitcoin short (call 7, confidence 0.55, made once), a
  heartbeat with the same `rev`, and `rev` 2 with no call open;
- `tampered`: the first one with its payload changed after signing.

Never pin the test key in a release.

## Signing key

| kid | Ed25519 public key (base64) |
|---|---|
| `k1` | `4YwkvSXI90nvycvuDte8h9N1ULf00v+PM95Yj3+8iNU=` |

A new key is announced in a release of this repository, never over the API.
