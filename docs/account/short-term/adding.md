# Repeats and adding

This page explains what happens when our algorithm calls the same side again while a call is open, what an agent does
with it, and why an opposite call never reverses a call.

## Same side: the call is made again

A long answer while a long call is open (or short while short) adds 1 to the call's `repeats`. Nothing else changes:
the call keeps its price, its take profit and stop loss, and its end (8 hours after it opened). The signal shows the
call with its new count and a new revision.

## What an agent does with a repeat

Each agent decides from its own add rule whether to add one entry to its own position on the call. The standard rule,
which our own account runs:

- add when the position is **at a loss**, or at least **50 bps in profit**, from its own average entry; between break
  even and +50 bps, add nothing;
- at most **3 adds**, so 4 entries on one call;
- the new entry is sized like the first, from the risk per trade at that moment;
- the take profit and stop loss are set again for the whole position at the call's distances from the new average
  entry; after an add in profit the stop loss is at least the new average entry.

An add at a loss makes the position larger while the trade goes against it: with all 4 entries in, the stop loss closes
four entries, about four times what one entry loses at its stop.

## Worked example

Our account with the standard settings on $1,000. A short call opens at 60,000, confidence 0.55, take profit 59,100,
stop loss 60,600:

| Step | Price | Entries | Position | Average entry | Its stop loss | Its take profit |
|---|---|---|---|---|---|---|
| The call opens | 60,000 | 1 | $1,500 short | 60,000 | 60,600 (1% above) | 59,100 (1.5% below) |
| Made again, 30 bps in profit | 59,820 | 1 | $1,500 short | 60,000 | 60,600 | 59,100 |
| 50 bps in profit: the moving stop | 59,700 | 1 | $1,500 short | 60,000 | 59,850 (25 bps in profit) | 59,100 |
| Made again | 59,700 | 2 | $3,000 short | 59,850 | 59,850 (kept) | about 58,952 |

The second entry doubled the position. Its stop loss is at the new average entry, so a bounce closes the whole position
at about break even. The call itself still has its take profit at 59,100 and its stop loss at 60,600, and ends there.

The same call, when the price goes against it:

| Step | Price | Entries | Position | Average entry | Its stop loss | Its take profit |
|---|---|---|---|---|---|---|
| The call opens | 60,000 | 1 | $1,500 short | 60,000 | 60,600 (1% above) | 59,100 (1.5% below) |
| Made again, 50 bps against it | 60,300 | 2 | $3,000 short | 60,150 | about 60,751 (1% above the average) | about 59,247 |

The agent's stop loss and take profit moved out with its average entry. The call's did not: if the price reaches
60,600, the call ends at its stop loss and the agent closes what it holds: about $22 lost on $3,000, where the first
entry alone would have lost $15.

You can change each part of the rule with `fuze limits` (see [Sizing: Adds](../../agent/sizing.md#adds)). A follower at
a slower horizon never adds and holds the size it opened with (see [Limits: Horizon](../../agent/limits.md#horizon)).

## What the tests found

Over 2023 to 2026, an added entry earned the same per dollar as a first entry. Adding makes the position bigger; it
does not make the entries better. Entries added at any small profit made the worst month about a third deeper than
entries added from 50 bps. Adding at a loss was not part of those tests. See
[What the tests found](../../research/findings.md).

## Opposite side: no reversal

An opposite answer does not end the call and does not open the other side: it is ignored, and the call keeps its levels
and its end. Over 2023 to 2026, reversing on an opposite signal lost about 13 bps more than holding, and closing early
made no measurable difference. See [What the tests found](../../research/findings.md).
