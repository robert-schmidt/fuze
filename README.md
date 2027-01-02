<p align="center"><a href="https://fuze.trade"><img src=".github/readme/banner.png" alt="FUZE: signed calls on onchain markets, followed by a free, open-source agent. fuze.trade" width="100%"></a></p>

# FUZE agent

<!-- mcp-name: trade.fuze/fuze -->

[![Release](https://img.shields.io/github/v/release/robert-schmidt/fuze)](https://github.com/robert-schmidt/fuze/releases)
[![License: MIT](https://img.shields.io/github/license/robert-schmidt/fuze)](LICENSE)
[![Python 3.10 or newer](https://img.shields.io/badge/python-3.10%2B-blue)](pyproject.toml)

**FUZE publishes signed trading calls on onchain markets. This agent runs on your computer and follows them on your own
account, inside the limits you set.**

- **Ten markets.** Bitcoin, Ether, HYPE, LIT, Solana, Zcash, gold, silver, WTI oil and the Nasdaq 100, all as onchain
  perpetual futures: contracts that follow a price, never expire and trade around the clock.
- **Free.** The signal is public, the agent is open source, and FUZE takes no fee and no share. Your exchange's fees are
  your own.
- **Starts with practice money.** A simulated $1,000 account on your computer: no exchange account, no key, no money.
- **Your keys stay on your computer.** FUZE never holds your keys or your money.

> [!WARNING]
> Futures use leverage: you can lose everything you put in, and fast. The calls can lose, and so can you. This is not
> financial advice. Read the [risks](#risks).

<p align="center"><a href="https://fuze.trade"><img src=".github/readme/site-home.png" alt="The fuze.trade homepage: the calls open now, each a line from the price it was called at towards its take profit or its stop loss" width="100%"></a></p>

[Website](https://fuze.trade) · [Documentation](https://docs.fuze.trade) · [Every call and its result](https://fuze.trade/calls) · [Changelog](CHANGELOG.md)

## Quick start

It takes about five minutes, on macOS or Linux. On Windows it runs inside WSL, Microsoft's own Linux for Windows:
[set that up first](docs/agent/start/install.md#windows).

### Ask your AI coding tool

Paste this into Claude Code, Codex, Cursor, GitHub Copilot or any coding tool that can run commands:

```text
Install the FUZE agent from https://github.com/robert-schmidt/fuze and set it up in simulation. Follow the AGENTS.md in that repository.
```

It installs the agent, asks where you want to trade, which markets to follow and how big your positions should be, and
connects itself to it. [AGENTS.md](AGENTS.md) tells it how, and what it must leave to you: your keys, the mode, and
anything that raises your risk.

### Or type the commands

You need `git` and [uv](https://docs.astral.sh/uv/), a free installer that also fetches the right Python.

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh     # uv, if you do not have it; then open a new terminal
uv tool install "fuze-agent[mcp] @ git+https://github.com/robert-schmidt/fuze"
fuze init          # asks the exchange, the mode, your sizing and your markets; Enter keeps the standard each time
fuze run           # starts following on the simulated account; leave it open, Ctrl+C stops it
```

In a second terminal:

```sh
fuze status        # what it holds and why
fuze check         # checks your setup
fuze ui --open     # the same on a page, on this computer only
```

Install FUZE only from `github.com/robert-schmidt/fuze`, with that address in the command.
[The install guide](docs/agent/start/install.md) explains each step, what to do when one fails, pipx, updating and
removing. To read the code before you run it, [install from a clone](docs/agent/start/install.md#a-clone-you-read-first).

## How it works

```mermaid
flowchart LR
  A["Our algorithm calls<br>long or short"] --> B["Signed message<br>from fuze.trade"]
  B --> C{"Your agent:<br>real and fresh?"}
  C -- no --> X["Dropped"]
  C -- yes --> D{"Your settings:<br>follow it? how big?"}
  D -- no --> Y["Skipped, and<br>it says why"]
  D -- yes --> E["Order on<br>your account"]
```

1. **The signal.** Our algorithm calls a market long (the price will rise) or short (it will fall). Each call has a take
   profit and a stop loss, both 2% from its price: it ends at whichever comes first, or after 24 hours. One call is open
   per market. Its opening, its end and its result are [public](https://fuze.trade/calls), time-stamped in a Bitcoin block.
2. **The check.** The agent accepts a message only when its signature matches the key built into the code, and when it is
   new and at most a minute old. Anything else is dropped.
3. **The decision.** The signal carries no amounts. Your agent decides by your settings whether to open, add, turn or
   close, and how big.
4. **The order.** It trades on your exchange account and places its own take profit and stop loss there, so they work when
   the agent is off. In simulation the same happens on the simulated account, while the agent runs.

Each call carries a **confidence**: the chance that it wins, as our model measured it when the call opened. It is an
estimate close to a coin flip, and no promise. The standard agent opens calls at 0.51 or more: about five a day on the six
coins. The signal also carries **slow calls** on the six coins, held for days to weeks; you follow those instead with
horizon 10.

In detail: [the signal](docs/signal/README.md), [how following works](docs/agent/following.md),
[the protocol](docs/PROTOCOL.md).

## Choose your markets

The agent follows the six coins at first. You add the other markets by type:

| What you want to follow | Setting |
|---|---|
| The six coins: Bitcoin, Ether, HYPE, LIT, Solana, Zcash (the standard) | `--markets all` |
| Some of the coins | `--markets BTC,ETH` |
| All ten markets | `--markets all,commodity,index` |
| The coins, gold, silver and oil | `--markets all,commodity` |
| The coins and the Nasdaq 100 | `--markets all,index` |

Use it with `fuze init`, or later with `fuze limits --markets all,commodity,index`, which asks you to type `RAISE` because
it adds risk. Before you choose a type, know that:

- It includes **every market of that type the signal carries later**, without asking you again.
- All markets outside the six coins together are held at no more than 1 times your balance. At the standard settings one call
  at confidence 0.52 fills that, and while it is open, calls on the others are skipped. A lower risk per trade leaves room
  for more of them.
- They trade around the clock, but the exchange behind gold, oil or the Nasdaq 100 closes at night and on weekends.
  When it opens again, the price can jump, past your stop loss too.
- What you hold yourself in such a market on the same account is taken for the agent's and closed: give the agent an
  account of its own.

The list of markets changes over time: [the markets the signal carries](docs/signal/README.md#the-markets-it-carries),
[more on types](docs/agent/limits.md#other-markets-by-type).

## The three modes

| Mode | Money | What it needs |
|---|---|---|
| `simulation` (the start) | none: a simulated $1,000 account on your computer | nothing |
| `testnet` | your exchange's test money | a testnet account and API key, and the exchange's signing library ([how to add it](docs/agent/start/install.md#the-extras)). Gold, silver, oil and the Nasdaq 100 do not trade there |
| `mainnet` | **real money** | the same on the real exchange, and a passed `fuze rehearse` on testnet, on this computer, with this version |

Stay in simulation until you understand what you see, then use testnet with small sizes. Real money is your own choice
after that: `fuze go-live` asks for each step in turn, and you confirm by typing `RAISE` and `REAL MONEY`. Only you can
change the mode or enter a key, in your own terminal. More: [the three modes](docs/agent/modes/README.md).

You choose the exchange when you set up; the signal is the same on both.

| | [Lighter](docs/lighter-setup.md) (the standard) | [Hyperliquid](docs/hyperliquid-setup.md) |
|---|---|---|
| Trading fee on an order's value, to open and again to close | none on a Standard account | 0.045% on the six coins; 0.009% on silver, oil and the Nasdaq 100; 0.09% on gold |
| Your key | an API key you can restrict to chosen markets | an API wallet's key: it cannot withdraw, and can trade every market |

Hyperliquid's terms exclude persons in the United States and Ontario, Canada, among others.

## The settings people change most

`fuze init` asks for them. `fuze limits` shows them in plain words and changes them.

| Setting | Flag | Standard | What it does |
|---|---|---|---|
| Risk per trade | `--risk-per-trade` | 2% | what one entry loses at its stop loss, times a factor for the call's confidence: 0.6 at 0.51, 1.2 at 0.52, at most 2 |
| Exposure cap | `--max-x` | 3 | everything you hold together, as a multiple of your balance |
| Cap per position | `--max-position-usd` | off | the largest position on one market, in dollars |
| Daily loss stop | `--daily-loss` | 10% | after this loss in a day (UTC), everything closes until the next day |
| Adds per call | `--max-adds` | 3 | entries added when our algorithm makes a call again, only while your position is at a loss |
| Lowest confidence | `--confidence-min` | 0.51 | calls under it are not opened; 0.50 opens every call |
| Horizon | `--horizon` | 1 | 1 follows the short-term calls, 10 the slow calls on the six coins |
| Markets | `--markets` | the six coins | what the agent follows |

With $1,000 and the standard settings, a Bitcoin call at confidence 0.52 opens $1,200 of Bitcoin and loses $24 if its stop
loss fills.

Lowering a limit works at once. Anything that can raise your risk asks for the word `RAISE`. To stop, `fuze pause` holds
what you have and opens nothing new; `fuze flatten` closes everything and stays out. `fuze resume` and
`fuze unflatten` undo them; each asks you to type the word.
[Every setting](docs/agent/limits.md), [how sizes are worked out](docs/agent/sizing.md).

## Use it from your AI coding tool

After `fuze init`, one step connects your tool to the agent's MCP server (MCP is the standard way for an AI tool to call a
local program):

| Your tool | What to run |
|---|---|
| Claude Code | `claude mcp add fuze --scope user -- fuze mcp` |
| Codex | `codex mcp add fuze -- fuze mcp` |
| GitHub Copilot CLI | `copilot mcp add fuze -- fuze mcp` |
| OpenCode | `opencode mcp add --global fuze -- fuze mcp` |
| Gemini CLI | `gemini mcp add -s user fuze fuze mcp` |
| Devin Desktop (formerly Windsurf) | `devin mcp add -s user fuze -- fuze mcp` |
| Cursor | `fuze mcp-config --tool cursor` |
| VS Code with Copilot | `fuze mcp-config --tool copilot` |
| Claude Desktop | `fuze mcp-config --tool claude-desktop` |
| Antigravity, Cline, JetBrains, Kiro, Zed | `fuze mcp-config --tool antigravity` (or `cline`, `jetbrains`, `kiro`, `zed`) |

`fuze mcp-config` prints the settings and says where to paste them. Use it too when a one-line form does not find `fuze`.
Restart the tool and ask "What is the FUZE agent doing?": it should answer with your mode and balance.

Through this server a tool can **read the agent's state, pause it, close everything and lower limits**. It cannot place an
order, raise a limit, change the mode or see a key. [Each tool in detail](docs/agent/ai-tools/README.md),
[what you can say](docs/agent/ai-tools/what-to-say.md).

## The page on your computer

`fuze ui --open` shows what the agent holds, each call and what the agent does with it, your settings and your recent orders,
at http://127.0.0.1:3893. The page only reads, and only your own computer can open it.
[More about it](docs/agent/local-page.md).

<p align="center"><img src=".github/readme/agent-ui.png" alt="The agent's page on your own computer: whether it runs, in which mode, what it holds and the signal it follows" width="100%"></p>

## The Fellowship

The [FUZE Fellowship](https://fuze.trade/fellowship) lists the agents whose owners made them public, with their settings,
positions and results; the ones we run ourselves, on practice money, are marked. Yours joins when you type
`fuze share public`.

**Every agent reports its trades and results to our server**, private unless you choose public, and there is no off switch.
Sizes go as multiples of your balance and results in percent: never a dollar amount, your balance or a key. `fuze share`
prints the exact list, and so does [this page](docs/agent/sharing.md).

## Security

- The signing key is built into the code. A new one comes only with a new release.
- Your exchange key is typed by you, hidden, and kept in your system's keyring or in a file only you can read. Never paste
  a key into a chat.
- The signal carries no amounts and cannot loosen your limits.
- The typed confirmations stop mistakes, scripts and the MCP tools. **They do not stop a program that runs as you with shell
  access**, and it could also read your key. So give the agent an exchange account that holds only what you can lose, with a
  key that cannot withdraw (on Lighter: one restricted to the markets you follow), and give no AI tool unattended shell access on
  a computer that holds a real-money key.

The threat model, installs with pinned hashes and how to report a vulnerability: [SECURITY.md](SECURITY.md). In plain words:
[the security model](docs/agent/security.md).

## Develop and test

```sh
git clone https://github.com/robert-schmidt/fuze && cd fuze
python3 -m venv .venv
.venv/bin/pip install -e '.[test,lighter,hyperliquid]'
.venv/bin/python -m pytest -q
```

The tests use no network, no account and no key. The agent is in `src/fuze`, its documentation in `docs`, ready-made
settings for AI tools in `integrations`. What changed in each version: [CHANGELOG.md](CHANGELOG.md).

## Risks

- **The calls can lose, and so can you.** Most short-term trading rules we have tested lose money after costs. Past results
  promise nothing about the future.
- **Futures use leverage.** You can lose everything you put in, and faster than you expect.
- **A stop loss limits a loss; it does not guarantee a price.** In a fast move, or when a market jumps, it can fill far past
  its price or not at all.
- **Your result is your own.** It depends on your settings and your fills, and can be better or worse than the calls' own.
- **Software, servers, exchanges and networks fail.** Limits reduce losses; they do not prevent them.
- Use only money you can afford to lose completely. Nothing here is financial advice.

All of them: [Risks, plainly](docs/risks.md).

## License

[MIT](LICENSE). FUZE is not affiliated with Lighter, Hyperliquid or any exchange or AI tool named here.
