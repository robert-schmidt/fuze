# Sizing

This page explains how big your positions are, with worked examples. You choose it at `fuze init` and can change it
with `fuze limits`. It works the same way on every market: Bitcoin, gold or the Nasdaq 100.

## The idea

The signal carries no size. It gives, per market, our algorithm's call if there is one: long or short, its confidence
(from 0.50 to 1: the chance that it wins, as our model measured it when the call opened), the price it opened at and where
its take profit and stop loss are from that price. A slow call, which your agent follows at horizon 10, gives instead how
far its trailing stop follows the price. Your agent decides how much to put on it from your own settings, so an agent
on $200 and an agent on $200,000 follow the same calls, each at its own size.
[FUZE standard](https://fuze.trade/fellowship/db43d9fdd2eb5c41), an agent we run ourselves, shows the standard settings at
work, [apart from two](../account/README.md).

The setting is your **risk per trade**: how much of your balance one entry loses over the call's stop distance.

## How one entry is sized

```
entry value = risk_per_trade% × your balance ÷ distance to the stop loss × confidence factor
```

- **Distance to the stop loss:** the call's, from its price to its stop loss, as a share of its price. Your agent's own
  stop loss rests at that distance from its own entry, so one entry risks your risk per trade at its stop. A stop 2%
  away gives an entry worth 50 times your risk. It is never counted as less than 0.5%, so a stop that rests very close
  never makes a huge entry; the caps below bound the rest.
- **Confidence factor:** the lower the confidence, the smaller the entry. With `e` = confidence − 0.50 it is the smaller
  of `60 × e` and `1 + 10 × e`, never under 0.25 and never over 2:

| Confidence | 0.50 | 0.51 | 0.52 | 0.53 | 0.54 | 0.55 | 0.56 | 0.60 or more |
|---|---|---|---|---|---|---|---|---|
| Factor | 0.25 | 0.6 | 1.2 | 1.3 | 1.4 | 1.5 | 1.6 | 2 |
| Lost at the stop loss with 2% risk per trade | 0.5% | 1.2% | 2.4% | 2.6% | 2.8% | 3% | 3.2% | 4% |

Why this shape: what a call earns on average grows with its confidence and is about nothing at 0.50 (see
[Questions](faq.md)). An agent that opens every call takes the unsure ones small, which also leaves room under its
caps for the surer ones. Slow calls are not measured: their factor is 1.
- **At horizon 10, a slow call:** the distance counted is the call's `stop`, how far its trailing stop follows the
  price (15%). The position rests under no stop loss of its own; it loses about your risk per trade if the call ends
  15% from your entry. See [Limits: Horizon](limits.md#horizon).

| Setting | Flag | Range | Default |
|---|---|---|---|
| Risk per trade | `--risk-per-trade` | 0.1 to 10 (percent of your balance) | 2 |
| Adds per call | `--max-adds` | 0 to 10, whole numbers | 3 |
| Add at a loss | `--add-at-loss` | on or off | on |
| Adds in profit | `--add-from-bps` | 0 to 1,000 bps from its own average entry | 1,000 (never in profit) |
| Adds by confidence | `--add-by-confidence` | on or off | off |
| Moving stop | `--trail` | on or off | on |

## Worked examples on a $1,000 balance

Risk per trade 2%, horizon 1 unless said, the standard caps (exposure cap 3 times the balance, no cap per position).

| Call | Entry | If its stop loss fills |
|---|---|---|
| Bitcoin short, confidence 0.52, stop loss 2% away (our calls) | $1,200 of Bitcoin | loses $24, 2.4% of the balance |
| Gold long, confidence 0.52, stop loss 2% away, for an agent that follows commodities | $1,000: it asks $1,200, and all markets outside the six coins together hold at most 1 times the balance | loses $20, 2% |
| Bitcoin short, confidence 0.52, stop loss 1% away | $2,400 | loses $24, 2.4% |
| Bitcoin short, confidence 0.52, stop loss 0.5% away | $3,000: it asks $4,800 and the exposure cap allows 3 times the balance | loses $15, 1.5% |
| Bitcoin short, confidence 0.60 or more, stop loss 2% away | $2,000 | loses $40, 4% |
| Bitcoin short, confidence 0.51, stop loss 2% away | $600 | loses $12, 1.2% |
| Bitcoin short, confidence 0.50, stop loss 2% away (an agent that opens every call) | $250 | loses $5, 0.5% |
| A slow Bitcoin short at horizon 10, its trailing stop 15% | $133.33, under no stop loss of its own | loses $20, 2%, if the call ends 15% from your entry |
| Bitcoin and Ether held at $1,000 each; a LIT long, confidence 0.52, stop loss 1.6% away, asks $1,500 | $1,000, the room left under the exposure cap of $3,000; what is held is not cut | loses $16, 1.6% |
| Then a Solana call asks $1,200 | nothing: no room is left, under half of what it would get with nothing held, and it is not opened later | |
| A Bitcoin and an Ether call, confidence 0.52, stop loss 1% away, arrive in the same step with nothing held | $2,400 each asks $4,800; they share the $3,000 in proportion: $1,500 each | each loses $15, five eighths of what it would uncut |

At 1% risk per trade every entry asks half these sizes; at 10%, five times, and the caps then decide most of them.

These figures leave out costs: Lighter takes no trading fee from a Standard account, Hyperliquid takes one that depends on
the market (see [Each market on each exchange](#each-market-on-each-exchange)). On Hyperliquid a $1,200 entry on one of the
six coins costs about $1.08 to open and close.

With our calls' stop loss 2% away, an entry at the standard 2% and a confidence of 0.52 is 1.2 times your balance (1.4 times
at 0.54), so the standard exposure cap of 3 holds about two entries: when more markets have a call, or a call is made again,
those that find less than half of their room are not taken. Following more markets does not change that: it gives your agent
more calls to take, under the same cap. Raising `max_x` makes room for them and lets everything lose more at once.

## Adds

When our algorithm makes a call again while your agent holds it (its repeats go from 1 to 2, and so on), your agent
may add one entry, sized the same way at that moment, up to your adds per call. Your add rule decides when:

- **at a loss** (`--add-at-loss on`, the standard): the position is below its own average entry, or
- **from your profit level** (`--add-from-bps`): the position is at least this many bps in profit from its own average
  entry. The standard, 1,000, never adds in profit: a replay of 50,198 calls over 2023 to 2026 found adds in profit cost
  money, and adds at a loss about broke even (13 December 2026; before agent 0.15.0 the standard was 50).

In between nothing is added.

Or let the repeat's own confidence decide (`--add-by-confidence on`, off in the standard; our own account runs it since
1 January 2027). It takes the place of both rules above:

- the repeat itself was measured at **0.50 or more** (the signal gives it as `repeat_confidence`), and
- your position is at a loss, or less than 100 bps in profit, from its own average entry;
- the add is sized by the **repeat's** confidence, not the call's: a quarter of your risk per trade at 0.50, 1.2 times at
  0.52;
- after an add in profit the stop loss rests at the call's distance from the new average entry, not at that entry.

[Repeats and adding](../account/short-term/adding.md#what-the-tests-found) has what the test on history found. With the
standard 3 adds, a call can hold four entries where your caps have the room. With 0 the agent never adds. Adds happen at horizon 1 only: a position
on a slow call is never added to. An add takes only the room left under your caps beside what you hold; if less than
half of it fits, it is not made and not counted among your adds per call. An agent that first sees a call made
several times opens one entry, not one for each repeat. After an add at a loss the take profit and stop loss move out
with the new average entry; after an add in profit with `--add-from-bps` under 1,000 the stop loss is at
least the new average entry (see
[How following works](following.md#5-take-profit-stop-loss-and-your-horizon)).

## Sizes are fixed when an entry is taken

A position is the sum of its entries, each sized when it was taken. The price moving does not resize it, and neither
does your balance moving. Lowering your risk per trade applies to the next entry; lowering a cap (below) applies at
once.

## Then your caps

Your caps bound what the agent opens and adds, never what it holds. A new entry (a call opened, or an add) takes the
room left beside what you hold:

1. on its market, under your cap per position, if you set one, counting what you already hold there;
2. on its market, under the highest leverage the exchange allows there times your counted balance;
3. under your exposure cap (`max_x` times your balance), counting everything you hold;
4. under the margin of all positions together, at most **90% of your counted balance**;
5. for a market outside the six coins, under 1 times your counted balance for all such markets together (see
   [Limits: Other markets, by type](limits.md#other-markets-by-type)).

If that room is less than half of what your caps would allow the entry with nothing held, it is not taken at all: a
sliver of a position is not worth its fills. A cap per position alone never stops an entry: with nothing else in the
way, an entry of $1,000 under a cap of $300 opens at $300. A short-term call passed over for room is not opened later,
even if room frees up; a slow call is opened once the room is there. Calls arriving in the same step share the room in
proportion. What you hold is never cut to make room, and never grows when room frees up. Only when you lower a cap is what
you hold cut to it, every position in proportion. When a cap cuts an entry or a position, its take profit and stop loss are
sized to what is held. Why: see [How following works](following.md#4-size-each-entry). More in
[Limits and safety switches](limits.md).

### Each market on each exchange

What the exchanges' market lists gave on 2 January 2027. With test or real money the agent reads the highest leverage from
your exchange, and for markets outside the six coins the fee too, so it follows their changes.

| Market | Lighter, highest leverage | Hyperliquid, highest leverage | Hyperliquid, trading fee per order |
|---|---|---|---|
| Bitcoin | 50 times | 40 times | 0.045% of its value |
| Ether | 50 times | 25 times | 0.045% |
| HYPE | 20 times | 10 times | 0.045% |
| LIT | 5 times | 5 times | 0.045% |
| Solana | 25 times | 20 times | 0.045% |
| Zcash | 20 times | 10 times | 0.045% |
| Gold | 25 times | 25 times | 0.09% |
| Silver | 25 times | 25 times | 0.009% |
| WTI oil | 20 times | 20 times | 0.009% |
| Nasdaq 100 | 30 times | 30 times | 0.009% |

- **The margin** a position takes is its value divided by the market's highest leverage: on Lighter $20 for $1,000 of
  Bitcoin, $40 for $1,000 of gold, $200 for $1,000 of LIT.
- **The fee** is taken on every order, so opening and closing costs twice as much: 0.09% on the six coins, 0.18% on gold,
  0.018% on the three others. These are Hyperliquid's base rates. Lighter takes none from a Standard account. Your agent
  says so in one line for every market outside the six coins that costs more than 0.1% there and back.
- **The simulation** takes the chosen exchange's fee and leverage too: for the six coins those in the table, for other
  markets those in the exchange's public list.

### Leverage and margin on Lighter

Before its first order that opens or adds on a market, the agent sets that market on your Lighter account to its
highest leverage, in cross margin, once. A market nobody set runs at Lighter's default, which can be lower (on 2 January
2027 Bitcoin, Ether and the Nasdaq 100 20 times, HYPE, Solana, Zcash, gold and silver 15 times), so a position the caps
allow would need more margin than the agent counted. In cross margin every position draws on the same balance: the margin of
all of them together must fit in it, or Lighter refuses the next order. The agent reads the leverage from Lighter's market
list every 30 seconds and sets the market again when the market list or the account shows something else. Change it in
Lighter's app and the agent sets it back before its next order that opens there.

The 90% leaves room for the price to move between sizing and the fill, and for a small loss without nearing Lighter's
maintenance margin, below which it starts closing positions.

### Leverage and margin on Hyperliquid

Here too the agent sets a market to its highest leverage, in cross margin, before it opens there, and keeps the margin of
all positions within 90% of your counted balance. It cannot switch a market to cross margin while an isolated position is
open on it. See [Hyperliquid account and API wallet](../hyperliquid-setup.md).

### When the margin cap binds

At the standard exposure cap of 3 the margin cap never binds: even $3,000 all on LIT holds $600 of margin on $1,000. It
matters above an exposure cap of 4.5. Example on $1,000 with an exposure cap of 25: LIT long $4,000 ($800 of margin) and
Bitcoin short $10,000 ($200), arriving in the same step with nothing held, ask $1,000 of margin, over $900, so both
are scaled by 0.9: LIT $3,600 and Bitcoin $9,000, $900 of margin. `fuze status` then says "Scaled down so the margin Lighter
holds for all positions together stays within 90% of your balance".

## Small sizes

A change smaller than **$10 or 2% of your balance** (whichever is larger) is skipped, unless it closes the position. An
entry at the standard 2% and horizon 1 is about half of your balance or more ($600 on $1,000 at confidence 0.51 with the
stop loss 2% away; $250 at 0.50, for an agent that opens every call), far above that step. At 0.1% on a balance of a few hundred dollars an entry
can fall under it and is then not taken; the exchange's own smallest order also applies (on Hyperliquid the smallest
position the agent opens is $15). At horizon 10 an entry at the
standard 2% is about an eighth of your balance (2% over the slow call's 15%), so on a balance under $75 it is under the
$10 step and nothing is opened. `fuze status` shows, per market,
what the agent aims for and what you hold, and says when a difference is under the step. `fuze limits` warns when the
sizing you choose would open nothing on the calls in the signal now.

## Changing it

```sh
fuze limits                          # shows your sizing and the worked example at your current balance
fuze limits --risk-per-trade 0.5     # lowering: applies to the next entry
fuze limits --risk-per-trade 3       # raising: asks you to type RAISE
fuze limits --max-adds 0             # never add to a call
fuze limits --add-at-loss off        # with the standard: never add (neither at a loss nor in profit)
fuze limits --add-from-bps 80        # also add in profit, from +80 bps: a raise, asks you to type RAISE
fuze limits --add-from-bps 1000      # never add in profit (the standard; for an agent set up before 0.15.0)
```

## Settings from an earlier agent

A `config.json` written by agent 0.10.x or earlier sized by a share of the balance (`percent`) or a fixed amount, and
had a risk allowed. It loads unchanged and is read this way: a share of the balance becomes a risk per trade of a tenth
of it (10% becomes 1%, 100% becomes 10%, kept between 0.1 and 10), since our entries risked about a tenth of the share
that followed them at our stop; a fixed amount becomes 1%. An update never raises your risk: the standard
became 2% in 0.22.0 for new setups, and a saved file keeps its own, or 1% if it names none. The risk allowed is dropped: the agent now works
out each entry's risk itself. A file from agent 0.13.x or earlier has no add rule or moving stop: they take the
standard values (add only at a loss, moving stop on). A horizon of 2 to 9, saved by an agent before
0.16.0, is read as 10: the agent then follows our slow calls (see [Limits: Horizon](limits.md#horizon)). `fuze limits`
shows the result; check it once after updating.
