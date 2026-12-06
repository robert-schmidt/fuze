# How following works

This page explains what the agent does from the moment a message arrives to the moment your position changes, and when
it deliberately does nothing.

## 1. Check the message

Every message is checked in this order; anything that fails is dropped without acting:

1. The key named in it is built into the agent's code, and the signature is valid over the exact payload text.
2. Protocol version 3 (`/v3/signal`). A version 1 or 2 message is refused with, for example, "a version 2 message:
   this agent reads version 3 of the signal (/v3/signal)". The server keeps serving versions 1 and 2 for older agents.
3. Its timestamp is newer than the newest message already accepted. That timestamp is kept on disk, so a restart cannot
   be fed an old message.
4. It has not expired, does not claim to live longer than 60 seconds after its timestamp, and is not from the future
   (more than 30 seconds ahead).
5. Every field has the right type and a sane range: coin names of 1 to 20 letters and digits (at most 32 coins), sizes
   within 50 times the balance, known states, at most one short-term trade per coin that belongs to its coin's
   position, each trend part equal to its coin's x less its short-term trade (0 on every coin since 6 December 2026),
   and risk scores that are whole numbers from 0 to 100. An activity score, on a coin or on a short-term trade, is optional; when it is there it must be a
   whole number from 0 to 100. One malformed coin drops the whole message.
6. A coin the agent does not trade (anything but Bitcoin, Ether, HYPE, LIT and Monero) passes the same checks and is
   then ignored: the agent never opens it and says so once in its log, "The signal names DOGE, which this agent does
   not know; it is ignored. A newer agent may trade it."

## 2. Decide whether to act

The agent acts when:

- the signal's revision changes (our position, a bracket or the state changed),
- it has just started (the first valid message), or
- your position no longer matches what it last set (something closed it, for example a stop loss), or
- your limits changed (`fuze limits`, or your AI tool's `lower_limits`): it resizes on its next step, within seconds,
  on the same revision. A lowered limit shrinks every coin, even by less than the smallest change below (the exchange's
  own smallest order still applies). A raise you confirmed with `RAISE` applies the same way, without a restart.

Every 5 minutes it also re-checks: it compares what the signal asks for at your limits with what you hold, and corrects
a coin only when the difference is over the step below **and** over 10% of that coin's position. That corrects drift
(for example a balance that grew a lot in percent mode) without small orders every few minutes.

It never trades just because the price moved. `x` moves with the price while our position does not.

A position your agent opened at a [horizon](#5-the-short-term-trades-and-your-horizon) above 1 is not acted on by any of
this: it is held under its own take profit and stop loss until one of them fills (or something closes everything; see
the table in section 7).

## 3. Choose the trades

Since 6 December 2026 our account holds only short-term trades: at most one per coin, each with its own take profit and
stop loss. The signal still carries a trend part on every coin for version 3, at 0 with score 0; this agent ignores it.
Each short-term trade carries a risk score (see [Limits: Risk allowed](limits.md#risk-allowed)). For each coin:

- not among your `coins`: the agent wants 0 of it, closes what it holds of it and never opens it;
- among your coins: it follows the coin's short-term trade, if there is one, when the trade's risk score at your
  horizon (below) is at or under your risk allowed. A trade is followed whole or skipped whole.

Then your activity allowed decides when it opens (see [Limits: Activity allowed](limits.md#activity-allowed)). With the
standard, from 0 to 100, it opens at any activity. With a narrower range a short-term trade is followed whole when the
activity its coin had when it opened is inside your range, and skipped whole otherwise (or when the signal does not
carry that activity). This never flips while the trade is open, and nothing is closed because of activity.

Each skip is said in plain words in `fuze status`, for example "The Bitcoin short-term trade scores 72, above your
risk allowed of 60: not followed." or "The Bitcoin short-term trade opened at activity 12, under your lowest of 30: not
followed." The risk score says how much a trade can lose, and the activity score how busy a market is; neither says how
likely a trade is to win.

## 4. Size your position

For each coin, your position value is the trade's x times your amount (a share of your balance, or a fixed amount; see
[Sizing](sizing.md)), times the size share of your horizon (all of it at horizon 1, half at 10). Then:

1. it is cut to your cap per position, if you set one;
2. HYPE is cut to 20 times your counted balance, LIT to 5 times and Monero (XMR) to 10 times, the highest leverage
   Lighter allows on them;
3. if the coins together exceed your exposure cap (`max_x` times your balance), all are scaled down; positions held at a
   horizon above 1 count first, and only what is left goes to the trades being opened;
4. a change smaller than **$10 or 2% of your balance** (whichever is larger) is skipped, unless the target is zero.
   A small size can therefore hold nothing: `fuze status` shows, per coin, what the signal asks for and what you hold,
   and says when the difference is under this step.

## 5. The short-term trades and your horizon

Each short-term trade you follow gets its own take profit and stop loss, sized to it (shrunk in the same proportion if a
cap cut the coin): one pair per coin. On Lighter they rest on the exchange as reduce-only orders. How far they rest, and
how long the position is held, is your **horizon**: a whole number from 1 (scalper) to 10 (slow), set at `fuze init`
and changed with `fuze limits --horizon N`.

- **Horizon 1, the scalper (the standard).** The agent holds the trade as our account holds it: our take profit and stop
  loss, moved when we move them, adds followed, and closed when we close it.
- **Horizon 2 to 10, slower.** The agent opens on our trade the same way, but its take profit and stop loss rest
  m = 10^((h-1)/9) times as far from the price as ours, at m^-0.3 of the size. From then on that pair alone closes
  it: our moves, adds and close no longer change it, and while it is open our next trade on that coin is not followed
  ("Bitcoin: the position opened on trade 4411 is held until its own take profit or stop loss; trade 4420 is not
  followed."). When one end fills, the next trade on that coin is followed again.

| Horizon | Take profit and stop loss, times ours | Size | A trade's risk score, times ours |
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
- A wider stop loses more when it fills, and a smaller size loses less, so a trade's risk score at your horizon is ours
  times both (capped at 100), and your risk allowed applies to that score. At horizon 10 a trade that scores 12 for us
  scores 60 for you. So the most a trade can lose stays what your risk allowed says, and changing the horizon, either
  way, needs no `RAISE`.
- A position keeps the horizon it opened at. A new horizon applies to the next trades; what is held stays as it was
  opened.
- A position held at a horizon above 1 is not resized or closed by a changed limit, except removing its coin from your
  `coins`. A flat signal, your daily loss stop, `stale_flat_min` and `FLATTEN` close it like everything else.
- Nothing we measured says a wider or a narrower horizon does better. The horizon is your choice of how long a trade is
  held and how much is at stake on it.

A short-term trade is **not opened** if:

- our stop loss is on the wrong side of the price, or more than 1.5% away,
- our take profit is on the wrong side,
- it already closed at its stop or target in your account (the same trade is never reopened), or
- it is smaller than the exchange's smallest order.

## 6. The emergency stop

Everything the agent opens rests under its own take profit and stop loss. A position can still hold a part no pair
covers: a slow part an agent of 0.9.x or earlier opened (this version closes it on its first step), a few units the
resting pair leaves out (a pair is kept while its size is within 2% of what is wanted), or a trade whose pair is being
placed again. So the agent rests one stop order for whatever no pair covers, the emergency stop:

- **Where:** 20% from the price, on the losing side. One reduce-only order per coin, for exactly the part that has no
  take profit and stop loss of its own.
- **While the agent follows a live signal** it sets the stop again each time the price has moved 5% from where the
  stop was set, in either direction, and when the size of that part changes. So it stays between 15% and 25% from the
  price and is not part of how the account trades.
- **When the agent is off, paused, or the signal is gone** nothing moves it, and it fills if the price reaches it. That
  is its job: a position nobody is watching loses a bounded amount.
- **When it filled:** the agent says so in its status. With a live signal it brings the position back to what the
  signal asks for and rests a new stop.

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

You follow with 10% of a $1,000 balance ($100), the standard risk allowed of 60 and horizon 1. The signal says
Bitcoin x = -1.30, all of it a short-term trade (score 13), and nothing else. Your target: Bitcoin short $130, under our
take profit and stop loss. It is above $20 (2% of your balance), so it is opened.

At horizon 10 instead: the trade scores 65 for you (13 times 5.01), above your 60, so it is skipped. With a risk allowed
of 70 it is followed: Bitcoin short $65 (half the size), with its stop loss and take profit ten times as far from the
price as ours, held until one of them fills.

With 1% instead of 10% at horizon 1, Bitcoin would be $13: under the $20 threshold, so nothing is opened until the
signal asks for more or your balance grows.

## On Lighter, in addition

- After every order the agent reads the account back before doing anything else, and never sends a blind second order.
  An order that did not fill (or filled in part) waits 60 seconds and starts again from a fresh account read.
- An order in flight is written to disk before it is sent; after a crash or restart the agent reads the account instead
  of sending it again.
- Reductions are reduce-only, and every market order has a worst price: 0.5% past the signal's price to open or add, 2%
  to reduce or close. On Lighter testnet, whose order book is thin, the bounds are 3% and 4%.
- Sizes and prices are rounded to the decimals and smallest order Lighter publishes.
- If a coin's take profit and stop loss cannot be seen on the exchange after placing them, that trade is closed with a
  reduce-only order.
- Coins are handled one at a time: cancel that coin's old pair if its trade changed or ended, trade the coin, then
  place its new pair. If an order does not fill in full, the agent stops there, and the coins it did not reach keep
  their pairs.
- Markets are found by their symbol on Lighter (mainnet: BTC 1, ETH 0, HYPE 24, LIT 120, XMR 77). A coin with no
  market on that network is said and not traded: on 28 November 2026 Lighter testnet listed Bitcoin and Ether but not
  HYPE, LIT or Monero.
- Lighter allows 60 requests a minute per account, orders included. In a quiet minute the agent stays at 30 or fewer
  with a short-term trade on every coin. With several pairs resting, it reads each coin's orders less often (with five
  pairs, each every 25 seconds). A take profit or stop loss that fills is still seen within 5 seconds, because the
  position moves; what can go unseen for up to 25 seconds is an order that went without a fill (cancelled or expired on
  the exchange). When a busy minute reaches 45 requests, reads wait; orders never do.
- The take profit, the stop loss and the emergency stop trigger on Lighter's mark price, not on the last trade. Lighter
  calls the mark price "the fair price of a perpetual contract" and builds it from its own order book, an index of spot
  prices and other exchanges' mark prices (https://docs.lighter.xyz/trading/fair-price-marking.md), so a stop can
  trigger before the last trade reaches it, or after.
- The emergency stop is a different order type from the take profit and stop loss (a stop-loss market order beside a
  take-profit-limit and a stop-loss-limit), so the agent never takes one for the other. If it cannot be placed, the
  position stays, the agent says so and tries again after 60 seconds.
