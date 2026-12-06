# First run in simulation

This page sets your sizing, starts the agent on a simulated $1,000 account, and shows you how to read what it does. No
exchange, no key, no money.

## 1. Choose how big your positions are

```sh
fuze init
```

It asks where to trade (press Enter to keep `simulation`), whether your agent is a scalper or slow (its horizon, 1 to
10; see [Limits](../limits.md#horizon)), your risk per trade (how much of your balance one entry may lose at its stop
loss; see [Sizing](../sizing.md)), your adds per call, three limits, your coins, and the lowest and highest activity at
which the agent opens (see [Limits](../limits.md#activity-allowed)); Enter keeps each default (horizon 1,
the scalper). Or give the answers as flags:

```sh
fuze init --yes --horizon 1 --risk-per-trade 0.5 --max-position-usd 300 --max-x 2 --daily-loss 5
```

It prints your sizing in words, with a worked example:

```text
Your sizing, shown on a $1,000 balance:
  Risk per trade: 0.5%. An entry loses about 0.5% of your balance if its stop loss fills, at confidence 0.50; at 0.60 or more twice that, 1%. The signal carries no size: the agent sizes each entry from this, the call's stop loss and your balance.
  Adds per call: up to 4 adds per call. When our account adds to a call, the agent adds one entry too, sized the same way, while it follows that call at horizon 1.
  Largest position on one coin: $300.
  Most you hold across coins: 2 times your balance.
  Daily loss stop: 5% of the balance in a UTC day closes everything.
  Horizon: 1, scalper. Each call is held as our account holds it, under our take profit and stop loss as they move: the agent adds when we add (up to your adds per call), turns when we turn, and closes when we close.
  Coins: BTC, ETH, HYPE, LIT, SOL. Any other coin is not opened, and what is held of it is closed.
  Activity allowed: any (0 to 100). The agent opens at any hour, busy or quiet.
  With $1,000, a call at confidence 0.55 with its stop loss 1% away opens $300 of Bitcoin ($750 before your caps); if that stop loss fills it loses $3.00, 0.30% of the balance.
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

With the settings above, while our account holds a Bitcoin short and a LIT long, its log reads like this:

```text
FUZE agent (simulated account, no real money). Ctrl+C to stop.
... Protected BTC -0.003299 (call 4411): take profit 90500, stop loss 91400.
... Protected LIT +115.830116 (call 4412): take profit 2.64, stop loss 2.564.
... Following revision 57: the agent aims for BTC short $300 (call 4411, 0.15% of the balance at its stop loss), ETH none, HYPE none, LIT long $300 (call 4412, 0.3% of the balance at its stop loss), SOL none. Cut to your cap of $300 per position.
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
Agent: running, last step 1 s ago
Balance: $999.87
Positions (what the agent aims for at your settings, and what you hold):
  BTC: the agent aims for short $300, you hold short $300
  LIT: the agent aims for long $300, you hold long $300
Take profit and stop loss (each call held): BTC -0.00329852, take profit 90,500.00, stop loss 91,400.00, LIT +115.83, take profit 2.64, stop loss 2.56
Signal: revision 57, live, from our practice money (paper) account. Why (data from the server): We hold a short on Bitcoin (call 4411, confidence 0.55, 2 entries): ...
Our calls: BTC short (call 4411, confidence 0.55, 2 entries), LIT long (call 4412, confidence 0.60, 1 entry)
Activity now (0 is a coin's quietest hour of its last six days, 100 its busiest): BTC 58, ETH 41, HYPE 23, LIT 9, SOL 64. You allow 0 to 100.
Last step: Following revision 57; nothing to change.
Pause: off. Flatten: off.
Sizing:
  ...
```

Per coin it shows what the agent aims for at your settings and what you hold, in dollars; our calls as the signal
carries them; and each call it skips or waits for, because of your coins, your activity allowed, a stop loss too far
from the price or your adds per call, and each coin the exchange does not list. Here both entries are cut to your cap of
$300 per position (see [How following works](../following.md)).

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
  [The three modes](../modes/README.md).
