# The three modes

This section explains the agent's three modes (where it trades, with what money), what each needs, what each risks,
and how you move between them.

## At a glance

| | simulation | testnet | mainnet |
|---|---|---|---|
| Where | A simulated account on your computer | The exchange's test network | The exchange |
| Money | None | The exchange's test money | **Real** |
| Needs | Nothing | The `[mcp,lighter]` or `[mcp,hyperliquid]` extras ([Install](../start/install.md#the-extras)), a testnet account and API key on that exchange | The same on mainnet, plus a passed testnet rehearsal on that exchange, on this machine with this version, confirmed by its testnet, and FUZE's proven calls in profit after costs by more than luck explains |
| Risks | Nothing | Test money only | **Everything on the mainnet account the agent trades** |
| Switch to it | `fuze mode simulation` | `fuze mode testnet`, type `RAISE` | `fuze mode mainnet`, type `RAISE` and `REAL MONEY` |

## The exchange

The agent trades on Lighter (the standard) or on Hyperliquid; the calls are the same on both. `fuze init` asks which
first, and `fuze exchange` shows it. To change it, be in simulation with the agent stopped:
`fuze exchange lighter` or `fuze exchange hyperliquid`. An agent set up before 0.27.0 stays on Lighter. Each exchange has
its own account and key. Hyperliquid takes a trading fee, which the simulation and the lock on real money count. Step by
step: [Lighter account and API key](../../lighter-setup.md),
[Hyperliquid account and API wallet](../../hyperliquid-setup.md).

## The guided way

```sh
fuze go-live
```

One command walks through everything below in order: a testnet account and key, the rehearsal, a mainnet account and
key, the switch. It skips what is already done, so you can stop at any question and run it again. See
[fuze go-live](../commands.md#fuze-go-live). The rest of this section is the same path by hand.

## The order to go in

1. **Simulation**: watch the agent follow the live signal with no money.
2. **Testnet, small sizes**: the same orders on the exchange's test network. `fuze rehearse` runs the whole order path once
   (open, emergency stop, take profit and stop loss, cancel both, close) and records it.
3. **Mainnet**: only after you have watched testnet work and accept that you can lose everything you put on that
   account, and only once FUZE's own proven calls have made money after costs by more than luck explains (`fuze mode`
   shows the figures; see [The record's lock](rehearsal.md#the-records-lock)). Each new version of FUZE asks for a
   new testnet rehearsal before mainnet unlocks again.

> **Warning:** on mainnet the protection for your money is on the exchange side: an account of its own holding only
> what you can lose, and on Lighter an API key restricted to the markets of the coins you follow (Hyperliquid's API
> wallets cannot be restricted to markets). See [Security model](../security.md).

## Rules that apply to every switch

- Only in a terminal, typed by you: never through the MCP server or an AI tool.
- The agent must be stopped.
- Nothing may be open in the current mode, and a mode change never strands a position: `fuze mode` closes simulated
  positions by itself and, on the exchange, closes what is open with market orders once you type `CLOSE`.
  Anything else typed there leaves everything as it is.
- An exchange account that already holds positions or orders FUZE did not open is refused: give FUZE an account of its
  own.
- Moving toward real money asks you to type `RAISE`; mainnet also `REAL MONEY`.

## What is remembered

Your account numbers or addresses, the API keys and the rehearsal stay on this computer when you change the mode. Going
from real money back to simulation and to real money again asks for the confirmations only (and asks the exchange's
testnet to confirm the rehearsal again). Your simulated account keeps its balance while you are away. What does not
carry over: a new version of FUZE asks for a new rehearsal, and so does another computer. A rehearsal counts only for
the exchange it ran on; each exchange keeps its own record.

## Any mode can follow any source

Because the signal carries no size, a follower in any mode can follow the calls, whichever mode our own account (the
one our standard agent trades) runs in (`source`: `paper`, `testnet` or `mainnet`). When your mode risks more real money than our
account (for example, real money while our account trades practice money), `fuze status`, `fuze check` and the MCP
`status` tool say so in plain words. Our account trades practice money.

## The same rules everywhere

Your sizing, cap per position, exposure cap, daily loss stop and stale-signal setting work the same in every mode.

## Pages

- [Simulation](simulation.md)
- [Testnet](testnet.md)
- [Lighter account and API key](../../lighter-setup.md)
- [Hyperliquid account and API wallet](../../hyperliquid-setup.md)
- [The rehearsal and the mainnet lock](rehearsal.md)
- [Mainnet](mainnet.md)
