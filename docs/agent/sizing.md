# Sizing

This page explains how big your positions are compared with ours, with worked examples. You choose it at `fuze init` and
can change it with `fuze limits`.

## The idea

The signal says, per coin, how big our position is compared with our balance: x. For example x = 1.8 when we hold
Bitcoin worth 1.8 times our balance (negative is short). You choose how much of your money follows that x.

## Two choices

| Choice | Setting | Your position on a coin | $1,000 balance, our x = 1.8 |
|---|---|---|---|
| **A share of your balance** (default) | `--percent 10` (1 to 100, default 10) | x times 10% of your balance. Grows and shrinks with your balance | $180 of Bitcoin; $360 once your balance is $2,000 |
| **A fixed amount** | `--size-mode fixed --fixed-usd 500` (10 to 1,000,000) | x times $500, whatever your balance: the size your position has when ours equals our whole balance | $900 of Bitcoin, also at $2,000 |

The x that is sized is the coin's short-term trade, when you follow it: a trade whose risk score at your horizon is
above your risk allowed, or a coin not among your coins, counts as 0 (see [Limits: Risk allowed](limits.md#risk-allowed)),
and so does a trade opened at an activity outside your activity allowed (see
[Limits: Activity allowed](limits.md#activity-allowed)). Above horizon 1 the trade is opened at a share of that size:
93% at horizon 2, 74% at 5, half at 10 (see [Limits: Horizon](limits.md#horizon)). The examples below are at horizon 1
and follow every trade. Then your caps apply (see [Limits and safety switches](limits.md)): a cap per position, and an exposure cap of at most
`max_x` times your real balance across coins, in both choices.

## Worked examples on a $1,000 balance

A signal with two short-term trades: Bitcoin x = -1.30 and Ether x = -0.33.

| Your setting | Bitcoin | Ether | Total |
|---|---|---|---|
| 10% | short $130 | short $33 | $163 (0.16x your balance) |
| 5% | short $65 | skipped ($16.50 is under the $20 minimum change) | $65 |
| 10% at horizon 10, risk allowed 70 | short $65, with its own take profit and stop loss ten times as far (at the standard risk allowed of 60 it is skipped: it scores 65 at this horizon) | skipped ($16.50) | $65 |
| Fixed $500 | short $650 | short $165 | $815 |
| Fixed $500, cap $300 per position | short $300 | short $165 | $465 |
| 100% with `max_x` 1.2 | $1,300 and $330 cut to fit $1,200 in all: about $957 | about $243 | $1,200 |

## Small sizes can open nothing

A change smaller than **$10 or 2% of your balance** (whichever is larger) is skipped, unless the target is zero. On a
$1,000 balance that is $20. So a very small share or fixed amount may never open a position on some coins. `fuze status`
shows what the agent actually holds.

## Why there is no "same dollar size every time" choice

When our short-term trade closes, our x on that coin goes to 0. A follower whose every position had the same dollar size
whatever x is would not know how much to hold. Both choices size on x, and at horizon 1 shrink and close when we do.

## Changing it

```sh
fuze limits                    # shows your sizing and the worked example at your current balance
fuze limits --percent 5        # lowering: applies within seconds
fuze limits --percent 20       # raising: asks you to type RAISE
fuze limits --size-mode fixed --fixed-usd 200
```

Switching between the two choices counts as raising when it gives a larger position at your current balance.
