# Balance and test periods

This page explains the public record's fields, how our algorithm's calls and the real-money lock's figures are kept, and
why the record is divided into test periods.

## The calls and the lock's figures

`https://fuze.trade/v1/record` lists our algorithm's latest calls, newest first, the open ones included. One that ended
on 12 December 2026 (shortened):

```json
{"proven": {"won": 0, "n": 0, "avg": null, "t": null, "open": false}, "proven_trades": {"won": 238, "n": 480},
 "calls": [{"coin": "HYPE", "id": 29, "side": "short", "confidence": 0.55, "px": 59.8203, "tp": 58.9227, "sl": 60.2985,
            "repeats": 2, "opened": 1797064503, "closed": 1797068103, "how": "burst", "exit": 60.0692, "bps": -41.61,
            "burst": true,
            "proof": {"open": {"proof": "a0288afd665e97945e4a558b2e368f9e53160884df486a3106f80ca88cb24af3", "mined": false},
                      "end": {"proof": "bef2064412798f163cbf88edcc14d6ef7aa4e76e433933660176cb62358508b2", "mined": false}}}]}
```

A burst short on HYPE, its stop loss 0.8% above its price, still losing an hour after it opened: it ended at 60.0692,
41.61 bps against it.

| Field | Meaning |
|---|---|
| `calls` | Our latest calls. `by`: who made it, `algorithm` or `opus` (the AI model, since 1 January 2027); `id`, `side`, `confidence`, `px`, `tp`, `sl`, `repeats`, `opened` as in the signal; `chance`: the chance of winning as measured when it opened (it can be under 0.50; null: not measured); `burst`: a call against the slow trend; `closed`, `how`, `exit`: when it ended, what ended it (`tp`, `sl`, `time` after 24 hours, 8 for calls made until 27 December 2026; `burst`, until then, after an hour at a loss; `replaced`: a call at 0.51 or more took the place of this one, which was under 0.51; `manual`) and at what price; `bps`: its result from `px` to `exit`, in bps (empty while it is open) |
| `proof`, `mined` | For a call's `open` and `end`: the record's SHA-256, stamped with OpenTimestamps. `https://fuze.trade/proof/<proof>.json` is the stamped record and `.json.ots` its stamp; `mined` is true once the stamp names a Bitcoin block. See [proofs](proofs.md) |
| `proven` | Since 12 December 2026, over every coin: `n` proven calls (opening and end both time-stamped in a Bitcoin block), `won` of them won (`bps` above 0), `avg` their average `bps` after 2 bps a call for costs (null when `n` is 0), `t` that average divided by its standard error (null with fewer than 2 calls or no spread), and `open`: true when, over at least 500 proven calls, `avg` is above zero by more than two standard errors (`t` above 2). The agent keeps real money locked until then and checks the figures itself ([The record's lock](../agent/modes/rehearsal.md#the-records-lock)). The record counts no exchange fee: an agent on Hyperliquid takes its 9 bps a call off `avg` before it asks. Until 18 December 2026 `open` was true when more than half had won, and the record gave no `avg` or `t` |
| `proven_trades` | History: the same count over our previous account's trades, 25 November to 12 December 2026 |

## The balance figures

These fields describe our previous account, which traded until 12 December 2026 (see
[Our previous account](../account/netting.md)). Our own account now runs the standard agent and reports like any agent
(see [What your agent reports](../agent/sharing.md)).

| Field | Meaning |
|---|---|
| `source` | Which money: `paper` (practice), `testnet`, `mainnet` |
| `balance` | The account's value, open positions included |
| `day_start` | The balance at the start of the UTC day |
| `low` | The lowest balance in the test period |
| `account` | A public exchange account link, when the account trades on an exchange; empty for practice money |
| `period` | The test period: its name, start time and starting balance |
| `curve` | Balance points over the period, as [time, balance] |
| `trades` | The account's short-term trades of the period, newest first. `fills`: each order with its time, side, units and price, each with its `proof`; `n`: how many were entries; `entry`: their average price; `tp`, `sl`: its take profit and stop loss; `moved`: the stop loss was moved into profit; `how`: what closed it; `exit`, `result`: the closing price and the trade's result in dollars |
| `trend` | Per coin, the slow trend position the account held until 6 December 2026 |

Times are Unix seconds.

## Test periods

The previous account's test periods and the changes since. The balance of an account is reset when the way of trading changes in a way that would make old and new results
meaningless to compare: a new decider, new sizing, a new exchange. Each reset starts a **test period** with a name that
says what is being tested and its starting balance. A reset never removes earlier trades; they stay with their proofs,
and the change history says what changed and why.

- **27 December 2026, 16:05 UTC.** A call's take profit and stop loss are both 2% from its price and it ends after 24
  hours at the latest; before, 1.5%, 1% and 8 hours, with a nearer stop loss and an earlier end for a burst
  ([The bracket](../account/short-term/bracket.md#why-these-distances)). **This started no new period**: `proven` counts
  the calls from before and after together, and the real-money lock reads that one count. Our own agents kept their
  balances and results, so theirs span both rules too. To tell the calls apart, look at `tp`: 2% from `px` since the
  change, 1.5% before.
- **12 December 2026.** Our algorithm's calls are kept on their own, with no money, and the record and the real-money
  lock count them. Our own account is traded from then on by the agent with the standard settings, on $1,000 of practice
  money: FUZE standard in the Fellowship.
- **27 November to 12 December 2026**, "Opus trades with the day's news; $1,000 start": our previous account's last test
  period, from $1,000 of practice money to $1,645.52.

## Reading the results

- Compare a period against its own start, not against another period.
- A short stretch says very little. The calls need hundreds of results before an average means anything.
- Practice results cost nothing. They are a measurement, not money made.
