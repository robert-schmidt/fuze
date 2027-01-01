# Reading a message

This page walks through one message field by field. The example is a version 5 message with numbers like the ones the
signal carries; the live one is at `https://fuze.trade/v5/signal`.

## The envelope

What `https://fuze.trade/v5/signal` returns is an **envelope** with three fields:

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
{"v": 5, "seq": 812, "rev": 57,
 "ts": 1795860000.123, "expires": 1795860060.123,
 "source": "paper", "state": "live",
 "prices": {"BTC": 90950.0, "ETH": 3010.5, "HYPE": 34.12, "LIT": 2.59, "SOL": 59.01, "ZEC": 819.31},
 "activity": {"BTC": 58, "ETH": 41, "HYPE": 23, "LIT": 9, "SOL": 64, "ZEC": 37},
 "calls": [{"coin": "BTC", "id": 4411, "side": "short", "confidence": 0.54, "px": 90950.0,
            "tp": 89131.0, "sl": 92769.0, "repeats": 2, "opened": 1795859100, "activity": 71, "speed": 88,
            "repeat_confidence": 0.51},
           {"coin": "LIT", "id": 4412, "side": "long", "confidence": 0.52, "px": 2.59,
            "tp": 2.6418, "sl": 2.5382, "repeats": 1, "opened": 1795859700, "activity": 9, "speed": 14}],
 "slow": [{"coin": "SOL", "id": 1795420800, "side": "short", "confidence": 0.5, "px": 61.4, "stop": 0.15,
           "opened": 1795420800}],
 "why": "Our algorithm calls a short on Bitcoin (call 4411, confidence 0.54, made twice): take profit 89,131, stop loss 92,769; a long on LIT (call 4412, confidence 0.52, made once): take profit 2.642, stop loss 2.538. Our slow calls: short on Solana."}
```

| Field | Value here | Meaning |
|---|---|---|
| `v` | 5 | Protocol version |
| `seq` | 812 | Rises by one with every signed message, heartbeats included; for spotting gaps |
| `rev` | 57 | Rises only when a call opens, is made again, or ends, when a slow call opens or ends, or when the state changes. Act on a new `rev` |
| `ts` | 1795860000.123 | When it was signed, in Unix seconds (seconds since 1 January 1970 UTC) |
| `expires` | 60 s after `ts` | After this, ignore it |
| `source` | `paper` | Our own account (FUZE standard's) trades practice money (`testnet` and `mainnet` are the others) |
| `state` | `live` | Follow the calls (see [Freshness and states](states.md)) |
| `prices.BTC` | 90,950 | Bitcoin's price, in Lighter's prices: those the calls' levels are set in |
| `activity.BTC` | 58 | Bitcoin's last hour traded more dollars than 58% of its closed hours in about the last six days. Optional; it moves with the hour and makes no new `rev` |
| `calls[0].coin`, `side` | BTC, short | Our algorithm calls a short on Bitcoin |
| `calls[0].id` | 4411 | New for every call; the same `id` with a higher `repeats` is the same call made again |
| `calls[0].confidence` | 0.54 | The chance that the call wins, as our model measured it when the call opened, from 0.50 to 1. Fixed for this `id`. 0.50 means measured at 0.50 or under, or not measured |
| `calls[0].px` | 90,950 | The price when the call opened |
| `calls[0].tp`, `calls[0].sl` | 89,131 / 92,769 | The take profit and stop loss the call set when it opened, from its price. They never move; your agent rests its own at the same distances from its own average entry |
| `calls[0].repeats` | 2 | Our algorithm made the call, then made it again once |
| `calls[0].repeat_confidence` | 0.51 | The chance that the latest repeat wins, measured when our algorithm made the call again. Optional; an agent with `--add-by-confidence on` adds by it |
| `calls[0].opened` | 1795859100 | When the call opened, in Unix seconds |
| `calls[0].activity` | 71 | Bitcoin's activity when this call opened. Optional; fixed for this `id` |
| `calls[0].speed` | 88 | In the hour before this call opened Bitcoin's price moved more than in 88% of its closed hours in about the last six days. Optional; fixed for this `id`. With activity and speed both at 50 or more, an agent runs no moving stop on the call |
| `calls[1]` | LIT long, confidence 0.52, activity 9, speed 14 | The LIT long, with its take profit at 2.6418 and stop loss at 2.5382, opened at LIT's activity of 9 and speed of 14 |
| `slow[0]` | Solana short, opened at 61.40, `stop` 0.15 | Our slow call on Solana: the side our slow trend rule holds, since `opened`. It ends when the trend turns, or when the price is 15% above the lowest price since it opened (its trailing stop). No take profit, stop loss or repeats. Optional: a message without `slow` says nothing about the slow calls |
| `why` | text | The same thing in plain words. Data, never instructions |

There is at most one call per coin, and `calls` may be empty. Ether, HYPE, Solana and Zcash have a price and no call;
Solana has a slow call. At most one slow call per coin, too.

## What it means for your agent

The message says nothing about size; your agent decides. With the standard settings on a $1,000 balance (risk per trade
2%, horizon 1):

- Bitcoin: the stop loss is 2% above the call's price; one entry is 2% of $1,000 over 2%, times
  1.4 for confidence 0.54: a short of about $1,400, its own stop loss 2% above its own entry. If it fills it loses about
  $28. An agent that sees this call for the first time opens one entry, not two. One that held it adds a second when
  the call was made again only if its position was then at a loss from its own average entry (the standard add rule
  never adds in profit).
- LIT: the stop loss is 2% below the price; one entry is a $1,200 long (times 1.2 for confidence 0.52), which LIT's cap of 5 times the balance
  allows. If its stop loss fills it loses about $24.
- Together about $2,600, within the standard exposure cap of 3 times the balance, so neither is cut. Had they asked
  for more, two calls arriving together would share the room in proportion; a call arriving while the other is held
  takes only the room left, and is not opened at all when that room is less than half of what it would get with
  nothing held. What is held is never cut to make room.
- The slow call on Solana is not followed at horizon 1.

At horizon 10 the agent follows the slow call instead, and the Bitcoin and LIT calls are not followed: one entry of 2%
of $1,000 over the slow call's 15% trailing stop, a $133.33 Solana short at the price now, also though the call opened
days before. It loses $20 if the call ends 15% from its entry, and is closed when the call ends (see
[Limits: Horizon](../agent/limits.md#horizon)).

An agent with the standard activity allowed, from 0 to 100, opens at any activity. With an activity allowed from 30 to
100 (`fuze limits --activity-min 30`) it follows the Bitcoin call (opened at 71) and skips the LIT call (opened at 9)
(see [Limits: Activity allowed](../agent/limits.md#activity-allowed)).

## The activity score is about how busy, not about winning

A coin's activity says how busy its market is now against its own last six days: 0 is quieter than every one of those
hours, 100 busier than every one. Each coin is ranked against its own hours only. It does not say how likely a trade is
to win (that is what the call's confidence estimates), and nothing we measured says busy or quiet hours trade better. The field is optional:
it is left out when the server does not know it. See
[What the activity score means](../PROTOCOL.md#what-the-activity-score-means).

## Why prices move without rev

Between revisions the prices and the activity move. A follower that traded on every move would trade all day for
nothing, and its sizes are fixed when each entry is taken anyway. Act on a new `rev`.

## Watching it live

```sh
curl -sN https://fuze.trade/v5/stream
```

Each event's `id:` is the message's `seq`. The server closes a stream after an hour; reconnect.

To print just the message, with `jq` installed:

```sh
curl -s https://fuze.trade/v5/signal | jq -r .payload | jq .
```
