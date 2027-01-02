# How following works

This page explains what the agent does from the moment a message arrives to the moment your position changes, and when
it deliberately does nothing.

The signal carries **calls, never sizes**: per coin, our algorithm's call if there is one (long or short), its
confidence, the price it opened at, the take profit and stop loss it set then, how many times our algorithm has made it,
and each coin's price. Since 18 December 2026 it also carries our slow calls: per coin, the side our slow trend rule
holds, for days to weeks (see [The slow trend and our slow calls](../account/trend.md)). It carries nothing of any
account. The same signal serves both exchanges the agent trades on, Lighter and Hyperliquid; its prices are Lighter's.
Everything about your money is decided in your agent, from your own settings: which of our calls it follows
(your horizon), whether to open, how much, when to add, where its own take profit and stop loss rest, when to close.
[FUZE standard](https://fuze.trade/fellowship/db43d9fdd2eb5c41), an agent we run ourselves, shows the standard settings at work.

## 1. Check the message

Every message is checked in this order; anything that fails is dropped without acting:

1. The key named in it is built into the agent's code, and the signature is valid over the exact payload text.
2. Protocol version 5 (`/v5/signal`). A message of an earlier version is refused with, for example, "a version 4
   message: this agent reads version 5 of the signal (/v5/signal)".
3. Its timestamp is newer than the newest message already accepted. That timestamp is kept on disk, so a restart cannot
   be fed an old message.
4. It has not expired, does not claim to live longer than 60 seconds after its timestamp, and is not from the future
   (more than 30 seconds ahead).
5. Every field has the right type and a sane range: coin names of 1 to 20 letters and digits (at most 32 coins), each
   price above 0, known states, at most one call per coin and only on a coin that has a price, a side of long or short,
   a confidence from 0.50 to 1, made from 1 to 1,000 times, the take profit on the winning side of the call's price and
   the stop loss on its losing side, and no call at all when the state is flat or offline. An activity
   score, on a coin or on a call, and a call's speed score are optional; when one is there it must be a whole number from 0 to 100. The slow calls are optional too; when they are there, at most one per coin,
   each with a side, a confidence from 0.50 to 1, the price it opened at and a trailing stop from 1% to 50%. One
   malformed coin or slow call drops the whole message. The full list is in
   [the protocol](../PROTOCOL.md#rules).
6. A coin the agent does not trade (none of Bitcoin, Ether, HYPE, LIT, Solana and Zcash, and no market of a type you follow) passes the same checks and is
   then ignored: the agent never opens it and says so once in its log, "The signal names DOGE, which this agent does
   not know; it is ignored. A newer agent may trade it."

## 2. Decide whether to act

The agent acts when:

- the signal's revision changes (a call opened, was made again, or ended, a slow call opened or ended, or the state
  changed),
- the moving stop of a position it holds at horizon 1 reaches its next step (section 5): it places that pair again,
- it has just started (the first valid message),
- your position no longer matches what it last set (something closed it, for example its stop loss),
- a short-term position has had no take profit and stop loss confirmed on the exchange for 5 seconds: it places them
  again, or closes the position when its call is over, on the same revision, and tries again every 60 seconds until it
  is done, or
- your limits changed (`fuze limits`, or your AI tool's `lower_limits`): on its next step, within seconds, on the same
  revision, it cuts what you hold to a lowered cap, every coin in proportion, even by less than the smallest change
  below (the exchange's own smallest order still applies). A raised cap never grows what you hold: it leaves more
  room for the next entries. A new risk per trade or adds per call applies to the next entry. A raise you confirmed
  with `RAISE` applies without a restart.

It never trades because the price moved: a position's size is fixed when each entry is taken. The moving stop only
moves the stop loss.

A position an agent before 0.16.0 opened at a [horizon](#5-take-profit-stop-loss-and-your-horizon) above 1 is not
acted on by any of this: it is held under its own take profit and stop loss until one of them fills (or something
closes everything; see the table in section 7).

## 3. Choose what to do on each coin

At horizon 1 (the standard) the agent follows our short-term calls. For each coin:

| The signal | You hold | Your agent |
|---|---|---|
| A call on a coin among your `coins` | Nothing | **Opens** one entry, sized from your risk per trade (section 4) |
| The same call, made again (more repeats than before) | That call | **Adds** one entry, sized the same way, up to your adds per call, when your position is at a loss from its own average entry (your add rule; the standard never adds in profit) |
| A new call on the other side | The old call | **Turns**: cancels the old take profit and stop loss, closes with a reduce-only order, then opens the new side with one entry |
| A new call on the same side | The old call | Takes the new call as it opens: one entry at today's size, under its own take profit and stop loss |
| No call | A call | **Closes** it: the call ended |
| A call on a coin not among your `coins` | Anything | Wants 0 of the coin: closes what it holds of it and never opens it |

A new call can also arrive while the old one is still open: a call at 0.51 or more ends an open call under 0.51 on its
coin and takes its place. If you hold the ended one, your agent follows the two "new call" rows above: what is added to
it goes, and if your settings do not open the new call, what you hold of the old one is closed.

At horizon 10 the agent follows our slow calls instead, and the short-term calls are not followed. For each coin:

| The signal | You hold | Your agent |
|---|---|---|
| A slow call on a coin among your `coins` | Nothing | **Opens** one entry at the market, sized from your risk per trade on the call's trailing stop (section 4), also in the middle of a call: an agent started later joins it |
| The same slow call | That call | **Holds** it: no adds, no moving stop, no take profit or stop loss of its own; the emergency stop rests for it (section 6) |
| A slow call on the other side | The old slow call | **Turns**: closes, then opens the new side with one entry |
| No slow call | A slow call | **Closes** it: the call ended |
| The same slow call | Nothing, after holding it (the emergency stop filled, or you closed it on the exchange) | Does not open that call again |
| A message without slow calls | Anything | Holds what it has and opens nothing: such a message says nothing about the slow calls |
| A slow call on a coin not among your `coins` | Anything | Wants 0 of the coin: closes what it holds of it and never opens it |

At either horizon, a position an agent before 0.16.0 opened at a horizon above 1 is **held** under its own take profit
and stop loss until one of them fills; meanwhile no call on that coin is followed ("Bitcoin: the position opened on
call 4411 is held until its own take profit or stop loss; call 4420 is not followed.").

Then your activity allowed decides when it opens (see [Limits: Activity allowed](limits.md#activity-allowed)). With the
standard, from 0 to 100, it opens at any activity. With a narrower range a call is opened when the activity its coin had
when the call opened is inside your range, and skipped whole otherwise (or when the signal does not carry that activity).
This never flips while the call is open, and nothing is closed because of activity. The activity allowed applies to
our short-term calls only: a slow call is opened at any activity.

Your [lowest confidence](limits.md#lowest-confidence) decides too (standard 0.51; 0.50: every call). A short-term call
whose confidence is under it is not opened; one you hold is kept and added to as before. Slow calls are exempt.

A short-term call is **not opened**, and a repeat of it **adds nothing**, if:

- the price is already past the call's stop loss or take profit,
- the call's stop loss is more than 2.5% from its price,
- the exchange's own price is more than 1% from the signal's (an exchange with prices of its own, such as Hyperliquid;
  this holds for opening a slow call too),
- it already closed at its own stop loss or take profit in your account (the same call is never opened again),
- the room left under your caps beside what you hold is less than half of what the call would get with nothing held
  (section 4): a call passed over this way is not opened later either, even if room frees up, and an add is not
  counted among your adds per call, or
- the entry is smaller than the exchange's smallest order (on Hyperliquid, a new position under $15).

A repeat also adds nothing when your position already has your adds per call, or when it is between a loss and your
profit level (with the standard, whenever it is in profit: the standard never adds in profit). A slow call that does
not fit is opened once the room is there.

Each skip is said in plain words in `fuze status`, for example "The Bitcoin call 4411 is not opened: its stop loss is
more than 2.5% from its price.", "Bitcoin: our algorithm repeated call 4411; the agent does not add (it is +20 bps
from your average entry, and you add only at a loss).", "The Ether call 4415 is not opened: less than half of its
entry fits under your caps beside what you hold." or "The Bitcoin call opened at activity 12, under
your lowest of 30: not followed." The activity score says nothing about whether a call wins. The confidence estimates
it, and is no promise.

## 4. Size each entry

One entry's value is your risk per trade, in percent of your balance, divided by the call's stop distance, times the
confidence factor (0.25 at confidence 0.50, 0.6 at 0.51, 1.2 at 0.52, rising to 2 at 0.60 and above; a slow call is not
measured, its factor is 1). The stop distance of a short-term call is its stop loss from its
price, never counted under 0.5%; that of a slow call is how far its trailing stop follows the price, 15%. See
[Sizing](sizing.md) for worked examples. A position is the sum of its entries.

Your caps bound what the agent opens and adds, **never what it holds**. What you hold is never cut to make room:

1. a new call or an add takes the room left beside what you hold, under your cap per position (if you set one), the
   highest leverage the exchange allows on its market times your counted balance (read from its market list; see
   [Sizing](sizing.md#leverage-and-margin-on-lighter) for both exchanges), your exposure cap (`max_x` times your
   balance) and the margin of everything together (each position's value divided by its coin's highest leverage) within
   90% of your counted balance;
2. if that room is less than half of what your caps would allow it with nothing held, it is not taken at all: a
   sliver of a position is not worth its fills. A cap per position alone never stops an entry: with nothing else in
   the way it is cut to the cap. A short-term call passed over this way is not opened later, even if room frees up; a
   slow call is opened once the room is there; an add that does not fit is not made and not counted among your adds
   per call;
3. two calls arriving in the same step share the room left in proportion;
4. only when you lower a cap is what you hold cut to it, every coin in proportion. A held position never grows by the
   caps: when room frees up, only a new entry uses it;
5. a change smaller than **$10 or 2% of your balance** (whichever is larger) is skipped, unless the target is zero.
   `fuze status` shows, per coin, what the agent aims for and what you hold, and says when the difference is under this
   step.

Before 0.16.0 the agent scaled every position down together when a new call did not fit, so held positions were cut to
make room. Replayed on 50,198 of our calls from 2023 to 13 December 2026, with every coin on one account and the rule
written down before the run, not cutting traded about 10% less (63,262 against 70,483 times the balance over the four
years on the five coins) and lost no more: it came out 35 percentage points of the balance better with fills at each
minute's close and 130 better with fills at the minute's worst price, with the same worst day. On our own account's
first week, cuts were 132 of its 506 trades.

## 5. Take profit, stop loss and your horizon

Your **horizon** says which of our calls your agent follows and how it holds them: 1 (the scalper, the standard)
follows our short-term calls, 10 (slow) follows our slow calls. It is set at `fuze init` and changed with
`fuze limits --horizon 10` or `fuze limits --horizon 1`. A 2 to 9 saved by an agent before 0.16.0 counts as 10.

- **Horizon 1, the scalper (the standard).** Each call you hold gets its own take profit and stop loss, sized to the
  whole position: one pair per coin. After an add the pair is placed again for the whole position. With test or real
  money they rest on the exchange as reduce-only orders, so they work when the agent is off; Lighter lets an order rest
  at most 30 days, so the agent places each pair for 28 and places it again at the first change after it is 14 days
  old. The
  take profit and stop loss rest at the call's distances from your own average entry, as the exchange shows it: a call
  at 60,000 with its stop loss at 60,420 (0.7% above) puts your stop loss 0.7% above your own entry. The agent adds by
  your add rule when the call is made again, turns when the call turns and closes when it ends.
  - **After an add in profit** (only if your add rule allows it; the standard does not) the stop loss is at least the
    new average entry: the bigger position cannot turn into a loss at its stop.
  - **After an add at a loss** the take profit and stop loss move out with the new average entry, at the same
    distances.
  - **The moving stop** (`--trail`, standard on): once your position is 50 bps in profit from its own average entry,
    its stop loss keeps 25 bps of profit; at 80 bps it keeps 50; then every 30 bps further it keeps 30 more (110 keeps
    80, 140 keeps 110). It never moves back. "Bitcoin: the moving stop sets the stop loss at 59,700."
  - **No moving stop in a busy, fast market.** A call that opened while its coin's activity and speed were both 50 or
    more keeps its take profit and stop loss, and the moving stop does not run on it: "No moving stop on the Bitcoin
    call 4411: it opened in a busy, fast market (activity 71, speed 88, both 50 or more)." Both scores are fixed when
    the call opens, so this never changes while the call is open. If the signal does not carry one of them, the moving
    stop runs. An agent updated while it holds such a call keeps a stop it had already moved. What this costs and gains
    is in [The bracket](../account/short-term/bracket.md#each-agents-own-bracket).
- **Horizon 10, slow.** The agent follows our slow calls, not the short-term ones: the side our slow trend rule holds
  on a coin, for days to weeks (see [The slow trend and our slow calls](../account/trend.md)). When a slow call is live
  on one of your coins and the agent holds nothing there, it opens one entry at the market, also in the middle of a
  call. The entry is sized on the call's trailing stop: with $1,000 and the standard 2%, $1,000 × 2% ÷ 15% = $133.33 per
  coin, which loses $20, 2% of the balance, if the call ends 15% from your entry. The position rests under **no take
  profit or stop loss of its own**: the emergency stop, 20% from the price, rests on the exchange for it (section 6).
  The agent closes it when the call leaves the signal and turns it when a slow call on the other side replaces it. If
  the position was held and is gone from the account (the emergency stop filled, or you closed it on the exchange),
  that call is not opened again. No adds, no moving stop; the activity allowed, the lowest confidence and the short-term wait do not apply.
  A signed message without slow calls says nothing about them: the agent holds what it has and opens nothing.

Changing the horizon closes, at the signal's next revision, what the agent opened on the other kind of call: that call
is no longer among those it follows. A position an agent before 0.16.0 opened at a horizon above 1 is the exception: it
keeps the take profit and stop loss it rests under until one of them fills, and only then does the agent follow the
call on that coin. A flat signal, your daily loss stop, `stale_flat_min`, `FLATTEN` and removing a coin from your
`coins` close any position.

Why two settings and nothing in between: before 0.16.0, a horizon above 1 opened our short-term call at a smaller
size under a take profit and stop loss up to ten times as far, and held it until one of them filled. Replayed on four
years of our calls (50,198 calls, 2023 to 13 December 2026), that lost at every horizon tried: summed over the four
years, about 625 percentage points of the balance at horizon 5, 317 at 7 and 190 at 10. A short-term call says nothing
about the next days. What does carry over days is the trend itself, so the slow setting follows the trend's own calls.
On the same four years of hourly prices, the slow rule, held at three quarters of the balance per coin on our five
coins with a 15% trailing stop and 1 bp a fill, made about 134 percentage points of the balance a year before funding;
2025 was about flat, almost all of it came from longs, a third of its positions won, and the worst month lost about 47
points. That is a test on the history the rule's settings were chosen on, so the future will be worse than that. A
slow position is held for days to weeks, so funding is a cost; it has no stop loss of its own, and while the agent is
off only the emergency stop limits it. Raising the horizon asks you to type `RAISE`; lowering it does not. Our own
account stays at horizon 1. Nothing here is a promise of profit.

## 6. The emergency stop

At horizon 1 everything the agent opens rests under its own take profit and stop loss. A position can still hold a
part no pair covers: a position on a slow call (horizon 10), which has no pair of its own, a slow part an agent of
0.9.x or earlier opened (this version closes it on its first step), a few units the resting pair leaves out (a pair is
kept while its size is within 2% of what is wanted), or a position whose pair is being placed again. So the agent
rests one stop order for whatever no pair covers, the emergency stop:

- **Where:** 20% from the price, on the losing side. One reduce-only order per coin, for exactly the part that has no
  take profit and stop loss of its own.
- **While the agent follows a live signal** it sets the stop again each time the price has moved 5% from where the
  stop was set, in either direction, and when the size of that part changes. So it stays between 15% and 25% from the
  price and is not part of how the account trades.
- **When the agent is off, paused, or the signal is gone** nothing moves it, and it fills if the price reaches it. That
  is its job: a position nobody is watching loses a bounded amount.
- **When it filled:** the agent says so in its status and in its trade report. With a live signal it brings the
  position back to what it aims for and rests a new stop, except on a slow call: that call is not opened again ("Bitcoin:
  the position on slow call 1795420800 is no longer on the exchange (its emergency stop filled, or it was closed
  there): that call is not opened again.").

What it does not do:

- It is not a price guarantee. Once triggered it is a market order that fills no worse than 4% past its price on
  Lighter, 10% on Hyperliquid; in a gap larger than that it does not fill.
- In a move of more than 15% within seconds, faster than the agent can move it, it can fill while the agent runs.
  The position is then bought or sold back at the price of that moment.
- Lighter lets an order rest between 5 minutes and 30 days. The agent places it for 28 days (the default of Lighter's
  SDK) and places it again after 14; an agent that is off for more than 28 days leaves that part without it.
- In simulation the stop is checked only while the agent runs, like the simulated take profit and stop loss.

## 7. States, staleness and switches

| Situation | What the agent does |
|---|---|
| Signal `flat` | Closes everything and stays out |
| Signal `offline`, expired, or nothing valid for 60 seconds | Holds what it has, opens nothing new |
| `stale_flat_min` set and no live signal for that long | Closes everything |
| Your daily loss stop reached | Closes everything until the next UTC day |
| `PAUSE` on | Holds, places no new orders |
| `FLATTEN` on | Closes everything and stays out |

## Example

You follow with the standard settings on a $1,000 balance: risk per trade 2%, adds per call 3, adds only at a loss,
moving stop on, horizon 1. The signal shows a Bitcoin short, call 4411, confidence 0.52, made once, at 60,000
with its stop loss at 61,200, 2% above, opened in a calm hour (speed 31). Your agent opens one entry: 2% of $1,000
over a 2% stop, times 1.2 for confidence 0.52, is a $1,200 Bitcoin short. It fills at 60,000, so its stop loss rests at 61,200 and its take profit
at the call's distance below 60,000. If the stop loss fills it loses $24, 2.4% of the balance.

The price falls to 59,640, 60 bps in profit: the moving stop sets the stop loss at 59,850, keeping 25 bps. Our
algorithm makes the call again: the position is in profit, so with the standard add rule your agent adds nothing (set
to add from 50 bps, it would add one entry of $1,200 and place the pair again for the whole $2,400 position, its stop
loss at the new average entry). Had the price been at 60,300, 50 bps against it, the repeat would have added one
entry and moved the pair out with the new average. Our algorithm then turns: the signal shows call 4420, a Bitcoin long. Your agent
cancels the pair, closes the short with a reduce-only order and opens one long entry, sized the same way.

At horizon 10 instead, none of these calls is followed. If the signal carries a slow call on Bitcoin, say a short
opened days before at 63,000, your agent opens one entry at the market: 2% of $1,000 over the call's 15% trailing stop,
a $133.33 Bitcoin short, with no take profit or stop loss of its own and the emergency stop 20% above the price. It
loses $20 if the call ends 15% from your entry, and it is closed when the slow call ends.

## On an exchange, in addition

These hold with test or real money, on Lighter and on Hyperliquid.

- After every order the agent reads the account back before doing anything else, and never sends a blind second order.
  An order that did not fill (or filled in part) waits 60 seconds and starts again from a fresh account read.
- An order in flight is written to disk before it is sent; after a crash or restart the agent reads the account instead
  of sending it again.
- Reductions are reduce-only, and every market order has a worst price: 0.5% past the price to open or add, 2% to
  reduce or close (the signal's price on Lighter, Hyperliquid's own on Hyperliquid). On testnet, whose order books are
  thin, the bounds are 3% and 4%.
- Sizes and prices are rounded to the decimals and smallest order the exchange publishes.
- **Markets outside the six coins**, when you follow their type, come after the coins in every step. See
  [Limits: Other markets, by type](limits.md#other-markets-by-type).
  - What goes wrong on one of them makes only that market wait: 60 seconds after an order that was refused or did not fill, and
    until its exchange answers when it does not.
  - When an order that closes one does not go through, because nobody takes it or the exchange refuses it, its take profit and
    stop loss are placed again. From the third order in a row that closes one and does not go through, the agent waits longer
    before the next, up to 15 minutes, with both resting meanwhile. It keeps trying every 60 seconds while a new call waits for
    that close, while everything is being closed, when they do not rest, or when the price is past the stop loss.
  - A call that was not opened because of what the exchange said of its market, or because of its price there, is looked at
    again as soon as that is over. It is opened then if it is still open and the price still between its take profit and stop
    loss, and with a [short-term wait](limits.md#the-short-term-wait) only at your point.
  - What the signal leaves out or puts on hold is kept under its take profit and stop loss too, unless the price is so far past
    the stop loss that it cannot fill: then the agent closes it.
  - Their requests count toward the exchange's limit too. In a busy minute the agent's reads wait, and the take profit and stop
    loss of one of the six coins can then come some seconds after its order.
- **When everything is closed at once** (`FLATTEN`, your daily loss stop, a flat signal), a coin whose order does not fill
  never keeps the others open.
- If a coin's take profit and stop loss cannot be seen on the exchange after placing them, that position is closed with
  a reduce-only order. If that order is refused too, or the account cannot be read at that moment, the agent looks again
  at every step and tries again every 60 seconds until the position is protected or closed.
- Coins are handled one at a time, those with a call first: cancel that coin's old pair if its call changed or ended,
  trade the coin, then place its new pair. A turn is two orders: a reduce-only close, then the new side. The pair is
  always cancelled before any order on its coin, so an old take profit or stop loss can never fill against the new
  side. If an order does not fill in full, the agent stops there, and the coins it did not reach keep their pairs.

### Lighter

- Markets are found by their symbol on Lighter (mainnet: BTC 1, ETH 0, HYPE 24, LIT 120, SOL 2, ZEC 90). A coin
  with no market on that network is said and not traded: on 25 December 2026 Lighter testnet listed Bitcoin, Ether and
  Solana but not HYPE, LIT or Zcash.
- Lighter allows 60 requests a minute per account, orders included. In a quiet minute the agent stays at 31 or fewer
  with a call on every coin. With several pairs resting, it reads each coin's orders less often (with six pairs, each
  every 30 seconds). A take profit or stop loss that fills is still seen within 5 seconds, because the position moves;
  what can go unseen for up to 30 seconds is an order that went without a fill (cancelled or expired on the exchange).
  When the agent sees that a position's take profit and stop loss are gone, also because you cancelled them in Lighter's
  app, it takes that call as over: it closes what is left of the position with a reduce-only market order and does not
  open that call again.
  When a busy minute reaches 45 requests, reads wait; orders never do.
- The take profit, the stop loss and the emergency stop trigger on Lighter's mark price, not on the last trade. Lighter
  calls the mark price "the fair price of a perpetual contract" and builds it from its own order book, an index of spot
  prices and other exchanges' mark prices (https://docs.lighter.xyz/trading/fair-price-marking.md), so a stop can
  trigger before the last trade reaches it, or after.
- The emergency stop is a different order type from the take profit and stop loss (a stop-loss market order beside a
  take-profit-limit and a stop-loss-limit), so the agent never takes one for the other. If it cannot be placed, the
  position stays, the agent says so and tries again after 60 seconds.

### Hyperliquid

- The agent sizes and trades at Hyperliquid's own price, keeps the call's distances from your own average entry, and
  compares the call's own take profit, stop loss and your short-term wait with the signal's prices.
- The take profit and stop loss are two reduce-only trigger orders on Hyperliquid's mark price; the stop loss fills at
  most 10% past its trigger, the take profit 2%. When one of the two is gone while the position is held, the agent takes
  that call as over, cancels the other and closes what is left.
- Each of the agent's orders carries a client order id of its own, which tells its take profit, stop loss and emergency
  stop apart. Orders without it are yours, and the agent never touches them.
- How to set it up, and what differs on its testnet: [Hyperliquid account and API wallet](../hyperliquid-setup.md).
