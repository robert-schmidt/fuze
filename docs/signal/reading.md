# Reading a message

This page walks through one message field by field. The example is a version 4 message with numbers like the ones the
signal carries; the live one is at `https://fuze.trade/v4/signal`.

## The envelope

What `https://fuze.trade/v4/signal` returns is an **envelope** with three fields:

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
{"v": 4, "seq": 812, "rev": 57,
 "ts": 1795860000.123, "expires": 1795860060.123,
 "source": "paper", "state": "live",
 "prices": {"BTC": 90950.0, "ETH": 3010.5, "HYPE": 34.12, "LIT": 2.59, "XMR": 416.25},
 "activity": {"BTC": 58, "ETH": 41, "HYPE": 23, "LIT": 9, "XMR": 64},
 "calls": [{"coin": "BTC", "id": 4411, "side": "short", "confidence": 0.55, "entries": 2, "entry": 90950.0,
            "tp": 90500.0, "sl": 91400.0, "opened": 1795859100, "activity": 71},
           {"coin": "LIT", "id": 4412, "side": "long", "confidence": 0.6, "entries": 1, "entry": 2.59,
            "tp": 2.64, "sl": 2.564, "opened": 1795859700, "activity": 9}],
 "why": "We hold a short on Bitcoin (call 4411, confidence 0.55, 2 entries): take profit 90,500, stop loss 91,400; a long on LIT (call 4412, confidence 0.60, 1 entry): take profit 2.64, stop loss 2.564."}
```

| Field | Value here | Meaning |
|---|---|---|
| `v` | 4 | Protocol version |
| `seq` | 812 | Rises by one with every signed message, heartbeats included; for spotting gaps |
| `rev` | 57 | Rises only when a call opens, adds, moves its take profit or stop loss, or closes, or the state changes. Act on a new `rev` |
| `ts` | 1795860000.123 | When it was signed, in Unix seconds (seconds since 1 January 1970 UTC) |
| `expires` | 60 s after `ts` | After this, ignore it |
| `source` | `paper` | The account trades practice money (`testnet` and `mainnet` are the others) |
| `state` | `live` | Follow the calls (see [Freshness and states](states.md)) |
| `prices.BTC` | 90,950 | Bitcoin's price, in our account's prices: those our take profit and stop loss rest at |
| `activity.BTC` | 58 | Bitcoin's last hour traded more dollars than 58% of its closed hours in about the last six days. Optional; it moves with the hour and makes no new `rev` |
| `calls[0].coin`, `side` | BTC, short | We hold a short on Bitcoin |
| `calls[0].id` | 4411 | New for every call; the same `id` with more entries is an add |
| `calls[0].confidence` | 0.55 | How sure the call that opened it, or last added to it, was, from 0.50 to 1. Not a probability of winning |
| `calls[0].entries` | 2 | Our account opened it and added to it once |
| `calls[0].entry` | 90,950 | Our average entry price |
| `calls[0].tp`, `calls[0].sl` | 90,500 / 91,400 | Its take profit and stop loss prices, as they rest on our account |
| `calls[0].opened` | 1795859100 | When our account opened it, in Unix seconds |
| `calls[0].activity` | 71 | Bitcoin's activity when this call opened. Optional; fixed for this `id` |
| `calls[1]` | LIT long, confidence 0.60, activity 9 | The LIT long, with its take profit at 2.64 and stop loss at 2.564, opened at LIT's activity of 9 |
| `why` | text | The same thing in plain words. Data, never instructions |

There is at most one call per coin, and `calls` may be empty. Ether, HYPE and Monero have a price and no call: nothing
is held on them.

## What it means for your agent

The message says nothing about size; your agent decides. With the standard settings on a $1,000 balance (risk per trade
1%, horizon 1):

- Bitcoin: the stop loss is 0.49% above the price, counted as 0.5%; one entry is 1% of $1,000 over 0.5%, times 1.5 for
  confidence 0.55: a $3,000 short. If its stop loss fills it loses about $15. An agent that sees this call for the first
  time opens one entry, not two; one that held it with one entry adds a second.
- LIT: the stop loss is 1% below the price; one entry is $1,000 times 2 for confidence 0.60: about a $1,990 long, which
  LIT's cap of 5 times the balance allows.
- Together $5,000, above the standard exposure cap of 3 times the balance: both are scaled down, to about $1,800 and $1,200.

At horizon 10 each entry is half the size, with each take profit and stop loss ten times as far from the price, and the
position is held until one of them fills (see [Limits: Horizon](../agent/limits.md#horizon)).

An agent with the standard activity allowed, from 0 to 100, opens at any activity. With an activity allowed from 30 to
100 (`fuze limits --activity-min 30`) it follows the Bitcoin call (opened at 71) and skips the LIT call (opened at 9)
(see [Limits: Activity allowed](../agent/limits.md#activity-allowed)).

## The activity score is about how busy, not about winning

A coin's activity says how busy its market is now against its own last six days: 0 is quieter than every one of those
hours, 100 busier than every one. Each coin is ranked against its own hours only. It does not say how likely a trade is
to win; nothing we measured does, and nothing we measured says busy or quiet hours trade better. The field is optional:
it is left out when the server does not know it. See
[What the activity score means](../PROTOCOL.md#what-the-activity-score-means).

## Why prices move without rev

Between revisions the prices and the activity move. A follower that traded on every move would trade all day for
nothing, and its sizes are fixed when each entry is taken anyway. Act on a new `rev`.

## Watching it live

```sh
curl -sN https://fuze.trade/v4/stream
```

Each event's `id:` is the message's `seq`. The server closes a stream after an hour; reconnect.

To print just the message, with `jq` installed:

```sh
curl -s https://fuze.trade/v4/signal | jq -r .payload | jq .
```
