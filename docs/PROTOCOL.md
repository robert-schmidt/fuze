# FUZE signal protocol, version 5

This page is the authoritative specification of the signal. For the same thing in plain words, see
[The signal](signal/README.md); to check a message yourself, see [Verifying a message yourself](signal/verify.md).

FUZE publishes **signed trading calls** made by our algorithm on onchain perpetual futures: per market, long or short, a
confidence (the chance that the call wins, as our model measured it when the call opened), the price the call opened at,
the take profit and stop loss it set then, how many times our algorithm has made the call, and the market's price. On the
six coins it also carries our **slow calls**: the side our slow trend rule holds, for days to weeks (see
[Slow calls](#slow-calls)). The signal carries **nothing of any account**: no size, no amount, no multiple of a balance, no
leverage, no entry of ours. Each agent decides everything else from its own settings: whether to open, how much to put on,
when to add, where its own take profit and stop loss rest, when to turn and close. The agents we run ourselves follow the
calls like any other agent. The signal does not publish orders either: an agent that starts late, reconnects, or misses a
message still sees the same calls.

On this page **the six coins** are `BTC`, `ETH`, `HYPE`, `LIT`, `SOL` and `ZEC`: an agent knows them by their names. Every
other market, such as gold or the Nasdaq 100, is described in the message itself (see
[Markets the message describes](#markets-the-message-describes)). In the fields of the message a market is called `coin`.
The markets carried now: [The signal](signal/README.md#the-markets-it-carries).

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
| `/v1/record` | unsigned public numbers for the website: our algorithm's latest calls with their results and proofs, their average after costs, and the balance figures |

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

A live message carries a price for every market the server has one for, and may carry the activity score, the markets
outside the six coins and the slow calls:

```json
{"v": 5, "seq": 812, "rev": 57,
 "ts": 1798912800.123, "expires": 1798912860.123,
 "source": "paper", "state": "live",
 "prices": {"BTC": 90950.0, "ETH": 3010.5, "HYPE": 34.12, "LIT": 2.59, "SOL": 59.01, "ZEC": 819.31,
            "XAU": 3565.4, "XAG": 42.08, "WTI": 88.14, "US100": 26712.0},
 "activity": {"BTC": 58, "ETH": 41, "HYPE": 23, "LIT": 9, "SOL": 64, "ZEC": 37,
              "XAU": 12, "XAG": 8, "WTI": 5, "US100": 7},
 "markets": {"XAU": {"type": "commodity", "lighter": "XAU", "hyperliquid": "xyz:GOLD"},
             "XAG": {"type": "commodity", "lighter": "XAG", "hyperliquid": "xyz:SILVER"},
             "WTI": {"type": "commodity", "lighter": "WTI", "hyperliquid": "xyz:CL"},
             "US100": {"type": "index", "lighter": "US100", "hyperliquid": "xyz:XYZ100"}},
 "calls": [{"coin": "BTC", "id": 4411, "side": "short", "confidence": 0.54, "px": 90950.0,
            "tp": 89131.0, "sl": 92769.0, "repeats": 2, "opened": 1798911900, "activity": 71, "speed": 88,
            "repeat_confidence": 0.51},
           {"coin": "LIT", "id": 4412, "side": "long", "confidence": 0.52, "px": 2.59,
            "tp": 2.6418, "sl": 2.5382, "repeats": 1, "opened": 1798912500, "activity": 9, "speed": 14},
           {"coin": "XAU", "id": 12, "side": "long", "confidence": 0.51, "px": 3560.0,
            "tp": 3631.2, "sl": 3488.8, "repeats": 1, "opened": 1798912200, "activity": 14, "speed": 33}],
 "slow": [{"coin": "SOL", "id": 1798473600, "side": "short", "confidence": 0.5, "px": 61.4, "stop": 0.15,
           "opened": 1798473600}],
 "why": "Our algorithm calls a short on Bitcoin (call 4411, confidence 0.54, made twice): take profit 89,131, stop loss 92,769; a long on LIT (call 4412, confidence 0.52, made once): take profit 2.642, stop loss 2.538; a long on gold (call 12, confidence 0.51, made once): take profit 3,631, stop loss 3,489. Our slow calls: short on Solana."}
```

| Field | Meaning |
|---|---|
| `v` | protocol version: `5`. Ignore a message whose `v` you do not know |
| `seq` | rises by one with every signed message, heartbeats included. For spotting gaps; it may restart if the signer is rebuilt, so it is not the replay guard |
| `rev` | rises only when a call opens, is made again (its `repeats` rises), or ends, when a slow call opens or ends, or when `state` or `source` changes. **Act on a new `rev`**, not on every message. `prices` and `activity` change without a new `rev` |
| `ts`, `expires` | unix seconds. `ts` rises with every message and **is the replay guard**. A message is valid until `expires` (60 s after `ts`); a heartbeat comes every 5 s |
| `source` | the mode our own account (the one our standard agent trades) runs in: `paper` (practice money), `testnet`, `mainnet`. The calls are the same in every mode, and since the signal carries no size, a follower in any mode (simulation, testnet, mainnet) can follow them; an agent should say so when its mode risks more real money than the source |
| `state` | `live`: follow `calls` (an agent at horizon 10: `slow`). `flat`: we stopped the calls by hand and are staying out (an emergency stop); close and stay out. `offline`: the server has no fresh calls or prices; hold what you have, open nothing new |
| `prices` | one price per market, keyed by its name in the signal (such as `BTC` or `XAU`), in Lighter's prices, the prices the calls' levels are set in. A market is present when the server has its price; an `offline` message may carry none |
| `activity` | optional: per market, a whole number from 0 to 100, how busy it is now against its own last six days (see [What the activity score means](#what-the-activity-score-means)). It moves with the hour and makes no new `rev`. A market is left out when the server does not know it |
| `markets` | optional, since agent 0.29.0: what each market in `prices` outside the six coins is, and its name on each exchange. See [Markets the message describes](#markets-the-message-describes) |
| `calls` | the calls open now: a list, possibly empty, at most one per market |
| `calls[i].coin` | the market's name in the signal, one that has a price in `prices` |
| `calls[i].id` | a whole number, new for every call on its market (each market counts its own, so two markets can have the same number). The same `id` with a higher `repeats` is the same call made again |
| `calls[i].side` | `long` or `short` |
| `calls[i].confidence` | from 0.5 to 1: the chance that the call wins (ends in its own direction), as our model measured it when the call opened. Fixed for its `id`. 0.5 means measured at 0.5 or under, or not measured. It sets the size of an entry |
| `calls[i].px` | the price when the call opened. Fixed for its `id` |
| `calls[i].tp`, `calls[i].sl` | the take profit and stop loss the call set when it opened, as prices measured from `px`. Fixed for its `id`: they never move. An agent rests its own at the same distances from its own average entry |
| `calls[i].repeats` | how many times our algorithm has made the call: 1 when it opens, one more each time it makes the same call again while it is open |
| `calls[i].repeat_confidence` | optional, since agent 0.26.0: from 0 to 1, the chance that the latest repeat wins if it were a call of its own, as our model measured it when our algorithm made the call again, two decimals rounded down. Under 0.5 it is given as measured. It changes with `repeats`; left out while `repeats` is 1 or when it was not measured. The call's own `confidence` stays |
| `calls[i].opened` | unix seconds, when the call opened |
| `calls[i].activity` | optional: the activity its market had when the call opened, fixed for its `id`. Left out when the server does not know it |
| `calls[i].speed` | optional, since agent 0.18.0: a whole number from 0 to 100, how far the market's price moved in the hour before the call opened, against its own last six days (see [What the speed score means](#what-the-speed-score-means)). Fixed for its `id`. Left out when the server does not know it. An agent before 0.18.0 does not read it |
| `slow` | optional, since 18 December 2026: our slow calls open now, a list, possibly empty, at most one per market (see [Slow calls](#slow-calls)). Only in a `live` message. An agent before 0.16.0 does not read it |
| `slow[i].coin` | the market's name in the signal, one that has a price in `prices` |
| `slow[i].id` | a whole number, new for every slow call of a market |
| `slow[i].side` | `long` or `short` |
| `slow[i].confidence` | from 0.5 to 1; slow calls are not measured and every one carries 0.5 |
| `slow[i].px` | the price when the slow call opened. Fixed for its `id` |
| `slow[i].stop` | from 0.01 to 0.5: how far its trailing stop follows behind the best price since it opened, as a share of that price (0.15 is 15%). An agent sizes its entry on it |
| `slow[i].opened` | unix seconds, when the slow call opened |
| `why` | the same thing in plain words |

A call opens when our algorithm calls a side on a market that has no open call, at Lighter's mid price then (`px`). It is
not opened when another market of the same group opened a call on the same side less than 15 minutes earlier: one bet per
call. The six coins are one group; the other markets are grouped by their type. (A call at 0.51 or more is held back only
by another such call, and the calls of a [look at all six coins](account/short-term/algorithm.md#all-six-coins-at-once) by
none.) Since 31 December 2026 our model measures the chance that each new call wins; it learned that chance from six years
of our algorithm's calls on coins, and measures every market. The number, 0.5 at the least, is the call's `confidence` and
part of its time-stamped opening. Every call our algorithm finds is made, about fifteen to twenty a day over the six coins
and about seven on gold, silver, oil and the Nasdaq 100; each agent takes those at its own lowest confidence or more.

Its take profit and stop loss are set from `px` and fixed for its whole life, on every market: both 200 bps from `px`
(until 27 December 2026: take profit 150 bps, stop loss 100 bps, and 80 bps for a burst, a call against the slow trend).
Each later call on the same side adds 1 to `repeats` and changes neither its levels nor its end; on an open call at 0.51
or more, a less sure answer does not count. A call on the other side is ignored. One exception to both: a call at 0.51
or more ends an open call under 0.51 on its market at the price of that moment, and opens with a new `id`, its own `px`,
`tp` and `sl`, on the same or the other side. A call at 0.51 or more is never ended that way. A call ends at the first
of:

- Lighter's mid price touching its take profit or its stop loss;
- 24 hours after it opened (a call from before the change of 27 December 2026: 8 hours, and a burst 60 minutes after it
  opened if it was losing then);
- a surer call taking its place, when it is under 0.51 (`how` is `replaced` in the public record);
- our manual stop (`state: "flat"`).

When it ends, it leaves `calls` with a new `rev`. No account's position opens or ends a call. Each call's opening and
end are time-stamped with OpenTimestamps, and its own result, in percent from `px` to where it ended, is what the
public record counts (see [Proof of results](record/proofs.md)).

## Slow calls

Since 18 December 2026 a live message may also carry `slow`: the side our slow trend rule holds on each of the six coins.
No other market has slow calls. The rule looks at the coin's price against its price 14, 30 and 60 days before, on hourly
prices, decides every 4 hours, and calls the side most of the three agree on; it is the same rule for every coin. A slow
call opens at the price then (`px`) and lasts days to weeks. It ends at the first of:

- the trend turning, or going flat;
- the coin's trend being judged too choppy to trust;
- the price being `stop` (15%) worse than the best price since the call opened, checked every hour: its trailing stop.
  After that end there is no new slow call on that side of the coin until the trend has turned.

A slow call has no take profit, no stop loss price and no repeats, and its confidence is 0.5. When one opens or ends,
`rev` rises. The calls and the slow calls are independent of each other: a coin can have both, on the same side or
not. A live message without the `slow` key says nothing about the slow calls; `"slow": []` says none is open. See
[The slow trend and our slow calls](account/trend.md).

## Markets the message describes

The signal can carry other markets beside the six coins: commodities, indices, stocks, currency pairs, other coins. Since
2 January 2027 it carries gold, silver and WTI oil (`commodity`) and the Nasdaq 100 (`index`). The message says what each of
them is, in `markets`, signed with everything else. For example:

```json
"markets": {"XAU": {"type": "commodity", "lighter": "XAU", "hyperliquid": "xyz:GOLD"}}
```

| Field | Meaning |
|---|---|
| the key | the market's name in `prices`, `activity`, `calls` and `slow`: 1 to 20 ASCII letters and digits, never with a colon, and never the word of a type |
| `type` | `crypto`, `commodity`, `index`, `stock` or `fx`. Users follow these markets by type |
| `lighter`, `hyperliquid` | the market's own name on that exchange, at least one of the two. A market of a builder exchange on Hyperliquid carries that exchange's name, as in `xyz:GOLD`. Both must be priced in the same unit as the message's price |
| `hold` | optional: `true` puts the market on hold. An agent then keeps what it holds of it, under its take profit and stop loss, and opens and adds nothing. Anything but `false` or `null` counts as `true` |

The entry says which market is meant and nothing else. Leverage, decimals, smallest order, fee and whether it is open for
trading are never in the signal: each agent reads them from its own exchange. These markets trade around the clock on Lighter
and Hyperliquid, while the exchange behind a commodity or an index closes at night and on weekends: when it reopens, the
price can jump past a stop loss.

**An entry that cannot be used is left out, and the message stays good:** one whose name has no price in the message, a
malformed one, an entry for one of the six coins, one that gives the market of one of the six coins, and every entry of a
market that two names give. When the price, activity or call of a market outside the six coins breaks a rule below, the
agent reads the six coins of that message alone. Both hold only after the signature is verified, so nobody but FUZE can
cause them, and both only make an agent do less: a mistake on one market never stops the six coins. What a message says of
the six coins is checked as before, and a mistake there refuses it whole. A message without `markets` is read exactly as
before 0.29.0. The agent says in its log and in `fuze status` when it read a message for the six coins alone.

**Whoever signs messages checks them by the strict rules** (`strict()` in `src/fuze/protocol.py`), never by what an agent
still reads in part: agents before 0.29.0 refuse such a message whole, for the six coins too.

**Following is by type.** An agent follows such a market only when its user chose the type
(`fuze limits --markets all,commodity,index`). Choosing a type includes every market of that type the signal carries later: nobody is asked again
when one is added. A market of a type the agent does not know is ignored, and the agent says so once.

**What the agent's own exchange must say** before anything is opened or added there:

- it lists the market open for trading, in cross margin, and takes more than closing orders on it;
- at least $1,000,000 was traded there in the last 24 hours, and as much is open;
- a market order costs at most 0.1% of its value;
- its price is within 1% of the message's, so that another market under the same name, or one priced in another unit, is
  never traded;
- the best bid and the best offer are at most 0.2% apart, read just before the order.

On Hyperliquid the agent trades the main list and the builder exchanges named in its own code: today `xyz`. All markets
outside the six coins together are held at no more than 1 times the balance, inside the exposure cap.

**While something is held.** What a name stands for never changes while the agent holds it: another description waits
until the position is closed. When a message leaves a market out, its call has not ended: the agent keeps what it holds under
its take profit and stop loss, and closes it once 24 hours went by without a word of it. That is the longest a short-term call
lives; a slow call is closed then too. When a market is named with a price and has no call, its call has ended and the position
is closed. What is held past a stop loss that could not fill is closed as well. When the exchange that lists the
market does not answer, the agent keeps what it holds there, opens nothing, and the six coins carry on. `FLATTEN`, the
daily loss stop and a `flat` state close everything, on hold or not.

Agents before 0.29.0 do not read `markets` and ignore every name they do not know. They refuse a message of more than 32
names, a name with a colon in it, and a malformed call on any market, so none of these is ever sent.

## Rules

An agent refuses a message that breaks any of these, as it refuses a message with a bad signature.

- `seq`, `rev`: whole numbers from 0 (under 2^53). `ts`, `expires`: finite numbers from 0, `expires` after `ts` and at
  most 60 s after it. `source` and `state`: one of the values above. `why`: text of at most 2,000 characters; the agent
  drops characters that are not printable.
- `prices`: an object of at most 32 markets, each named by 1 to 20 ASCII letters and digits, each price a finite number
  above 0 and at most 1,000,000,000. `state: "live"` needs at least one price, counting markets the agent does not know.
- `activity`: optional; an object of at most 32 markets, each one present in `prices`, each value a whole number from 0
  to 100.
- `calls`: a list of at most 32, **at most one per market**, each market present in `prices`. Each call has `id` (a whole
  number), `side` (`long` or `short`), `confidence` (from 0.5 to 1), `px`, `tp` and `sl` (prices, by the same rule as
  `prices`), `repeats` (a whole number from 1 to 1,000) and `opened` (a finite number from 0); `activity` and `speed` are
  optional and, when present, whole numbers from 0 to 100; `repeat_confidence` is optional and, when present, a number
  from 0 to 1.
- A call's take profit is on its winning side of `px` and its stop loss on its losing side: on a long `sl < px < tp`,
  on a short `tp < px < sl`.
- `slow`: optional; a list of at most 32, **at most one per market**, each market present in `prices`. Each slow call has
  `id` (a whole number), `side` (`long` or `short`), `confidence` (from 0.5 to 1), `px` (a price, by the same rule as
  `prices`), `stop` (a number from 0.01 to 0.5) and `opened` (a finite number from 0).
- `state: "flat"` and `state: "offline"` carry no call and no slow call.

These rules hold for every market in the message, known to the agent or not: a message with one malformed market is
refused whole, and so is a message with a malformed `slow`, as with a malformed call. One exception, since agent 0.29.0: in
a message with `markets`, a mistake on a market outside the six coins leaves the six coins to be read alone (see
[Markets the message describes](#markets-the-message-describes)).

## Markets an agent does not know

A name in `prices` that is not one of the six coins, and that `markets` does not describe, is not a reason to refuse the
message. The agent checks it with every rule above (its name, its price, its activity, its call, its slow call), so a
malformed message is still refused whole. Then it ignores that market: it is left out of what the agent follows, the agent
wants 0 of it and never opens it, and its call and slow call are ignored with it. The agent says so once per market while it
runs, for example: "The signal names DOGE, which this agent does not know; it is ignored. A newer agent may trade it." A
live message whose markets are all unknown to the agent is valid: that agent then wants 0 of everything it knows. So a new
market needs its entry in `markets`, or a newer agent, to be traded, never a new version of the protocol.

In this repository, `clean()` in `src/fuze/protocol.py` returns the message without those markets and names them in
`ignored`, in the order the message gives them; the agent logs each name the first time it sees it.

## What the activity score means

How busy a market is now, compared with its own last six days. Exactly: the share, in percent, of the market's closed hours
in about the last six days (its hourly candles) that traded fewer dollars than its last hour. Its last hour is the twelve
five-minute slots before the current one; a slot with no trade counts as 0. It is measured on the market's perpetual
future.

- 0 means the last hour was quieter than every one of those hours; 100 means it was busier than every one.
- Each market is ranked against its own hours only, so a quiet one and a busy one both use the whole range. The
  calculation is the same for every market.
- It moves as the hour goes on and makes no new `rev`.
- A call carries the activity its market had when the call opened, fixed for its `id`.
- The server leaves the field out when it does not know the value: a market with under three days of hourly history, one
  whose last measurement is more than 15 minutes old, or a call that opened before the score existed.

**The activity score says how busy a market is. It does not say how likely a trade is to win.** Nothing we measured says that trading in busy hours or in quiet hours does better. Choosing when the agent
opens is the user's choice.

## What the speed score means

How far a market's price moved in the hour before a call opened, compared with its own last six days. Exactly: the share,
in percent, of the market's closed hours in about the last six days (its hourly candles) whose range, the high over the
low, was smaller than that of its last hour, the twelve five-minute slots before the current one. It is measured in the
same place and against the same hours as the activity score, with the same calculation for every market.

- 0 means that hour moved less than every one of those hours; 100 means it moved more than every one.
- Only a call carries it, as it was when the call opened, fixed for its `id`: made again, the call keeps it.
- The server leaves the field out when it does not know the value: a market with under three days of hourly history, a
  measurement more than 15 minutes old, or a call that opened before the score existed.

An agent uses it together with the call's activity for one thing: a call that opened with both at 50 or more, in a busy,
fast market, gets no moving stop. Like activity, it does not say how likely a trade is to win.

## How an agent uses it

This is how agent 0.30.1 uses it. It trades on Lighter or on Hyperliquid, by the user's setting `exchange`; the signal
is the same for both. Everything about the follower's money is decided in the agent, from its own settings:
`risk_per_trade` (0.1 to 10, in percent of its balance, standard 2), `max_adds` (0 to 10, standard 3, so at most 4
entries), the add rule (`add_at_loss`, standard on, and `add_from_bps`, 0 to 1,000, standard 1,000: never in profit;
`add_by_confidence`, standard off, in place of both), the moving stop (`trail`, standard on), `horizon` (1, the scalper,
follows `calls`; 10, slow, follows `slow`; standard 1; a 2 to 9 saved by an earlier agent counts as 10), the markets it
follows (`coins`: among BTC, ETH, HYPE, LIT, SOL, ZEC, standard all six, and the types of other markets: `crypto`,
`commodity`, `index`, `stock`, `fx`), the activity allowed (`activity_min` and `activity_max`, 0 to 100, standard 0 and
100), the lowest confidence (`confidence_min`, 0.50 to 1, standard 0.51) and its caps. The standard settings are the rules
our own account runs, except that it opens every call (`confidence_min` 0.50), as every agent set up before 0.24.0 does,
and adds by the repeat's confidence (`add_by_confidence`).

The signal's `prices` are Lighter's. An exchange with prices of its own (Hyperliquid) is sized and traded at its own:
entry sizes, orders, and what is measured from the agent's own average entry (its take profit, stop loss, moving stop
and add rule) use the exchange's price. A call's own `tp` and `sl` and the short-term wait are compared with the
signal's. A call, short-term or slow, is not opened or added to on a market where the two prices are more than 1% apart. In
simulation the agent uses the signal's prices, with the chosen exchange's trading fee and highest leverage.

At horizon 1, for each market:

- **not known to the agent:** ignored, as above; the agent wants 0 of it and never opens it.
- **not followed** (one of the six coins that is not in `coins`, or another market whose type is not): the agent wants 0 of
  it: it never opens it, closes what it holds of it, and ignores its call.
- **a call the agent does not hold:** opened with one entry, when its activity is inside the activity allowed (with the
  standard range, always), its `confidence`, to two decimals, is at or over `confidence_min`, the price is still between its `tp` and `sl`, and its `sl` is at most 2.5% from its `px` (1.5% before agent 0.21.0).
  A call that already closed at the agent's own take profit or stop loss is never opened again. An agent that first
  sees a call made several times opens one entry.
- **the call it holds, with a higher `repeats`:** our algorithm made it again. The agent adds one entry
  when it has fewer than `max_adds` adds on the call, the price is still between the call's `tp` and `sl`, and its own
  position is at a loss (with `add_at_loss` on) or at least `add_from_bps` in profit from its own average entry. In
  between it adds nothing. With `add_by_confidence` on, instead: the call's `repeat_confidence` is 0.50 or more and its
  position is at a loss or less than 100 bps in profit; the entry is sized with `repeat_confidence` in place of
  `confidence`. Several repeats between two of its steps count as one.
- **a call with a new `id`:** the old call ended. The agent takes the new call as it opens: on the other
  side that is a turn (cancel the take profit and stop loss, close with a reduce-only order, then open one entry of the
  new side).
- **no call:** the agent closes what it held of the market's call.

One entry is sized `risk_per_trade/100 × balance ÷ max(0.005, stop distance) × confidence factor`, where the stop
distance is the call's own, `|sl / px − 1|` (for a slow call, its `stop`), and the confidence factor `f` is, with
`e = confidence − 0.50`: `f = min(60 × e, 1 + 10 × e)`, never under 0.25 and never over 2 (1 for a slow call, which is
not measured). So a full stop loss on one entry costs `f × risk_per_trade` percent of the balance: with a risk per
trade of 2%, 0.5% at confidence 0.50, 1.2% at 0.51, 2.4% at 0.52, 2.8% at 0.54 and 4% at 0.60 or more. Before agent
0.25.0 it was `1 + 10 × e` at every confidence.
A position is the sum of its entries, each fixed when taken. Then the agent's caps: cap per position, the highest
leverage the exchange allows on each market (from its market list; the figures are on
[Sizing](agent/sizing.md#each-market-on-each-exchange)), the exposure cap `max_x` across all markets, 1 times the balance
for all markets outside the six coins together, the margin of all positions together (each one's value over that leverage)
within 90% of the balance, the balance ceiling, the daily loss stop and the smallest order. The caps
bound what the agent opens and adds, never what it holds: a new call or an add takes the room left beside what is
held, and is not taken at all when less than half of what the caps would allow it with nothing held fits there (a
short-term call passed over is not opened
later; a slow call is opened once the room is there; an add that does not fit is not made and not counted). Calls
arriving in the same step share the room in proportion. Only a cap the user lowers cuts what is held, every position in
proportion. The agent sets each market to that leverage, cross margin, before it opens there.

At horizon 1 the agent rests its own take profit and stop loss for the whole position at the call's distances from its
own average entry, as the exchange shows it: `entry × tp / px` and `entry × sl / px`. After an add at a loss both move
out with the average; after an add in profit (only with `add_from_bps` under 1,000) its stop loss is at least the new
average entry. With `trail` on, the moving stop: once the position is 50 bps in profit from its own average entry its
stop loss keeps 25 bps of profit, at 80 bps it keeps 50, then every 30 bps further it keeps 30 more, and it never moves
back. A call whose `activity` and `speed` are both 50 or more has no moving stop: its take profit and stop loss stay at
the call's distances. When the call does not carry one of the two, the moving stop runs. A position held with no take
profit and stop loss confirmed on the exchange is repaired without waiting for a new `rev`: once seen for 5 seconds, the
pair is placed again, or the position is closed when its call is over there, and this is tried again every 60 seconds
until it is done. Otherwise the agent places the pair again only after 14 days or when its levels change.

At horizon 10 the agent reads `slow` in place of `calls`, by the same rules for markets it does not know or does not
follow. A slow call it follows and does not hold is opened with one entry at the market price, at any price
while the call is live, so an agent that starts in the middle of a slow call joins it. The signal carries slow calls on the
six coins only, so at horizon 10 nothing is opened on any other market. The entry is sized on the
call's `stop`: with $1,000 and the standard 2%, $1,000 × 2% ÷ 0.15 = $133.33, which loses $20 if the call ends 15%
from the agent's entry. It rests under no take profit or stop loss of its own; the agent's emergency stop, 20% from
the price, rests on the exchange for it. The agent closes the position when the slow call leaves `slow`, and turns it
when a slow call on the other side replaces it. A slow position the agent held that is gone from the account (the
emergency stop filled, or it was closed on the exchange) is not opened again on the same call. It never adds and has
no moving stop; the activity allowed, the lowest confidence and the short-term wait do not apply. A live message without `slow` says nothing
about the slow calls: the agent holds what it has and opens nothing. Changing the horizon closes, at the signal's next
revision, what the agent holds on the other kind of call. A position an agent before 0.16.0 opened at a horizon above 1
keeps the take profit and stop loss it rests under until one of them fills; only then does the agent follow the call
there. A `flat` state, removing the market from `coins`, and the agent's own daily loss stop, `stale_flat_min`
and flatten close any position. Anything a pair does not cover carries the agent's emergency stop, 20% from the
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

Agents 0.14.0 to 0.15.1 read version 5 too. They do not read `slow`, and follow the calls as before at every horizon, so
they keep working unchanged on the same signal. Agents 0.14.0 to 0.17.0 do not read a call's `speed`: with `trail` on
they run the moving stop on every call. Agents before 0.26.0 do not read `repeat_confidence`. Agents before 0.29.0 do not
read `markets`, and trade the six coins as before. An update keeps the coins a settings file already lists: an agent set up
before 0.19.0 gets Zcash with `fuze limits --markets all` (`--coins all` before 0.30.0), a raise you confirm. Agents before
0.19.0 do not know `ZEC` (Zcash, called since 25 December 2026): they ignore it, say so once in the log and trade the other
coins as before.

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
- `markets`: a live message with a market outside the six coins: gold, described in `markets`, with a call of its own beside
  a Bitcoin short;
- `tampered`: the first one with its payload changed after signing.

Never pin the test key in a release.

## Signing key

| kid | Ed25519 public key (base64) |
|---|---|
| `k1` | `4YwkvSXI90nvycvuDte8h9N1ULf00v+PM95Yj3+8iNU=` |

A new key is announced in a release of this repository, never over the API.
