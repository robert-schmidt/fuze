# Limits and safety switches

This page lists every limit the agent enforces, what it does, and the two emergency switches. Lowering a limit is free:
a running agent applies a lowered cap to what you hold within seconds, and a lowered risk per trade or adds per call to
its next entry (a position an agent before 0.16.0 opened at a horizon above 1 stays as it was opened). Raising one is
confirmed with `RAISE`:
typed at a terminal, or `--confirm RAISE` when you ask your AI tool to do it.

## Your limits

| Setting | Flag | Range | Default | What it does |
|---|---|---|---|---|
| Risk per trade | `--risk-per-trade` | 0.1 to 10 (percent) | 2 | What one entry loses if its stop loss fills, times a factor by the call's confidence: 0.25 at 0.50, 1.2 at 0.52, 2 at 0.60 or more (see [Sizing](sizing.md)) |
| Adds per call | `--max-adds` | 0 to 10, whole numbers | 3 | When our algorithm makes a call again, the agent may add one entry, up to this many (horizon 1 only); 0 never adds |
| Add at a loss | `--add-at-loss` | on or off | on | An add may go into a position below its own average entry |
| Adds in profit | `--add-from-bps` | 0 to 1,000 (bps) | 1,000 (never in profit) | An add goes into a position in profit only once it is this far from its own average entry; nothing is added in between (see [Sizing: Adds](sizing.md#adds)) |
| Adds by confidence | `--add-by-confidence` | on or off | off | In place of the two above: an add goes in when the repeat itself was measured at 0.50 or more, at a loss or less than 100 bps in profit, sized by the repeat's own confidence. Our account's rule. Turning it on or off asks for `RAISE` |
| Moving stop | `--trail` | on or off | on | Once 50 bps in profit from its own average entry the stop loss keeps 25 bps, at 80 keeps 50, then 30 more every 30 bps; never back (horizon 1 only). Not on a call opened in a busy, fast market (its activity and speed both 50 or more) |
| Horizon | `--horizon` | 1 or 10 | 1 | Scalper or slow: 1 follows our short-term calls, 10 our slow calls (below) |
| Cap per position | `--max-position-usd` | off, or 10 to 1,000,000 | off | No position larger than this, in dollars |
| Exposure cap | `--max-x` | 0.1 to 25 | 3 | Everything together at most this many times your real balance |
| Balance ceiling | `--max-balance-usd` | off, or 10 and up | off | The agent counts no more than this as your balance, whatever the account holds (below) |
| Daily loss stop | `--daily-loss` | 1 to 50 (percent) | 10 | If the balance falls this much in a UTC day, everything closes until the next UTC day |
| Close after no signal | `--stale-flat-min` | off, or minutes | off | Close everything after this long without a live signal (`fuze limits` only) |
| Activity allowed | `--activity-min`, `--activity-max` | 0 to 100, whole numbers, lowest not above highest | 0 and 100 | The agent opens a call only when the activity its market had when the call opened is in this range (below) |
| Lowest confidence | `--confidence-min` | 0.50 to 1, at most two decimals | 0.51 (0.50 on an agent set up before 0.24.0, 0.52 on one set up before 0.28.0) | The agent opens a short-term call only when its confidence is this or more (below) |
| Short-term wait | `--scalp-wait` | 0 to 10 (percent) | 0 | A call is opened only once the price has moved this far against it from the call's price (below) |
| Markets | `--markets` | among BTC, ETH, HYPE, LIT, SOL, ZEC, or `all` for the six, and the types of other markets: commodity, index, stock, fx, crypto | all six coins | What the agent follows; anything else is closed and never opened (below) |

The caps bound what the agent opens and adds, never what it holds: a new call or an add takes the room left beside what
you hold, and is not taken at all when that room is less than half of what the caps would allow it with nothing held (see
[Sizing: Then your caps](sizing.md#then-your-caps)). Only when you lower a cap is what you hold cut to it, every position
in proportion. When a cap cuts an entry or a position, its take profit and stop loss are sized to what is held. The
signal can never loosen any of these: it carries no size at all, only our algorithm's calls. The standard values are
the rules our own account runs (FUZE standard in the Fellowship).

More limits come from the exchange you chose and are not settings:

- **Each market's highest leverage.** No position is larger than the highest leverage the exchange allows on its market
  times your counted balance: on 2 January 2027 from 5 times on LIT to 50 times on Bitcoin. With test or real money the
  agent reads it from the exchange's market list, so it follows the exchange's changes. The figure for every market on both
  exchanges is on [Sizing](sizing.md#each-market-on-each-exchange). When this cuts an entry, `fuze status` says, for example,
  "Cut LIT to 5 times your balance, the highest leverage Lighter allows on it."
- **The margin of everything together.** A position's margin is its value divided by its market's highest leverage
  ($1,000 of LIT holds $200, $1,000 of Bitcoin $20). All of them together are kept within 90% of your counted balance:
  a new entry takes only the margin left, and `fuze status` says "Scaled down so the margin Lighter holds for all
  positions together stays within 90% of your balance" (or Hyperliquid). At an exposure cap of 4.5 or less it never
  binds.

One more is fixed in the agent: **all markets outside the six coins together** are held at no more than 1 times your
counted balance, inside your exposure cap (see [Other markets, by type](#other-markets-by-type)).

The agent sets each market on your account to its highest leverage, in cross margin, before its first order that opens or
adds there. If the exchange refuses that, nothing is opened on that market, the others carry on, and `fuze status` says
why; see [Sizing: Leverage and margin on Lighter](sizing.md#leverage-and-margin-on-lighter) and
[on Hyperliquid](sizing.md#leverage-and-margin-on-hyperliquid).

## Markets

This is the place to choose what your agent follows. `fuze init` asks for it, and you change it here at any time:

```sh
fuze limits --markets all                       # the six coins: the standard for a new agent
fuze limits --markets BTC,ETH                   # only these two
fuze limits --markets all,commodity,index       # the six coins, and gold, silver, oil and the Nasdaq 100
fuze limits --markets commodity                 # only gold, silver and oil
```

- **The six coins by name:** BTC, ETH, HYPE, LIT, SOL (Solana) and ZEC (Zcash), or `all` for the six.
- **Every other market by its type:** `commodity` (today gold, silver and WTI oil), `index` (today the Nasdaq 100), `stock`,
  `fx` (currencies) and `crypto` (other coins). A type includes every market of it the signal carries later. Read
  [Other markets, by type](#other-markets-by-type) before you add one.

Commas or spaces, in any case. `--coins` is the earlier name of `--markets` and still works; the settings file keeps the name
`coins`, and the MCP tools take either.

What you leave out is wanted at 0: the agent never opens it, and closes what it holds of it. `fuze status` says "HYPE is not
among your markets: what you hold of it is closed." Leaving something out needs no confirmation; adding a coin or a type
asks you to type `RAISE`.

Which markets the signal carries, and since when: [The markets it carries](../signal/README.md#the-markets-it-carries). When
the exchange you trade on has no market for one of the six coins (Lighter testnet lists no HYPE, LIT or ZEC market; on
Hyperliquid's testnet HYPE takes isolated margin only and ZEC is delisted), the agent says, for example, "The exchange lists
no LIT market here: LIT is not traded." and follows the others. Gold, silver, oil and the Nasdaq 100 trade in simulation and
on mainnet only.

**An update never adds a market to your settings.** A file that lists BTC, ETH, HYPE, LIT and SOL follows those five after
an update, and `fuze limits --markets all` adds Zcash. A file with no `coins` at all (written before 0.6.0) keeps BTC, ETH,
HYPE and LIT. One that lists Monero (XMR), which FUZE no longer calls since 6 December 2026, is read with Solana in its
place; that is not a raise. If your Lighter API key is restricted to some markets, allow the new ones first (Zcash is market
90), or their orders are refused and the other markets carry on.

### Other markets, by type

Gold, silver, oil and the Nasdaq 100 follow the same rules as the coins: the same calls, the same 2% take profit and stop
loss, sized from the same risk per trade. Read this before you add a type.

> **A type includes what comes later.** Following `commodity` means every commodity our signal carries, also one it starts
> to carry months from now, without asking you again. If you want to decide on each market, leave the type out.

> **Use an account of its own.** What you hold yourself in such a market on this account is taken for the agent's and is
> closed, also in a market added later.

- **The price can jump past your stop loss.** These markets trade around the clock on Lighter and Hyperliquid. The gold, oil
  or stock exchange behind them closes at night and on weekends, and when it reopens the price can jump. That is why **all of
  them together are held at no more than 1 times your balance**, inside your exposure cap. One whose call ended counts until
  it is closed: if it cannot be closed yet, a new call that has no room beside it waits, and the agent says so.
- **WTI oil changes its futures contract every month.** The exchanges move the price over to the next contract in about five
  days.
- **No slow calls.** Our slow calls are on the six coins only: at [horizon](#horizon) 10 nothing is opened on other markets.
- **Your own exchange decides whether a market is opened.** The agent opens and adds nothing unless the exchange lists it
  open for trading in cross margin, at least $1,000,000 was traded there in 24 hours and as much is open, a market order
  costs at most 0.1% of its value, its price is within 1% of the signal's, and the best bid and offer are at most 0.2%
  apart. `fuze status` says which of these it was. What you hold is never closed because of them.
- **The trading fee differs per market.** Lighter takes none from a Standard account. On Hyperliquid gold costs 0.18% of the
  position's value to open and close, silver, oil and the Nasdaq 100 0.018%. The agent says so in one line when it is more
  than 0.1%, for example "Opening and closing Gold (XAU) costs 0.18% of the position's value on Hyperliquid." See
  [Sizing](sizing.md#each-market-on-each-exchange).
- **On Hyperliquid they are on a builder exchange** inside it, `xyz`, which needs your account in Unified mode:
  see [Hyperliquid account and API wallet](../hyperliquid-setup.md#other-markets-and-the-builder-exchange-xyz). On Lighter,
  an API key restricted to markets has to allow the new ones too: see
  [Lighter account and API key](../lighter-setup.md#other-markets).
- **A fault never stops the six coins.** When a market cannot be traded, its exchange does not answer, or an order there
  does not fill, that market waits and the six coins trade on. What you hold of it stays under its take profit and stop loss;
  when an order that closes it does not go through, they are placed again until the next try, which comes after 60 seconds, and
  after several in a row later each time, up to 15 minutes, unless a new call waits for that close.
- **A price far past the stop loss closes it.** When a market opens again so far away that its stop loss cannot fill, the
  agent closes what you hold of it at the market price, also while it is on hold.
- **We can put one on hold.** The agent then keeps what it holds of it and opens and adds nothing: "Gold: our signal has it
  on hold; what you hold of it is kept as it is."

## Horizon

`horizon` says whether your agent is a scalper or slow: which of our calls it follows. It is 1 or 10, asked
at `fuze init` and changed with `fuze limits --horizon 10` or `fuze limits --horizon 1`. A value from 2 to 9, typed or
saved by an agent before 0.16.0, counts as 10.

- **1, the scalper (standard):** the agent follows our short-term calls. Each call is held under its take profit and
  stop loss at the call's distances from your own average entry, moved by your add rule and the moving stop: the agent
  adds by your add rule when the call is made again (up to your adds per call), turns when the call turns, and closes
  when it ends.
- **10, slow:** the agent follows our slow calls instead, which are on the six coins only: the side our slow trend rule
  holds on a coin, for days to weeks (see [The slow trend and our slow calls](../account/trend.md)). On gold, silver, oil and
  the Nasdaq 100 nothing is opened. When a slow call is live on one of your coins and the agent holds nothing there, it
  opens one entry at the market price, sized from your risk per trade on the call's
  15% trailing stop: with $1,000 and the standard 2%, $133.33 per coin, which loses $20 if the call ends 15% from your
  entry. The position rests under no take profit or stop loss of its own; the emergency stop, 20% from the price,
  rests on the exchange for it. The agent closes it when the call ends and turns it when a slow call on the other side
  replaces it. It never adds and has no moving stop; your activity allowed, lowest confidence and short-term wait do not apply.

Changing the horizon closes, at the signal's next revision, what the agent opened on the other kind of call. A position an
agent before 0.16.0 opened at a horizon above 1 keeps the take profit and stop loss it rests under until one of them
fills. Raising the horizon asks you to type `RAISE`; lowering it does not. How it works step by step:
[How following works](following.md#5-take-profit-stop-loss-and-your-horizon).

Before 0.16.0 the horizon went from 1 to 10, and above 1 the agent opened our short-term call at a smaller size under
a take profit and stop loss up to ten times as far. Replayed on four years of our calls (50,198 calls, 2023 to
13 December 2026), that lost at every horizon tried: summed over the four years, about 625 percentage points of the
balance at horizon 5, 317 at 7 and 190 at 10. A short-term call says nothing about the next days; what does carry over
days is the trend itself, so the slow setting now follows the trend's own calls.

On the same four years of hourly prices, the slow rule, held at three quarters of the balance per coin on our five
coins with a 15% trailing stop and 1 bp a fill, made about 134 percentage points of the balance a year before funding;
2025 was about flat, almost all of it came from longs, a third of its positions won, and the worst month lost about 47
points. That is a test on the history the rule's settings were chosen on, so the future will be worse than that, and
at the standard 2% an agent holds under a fifth of that size. A slow position is held for days to weeks, so funding
is a cost; while the agent is off, only the emergency stop limits it. Our own account stays at horizon 1. Nothing here is a
promise of profit.

## Activity allowed

The signal can carry an activity score for each market, from 0 to 100: how busy it is now, compared with its own last six
days. 0 means its last hour was quieter than every one of those hours, 100 busier than every one. A call carries the
activity its market had when we opened it, fixed for that call. How it is worked out:
[What the activity score means](../PROTOCOL.md#what-the-activity-score-means).

The activity allowed is two settings: `activity_min` (standard 0) and `activity_max` (standard 100), whole numbers from
0 to 100, the lowest not above the highest. It says **when the agent opens calls**: our short-term calls, at horizon
1. A slow call carries no activity and is opened at any.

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

`fuze status` and the local page also show your range and each market's activity as the signal carries it.

Narrowing the range (raising `activity_min` or lowering `activity_max`) applies at once. Widening it (lowering
`activity_min` or raising `activity_max`) lets the agent open more, so it counts as raising risk: it asks you to type
`RAISE`.

**The activity score says how busy a market is. It does not say how likely a trade is to win.** Nothing we measured says that busy or quiet hours trade better. The range is your choice of when the agent
opens. A narrower range opens fewer calls: it skips their losses and their gains alike.

## Lowest confidence

A short-term call's confidence is the chance that it wins, as our model measured it when the call opened (see
[The confidence](../signal/README.md#the-confidence)). A call wins when it ends in its own direction. Our algorithm makes
every call it finds, about fifteen to twenty a day over the six coins and about seven more on gold, silver, oil and the
Nasdaq 100; few are over 0.56 and almost none reach 0.60.

`confidence_min` is the lowest confidence at which your agent opens a call: from 0.50 to 1 with at most two decimals.
The standard for a new agent, 0.51, is about five calls a day on the six coins; 0.50 follows every call. Set it with
`fuze limits --confidence-min 0.54`. An agent set up before version 0.24.0 keeps opening every call unless you chose a
value yourself, and so does our own account. One set up with 0.24.0 to 0.27.0 stays at the standard of then, 0.52; since
1 January 2027 a call at 0.51 is no longer replaced by a surer one, so an agent at 0.52 gets 35% fewer
calls than before in our replay since 2022, and 43% fewer in 2026 alone. To take the standard: `fuze limits --confidence-min 0.51`.

- **A call** under your setting is not opened: "The Bitcoin call opened at confidence 0.52, under your lowest of 0.54:
  not followed." The number is fixed for the call, so this does not change while it is open. A call that carries exactly
  your setting is opened.
- **Nothing is ever closed, cut or dropped because of it**, also when you raise it while your order is still on its way.
  Adds to a call you hold go on by your add rule.
- **Slow calls** are not measured and are always followed.
- **A call that gives way to a surer one.** A call at 0.51 or more ends an open call under 0.51 on its market and opens
  with a new id. If you hold the ended one (your setting is under 0.51), your agent handles it as any new call: see
  [How following works](following.md#3-choose-what-to-do-on-each-market).

A higher setting opens far fewer calls: about two a week at 0.53 in 2026. **It does not mean more wins:** in our test on history
since 2022, on five of our coins, calls at 0.53, 0.54 or 0.55 and more won 52% to 53%, as those at 0.52 and more did, and
over 0.55 there are too few to tell. Each entry is larger too, because size follows confidence: with a risk per trade of
2%, an entry at 0.54 loses 2.8% of the balance at its stop loss. It is an estimate and no promise: over any 100
calls the share won can be anywhere from about 45% to 59%.

Raising the setting applies at once. Lowering it lets the agent open more, so it counts as raising risk: it asks you to
type `RAISE`. If a call that was skipped is still open when you lower it, the agent may open that call then, at the
price of that moment.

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
> See [Lighter account and API key](../lighter-setup.md) or
> [Hyperliquid account and API wallet](../hyperliquid-setup.md).

## Lowering and raising

| Change | How |
|---|---|
| Lower the risk per trade or the adds per call; add later | `fuze limits --risk-per-trade 0.5`, `--max-adds 2`, `--add-at-loss off` or `--add-from-bps 80`, or your AI tool's `lower_limits` tool. Applies to the next entry |
| Turn the moving stop on | `fuze limits --trail on`, or `lower_limits` |
| Lower a cap, add a cap per position | `fuze limits --max-x 2` or `--max-position-usd 500`, or `lower_limits`. The running agent cuts what you hold within seconds, on the same signal revision |
| Remove a coin or a type of market, narrow the activity allowed, raise the lowest confidence | `fuze limits --markets BTC,ETH`, `--activity-min 30` or `--confidence-min 0.54`, or `lower_limits` |
| Lower the horizon | `fuze limits --horizon 1`, no `RAISE`. The next time it acts, the agent closes what it holds on slow calls and follows the short-term calls |
| Raise the risk per trade, adds per call, horizon, `max_x`, daily loss stop or `stale_flat_min`; add at a loss again or from a lower profit; turn the moving stop off; add a coin or a type of market; widen the activity allowed; lower the lowest confidence; raise or remove the cap per position or the balance ceiling | `fuze limits ...` in a terminal, then type `RAISE`; or ask your AI tool, which runs `fuze limits ... --confirm RAISE` |
| Replace the whole config | `fuze init --force`; if it raises anything, you type `RAISE` (or add `--confirm RAISE`) |

A raise you confirmed also applies to the running agent within seconds, without a restart.

Raising refuses when input is not a terminal and `--confirm RAISE` is not given; `--yes` does not count. What this does
and does not protect against is on [Security model](security.md).

## Emergency switches

| Command | What it does | Undo |
|---|---|---|
| `fuze pause` | Holds what you have, places no new orders. On the exchange, each position's take profit and stop loss stay on the exchange | `fuze resume`, at a terminal, typing `RESUME` |
| `fuze flatten` | Closes everything and stays out. On the exchange, cancels the take profit and stop loss and closes every position | `fuze unflatten`, at a terminal, typing `UNFLATTEN` |

Your AI tool can switch both on (`pause`, `flatten`), never off. Undoing one refuses when input is not a terminal, like
raising a limit. They are files in your FUZE folder (`PAUSE`,
`FLATTEN`), so they survive a restart.

## When a size is too small to trade

The agent skips any change smaller than the larger of $10 and 2% of your balance (unless it closes the position). On a
$1,000 balance that is $20. `fuze status`, the MCP `status` tool and the local page show, per market, what the agent aims
for and what you hold, and say when the difference is under that step. `fuze limits` warns when the sizing you choose
can never open anything on the calls in the signal now.

## Order of precedence

On every step the agent checks, in this order: flatten, the daily loss stop, pause, whether the signal is fresh, whether
the signal says flat, and only then follows the calls.

## Suggested starting values

A risk per trade of 2% or lower, `max_x` 3 or lower, a daily loss stop of 10% or lower, a cap per position, and horizon
1 until you have watched the agent trade.

## The short-term wait

`scalp_wait` (standard 0, from 0 to 10 percent) makes the agent wait for a better price before it opens a call. A short
is opened only once the price has bounced up that far from the call's price, a long only once it has dipped that far.
`fuze limits --scalp-wait 0.3` on a Bitcoin short entered at 58,120 waits for 58,294.

- The point is measured from the call's `px` in the signal: the price when the call opened.
- A call that reaches its take profit, or ends, before the price comes back is never opened. A wait
  as far as the call's stop loss or beyond never opens it.
- Once the point is reached the agent follows the call as usual. A call already held is never held back. One on
  [another market](#other-markets-by-type) that your exchange says is not fit to trade at that moment waits for the point again.
- It applies at horizon 1 only: a slow call is opened at once.
- The agent checks the price at each step, every few seconds: a wick between two steps is not seen.

A wait trades less and at a better price, but the calls that come back to your point are more often the ones that go
on to the stop loss, and the ones that run straight to the take profit are missed. Over our own account's 138
short-term trades from 10 to 30 November 2026, no wait from 10% to 75% of the way to the stop loss, or from 0.1% to 0.5% of the price, did better than opening
at once by more than chance. While the agent waits, `fuze status`, the MCP `status` tool and the local page say so.
