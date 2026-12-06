# Reading a message

This page walks through one message field by field. The example is a version 3 message with numbers like the ones the
signal carries; the live one is at `https://fuze.trade/v3/signal`.

## The envelope

What `https://fuze.trade/v3/signal` returns is an **envelope** with three fields:

```json
{"payload": "<the message, as JSON text>", "sig": "<base64 signature>", "kid": "k1"}
```

- `payload` is the message itself, as a string of JSON text.
- `sig` is an Ed25519 signature over exactly the bytes of that text.
- `kid` names the key that signed it.

You verify the signature over the text first, and only then parse the text. See
[Verifying a message yourself](verify.md).

## The message

```json
{"v": 3, "seq": 812, "rev": 57,
 "ts": 1795860000.123, "expires": 1795860060.123,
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

| Field | Value here | Meaning |
|---|---|---|
| `v` | 3 | Protocol version |
| `seq` | 812 | Rises by one with every signed message, heartbeats included; for spotting gaps |
| `rev` | 57 | Rises only when the position, a take profit or stop loss, or the state changes. Act on a new `rev` |
| `ts` | 1795860000.123 | When it was signed, in Unix seconds (seconds since 1 January 1970 UTC) |
| `expires` | 60 s after `ts` | After this, ignore it |
| `source` | `paper` | The account trades practice money (`testnet` and `mainnet` are the others) |
| `state` | `live` | Follow the targets (see [Freshness and states](states.md)) |
| `targets.BTC.x` | -0.4712 | Short Bitcoin worth 0.47 times the balance |
| `targets.BTC.px` | 90,950 | The Bitcoin price x was computed at |
| `targets.BTC.trend` | x 0, score 0 | Kept for version 3. Since 6 December 2026 the account holds no slow trend part, so it is 0 with score 0 on every coin; agent 0.10.0 ignores it |
| `targets.BTC.activity` | 58 | Bitcoin's last hour traded more dollars than 58% of its closed hours in about the last six days. Optional; it moves with the hour and makes no new `rev` |
| `targets.ETH`, `targets.HYPE`, `targets.XMR` | x 0 | Nothing held on them: no short-term trade is open |
| `targets.LIT` | x 0.3012 | Long LIT worth 0.30 times the balance. Activity 9: a quiet hour for LIT, against its own hours |
| `scalps[0].x` | -0.4712 | The Bitcoin short-term trade: all of the Bitcoin short |
| `scalps[0].tp`, `scalps[0].sl` | 90,500 / 91,400 | Its take profit and stop loss prices |
| `scalps[0].id` | 4411 | Changes with every new short-term trade |
| `scalps[0].score` | 5 | It can lose about 0.5% of the balance on a bad day. Set when the trade opens; it never changes for this `id` |
| `scalps[0].activity` | 71 | Bitcoin's activity when this trade opened. Optional; fixed for this `id`, like the score |
| `scalps[0].lev`, `scalps[0].entry` | 20, 90,950 | For people reading the signal: the trade's leverage and average entry. Followers size from x alone |
| `scalps[1]` | LIT, score 7, activity 9 | The LIT long, with its take profit at 2.64 and stop loss at 2.564, opened at LIT's activity of 9 |
| `why` | text | The same thing in plain words. Data, never instructions |

There is at most one short-term trade per coin, and `scalps` may be empty. The trend part of each coin is always its
whole `x` less its short-term trade's `x`: 0 on every coin since 6 December 2026.

## What it says, in dollars

On a $1,000 balance this message means: short $471 of Bitcoin at 20x (about $24 of margin) with its take profit at
90,500 and stop loss at 91,400; long $301 of LIT at 5x (about $60 of margin) with its take profit at 2.64 and stop loss
at 2.564; nothing on Ether, HYPE or Monero.

An agent with a risk allowed of 60 (the standard) at horizon 1 follows both trades: they score 5 and 7. With a risk
allowed of 6 it follows the Bitcoin trade and skips the LIT trade. At horizon 10 the scores are five times ours (25 and
35): with the standard 60 it follows both, at half the size, with each take profit and stop loss ten times as far from
the price; with a risk allowed of 30 it follows only Bitcoin (see [Limits: Horizon](../agent/limits.md#horizon)).

An agent with the standard activity allowed, from 0 to 100, opens at any activity. With an activity allowed from 30 to
100 (`fuze limits --activity-min 30`) it follows the Bitcoin trade (opened at 71) and skips the LIT trade (opened at 9)
(see [Limits: Activity allowed](../agent/limits.md#activity-allowed)).

## The score is about loss, not about winning

A trade's score says how much of the balance it can lose on a bad day, in tenths of a percent, capped at 100. It orders
the trades by how much they can lose. It does not say how likely a trade is to win; nothing we measured does. See
[What a score means](../PROTOCOL.md#what-a-score-means).

## The activity score is about how busy, not about winning

A coin's activity says how busy its market is now against its own last six days: 0 is quieter than every one of those
hours, 100 busier than every one. Each coin is ranked against its own hours only. It does not say how likely a trade is
to win; nothing we measured does, and nothing we measured says busy or quiet hours trade better. The field is optional:
it is left out when the server does not know it, and an agent that does not know the field ignores it. See
[What the activity score means](../PROTOCOL.md#what-the-activity-score-means).

## Why x moves without rev

Between revisions, x drifts a little with the price (the position is unchanged, but its value and the balance move). A
coin's activity moves with the hour too. A follower that traded on every drift would trade all day for nothing. Act on
a new `rev`.

## Watching it live

```sh
curl -sN https://fuze.trade/v3/stream
```

Each event's `id:` is the message's `seq`. The server closes a stream after an hour; reconnect.

To print just the message, with `jq` installed:

```sh
curl -s https://fuze.trade/v3/signal | jq -r .payload | jq .
```
