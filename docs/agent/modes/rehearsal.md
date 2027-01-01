# The rehearsal and the mainnet lock

This page explains `fuze rehearse`, the short testnet run that must pass on your machine before mainnet can be chosen,
the second lock that waits for FUZE's own record, and what the locks do and do not protect against.

## What the rehearsal does

On your testnet account on the chosen exchange (Lighter or Hyperliquid), with test money, each step confirmed by
reading the account back:

| Step | Order | Passes when |
|---|---|---|
| open | Set the Bitcoin market to the highest leverage the exchange allows, cross margin (the agent does the same before its first order on each market), then buy twice the smallest Bitcoin position it opens there | The account shows the position |
| guard | Place the emergency stop for one half, 20% under the price | The account shows it, and not as a take profit / stop loss |
| protect | Place a reduce-only take profit (+3%) and stop loss (-3%) for the other half | The account shows them beside the emergency stop |
| cancel | Cancel the take profit and stop loss | The account shows none, and the emergency stop still rests |
| unguard | Cancel the emergency stop | The account shows none |
| close | A reduce-only market order for the whole position | The account is flat |

If a step fails, it cancels and closes what it opened and tells you to check the account on the explorer. It refuses to
start if the testnet account already holds a position or protective orders.

It writes `rehearsal.json` in your FUZE folder: the exchange, the testnet account index and API key index (on
Hyperliquid the account's address and the API wallet's address), the time, the FUZE version, the machine, each step's
result and the transaction hash of each order it sent (open, emergency stop, take profit / stop loss, close; on
Hyperliquid the agent's own client order id). Each exchange has its own record: Hyperliquid's file is
`hyperliquid-rehearsal.json`.

```sh
fuze rehearse          # agent stopped; asks you to type yes before sending the test orders
```

## The lock

Mainnet can be chosen only when the last rehearsal:

- passed every step,
- ran on testnet,
- ran on **the exchange you trade on** (a record from before 0.27.0 is Lighter's),
- ran on **this machine**,
- ran with **this version** of FUZE. The rehearsal is recorded for the version that passed it, so an update asks for a new
  rehearsal: the version that will trade real money must have worked on testnet first.

`fuze mode mainnet` does not trust the file alone. It asks that exchange's testnet (reads only, no order):

- that the exchange accepts your stored testnet key for the recorded account (on Lighter at the recorded key index; on
  Hyperliquid as an API wallet that account approved);
- that each recorded order exists on testnet, belongs to that account and is from the time the record gives (within an
  hour). On Lighter it must also be signed with that key index; Hyperliquid does not show which API wallet signed, so
  there the record must name the one stored now.

If testnet does not confirm all of it, or cannot be reached, mainnet stays locked and the message says why; try again
later or run `fuze rehearse` again. `fuze mode` shows whether a passed rehearsal is recorded. `fuze run` checks the
local record again at every start, without the network.

## The record's lock

Mainnet also stays locked until FUZE's own proven calls have made money after costs by more than luck explains. A
proven call is one of our algorithm's calls, counted from 12 December 2026, whose opening and end are both time-stamped
in a Bitcoin block (see [Proof of results](../../record/proofs.md)). Its result is the price's move from the call's
price to its end, in the call's direction, in bps (hundredths of a percent). Until 12 December 2026 the count was over
our previous account's trades. This lock comes on top of the rehearsal; passing one does not replace the other.

The rule: over at least 500 proven calls, their average result, after 2 bps a call for costs, is above zero by more
than two standard errors. Every proven call counts, whatever its confidence, old and new. 2 bps a call is the simulated account's slippage: 1 bp on each of two fills. The standard error
is the spread of the results (their sample standard deviation) divided by the square root of how many there are: it
says how far from zero the average of that many calls lands by luck alone. If the calls had no real edge, a rule like
this would open by luck about 1 time in 40.

**Hyperliquid's fee.** The public record counts no trading fee. On Hyperliquid, which takes 0.045% of each order's
value at its base rate, the agent takes 9 bps a call (both orders) off the record's average, which already has the 2 bps
off, before asking for more than two standard errors above zero: `t` falls in the same proportion as the average, since
the standard error stays. The 500 calls are the same. On Lighter, where a standard account pays no fee, nothing more
comes off. So the lock opens on Hyperliquid later than on Lighter, or never.

Why this rule: until 18 December 2026 (agent 0.16.1) the lock opened when more than half of the proven calls had won.
Our calls then set a take profit 1.5 times as far as the stop loss (150 against 100 bps), so they broke even at 40% won;
over four years of history and in the live record they won 37% to 41% of the time. More than half won could not open
even if the calls made money, and it said nothing about whether they do.

Every switch to mainnet (`fuze mode mainnet`, `fuze go-live`, `fuze init` with mainnet) reads `proven` from the public
record on the server the signal comes from (`https://fuze.trade/v1/record`) before it asks you anything:

```json
"proven": {"won": 205, "n": 520, "avg": -3.52, "t": -0.67, "open": false}
```

| Field | What it is |
|---|---|
| `n` | How many calls are proven |
| `won` | How many of them ended above 0 bps; shown on the homepage, not part of the rule |
| `avg` | Their average result in bps after 2 bps a call for costs; null when `n` is 0 |
| `t` | `avg` divided by its standard error; null when it cannot be computed (fewer than 2 calls, or no spread) |
| `open` | The server's own verdict by the same rule |

Real money opens only when the agent's own check passes: `n` is a whole number of at least 500, `avg` and `t` are
numbers, `avg` is above 0, `t` is more than 2 (exactly 2 stays locked), both after the exchange's fee, and the record
says `open` is true. The 500 and
the 2 are written in the agent, so a record cannot loosen them. Anything else, an unreachable server, a slow answer, an
error, a record without `avg` and `t` (as before 18 December 2026) or a field that is missing or malformed, keeps it
locked, and the message says why with the figures when they are known:

```text
Real money is locked: FUZE's 520 proven calls averaged -3.5 bps a call after costs; it opens when that is above zero by more than luck explains (more than 2 standard errors).
```

On Hyperliquid the same figures read:

```text
Real money is locked: FUZE's 520 proven calls averaged -12.5 bps a call after costs, Hyperliquid's trading fee of 9 bps a call among them; it opens when that is above zero by more than luck explains (more than 2 standard errors).
```

The numbers above show the format only; `fuze mode` and [fuze.trade/run](https://fuze.trade/run) show the live figures. Agents before 0.16.1 keep
the older check, more than half won, beside the record's `open`: with calls that win 37% to 41% of the time they stay
locked, so update to 0.16.1 for this rule. An agent already in mainnet keeps running when the figures fall back, so a
position is never stranded, and leaving mainnet always works.

The record is not signed. The check can only refuse a switch, so a forged answer could at most take this one lock
away; the rehearsal, the typed confirmations and your own limits stay.

## What the lock is for, and its limit

The lock makes sure the order path has worked against the real exchange, on your setup, before real money is used. The
testnet confirmation means a hand-written record does not unlock mainnet. It cannot prove that the orders were sent by
this copy of FUZE or this version: a program with your shell access could run a real rehearsal, edit FUZE's code, or
read your key. It is a check against mistakes and tools without your access, not a barrier against a program running
as you. See [Security model](../security.md).
