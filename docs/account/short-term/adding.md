# Repeats and adding

This page explains what happens when our algorithm calls the same side again while a call is open, what an agent does
with it, and when an opposite call ends a call.

## Same side: the call is made again

A long answer while a long call is open (or short while short) adds 1 to the call's `repeats`; on an open call at 0.51 or
more only an answer that is itself at 0.51 or more counts. Nothing else changes:
the call keeps its price, its take profit and stop loss, and its end (24 hours after it opened). The signal shows the
call with its new count and a new revision, and the repeat's own confidence: how likely our model found that answer, at
that moment, to win.

## What an agent does with a repeat

Each agent decides from its own add rule whether to add one entry to its own position on the call. The standard rule:

- add only when the position is **at a loss** from its own average entry; **never in profit** (since agent 0.15.0,
  13 December 2026; before, also from 50 bps in profit);
- at most **3 adds**, so 4 entries on one call;
- the new entry is sized like the first, from the risk per trade at that moment;
- the take profit and stop loss are set again for the whole position at the call's distances from the new average
  entry, so after an add at a loss both move out with it.

Our own account, FUZE standard, adds by another rule since 1 January 2027 (`--add-by-confidence on`): the repeat's own
confidence decides.

- add when that repeat was measured at **0.50 or more**; under it, nothing;
- at a loss, or up to 1% in profit, where at least half of the way to the take profit is left;
- sized by the **repeat's** confidence: small at 0.50, full size from 0.52;
- at most 3 adds, and the take profit and stop loss at the call's distances from the new average entry, as above.

An add at a loss makes the position larger while the trade goes against it: with several entries in, the stop loss closes
them all at once. With the standard settings the exposure cap of 3 times the balance leaves room for about two entries at a
confidence of 0.52 to 0.56, on one market or several. With the stop loss 2% away, everything held under that cap loses at
most about 6% of the balance at its stops, when they fill at their price.

## Worked example

The standard settings on $1,000. A short call opens at 60,000, confidence 0.52, take profit 58,800,
stop loss 61,200, in a calm market (in a busy, fast one the moving stop does not run):

| Step | Price | Entries | Position | Average entry | Its stop loss | Its take profit |
|---|---|---|---|---|---|---|
| The call opens | 60,000 | 1 | $1,200 short | 60,000 | 61,200 (2% above) | 58,800 (2% below) |
| Made again, 30 bps in profit | 59,820 | 1 | $1,200 short | 60,000 | 61,200 | 58,800 |
| 50 bps in profit: the moving stop | 59,700 | 1 | $1,200 short | 60,000 | 59,850 (25 bps in profit) | 58,800 |
| Made again | 59,700 | 1 | $1,200 short | 60,000 | 59,850 (kept) | 58,800 |

In profit, the standard agent adds nothing. An agent set to add in profit (`--add-from-bps 50`) would double the
position here with its stop loss at the new average entry, so a bounce would close the whole position at about break
even. The call itself still has its take profit at 58,800 and its stop loss at 61,200, and ends there.

The same call, when the price goes against it:

| Step | Price | Entries | Position | Average entry | Its stop loss | Its take profit |
|---|---|---|---|---|---|---|
| The call opens | 60,000 | 1 | $1,200 short | 60,000 | 61,200 (2% above) | 58,800 (2% below) |
| Made again, 50 bps against it | 60,300 | 2 | $2,400 short | 60,150 | about 61,353 (2% above the average) | about 58,947 |

The agent's stop loss and take profit moved out with its average entry. The call's did not: if the price reaches
61,200, the call ends at its stop loss and the agent closes what it holds: about $42 lost on $2,400, where the first
entry alone would have lost $24.

You can change each part of the rule with `fuze limits` (see [Sizing: Adds](../../agent/sizing.md#adds)). An add takes
only the room left under your caps beside what the agent holds, and is not made when that room is less than half of what
the caps would allow it with nothing held. An agent at horizon 10 follows our slow calls, which are never repeated, so it
never adds (see [Limits: Horizon](../../agent/limits.md#horizon)).

## What the tests found

All these tests are on coins. Over 2023 to 2026, an added entry earned the same per dollar as a first entry. Adding
makes the position bigger; it does not make the entries better. A replay of the agent on 50,198 calls of our algorithm
over 2023 to 2026 (13 December 2026) found that adds in profit cost money in every period, and adds at a loss about
broke even. Adding only at a loss did better than the old standard in all three periods and on all 8 coins tested,
which is why it is the standard now. Not adding at all did slightly better again, but not by a clear margin.

On 1 January 2027 we measured every repeat of 2022 to 2024 as a call of its own. What an add earns follows the repeat's
own confidence: repeats under 0.49 lost money on average, those at 0.53 or more earned most. How deep the loss was, how old
the call was and how many repeats came before said nothing steady. So we replayed our account, which opens every call, with
40 add rules on 2022 to 2024, picked two, and then looked once at the rest: 2025 and 2026, and 18 coins on three accounts
that had no part in the choice. This is the better of the two.

| Five of our coins, 2022 to 2026 | Worst fall |
|---|---|
| Adds at any loss (the standard rule) | 70% |
| Adds by the repeat's confidence | 54% |
| Never adds | 46% |

Against adding at any loss, this rule did better in each of the five years. In 2025 and 2026 the margin was clear; on the
three accounts that had no part in the choice it was positive but within what luck gives. Against never adding it was
better on those five coins and about even on the others. It is a test on history, no promise for your own agent. See
[What the tests found](../../research/findings.md).

## Opposite side: no reversal

An opposite answer does not end the call and does not open the other side: it is ignored, and the call keeps its levels
and its end. The one exception is a surer call: a call at 0.51 or more ends an open call under 0.51 on its market and
takes its place, on either side. Over 2023 to 2026, reversing on an opposite signal lost about 13 bps more than holding,
and closing early made no measurable difference. See [What the tests found](../../research/findings.md).
