# First run in simulation

This page chooses your exchange, your markets and your sizing, starts the agent on a simulated $1,000 account, and shows you
how to read what it does. No exchange account, no key, no money.

## 1. Choose your exchange, your markets and how big your positions are

```sh
fuze init
```

It asks these questions, one at a time. Press Enter to keep the value in brackets: that is the standard.

| Question | Standard | More |
|---|---|---|
| Where to trade: `lighter` or `hyperliquid`. The signal is the same on both; Hyperliquid takes a trading fee | `lighter` | [Hyperliquid](../../hyperliquid-setup.md#before-you-choose-it) |
| With which money | `simulation` | [The three modes](../modes/README.md) |
| Scalper or slow: horizon 1 follows our short-term calls, 10 our slow calls | 1 | [Limits: Horizon](../limits.md#horizon) |
| Risk per trade: how much of your balance one entry may lose at its stop loss | 2% | [Sizing](../sizing.md) |
| Adds per call | 3 | [Sizing: Adds](../sizing.md#adds) |
| Three limits: the largest position on one market, the most across all markets, the daily loss stop | none, 3 times your balance, 10% | [Limits](../limits.md) |
| **Which markets to follow** | the six coins | Just below |
| The lowest and highest activity at which the agent opens | 0 and 100 (any hour) | [Limits: Activity allowed](../limits.md#activity-allowed) |
| The lowest confidence at which the agent opens a call | 0.51 | [Limits: Lowest confidence](../limits.md#lowest-confidence) |

**Your markets.** Enter follows the six coins: Bitcoin, Ether, HYPE, LIT, Solana and Zcash. Type `all,commodity,index` to
follow gold, silver, oil and the Nasdaq 100 too, or only the coins you want, such as `BTC,ETH`. `commodity` and `index` are
types: a type includes every market of it that our signal carries later. The price of such a market can jump past your stop
loss when the exchange behind it opens again after a night or a weekend, so all of them together are held at no more than
1 times your balance. You can change your choice at any time with `fuze limits --markets`: see
[Limits: Markets](../limits.md#markets).

Or give the answers as flags (add `--markets all,commodity,index` for more than the six coins):

```sh
fuze init --yes --exchange lighter --horizon 1 --risk-per-trade 0.5 --max-position-usd 300 --max-x 2 --daily-loss 5
```

Without `--exchange` it is Lighter. To change it later, in simulation with the agent stopped: `fuze exchange
hyperliquid`.

It prints your sizing in words, with a worked example:

```text
Your sizing, shown on a $1,000 balance:
  Risk per trade: 0.5%. An entry loses about 0.5% of your balance if its stop loss fills, times a factor by the call's confidence: 0.3% at 0.51 (the standard lowest confidence), 0.6% at 0.52, 1% at 0.60 or more, and only 0.125% at 0.50. The signal carries no size: the agent sizes each entry from this, the call's stop loss and your balance.
  Adds per call: up to 3 adds per call. When our algorithm makes a call again, the agent adds one entry, sized the same way, only when its position is at a loss from its own average entry, never in profit. Horizon 1 only. After an add at a loss the take profit and stop loss move out with the average.
  Moving stop: on. Once a position is 50 bps in profit from its own average entry, its stop loss keeps 25 bps of profit; at 80 bps it keeps 50; then every 30 bps further it keeps 30 more. It never moves back. A call opened in a busy, fast market (its activity and speed both 50 or more) has none: it keeps its take profit and stop loss. Horizon 1 only.
  Largest position on one market: $300.
  Most you hold across all markets: 2 times your balance.
  Daily loss stop: 5% of the balance in a UTC day closes everything.
  Horizon: 1, scalper. The agent follows our short-term calls. Each is held under its take profit and stop loss, at the call's distances from your own average entry: the agent adds by your add rule when our algorithm repeats the call, moves its stop by your moving stop, turns when the call turns, and closes when the call ends.
  Markets: BTC, ETH, HYPE, LIT, SOL, ZEC. Any other market is not opened, and what the agent holds of it is closed.
  Activity allowed: any (0 to 100). The agent opens at any hour, busy or quiet.
  Lowest confidence: 0.51. A call's confidence is the chance that it wins, as our model measured it when the call opened. The agent opens a call only at 0.51 or more; what it holds is kept. The standard is 0.51, about five calls a day on the six coins; 0.50 opens every call. Few calls are over 0.56 and almost none reach 0.60. In our test on history calls at 0.53 or more did not win more often than those at 0.52.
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
... Protected BTC -0.003299 (call 4411): take profit 89122.1, stop loss 92759.7.
... Protected LIT +115.830116 (call 4412): take profit 2.64206, stop loss 2.53845.
... Following revision 57: the agent aims for BTC short $300 (call 4411, 0.6% of the balance at its stop loss), ETH none, HYPE none, LIT long $300 (call 4412, 0.6% of the balance at its stop loss), SOL none, ZEC none. Cut to your cap of $300 per position. No moving stop on the Bitcoin call 4411: it opened in a busy, fast market (activity 71, speed 88, both 50 or more).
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
Balance: $999.94
Positions (what the agent aims for at your settings, and what you hold):
  BTC: the agent aims for short $300, you hold short $300
  LIT: the agent aims for long $300, you hold long $300
Take profit and stop loss (each call held): BTC -0.00329852, take profit 89,122.09, stop loss 92,759.72, LIT +115.83, take profit 2.64, stop loss 2.54
Signal: revision 57, live; our own account trades practice money (paper). Why (data from the server): Our algorithm calls a short on Bitcoin (call 4411, confidence 0.54, made twice): ...
Our calls: BTC short (call 4411, confidence 0.54, made 2 times), LIT long (call 4412, confidence 0.52, made once). You allow confidence 0.51 or more.
Our calls on types of market you do not follow: 1, left out here (`fuze limits --markets` adds a type).
Activity now (0 is a market's quietest hour of its last six days, 100 its busiest): BTC 58, ETH 41, HYPE 23, LIT 9, SOL 64, ZEC 37. You allow 0 to 100.
Last step: Following revision 57; nothing to change.
Pause: off. Flatten: off.
Sizing:
  ...
```

Per market it shows what the agent aims for at your settings and what you hold, in dollars (shortened here: a line for each
of the other four coins says none); our calls as the signal carries them; and each call it skips or waits for, with the
reason. Here the Bitcoin entry, which asked for $350, is cut to your cap of $300 per position (see
[How following works](../following.md#4-size-each-entry)), and one call is on a type of market this agent does not follow:
the long on gold.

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
