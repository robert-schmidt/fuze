# FUZE signal protocol, version 4

This page is the authoritative specification of the signal. For the same thing in plain words, see
[The signal](signal/README.md); to check a message yourself, see [Verifying a message yourself](signal/verify.md).

FUZE publishes **signed trading calls**: per coin, long or short, how sure we are of it (the confidence), how many
entries it has, its average entry, its take profit and its stop loss, all in our account's prices, and each coin's
price. Our algorithm and an AI make the calls, and our account trades every call first, as its track record. The
signal publishes **no size**: no amount, no multiple of our balance, no leverage. Each agent decides how much to put
on a call, and whether to open, add, turn or close, from its own settings. It does not publish orders either: an agent
that starts late, reconnects, or misses a message still sees the same calls.

Version 4 (6 December 2026) replaces version 3, which published our position as a multiple of our balance. Versions 1,
2 and 3 are no longer served: their paths answer 404, and agent 0.11.0 refuses a message of any of them in plain words
(see [Earlier versions](#earlier-versions)). Agent 0.11.0 and later read version 4.

Reading the signal sends nothing: these endpoints take no input. The agent reports its trades and results on a
separate endpoint, signed with a key of its own, never with a key, a balance or a dollar amount; see
[What your agent reports](agent/sharing.md). Nothing in a report reaches the signal or the signer, and nothing about any
agent is in the signal.

## Endpoints (HTTPS, GET only)

| Path | Returns |
|---|---|
| `/v4/signal` | the current envelope |
| `/v4/stream` | Server-Sent Events: the current envelope at once, then each new one (`id:` is `seq`). A stream is closed after an hour; reconnect |
| `/v1/key` | `{"kid", "public_key"}`, for information only. **Agents must not trust it**: the key is pinned in the agent's source |
| `/v1/record` | unsigned public numbers for the website (balance, test period) |

## Envelope

```json
{"payload": "<compact JSON text>", "sig": "<base64 Ed25519 signature over exactly the bytes of payload>", "kid": "k1"}
```

The signature covers the payload **text**. Verify first, parse after. Never re-serialise before verifying. A payload
is at most 16,384 bytes.

## Payload

The first message of the test vectors (`tests/vectors.json`):

```json
{"v": 4, "seq": 1, "rev": 1, "ts": 1000.0, "expires": 1060.0, "source": "paper", "state": "live",
 "prices": {"BTC": 60000.0, "ETH": 2000.0},
 "calls": [{"coin": "BTC", "id": 7, "side": "short", "confidence": 0.55, "entries": 1, "entry": 60000.0,
            "tp": 59400.0, "sl": 60420.0, "opened": 990}],
 "why": "We hold a short on Bitcoin (call 7, confidence 0.55, 1 entry): take profit 59,400, stop loss 60,420."}
```

A live message from our account carries a price on every coin it has one for, and may carry the activity score:

```json
{"v": 4, "seq": 812, "rev": 57, "ts": 1795860000.123, "expires": 1795860060.123, "source": "paper", "state": "live",
 "prices": {"BTC": 90950.0, "ETH": 3010.5, "HYPE": 34.12, "LIT": 2.59, "XMR": 416.25},
 "activity": {"BTC": 58, "ETH": 41, "HYPE": 23, "LIT": 9, "XMR": 64},
 "calls": [{"coin": "BTC", "id": 4411, "side": "short", "confidence": 0.55, "entries": 2, "entry": 90950.0,
            "tp": 90500.0, "sl": 91400.0, "opened": 1795859100, "activity": 71},
           {"coin": "LIT", "id": 4412, "side": "long", "confidence": 0.6, "entries": 1, "entry": 2.59,
            "tp": 2.64, "sl": 2.564, "opened": 1795859700, "activity": 9}],
 "why": "We hold a short on Bitcoin (call 4411, confidence 0.55, 2 entries): take profit 90,500, stop loss 91,400; a long on LIT (call 4412, confidence 0.60, 1 entry): take profit 2.64, stop loss 2.564."}
```

| Field | Meaning |
|---|---|
| `v` | protocol version: `4`. Ignore a message whose `v` you do not know |
| `seq` | rises by one with every signed message, heartbeats included. For spotting gaps; it may restart if the signer is rebuilt, so it is not the replay guard |
| `rev` | rises only when a call opens, adds, moves its take profit or stop loss, or closes, or when `state` or `source` changes. **Act on a new `rev`**, not on every message. `prices` and `activity` change without a new `rev` |
| `ts`, `expires` | unix seconds. `ts` rises with every message and **is the replay guard**. A message is valid until `expires` (60 s after `ts`); a heartbeat comes every 5 s |
| `source` | the account we trade: `paper` (practice money), `testnet`, `mainnet`. Independent of the follower's own mode: since the signal carries no size, a follower in any mode (simulation, testnet, mainnet) can follow any source; an agent should say so when its mode risks more real money than the source |
| `state` | `live`: follow `calls`. `flat`: we closed everything by hand and are staying out (an emergency stop of ours); close and stay out. Our daily loss stop and a switch of our account are not `flat`: our calls then end one by one as we close them. `offline`: we have no fresh reading of our account; hold what you have, open nothing new |
| `prices` | one price per coin, keyed by its symbol (BTC, ETH, HYPE, LIT, XMR), in our account's prices: the prices our take profit and stop loss rest at on Lighter, so a follower's checks of a stop against the price read right. A coin is present when the server has its price; an `offline` message may carry none |
| `activity` | optional: per coin, a whole number from 0 to 100, how busy the coin's market is now against its own last six days (see [What the activity score means](#what-the-activity-score-means)). It moves with the hour and makes no new `rev`. A coin is left out when the server does not know it |
| `calls` | the calls our account holds: a list, possibly empty, at most one per coin |
| `calls[i].coin` | the coin's symbol, one that has a price in `prices` |
| `calls[i].id` | a whole number, new for every call. The same `id` with more `entries` is an add to the same call |
| `calls[i].side` | `long` or `short` |
| `calls[i].confidence` | from 0.5 to 1: how sure the call that opened it, or last added to it, was. Our account takes more leverage on a surer call: 20 times at 0.50, rising to 40 times at 0.60 and above. It is not a probability of winning |
| `calls[i].entries` | how many entries our account has taken on the call: 1 when it opens, one more with each add |
| `calls[i].entry` | our average entry price |
| `calls[i].tp`, `calls[i].sl` | the take profit and stop loss resting on our account, as prices |
| `calls[i].opened` | unix seconds, when our account opened the call |
| `calls[i].activity` | optional: the activity its coin had when the call opened, fixed for its `id`: later adds never change it. Left out when the server does not know it |
| `why` | the same thing in plain words |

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
  number), `side` (`long` or `short`), `confidence` (from 0.5 to 1), `entries` (a whole number from 1 to 100), `entry`,
  `tp` and `sl` (prices, by the same rule as `prices`) and `opened` (a finite number from 0); `activity` is optional
  and, when present, a whole number from 0 to 100.
- A call's take profit is on the winning side of its stop loss: above it on a long, below it on a short.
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

This is how agent 0.11.0 uses it. Everything about the follower's money is decided in the agent, from its own settings:
`risk_per_trade` (0.1 to 10, in percent of its balance, standard 1), `max_adds` (0 to 10, standard 4), `horizon` (1,
the scalper, to 10, slow; standard 1), `coins` (among BTC, ETH, HYPE, LIT, XMR, standard all five), the activity
allowed (`activity_min` and `activity_max`, 0 to 100, standard 0 and 100) and its caps.

For each coin:

- **not known to the agent:** ignored, as above; the agent wants 0 of it and never opens it.
- **not in `coins`:** the agent wants 0 of it: it never opens it, closes what it holds of it, and ignores its call.
- **a call the agent does not hold:** opened with one entry, when its activity is inside the activity allowed (with the
  standard range, always) and its levels pass the agent's checks: `sl` on the losing side of the price and at most 1.5%
  from it, `tp` on the winning side. A call that already closed at the agent's own take profit or stop loss is never
  opened again. An agent that first sees a call with several entries opens one.
- **the call it holds, with more `entries`:** our account added. At horizon 1 the agent adds one entry, up to
  `max_adds`, when the levels pass the same checks.
- **a call with a new `id`:** the old call ended. At horizon 1 the agent takes the new call as it opens: on the other
  side that is a turn (cancel the take profit and stop loss, close with a reduce-only order, then open one entry of the
  new side).
- **no call:** at horizon 1 the agent closes what it held of the coin's call.

One entry is sized `risk_per_trade/100 × balance ÷ max(0.005, |price − sl| / price) × confidence factor × size factor`,
where the confidence factor rises in a straight line from 1 at confidence 0.50 to 2 at 0.60 and above, and the size
factor is `f` below. So a full stop loss on one entry costs `risk_per_trade` percent of the balance at confidence 0.50
and horizon 1. A position is the sum of its entries, each fixed when taken. Then the agent's caps apply: cap per
position, the highest leverage Lighter allows on each coin's market (from Lighter's market list; on 6 December 2026
BTC and ETH 50, HYPE 20, LIT 5, XMR 10), the exposure cap `max_x` across coins, the margin of all positions together
(each one's value over that leverage) within 90% of the balance, the balance ceiling, the daily loss stop and the
smallest order. On Lighter the agent sets each market to that leverage, cross margin, before it opens there.

At horizon 1 the agent rests the call's own `tp` and `sl` on the exchange for the whole position and moves them when the
signal does. From the horizon `h` it takes a bracket factor `m = 10^((h-1)/9)` and a size factor `f = m^-0.3`: 1 and 1
at horizon 1, 10 and 0.5 at horizon 10. Above horizon 1 the agent opens at `f` of the size and rests its own `tp` and
`sl`, each `m` times as far from the price at which it opens as the call's (and at most half the price away). It holds
that position until one of them fills: later revisions of the call (adds, moved levels, a turn, its close) and the next
call on that coin do not change it. A position keeps the horizon it opened at. A `flat` state, removing the coin from
`coins`, and the agent's own daily loss stop, `stale_flat_min` and flatten close it. Anything a pair does not cover
carries the agent's emergency stop, 20% from the price.

Our own account takes every call it publishes: an agent at horizon 1 with the activity allowed from 0 to 100 opens,
adds, turns and closes with it, each at its own size.

## What an agent must check, in this order

1. `kid` is a key pinned in its own source, and `sig` verifies over `payload` with that key.
2. `v == 4`.
3. `ts` is greater than the last `ts` it accepted (kept on disk, so a restart does not reset it).
4. `now < expires`, and `ts` is not more than 30 s in the future.

The agent also checks every rule above and drops a signed message that breaks one. It keeps only the fields named here.
A replayed message is at most 60 s old and never newer than one already accepted, so it cannot move a follower back to
an earlier call.

Anything that fails is dropped without acting. With no valid message for 60 s the agent treats the signal as `offline`.

## Earlier versions

| Version | Paths | What it published | Read by |
|---|---|---|---|
| 4 | `/v4/signal`, `/v4/stream` | calls: side, confidence, entries, levels and prices; no size | agent 0.11.0 and later |
| 3 | `/v3/signal`, `/v3/stream` (no longer served) | our position on five coins as a multiple of our balance, its short-term trades with risk scores | agents 0.7.0 to 0.10.x |
| 2 | `/v2/signal`, `/v2/stream` (no longer served) | version 3 without Monero | agents 0.6.x |
| 1 | `/v1/signal`, `/v1/stream` (no longer served) | Bitcoin and Ether only, one short-term trade | agents 0.4.x and 0.5.0 |

Agent 0.11.0 refuses a message of version 1, 2 or 3 and says why: "a version 3 message: this agent reads version 4 of
the signal (/v4/signal)". An agent of 0.10.x or earlier reads no signal from this server: update it with the install
command on [Install](agent/start/install.md). Its settings file loads unchanged (see
[Sizing: Settings from an earlier agent](agent/sizing.md#settings-from-an-earlier-agent)).

## Test vectors

`tests/vectors.json`, signed with a published test key (the Ed25519 private key whose 32 bytes are 0, 1, 2, ... 31):

- `valid`: three version 4 envelopes. A live message with a Bitcoin short (call 7, confidence 0.55, one entry), a
  heartbeat with the same `rev`, and `rev` 2 with that call closed;
- `tampered`: the first one with its payload changed after signing.

Never pin the test key in a release.

## Signing key

| kid | Ed25519 public key (base64) |
|---|---|
| `k1` | `4YwkvSXI90nvycvuDte8h9N1ULf00v+PM95Yj3+8iNU=` |

A new key is announced in a release of this repository, never over the API.
