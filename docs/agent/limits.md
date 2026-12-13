# Limits and safety switches

This page lists every limit the agent enforces, what it does, and the two emergency switches. Lowering a limit is free:
a running agent applies a lowered cap to what you hold within seconds, and a lowered risk per trade or adds per call to
its next entry (a position held at a horizon above 1 stays as it was opened). Raising one is confirmed with `RAISE`:
typed at a terminal, or `--confirm RAISE` when you ask your AI tool to do it.

## Your limits

| Setting | Flag | Range | Default | What it does |
|---|---|---|---|---|
| Risk per trade | `--risk-per-trade` | 0.1 to 10 (percent) | 1 | What one entry loses if its stop loss fills, at confidence 0.50; twice that at 0.60 or more (see [Sizing](sizing.md)) |
| Adds per call | `--max-adds` | 0 to 10, whole numbers | 3 | When our algorithm makes a call again, the agent may add one entry, up to this many (horizon 1 only); 0 never adds |
| Add at a loss | `--add-at-loss` | on or off | on | An add may go into a position below its own average entry |
| Add from this profit | `--add-from-bps` | 0 to 1,000 (bps) | 1,000 (never in profit) | An add goes into a position in profit only once it is this far from its own average entry; nothing is added in between (see [Sizing: Adds](sizing.md#adds)) |
| Moving stop | `--trail` | on or off | on | Once 50 bps in profit from its own average entry the stop loss keeps 25 bps, at 80 keeps 50, then 30 more every 30 bps; never back (horizon 1 only) |
| Horizon | `--horizon` | 1 to 10, whole numbers | 1 | Scalper or slow: how far each position's take profit and stop loss rest, how big it is, and how long it is held (below) |
| Cap per position | `--max-position-usd` | off, or 10 to 1,000,000 | off | No coin larger than this, in dollars |
| Exposure cap | `--max-x` | 0.1 to 25 | 3 | Everything together at most this many times your real balance |
| Balance ceiling | `--max-balance-usd` | off, or 10 and up | off | The agent counts no more than this as your balance, whatever the account holds (below) |
| Daily loss stop | `--daily-loss` | 1 to 50 (percent) | 10 | If the balance falls this much in a UTC day, everything closes until the next UTC day |
| Close after no signal | `--stale-flat-min` | off, or minutes | off | Close everything after this long without a live signal (`fuze limits` only) |
| Activity allowed | `--activity-min`, `--activity-max` | 0 to 100, whole numbers, lowest not above highest | 0 and 100 | The agent opens a call only when the activity its coin had when the call opened is in this range (below) |
| Short-term wait | `--scalp-wait` | 0 to 10 (percent) | 0 | A call is opened only once the price has moved this far against it from the call's price (below) |
| Coins | `--coins` | among BTC, ETH, HYPE, LIT, SOL, or `all` | all five | The coins the agent follows; any other is closed and never opened (below) |

When a cap cuts a coin's position, its take profit and stop loss are sized to what is held. The signal can never loosen
any of these: it carries no size at all, only our algorithm's calls. The standard values are the rules our own account,
the public example, runs.

More limits come from Lighter and are not settings:

- **Each coin's highest leverage.** No coin is held at more than the highest leverage Lighter allows on its market
  times your counted balance. On 6 December 2026 Lighter's market list gave Bitcoin 50, Ether 50, HYPE 20, LIT 5 and
  Solana (SOL) 25; on Lighter the agent reads them from that list, so they follow Lighter's changes. When this cuts a
  coin, `fuze status` says "Cut LIT to 5 times your balance, the highest leverage Lighter allows on it."
- **The margin of everything together.** A position's margin is its value divided by its coin's highest leverage
  ($1,000 of LIT holds $200, $1,000 of Bitcoin $20). All of them together are kept within 90% of your counted balance;
  over it, every coin is scaled down by the same factor, and `fuze status` says "Scaled down so the margin Lighter
  holds for all positions together stays within 90% of your balance". At an exposure cap of 4.5 or less it never binds.

For this the agent sets each market on your Lighter account to its highest leverage, in cross margin, before its first
order that opens or adds there (a market nobody set runs at Lighter's lower default: Bitcoin and Ether 20 times, HYPE
15). If Lighter refuses that, nothing is opened on that coin, the other coins carry on, and `fuze status` says why;
see [Sizing: Leverage and margin on Lighter](sizing.md#leverage-and-margin-on-lighter).

## Horizon

`horizon`, from 1 to 10, says whether your agent is a scalper or slow. It is asked at `fuze init` and changed with
`fuze limits --horizon 5`.

- **1, the scalper (standard):** each call is held under its take profit and stop loss at the call's distances from
  your own average entry, moved by your add rule and the moving stop: the agent adds by your add rule when the call is
  made again (up to your adds per call), turns when the call turns, and closes when it ends.
- **2 to 10, slower:** a call opens at a smaller size, with its own take profit and stop loss m = 10^((h-1)/9) times
  as far from the call's price as the call's, and is held until one of them fills, whatever the call does: it does not
  add, and an opposite call does not turn it. Our next call on that coin is not followed while it is open.

| Horizon | Take profit and stop loss, times the call's | Size | Loss at a full stop loss, times horizon 1 |
|---|---|---|---|
| 1 (scalper) | 1 | 100% | 1 |
| 2 | 1.29 | 93% | 1.2 |
| 3 | 1.67 | 86% | 1.43 |
| 5 | 2.78 | 74% | 2.05 |
| 7 | 4.64 | 63% | 2.93 |
| 10 (slow) | 10 | 50% | 5.01 |

With the call's stop loss 1% from its price and its take profit 1.5%, horizon 10 opens at half the size with a stop loss 10%
away and a take profit 15% away. The size shrinks less than the stop widens, so a full stop loss costs more at a higher
horizon: at risk per trade 1%, an entry at confidence 0.50 loses 1% of the balance at its stop at horizon 1 and 5% at
horizon 10. Raising the horizon therefore asks you to type `RAISE`; lowering it does not. A new horizon applies to the
next calls: a position keeps the horizon it opened at. How it works step by step:
[How following works](following.md#5-take-profit-stop-loss-and-your-horizon).

Nothing we measured says a wider or a narrower horizon does better. On 2023-2026 history of our algorithm's trades,
every horizon came out about the same as horizon 1 on Bitcoin and Ether, a small loss after costs; on HYPE, LIT and
Monero a higher horizon lost less, mostly by trading far less, and none made money beyond chance. At horizon 10 a
Bitcoin position was held a median of 16 days (one in ten over 56), so funding becomes a cost.

## Activity allowed

The signal carries an activity score for each coin, from 0 to 100: how busy that coin's market is now, compared with
its own last six days. It is the share, in percent, of the coin's closed hours in about the last six days that traded
fewer dollars than its last hour. 0 means the last hour was quieter than every one of those hours, 100 busier than
every one. Each coin is ranked against its own hours only, so a quiet coin and a busy coin both use the whole range.
Each call also carries the activity its coin had when we opened it, fixed for that call.

The activity allowed is two settings: `activity_min` (standard 0) and `activity_max` (standard 100), whole numbers from
0 to 100, the lowest not above the highest. It says **when the agent opens calls**.

| Activity allowed | What the agent does |
|---|---|
| From 0 to 100 (standard) | Opens at any activity, known or not, like our own account. Nothing changes for you |
| From 30 to 100 | Stays out of quiet hours: `fuze limits --activity-min 30` |
| From 0 to 40 | Opens only in quiet hours: `fuze limits --activity-max 40` |

With a range narrower than 0 to 100:

- **A call** is followed whole when the activity it opened at is inside your range, and skipped whole otherwise. This
  is decided once: it never flips while the call is open. A call whose activity the signal does not carry is skipped.
- **Nothing is ever closed because of activity.** It decides only whether a call is opened.

Each skip is said in plain words, in `fuze status`, the MCP `status` tool and the local page, for example:

- "The Bitcoin call opened at activity 12, under your lowest of 30: not followed."
- "The Bitcoin call opened at activity 91, above your highest of 60: not followed."
- "The Bitcoin call opened at activity not known, and you allow only 30 to 100: not followed."

`fuze status` and the local page also show your range and each coin's activity as the signal carries it.

Narrowing the range (raising `activity_min` or lowering `activity_max`) applies at once. Widening it (lowering
`activity_min` or raising `activity_max`) lets the agent open more, so it counts as raising risk: it asks you to type
`RAISE`.

**The activity score says how busy a market is. It does not say how likely a trade is to win; nothing we measured
does.** Nothing we measured says that busy or quiet hours trade better. The range is your choice of when the agent
opens. A narrower range opens fewer calls: it skips their losses and their gains alike.

## Coins

`coins` lists the coins the agent follows, among BTC, ETH, HYPE, LIT and SOL (Solana); the standard is all five. Give them with commas
or spaces, in any case: `fuze limits --coins BTC,ETH`, or `--coins all`. A coin left out is wanted at 0: the agent never
opens it, and closes what it holds of it. `fuze status` says "HYPE is not among your coins: what you hold of it is
closed."

Removing a coin lowers risk and needs no confirmation; adding one back asks you to type `RAISE`. When the exchange you
trade on lists no market for a coin (Lighter testnet lists no HYPE or LIT market), the agent says "The exchange
lists no LIT market here: LIT is not traded." and follows the others.

A settings file that already lists its coins keeps them: an agent set up with 0.6.x to follow BTC, ETH, HYPE and LIT
still follows those four, and adding Solana is `fuze limits --coins all` (it asks you to type `RAISE`). A settings file
with no `coins` at all (written before 0.6.0) keeps the four 0.6.x followed for it: BTC, ETH, HYPE and LIT. Only a new
setup follows all five. A settings file that lists Monero (XMR), which FUZE no longer calls since 6 December 2026, is
read with Solana (SOL) in its place (0.13.0); that is not a raise.

## The balance ceiling

An account can hold more than you want to trade. With a balance ceiling the agent counts no more than that amount as
your balance: each entry's size, the exposure cap and the daily loss stop are all worked out on it. An account that
holds $50,000 with a ceiling of $1,000 gets the positions of a $1,000 account, and the daily loss stop fires after 10%
of $1,000. When the balance is under the ceiling, the real balance counts. Money you add later never makes a position
bigger.

`fuze go-live` and `fuze mode mainnet` ask for it before real money: an amount, or `all` for no ceiling. Set or change
it any time with `fuze limits --max-balance-usd 1000`; raising or removing it asks you to type `RAISE`.

> **Warning:** the ceiling limits the size of the positions, not what the exchange can take. Everything on the account
> stands behind its positions, and a fast move with nothing running can cost more than the ceiling. The hard limit is
> an account of its own that holds only the money you want to trade: a wallet used for nothing else, or a sub-account.
> See [Lighter account and API key](../lighter-setup.md).

## Lowering and raising

| Change | How |
|---|---|
| Lower the risk per trade or the adds per call; add later | `fuze limits --risk-per-trade 0.5`, `--max-adds 2`, `--add-at-loss off` or `--add-from-bps 80`, or your AI tool's `lower_limits` tool. Applies to the next entry |
| Turn the moving stop on | `fuze limits --trail on`, or `lower_limits` |
| Lower a cap, add a cap per position | `fuze limits --max-x 2` or `--max-position-usd 500`, or `lower_limits`. The running agent cuts what you hold within seconds, on the same signal revision |
| Remove a coin, narrow the activity allowed | `fuze limits --coins BTC,ETH` or `--activity-min 30`, or `lower_limits` |
| Lower the horizon | `fuze limits --horizon 1`, no `RAISE`. It applies to the next calls |
| Raise the risk per trade, adds per call, horizon, `max_x`, daily loss stop or `stale_flat_min`; add at a loss again or from a lower profit; turn the moving stop off; add a coin; widen the activity allowed; raise or remove the cap per position or the balance ceiling | `fuze limits ...` in a terminal, then type `RAISE`; or ask your AI tool, which runs `fuze limits ... --confirm RAISE` |
| Replace the whole config | `fuze init --force`; if it raises anything, you type `RAISE` (or add `--confirm RAISE`) |

A raise you confirmed also applies to the running agent within seconds, without a restart.

Raising refuses when input is not a terminal and `--confirm RAISE` is not given; `--yes` does not count. What this does
and does not protect against is on [Security model](security.md).

## Emergency switches

| Command | What it does | Undo |
|---|---|---|
| `fuze pause` | Holds what you have, places no new orders. On Lighter, each position's take profit and stop loss stay on the exchange | `fuze resume`, at a terminal, typing `RESUME` |
| `fuze flatten` | Closes everything and stays out. On Lighter, cancels the take profit and stop loss and closes every position | `fuze unflatten`, at a terminal, typing `UNFLATTEN` |

Your AI tool can switch both on (`pause`, `flatten`), never off. Undoing one refuses when input is not a terminal, like
raising a limit. They are files in your FUZE folder (`PAUSE`,
`FLATTEN`), so they survive a restart.

## When a size is too small to trade

The agent skips any change smaller than the larger of $10 and 2% of your balance (unless it closes the coin). On a
$1,000 balance that is $20. `fuze status`, the MCP `status` tool and the local page show, per coin, what the agent aims
for and what you hold, and say when the difference is under that step. `fuze limits` warns when the sizing you choose
can never open anything on the calls in the signal now.

## Order of precedence

On every step the agent checks, in this order: flatten, the daily loss stop, pause, whether the signal is fresh, whether
the signal says flat, and only then follows the calls.

## Suggested starting values

A risk per trade of 1% or lower, `max_x` 3 or lower, a daily loss stop of 10% or lower, a cap per position, and horizon
1 until you have watched the agent trade.

## The short-term wait

`scalp_wait` (standard 0, from 0 to 10 percent) makes the agent wait for a better price before it opens a call. A short
is opened only once the price has bounced up that far from the call's price, a long only once it has dipped that far.
`fuze limits --scalp-wait 0.3` on a Bitcoin short entered at 58,120 waits for 58,294.

- The point is measured from the call's `px` in the signal: the price when the call opened.
- A call that reaches its take profit, or ends, before the price comes back is never opened. A wait
  as far as the call's stop loss or beyond never opens it.
- Once the point is reached the agent follows the call as usual, at your horizon. A call already held is never held
  back.
- The agent checks the price at each step, every few seconds: a wick between two steps is not seen.

A wait trades less and at a better price, but the calls that come back to your point are more often the ones that go
on to the stop loss, and the ones that run straight to the take profit are missed. Over our own account's 138
short-term trades from 10 to 30 November 2026, no wait from 10% to 75% of the way to the stop loss, or from 0.1% to 0.5% of the price, did better than opening
at once by more than chance. While the agent waits, `fuze status`, the MCP `status` tool and the local page say so.
