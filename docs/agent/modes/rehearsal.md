# The rehearsal and the mainnet lock

This page explains `fuze rehearse`, the short testnet run that must pass on your machine before mainnet can be chosen,
and what this lock does and does not protect against.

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

There is none any more. Since 0.29.0 (2 January 2027) real money is your own choice: the agent reads no record of ours for
it, and the rehearsal above is the only lock. What the switch asks of you is on [Mainnet](mainnet.md).

Agents from 0.6.1 to 0.28.0 also kept mainnet locked until FUZE's own proven calls had done well enough: since 0.16.1 this
means over at least 500 calls an average result after costs above zero by more than two standard errors. They read that
figure from the public record, where it stays ([`proven`](../../record/balance.md#the-calls-and-their-average)). To choose
real money yourself, update the agent.

## What the lock is for, and its limit

The lock makes sure the order path has worked against the real exchange, on your setup, before real money is used. The
testnet confirmation means a hand-written record does not unlock mainnet. It cannot prove that the orders were sent by
this copy of FUZE or this version: a program with your shell access could run a real rehearsal, edit FUZE's code, or
read your key. It is a check against mistakes and tools without your access, not a barrier against a program running
as you. See [Security model](../security.md).
