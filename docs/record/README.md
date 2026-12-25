# The public record

This section explains how to read FUZE's results as published on [fuze.trade](https://fuze.trade): our algorithm's
calls with their results, the figures the real-money lock reads, our own account (the public example), the previous
account's history, and the time-stamped proofs that the record was not changed afterwards.

## What is counted

| From | What the record counts |
|---|---|
| 12 December 2026 | **Our algorithm's calls.** Each call's own result, in percent from its price to where it ended; it won when it ended above its price for a long, below it for a short. Its opening and its end are time-stamped. The real-money lock is measured on these: mainnet opens when the proven calls have made money after costs by more than luck explains (over at least 500 calls, their average result after 2 bps a call for costs above zero by more than two standard errors) |
| 12 December 2026 | **Our own account, the public example**: the standard agent with the standard settings on $1,000 of practice money, reported and time-stamped like any agent's |
| 25 November to 12 December 2026 | **Our previous account** (history): its trades with their proofs; its last test period went from $1,000 on 27 November to $1,645.52 on 12 December |

## Where it lives

| Where | What you see |
|---|---|
| [fuze.trade](https://fuze.trade) | The calls open now, how many of the proven calls won, and every agent combined (our own ten test agents included) |
| [fuze.trade/run](https://fuze.trade/run) | The figures behind the real-money lock |
| [fuze.trade/account](https://fuze.trade/account) | Our account: its balance, its positions and its last closes. Below them, the latest calls that ended, with their results and stamps |
| [fuze.trade/account](https://fuze.trade/account), **All the data** | Read-only research and history: results by period and by day, the previous account's closed trades with their proofs, the change history, the markets we watch |
| `https://fuze.trade/v1/record` | The record as JSON: the latest calls with their results and proofs, the lock's figures, the balance figures (see [Balance and test periods](balance.md)) |

## The record is shown as it is

Losses are shown like gains. The calls carry no money and our account trades practice money; the site says so wherever
a dollar figure appears. Nothing on it is a promise about tomorrow.

## Pages

| Page | Covers |
|---|---|
| [Balance and test periods](balance.md) | The record's fields, the calls and the lock's figures, and the test periods |
| [Account leverage, margin and size](leverage.md) | How to read what an account holds |
| [Proof of results](proofs.md) | How each call and trade is time-stamped on the Bitcoin blockchain, and how to check one |
