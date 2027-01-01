# First run in simulation

This page chooses your exchange, sets your sizing, starts the agent on a simulated $1,000 account, and shows you how to
read what it does. No exchange, no key, no money.

## 1. Choose your exchange and how big your positions are

```sh
fuze init
```

It asks first where you want to trade, `lighter` or `hyperliquid` (press Enter for Lighter; the signal is the same on
both, and [Hyperliquid](../../hyperliquid-setup.md#before-you-choose-it) takes a trading fee), then with which money
(press Enter to keep `simulation`), then whether your agent is a scalper or slow (its horizon: 1
follows our short-term calls, 10 our slow calls; see [Limits](../limits.md#horizon)), your risk per trade (how much of your balance one entry may lose at its stop
loss; see [Sizing](../sizing.md)), your adds per call, three limits, your coins, and the lowest and highest activity at
which the agent opens (see [Limits](../limits.md#activity-allowed)), and your lowest confidence (see [Limits](../limits.md#lowest-confidence)); Enter keeps each default (horizon 1,
the scalper). Or give the answers as flags:

```sh
fuze init --yes --exchange lighter --horizon 1 --risk-per-trade 0.5 --max-position-usd 300 --max-x 2 --daily-loss 5
```

Without `--exchange` it is Lighter. To change it later, in simulation with the agent stopped: `fuze exchange
hyperliquid`.

It prints your sizing in words, with a worked example:

```text
Your sizing, shown on a $1,000 balance:
  Risk per trade: 0.5%. An entry loses about 0.5% of your balance if its stop loss fills, times a factor by the call's confidence: 0.6% at 0.52 (the standard lowest confidence), 1% at 0.60 or more, and much less on an unsure call: 0.3% at 0.51 and 0.125% at 0.50. The signal carries no size: the agent sizes each entry from this, the call's stop loss and your balance.
  Adds per call: up to 3 adds per call. When our algorithm makes a call again, the agent adds one entry, sized the same way, only when its position is at a loss from its own average entry, never in profit. Horizon 1 only. After an add at a loss the take profit and stop loss move out with the average.
  Moving stop: on. Once a position is 50 bps in profit from its own average entry, its stop loss keeps 25 bps of profit; at 80 bps it keeps 50; then every 30 bps further it keeps 30 more. It never moves back. A call opened in a busy, fast market (its activity and speed both 50 or more) has none: it keeps its take profit and stop loss. Horizon 1 only.
  Largest position on one coin: $300.
  Most you hold across coins: 2 times your balance.
  Daily loss stop: 5% of the balance in a UTC day closes everything.
  Horizon: 1, scalper. The agent follows our short-term calls. Each is held under its take profit and stop loss, at the call's distances from your own average entry: the agent adds by your add rule when our algorithm repeats the call, moves its stop by your moving stop, turns when the call turns, and closes when the call ends.
  Coins: BTC, ETH, HYPE, LIT, SOL, ZEC. Any other coin is not opened, and what is held of it is closed.
  Activity allowed: any (0 to 100). The agent opens at any hour, busy or quiet.
  Lowest confidence: 0.52. A call's confidence is the chance that it wins, as our model measured it when the call opened. The agent opens a call only at 0.52 or more; what it holds is kept. The standard is 0.52, about two calls a day; 0.50 opens every call. Few calls are over 0.56 and almost none reach 0.60. In our test on history calls at 0.53 or more did not win more often than those at 0.52.
  With $1,000, a call at confidence 0.52 with its stop loss 2% away opens $300 of Bitcoin; if that stop loss fills it loses $6.00, 0.60% of the balance.
```

What the choices mean: [Sizing](../sizing.md) and [Limits and safety switches](../limits.md).

## 2. Check the setup

```sh
fuze check
```

Everything should say `[ok]` except `[NO] Agent is running`, because it is not running yet.

## 3. Start the agent

In its own terminal window:

```sh
fuze run
```

With the settings above, on Lighter, while our algorithm calls a Bitcoin short and a LIT long, its log reads like this:

```text
FUZE agent (simulated account, no real money, as on Lighter). Ctrl+C to stop.
... Protected BTC -0.003299 (call 4411): take profit 89577, stop loss 91849.8.
... Protected LIT +115.830116 (call 4412): take profit 2.62906, stop loss 2.56436.
... Following revision 57: the agent aims for BTC short $300 (call 4411, 0.3% of the balance at its stop loss), ETH none, HYPE none, LIT long $300 (call 4412, 0.3% of the balance at its stop loss), SOL none, ZEC none. Cut to your cap of $300 per position.
... Following revision 57; nothing to change.
```

Leave it running. Ctrl+C stops it; positions stay as they are.

## 4. See what it holds and why

In another terminal:

```sh
fuze status
```

```text
Mode: simulation (a simulated account, no money)
Exchange: Lighter
Agent: running, last step 1 s ago
Balance: $999.87
Positions (what the agent aims for at your settings, and what you hold):
  BTC: the agent aims for short $300, you hold short $300
  LIT: the agent aims for long $300, you hold long $300
Take profit and stop loss (each call held): BTC -0.00329852, take profit 89,577.04, stop loss 91,849.81, LIT +115.83, take profit 2.63, stop loss 2.56
Signal: revision 57, live; our own account trades practice money (paper). Why (data from the server): Our algorithm calls a short on Bitcoin (call 4411, confidence 0.54, made twice): ...
Our calls: BTC short (call 4411, confidence 0.54, made 2 times), LIT long (call 4412, confidence 0.52, made once). You allow confidence 0.52 or more.
Activity now (0 is a coin's quietest hour of its last six days, 100 its busiest): BTC 58, ETH 41, HYPE 23, LIT 9, SOL 64, ZEC 37. You allow 0 to 100.
Last step: Following revision 57; nothing to change.
Pause: off. Flatten: off.
Sizing:
  ...
```

Per coin it shows what the agent aims for at your settings and what you hold, in dollars; our calls as the signal
carries them; and each call it skips or waits for, because of your coins, your activity allowed, your lowest confidence, a stop loss too far
from its price or your add rule, and each coin the exchange does not list. Here both entries are cut to your cap of
$300 per position: with nothing else held, a cap per position cuts an entry to it (see
[How following works](../following.md#4-size-each-entry)).

## 5. Try the safety switches

```sh
fuze pause      # hold, no new orders
fuze resume     # undo: type RESUME
fuze flatten    # close everything and stay out
fuze unflatten  # undo, type UNFLATTEN: it follows again
```

## Next

- Connect your AI coding tool: [Using it from an AI coding tool](../ai-tools/README.md).
- Leave it running for a few days and compare with the public record. When you understand what you see, read
  [The three modes](../modes/README.md) and your exchange's page: [Lighter](../../lighter-setup.md) or
  [Hyperliquid](../../hyperliquid-setup.md).
