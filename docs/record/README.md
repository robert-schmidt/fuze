# The public record

This section explains how to read FUZE's results as published on [fuze.trade](https://fuze.trade): our algorithm's
calls with their results, the figures the real-money lock reads, where our own agents are, the previous
account's history, and the time-stamped proofs that the record was not changed afterwards.

## What is counted

| From | What the record counts |
|---|---|
| 12 December 2026 | **Our algorithm's calls.** Each call's own result, in percent from its price to where it ended; it won when it ended above its price for a long, below it for a short. Its opening and its end are time-stamped. The real-money lock is measured on these: mainnet opens when the proven calls have made money after costs by more than luck explains (over at least 500 calls, their average result after 2 bps a call for costs above zero by more than two standard errors; on Hyperliquid your agent first takes that exchange's fee, 9 bps a call, off the average). Since 27 December 2026 a call's take profit and stop loss are both 2% away, for up to 24 hours (before: 1.5%, 1% and 8 hours); the calls from before and after are counted together |
| 12 December 2026 | **Our own agents**, reported and time-stamped like any agent's, on practice money: [FUZE standard](https://fuze.trade/fellowship/db43d9fdd2eb5c41) with the standard settings, and since 25 December ten tests with something set differently (an eleventh since 29 December, a twelfth and a thirteenth since 31 December, a fourteenth and six on Hyperliquid since 1 January 2027). They kept their balances when the calls changed on 27 December, so their results span both rules |
| 25 November to 12 December 2026 | **Our previous account** (history): its trades with their proofs; its last test period went from $1,000 on 27 November to $1,645.52 on 12 December |

## Where it lives

| Where | What you see |
|---|---|
| [fuze.trade](https://fuze.trade) | The calls open now, how many of the calls we count won, and every agent combined, with how many of them we run ourselves |
| [fuze.trade/run](https://fuze.trade/run) | The figures behind the real-money lock |
| [fuze.trade/calls](https://fuze.trade/calls) | The latest calls that ended, with their results and stamps, how many of the calls we count won, what one made on average, and the total of the older ones |
| [fuze.trade/fellowship](https://fuze.trade/fellowship) | Every public agent: its settings, what it holds, its result and its last trades. The ones we run ourselves are marked as run by FUZE |
| [fuze.trade/calls](https://fuze.trade/calls#advanced), **All the data** | Lower on the same page: every call that ended, with its result and proof, and how they did by period, by coin and by day. Then read-only research and history: the previous account's closed trades with their proofs, the change history, the markets we watch |
| `https://fuze.trade/v1/record` | The record as JSON: the latest calls with their results and proofs, the lock's figures, the balance figures (see [Balance and test periods](balance.md)) |

**Which calls the win rate counts:** the calls whose chance of winning, measured by our model as they opened, was 0.51 or
more: about five a day. On 1 January 2027 we lowered this limit from 0.52 and counted the calls since 31 December again. Our algorithm makes every call its rules find, and the others are
listed too and counted apart. The number is in the time-stamped opening, and a later change of the limit holds only for the calls opened after it, so whether a call counts is settled before
anyone knows how it ends. A call counts from the minute it ends; the page says how many of them still wait for a Bitcoin
block to confirm their stamp, which takes a few hours. The real-money lock judges every proven call, old and new, and
only once both its stamps are in a block. In `/v1/record`, `sure` is the win rate (`min`: the limit; `lines`: each limit and when it began; `won`, `n`, `avg`; `waiting`: stamps
not yet in a block; `under`: ended calls measured lower; `unmeasured`: ended calls never measured, almost all from
before 31 December 2026) and `proven` the lock.

## The record is shown as it is

Losses are shown like gains. An agent of ours that did badly stays in the list like one that did well. The
calls carry no money and our own agents trade practice money; the site says so wherever a dollar figure appears. Nothing on it is a promise about tomorrow.

## Pages

| Page | Covers |
|---|---|
| [Balance and test periods](balance.md) | The record's fields, the calls and the lock's figures, and the test periods |
| [Account leverage, margin and size](leverage.md) | How to read what an account holds |
| [Proof of results](proofs.md) | How each call and trade is time-stamped on the Bitcoin blockchain, and how to check one |
