# Files it keeps

This page lists the files the agent keeps in its folder, `~/.fuze` (or `FUZE_HOME`), and what each one is for. The
folder is private to your user. No file in it is sent anywhere; the reports the agent sends are listed in
[What your agent reports](sharing.md).

| File | What it holds | Modes |
|---|---|---|
| `config.json` | Your exchange, mode, sizing, limits, Lighter account and key indexes, Hyperliquid account addresses, and public or private with your handle. No secret | All |
| `status.json` | What the agent last did: balance, positions, what it aims for per market, the latest signal, its reason, flags | All |
| `trades.jsonl` | One line per order or fill, with explorer links on an exchange (on Hyperliquid to the account's page: an order has no page of its own there) | All |
| `state.json` | The agent's memory between steps: the revision it follows, the call it holds on each market (its horizon, adds and loss at the stop, which the local page shows; whether it is a slow call), the calls passed over for lack of room under your caps, what it last set, the day's starting balance | All |
| `markets.json` | The markets outside the six coins your agent follows, as the signal described them, so that a position on one is known right after a restart. Only when you follow a type | All |
| `guard.json` | The timestamp of the newest signal accepted (the replay guard) | All |
| `agent.lock` | Held while `fuze run` runs, so a second agent refuses to start | All |
| `agent.key` | The agent's own signing key for its reports, made on first use. Readable by you only, never printed. Moving it away gives the agent a new id | All |
| `report.json` | The last report's counter, so it only goes up across restarts | All |
| `equity.json` | The result index the reports carry, so a restart continues it | All |
| `PAUSE`, `FLATTEN` | Present while pause or flatten is on | All |
| `ui.json` | The local page's port while `fuze ui` runs | All |
| `dry.json` | The simulated account | Simulation |
| `pending.json` | An order in flight, written before it is sent, so a restart never sends it twice | Testnet, mainnet |
| `lighter-testnet.json`, `lighter-mainnet.json` | The take profit and stop loss the agent placed on Lighter. On Hyperliquid no file: what rests is read back from the exchange | Testnet, mainnet |
| `lighter-testnet-guards.json`, `lighter-mainnet-guards.json` | The emergency stops the agent placed on Lighter | Testnet, mainnet |
| `lighter-testnet-leverage.json`, `lighter-mainnet-leverage.json` | The leverage the agent set on each Lighter market (market, leverage, account index, transaction), so it is sent once | Testnet, mainnet |
| `rehearsal.json` (Lighter), `hyperliquid-rehearsal.json` | The last testnet rehearsal on that exchange: each step's result, the exchange, the testnet account and key index (Hyperliquid: the account's and API wallet's addresses), time, version, machine and each order's transaction hash (Hyperliquid: client order id), which `fuze mode mainnet` asks that testnet to confirm | Testnet, mainnet |
| `keys.json` | Where each key is kept (keyring or file), never the key | Testnet, mainnet |
| `lighter-testnet.key`, `lighter-mainnet.key`, `hyperliquid-testnet.key`, `hyperliquid-mainnet.key` | The API key (Hyperliquid: the API wallet's private key), only when there is no OS keyring. Readable by you only | Testnet, mainnet |

## Rules

- Do not edit `config.json`, `state.json`, `pending.json` or a rehearsal file by hand: use the `fuze` commands. Your AI
  tool must not edit them either; `AGENTS.md` forbids it.
- `fuze mode` deletes `state.json` and `pending.json` when switching, because notes about one account mean nothing on
  another.
- To reset the simulated account, stop the agent and delete `dry.json`.
