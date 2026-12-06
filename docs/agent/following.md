# How following works

This page explains what the agent does from the moment a message arrives to the moment your position changes, and when
it deliberately does nothing.

The signal carries **calls, never sizes**: per coin, our call if there is one (long or short), its confidence, how
many entries it has, its average entry, take profit and stop loss, and each coin's price. Our account trades every call
first, as its track record; your agent never copies that account's position or size. Everything about your money is
decided in your agent, from your own settings.

## 1. Check the message

Every message is checked in this order; anything that fails is dropped without acting:

1. The key named in it is built into the agent's code, and the signature is valid over the exact payload text.
2. Protocol version 4 (`/v4/signal`). A message of an earlier version is refused with, for example, "a version 3
   message: this agent reads version 4 of the signal (/v4/signal)".
3. Its timestamp is newer than the newest message already accepted. That timestamp is kept on disk, so a restart cannot
   be fed an old message.
4. It has not expired, does not claim to live longer than 60 seconds after its timestamp, and is not from the future
   (more than 30 seconds ahead).
5. Every field has the right type and a sane range: coin names of 1 to 20 letters and digits (at most 32 coins), each
   price above 0, known states, at most one call per coin and only on a coin that has a price, a side of long or short,
   a confidence from 0.50 to 1, at least one entry, the take profit on the winning side of the stop loss, and no call
   at all when the state is flat or offline. An activity score, on a coin or on a call, is optional; when it is there it
   must be a whole number from 0 to 100. One malformed coin drops the whole message. The full list is in
   [the protocol](../PROTOCOL.md#rules).
6. A coin the agent does not trade (anything but Bitcoin, Ether, HYPE, LIT and Solana) passes the same checks and is
   then ignored: the agent never opens it and says so once in its log, "The signal names DOGE, which this agent does
   not know; it is ignored. A newer agent may trade it."

## 2. Decide whether to act

The agent acts when:

- the signal's revision changes (a call opened, added, moved its take profit or stop loss, or closed, or the state
  changed),
- it has just started (the first valid message),
- your position no longer matches what it last set (something closed it, for example its stop loss), or
- your limits changed (`fuze limits`, or your AI tool's `lower_limits`): on its next step, within seconds, on the same
  revision, it applies your caps to what you hold. A lowered cap shrinks every coin, even by less than the smallest
  change below (the exchange's own smallest order still applies). A new risk per trade or adds per call applies to the
  next entry. A raise you confirmed with `RAISE` applies the same way, without a restart.

It never trades because the price moved: a position's size is fixed when each entry is taken.

A position your agent opened at a [horizon](#5-take-profit-stop-loss-and-your-horizon) above 1 is not acted on by any of
this: it is held under its own take profit and stop loss until one of them fills (or something closes everything; see
the table in section 7).

## 3. Choose what to do on each coin

For each coin:

| The signal | You hold | Your agent |
|---|---|---|
| A call on a coin among your `coins` | Nothing | **Opens** one entry, sized from your risk per trade (section 4) |
| The same call, with more entries than before | That call, at horizon 1 | **Adds** one entry, sized the same way, up to your adds per call |
| A new call on the other side | The old call, at horizon 1 | **Turns**: cancels the old take profit and stop loss, closes with a reduce-only order, then opens the new side with one entry |
| A new call on the same side | The old call, at horizon 1 | Takes the new call as it opens: one entry at today's size, under its own take profit and stop loss |
| No call | A call, at horizon 1 | **Closes** it: our account closed it, at its take profit, its stop loss or by hand |
| Anything | A call held at a horizon above 1 | **Holds** it under its own take profit and stop loss until one of them fills; our adds, turns, closes and next call on that coin are not followed meanwhile |
| A call on a coin not among your `coins` | Anything | Wants 0 of the coin: closes what it holds of it and never opens it |

Then your activity allowed decides when it opens (see [Limits: Activity allowed](limits.md#activity-allowed)). With the
standard, from 0 to 100, it opens at any activity. With a narrower range a call is opened when the activity its coin had
when we opened it is inside your range, and skipped whole otherwise (or when the signal does not carry that activity).
This never flips while the call is open, and nothing is closed because of activity.

A call is **not opened**, and our add to it is **not followed**, if:

- our stop loss is on the wrong side of the price, or more than 1.5% away,
- our take profit is on the wrong side,
- it already closed at its stop loss or take profit in your account (the same call is never opened again), or
- the entry is smaller than the exchange's smallest order.

Each skip is said in plain words in `fuze status`, for example "The Bitcoin call 4411 is not opened: its stop loss is
more than 1.5% away from the price.", "Bitcoin: our account added to call 4411; the agent does not add (it has your 4
adds already)." or "The Bitcoin call opened at activity 12, under your lowest of 30: not followed." The confidence and
the activity score say nothing certain about whether a call wins; nothing we measured does.

## 4. Size each entry

One entry's value is your risk per trade, in percent of your balance, divided by the distance from the price to our stop
loss (never counted under 0.5%; at a horizon above 1, the distance to its own wider stop loss divided by how many times
wider it is, so it risks the same share wherever it opens), times the confidence factor (1 at confidence 0.50, rising to 2 at 0.60 and above),
times your horizon's size factor (1 at horizon 1, half at 10). See [Sizing](sizing.md) for worked examples. A position
is the sum of its entries. Then, every step:

1. it is cut to your cap per position, if you set one;
2. it is cut to the highest leverage Lighter allows on its market times your counted balance (on 6 December 2026:
   Bitcoin and Ether 50, HYPE 20, LIT 5, Solana 25, read from Lighter's market list);
3. if the coins together exceed your exposure cap (`max_x` times your balance), all are scaled down; positions held at a
   horizon above 1 count first, and only what is left goes to the calls being opened;
4. if their margin together (each position's value divided by its coin's highest leverage) is more than 90% of your
   counted balance, all are scaled down until it is 90%; positions held at a horizon above 1 count first;
5. a change smaller than **$10 or 2% of your balance** (whichever is larger) is skipped, unless the target is zero.
   `fuze status` shows, per coin, what the agent aims for and what you hold, and says when the difference is under this
   step.

## 5. Take profit, stop loss and your horizon

Each call you hold gets its own take profit and stop loss, sized to the whole position (shrunk if a cap cut the coin):
one pair per coin. After an add the pair is placed again for the whole position. On Lighter they rest on the exchange
as reduce-only orders, so they work when the agent is off; Lighter lets an order rest at most 30 days, so the agent
places each pair for 28 and places it again at the first change in our calls after it is 14 days old. How far they
rest, and how long the position is held, is your **horizon**: a whole number from 1 (scalper) to 10 (slow), set at
`fuze init` and changed with `fuze limits --horizon N`.

- **Horizon 1, the scalper (the standard).** The agent holds the call as our account holds it: our take profit and stop
  loss, moved when we move them, our adds followed up to your adds per call, turned when we turn and closed when we
  close.
- **Horizon 2 to 10, slower.** The agent opens on our call the same way, but its take profit and stop loss rest
  m = 10^((h-1)/9) times as far from our entry as ours, at m^-0.3 of the size. From then on that pair alone closes
  it: our moves, adds, turns and close no longer change it, and while it is open our next call on that coin is not
  followed ("Bitcoin: the position opened on call 4411 is held until its own take profit or stop loss; call 4420 is not
  followed."). When one end fills, the next call on that coin is followed again.

| Horizon | Take profit and stop loss, times ours | Size | Loss at a full stop loss, times horizon 1 |
|---|---|---|---|
| 1 (scalper) | 1 | 100% | 1 |
| 2 | 1.29 | 93% | 1.2 |
| 3 | 1.67 | 86% | 1.43 |
| 5 | 2.78 | 74% | 2.05 |
| 7 | 4.64 | 63% | 2.93 |
| 10 (slow) | 10 | 50% | 5.01 |

Example: our short has its stop loss 1% above the price and its take profit 1.5% below. At horizon 10 your agent opens
the short at half the size, with its stop loss 10% above the price and its take profit 15% below, and holds it until the
price reaches one of them. At horizon 5: 2.78% and 4.17%, at 74% of the size.

- The distances are measured from the price when your agent opens; no level is set more than half the price away.
- A wider stop loses more when it fills, and a smaller size loses less: at horizon 10 a full stop loss costs 5 times
  what it does at horizon 1. Raising the horizon therefore asks you to type `RAISE`.
- A position keeps the horizon it opened at. A new horizon applies to the next calls.
- A position held at a horizon above 1 is not resized or closed by a changed limit, except removing its coin from your
  `coins`. A flat signal, your daily loss stop, `stale_flat_min` and `FLATTEN` close it like everything else.
- Nothing we measured says a wider or a narrower horizon does better. The horizon is your choice of how long a position
  is held and how much is at stake on it.

## 6. The emergency stop

Everything the agent opens rests under its own take profit and stop loss. A position can still hold a part no pair
covers: a slow part an agent of 0.9.x or earlier opened (this version closes it on its first step), a few units the
resting pair leaves out (a pair is kept while its size is within 2% of what is wanted), or a position whose pair is
being placed again. So the agent rests one stop order for whatever no pair covers, the emergency stop:

- **Where:** 20% from the price, on the losing side. One reduce-only order per coin, for exactly the part that has no
  take profit and stop loss of its own.
- **While the agent follows a live signal** it sets the stop again each time the price has moved 5% from where the
  stop was set, in either direction, and when the size of that part changes. So it stays between 15% and 25% from the
  price and is not part of how the account trades.
- **When the agent is off, paused, or the signal is gone** nothing moves it, and it fills if the price reaches it. That
  is its job: a position nobody is watching loses a bounded amount.
- **When it filled:** the agent says so in its status and in its trade report. With a live signal it brings the
  position back to what it aims for and rests a new stop.

What it does not do:

- It is not a price guarantee. Once triggered it is a market order that fills no worse than 4% past its price; in a
  gap larger than that it does not fill.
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

You follow with the standard settings on a $1,000 balance: risk per trade 1%, adds per call 4, horizon 1. The signal
shows a Bitcoin short, call 4411, confidence 0.55, one entry, its stop loss 1% above the price. Your agent opens one
entry: 1% of $1,000 over a 1% stop is $1,000, times 1.5 for the confidence: a $1,500 Bitcoin short, under our take
profit and stop loss. If the stop loss fills it loses $15.

Our account adds to it: the call now shows two entries, its stop loss again 1% above the new price. Your agent adds
one entry of $1,500 and places the pair again for the whole $3,000 position. That is also your exposure cap, 3 times
the balance, so a third entry would add nothing. Our account then turns: the signal shows call 4420, a Bitcoin long. Your agent cancels the pair, closes the
short with a reduce-only order and opens one long entry, sized the same way.

At horizon 10 instead: the first entry is $752 with its stop loss 10% above the price and its take profit ten times as
far as ours, our add and our turn are not followed, and the short is held until one of its own two orders fills.

## On Lighter, in addition

- After every order the agent reads the account back before doing anything else, and never sends a blind second order.
  An order that did not fill (or filled in part) waits 60 seconds and starts again from a fresh account read.
- An order in flight is written to disk before it is sent; after a crash or restart the agent reads the account instead
  of sending it again.
- Reductions are reduce-only, and every market order has a worst price: 0.5% past the signal's price to open or add, 2%
  to reduce or close. On Lighter testnet, whose order book is thin, the bounds are 3% and 4%.
- Sizes and prices are rounded to the decimals and smallest order Lighter publishes.
- If a coin's take profit and stop loss cannot be seen on the exchange after placing them, that position is closed with
  a reduce-only order.
- Coins are handled one at a time, those with a call first: cancel that coin's old pair if its call changed or ended,
  trade the coin, then place its new pair. A turn is two orders: a reduce-only close, then the new side. The pair is
  always cancelled before any order on its coin, so an old take profit or stop loss can never fill against the new
  side. If an order does not fill in full, the agent stops there, and the coins it did not reach keep their pairs.
- Markets are found by their symbol on Lighter (mainnet: BTC 1, ETH 0, HYPE 24, LIT 120, SOL 2). A coin with no
  market on that network is said and not traded: on 6 December 2026 Lighter testnet listed Bitcoin, Ether and Solana
  but not HYPE or LIT.
- Lighter allows 60 requests a minute per account, orders included. In a quiet minute the agent stays at 30 or fewer
  with a call on every coin. With several pairs resting, it reads each coin's orders less often (with five pairs, each
  every 25 seconds). A take profit or stop loss that fills is still seen within 5 seconds, because the position moves;
  what can go unseen for up to 25 seconds is an order that went without a fill (cancelled or expired on the exchange).
  When a busy minute reaches 45 requests, reads wait; orders never do.
- The take profit, the stop loss and the emergency stop trigger on Lighter's mark price, not on the last trade. Lighter
  calls the mark price "the fair price of a perpetual contract" and builds it from its own order book, an index of spot
  prices and other exchanges' mark prices (https://docs.lighter.xyz/trading/fair-price-marking.md), so a stop can
  trigger before the last trade reaches it, or after.
- The emergency stop is a different order type from the take profit and stop loss (a stop-loss market order beside a
  take-profit-limit and a stop-loss-limit), so the agent never takes one for the other. If it cannot be placed, the
  position stays, the agent says so and tries again after 60 seconds.
