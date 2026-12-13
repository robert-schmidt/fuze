# Sizing

This page explains how big your positions are, with worked examples. You choose it at `fuze init` and can change it
with `fuze limits`.

## The idea

The signal carries no size. It gives, per coin, our algorithm's call if there is one: long or short, how sure it is
(its confidence, from 0.50 to 1), the price it opened at and where its take profit and stop loss are from that price.
Your agent decides how much to put on it from your own settings, so an agent on $200 and an agent on $200,000 follow
the same calls, each at its own size. Our own account is a public example: it runs this same agent with the standard
settings.

The setting is your **risk per trade**: how much of your balance one entry loses over the call's stop distance.

## How one entry is sized

```
entry value = risk_per_trade% × your balance ÷ distance to the stop loss × confidence factor × horizon factor
```

- **Distance to the stop loss:** the call's, from its price to its stop loss, as a share of its price. Your agent's own
  stop loss rests at that distance from its own entry, so one entry risks your risk per trade at its stop. A stop 1%
  away gives an entry worth 100 times your risk. It is never counted as less than 0.5%, so a stop that rests very close
  never makes a huge entry; the caps below bound the rest.
- **Confidence factor:** 1 at confidence 0.50, rising in a straight line to 2 at 0.60 and above (1.5 at 0.55).
- **Horizon factor:** 1 at horizon 1, smaller above it (half at 10). See [Limits: Horizon](limits.md#horizon).
- **Distance to the stop loss** at a horizon above 1: the agent's own stop loss rests m times as far from the call's
  price as the call's (m = 10 at horizon 10); the distance counted is the one from the price to that stop loss, divided by m. An entry
  opened after a wait or a bounce therefore keeps the full width and risks the same share of your balance at its stop.

| Setting | Flag | Range | Default |
|---|---|---|---|
| Risk per trade | `--risk-per-trade` | 0.1 to 10 (percent of your balance) | 1 |
| Adds per call | `--max-adds` | 0 to 10, whole numbers | 3 |
| Add at a loss | `--add-at-loss` | on or off | on |
| Adds in profit | `--add-from-bps` | 0 to 1,000 bps from its own average entry | 1,000 (never in profit) |
| Moving stop | `--trail` | on or off | on |

## Worked examples on a $1,000 balance

Risk per trade 1%, horizon 1, the standard caps (exposure cap 3 times the balance, no cap per position).

| Call | Entry | If its stop loss fills |
|---|---|---|
| Bitcoin short, confidence 0.50, stop loss 1% away | $1,000 of Bitcoin | loses $10, 1% of the balance |
| Bitcoin short, confidence 0.55, stop loss 1% away | $1,500 | loses $15, 1.5% |
| Bitcoin short, confidence 0.60 or more, stop loss 1% away | $2,000 | loses $20, 2% |
| Bitcoin short, confidence 0.55, stop loss 0.5% away | $3,000 | loses $15, 1.5% |
| Bitcoin short, confidence 0.55, stop loss 1% away, at horizon 10 | $752, its stop loss 10% away | loses $75, 7.5% |
| Bitcoin short at confidence 0.55 (stop 1%) and Ether long at 0.60 (stop 0.8%) | $1,500 and $2,500 ask $4,000; the exposure cap of $3,000 scales both by 0.75: $1,125 and $1,875 | each loses three quarters of what it would unscaled |

At 0.5% risk per trade every entry is half these sizes; at 2%, twice.

## Adds

When our algorithm makes a call again while your agent holds it (its repeats go from 1 to 2, and so on), your agent
may add one entry, sized the same way at that moment, up to your adds per call. Your add rule decides when:

- **at a loss** (`--add-at-loss on`, the standard): the position is below its own average entry, or
- **from your profit level** (`--add-from-bps`): the position is at least this many bps in profit from its own average
  entry. The standard, 1,000, never adds in profit: a replay of 50,198 calls over 2023 to 2026 found adds in profit cost
  money, and adds at a loss about broke even (13 December 2026; before agent 0.15.0 the standard was 50).

In between nothing is added. These standards are the rules our own account runs. With the
standard 3 adds, a call can hold four entries. With 0 the agent never adds. Adds happen at horizon 1 only: above it a
position is held under its own take profit and stop loss and never added to. An agent that first sees a call made
several times opens one entry, not one for each repeat. After an add at a loss the take profit and stop loss move out
with the new average entry; after an add in profit (only if you set `--add-from-bps` under 1,000) the stop loss is at
least the new average entry (see
[How following works](following.md#5-take-profit-stop-loss-and-your-horizon)).

## Sizes are fixed when an entry is taken

A position is the sum of its entries, each sized when it was taken. The price moving does not resize it, and neither
does your balance moving. Lowering your risk per trade applies to the next entry; lowering a cap (below) applies at
once.

## Then your caps

After the entries are added up, every step:

1. a coin is cut to your cap per position, if you set one;
2. a coin is cut to the highest leverage Lighter allows on its market times your counted balance;
3. if the coins together exceed your exposure cap (`max_x` times your balance), all are scaled down; positions held at
   a horizon above 1 count first;
4. if the margin of all positions together is more than **90% of your counted balance**, all are scaled down by the
   same factor until it is 90%; positions held at a horizon above 1 count first.

When a cap cuts a coin, its take profit and stop loss are sized to what is held. See [Limits and safety switches](limits.md).

### Leverage and margin on Lighter

Lighter's market list gives each market's highest leverage. On 6 December 2026:

| Coin | Highest leverage | Margin for $1,000 of it |
|---|---|---|
| Bitcoin | 50 times | $20 |
| Ether | 50 times | $20 |
| HYPE | 20 times | $50 |
| LIT | 5 times | $200 |
| Solana (SOL) | 25 times | $40 |

Before its first order that opens or adds on a market, the agent sets that market on your Lighter account to its
highest leverage, in cross margin, once. A market nobody set runs at Lighter's default, which is lower (Bitcoin and
Ether 20 times, HYPE 15 times), so a position the caps allow would need more margin than the agent counted. In cross
margin every position draws on the same balance: the margin of all of them together must fit in it, or Lighter refuses
the next order. The agent reads the leverage from Lighter's market list every 30 seconds, so it follows when Lighter
changes it, and sets the market again when the market list or the account shows something else. Change it in Lighter's app and
the agent sets it back before its next order that opens there. In simulation the agent uses the table above.

The 90% leaves room for the price to move between sizing and the fill, and for a small loss without nearing Lighter's
maintenance margin, below which it starts closing positions.

At the standard exposure cap of 3 the margin cap never binds: even $3,000 all on LIT holds $600 of margin on $1,000. It
matters above an exposure cap of 4.5. Example on $1,000 with an exposure cap of 25: LIT long $4,000 ($800 of margin) and
Bitcoin short $10,000 ($200) ask $1,000 of margin, over $900, so both are scaled by 0.9: LIT $3,600 and Bitcoin $9,000,
$900 of margin. `fuze status` then says "Scaled down so the margin Lighter holds for all positions together stays within
90% of your balance".

## Small sizes

A change smaller than **$10 or 2% of your balance** (whichever is larger) is skipped, unless it closes the coin. Since
no call is opened with its stop loss more than 1.5% away, an entry at the standard 1% and horizon 1 is at least two thirds of your
balance, far above that step. At 0.1% on a balance of a few hundred dollars, or under a tight cap per position, an entry
can fall under it and is then not taken; the exchange's own smallest order also applies. `fuze status` shows, per coin,
what the agent aims for and what you hold, and says when a difference is under the step. `fuze limits` warns when the
sizing you choose would open nothing on the calls in the signal now.

## Changing it

```sh
fuze limits                          # shows your sizing and the worked example at your current balance
fuze limits --risk-per-trade 0.5     # lowering: applies to the next entry
fuze limits --risk-per-trade 2       # raising: asks you to type RAISE
fuze limits --max-adds 0             # never add to a call
fuze limits --add-at-loss off        # with the standard: never add (neither at a loss nor in profit)
fuze limits --add-from-bps 80        # also add in profit, from +80 bps: a raise, asks you to type RAISE
fuze limits --add-from-bps 1000      # never add in profit (the standard; for an agent set up before 0.15.0)
```

## Settings from an earlier agent

A `config.json` written by agent 0.10.x or earlier sized by a share of the balance (`percent`) or a fixed amount, and
had a risk allowed. It loads unchanged and is read this way: a share of the balance becomes a risk per trade of a tenth
of it (10% becomes 1%, 100% becomes 10%, kept between 0.1 and 10), since our entries risked about a tenth of the share
that followed them at our stop; a fixed amount takes the standard 1%. The risk allowed is dropped: the agent now works
out each entry's risk itself. A file from agent 0.13.x or earlier has no add rule or moving stop: they take the
standard values (add at a loss or from +50 bps, moving stop on). `fuze limits` shows the result; check it once after
updating.
