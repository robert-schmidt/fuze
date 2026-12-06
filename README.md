<p align="center"><a href="https://fuze.trade"><img src=".github/readme/banner.png" alt="FUZE: a signed crypto futures signal, followed by a free, open-source agent. fuze.trade" width="100%"></a></p>

# FUZE agent

<!-- mcp-name: trade.fuze/fuze -->

**F**utures signals, **U**ser-side, **Z**ero-custody **E**xecution.

**Vibe trading, with your limits.** Tell your AI coding tool (Claude Code, Codex, GitHub Copilot, Cursor and others),
in plain words, "follow the FUZE signal with 5% of my balance". It installs and sets up this agent for you, on your
machine and your own account. Your limits stay yours: you can raise or lower them at any time, yourself or by asking
your AI tool (a raise is confirmed with `RAISE`). FUZE's MCP server can only lower them and stop the agent. The mode
(simulation, test money, real money) and your exchange key are typed by you in your own terminal. Those typed steps stop the MCP tools, scripts and mistakes, not a program that already runs
as you with shell access: see [What the confirmations protect against](#what-the-confirmations-protect-against).
No promise of profit: the signal is one account's trading, and that account can lose.

A FUZE server publishes, signed, the position that our own trading account holds on Bitcoin, Ether, HYPE, LIT
and Monero (XMR) perpetual futures: short-term trades, one per coin at most, each with its take profit, stop loss and risk score. This agent checks every message against a key built into the code, and follows that position on **your**
account at the size, limits and horizon **you** set: from 1, the scalper, which holds each trade as we do, to 10,
slow, which holds it longer under a take profit and stop loss further out. Nobody else holds your keys or your money. The AI tool watches and
controls the agent through an MCP server that can only make things safer.

FUZE is not affiliated with Lighter or with any exchange or AI tool named here.

## See it live

The first three are on [fuze.trade](https://fuze.trade), updated every few seconds; the last one is your agent's own page.

<p align="center"><a href="https://fuze.trade"><img src=".github/readme/site-home.png" alt="The fuze.trade homepage: a signed crypto futures signal you follow with your own keys" width="100%"></a></p>

**The account the signal comes from.** Every position, its size as a multiple of the balance, its take profit and stop
loss, its risk score and its result so far, with every order time-stamped in a Bitcoin block. Practice money for now,
at a real exchange's prices.

<p align="center"><a href="https://fuze.trade/#account"><img src=".github/readme/site-account.png" alt="The account right now: open positions with size, entry, take profit, stop loss, risk and result" width="100%"></a></p>

**The Fellowship.** Every agent that its owner made public, with its mode, its limits and its result, reported by the
agent itself. Yours can join with `fuze share public`.

<p align="center"><a href="https://fuze.trade/fellowship"><img src=".github/readme/site-fellowship.png" alt="The FUZE Fellowship: public agents with their mode, limits, coins and result" width="100%"></a></p>

**Your agent, on your computer.** `fuze ui --open` shows what it holds, the signal it follows and its signature check,
and your limits in plain words. The page only reads: every change is a command you type. See [The local page](#the-local-page).

<p align="center"><img src=".github/readme/agent-ui.png" alt="The agent's local page: running in simulation, long Bitcoin following the signal, with its take profit and stop loss" width="100%"></p>

## Where it trades

| Mode | Where it trades | How it unlocks |
|---|---|---|
| `simulation` (default) | a simulated $1,000 account on your computer, no money | on from the start |
| `testnet` | Lighter's test exchange, test money | your testnet API key (`fuze keys testnet`), then `fuze mode testnet` |
| `mainnet` | Lighter, **real money** | locked on each machine until that machine passed `fuze rehearse` on testnet, for each new version, and while no more than half of FUZE's proven trades have won |

Lighter describes itself as "a zero-knowledge rollup on top of Ethereum" that "generates ZK proofs of all operations
including order matching and liquidations" (https://lighter.xyz). A standard account pays no trading fee on regular
orders (https://docs.lighter.xyz/trading/trading-fees.md).

Start in simulation, then testnet with small sizes, and watch it; mainnet after that. The signal server is
https://fuze.trade (`/v3/signal`, `/v3/stream`; agent 0.7.0 and later read version 3 only, older agents keep reading `/v2/signal` or `/v1/signal`); the code is at https://github.com/robert-schmidt/fuze.

## Three modes

The signal is the same in every mode: per coin, our position divided by our balance (`x`). Because it is a ratio, any
mode follows any of our accounts (`source` in the signal: our practice account `paper`, `testnet` or `mainnet`). When
your mode risks more real money than the account you follow, for example real money following our practice account,
`fuze status`, `fuze check` and the MCP `status` tool say so in plain words.

| | simulation | testnet | mainnet |
|---|---|---|---|
| Money | none | Lighter test money | **real** |
| Needs | nothing | the `lighter` extra (below), a Lighter testnet account and API key | the same on mainnet, plus a passed testnet rehearsal on this machine, confirmed by Lighter testnet, and more than half of FUZE's proven trades won |
| Switch to it | `fuze mode simulation` | `fuze mode testnet`, type `RAISE` | `fuze mode mainnet`, type `RAISE` and `REAL MONEY` |

- **Choosing**: `fuze init` asks the mode (Enter keeps simulation). Later, `fuze mode` shows it and `fuze mode testnet`
  changes it. Only in a terminal; never through the MCP server or an AI tool. The agent must be stopped. Nothing is
  left open in the mode you leave: simulated positions are closed by the switch, and on Lighter it closes them with
  market orders once you type `CLOSE`.
- **The guided way to real money**: `fuze go-live` asks for each thing in turn (a Lighter testnet account and key, the
  rehearsal, a mainnet account and key, the switch) and skips what is done. Keys, account numbers and the rehearsal
  stay on this computer, so `fuze mode simulation` and `fuze mode mainnet` then move you back and forth.
- **Keys**: `fuze keys testnet` (or `mainnet`) asks your Lighter account index, the API key's index and the API key
  itself (80 hexadecimal characters), hidden as you type; a key of the wrong shape is refused and nothing is saved. The key goes into your OS keyring (with the `keyring` package) or else a file only you can
  read in `~/.fuze`. It is never printed, logged, shown to an AI tool, or accepted as a command-line argument. Use an
  API key restricted to the markets of the coins you follow (BTC, ETH, HYPE, LIT, XMR), on a sub-account holding only what you can lose:
  [docs/lighter-setup.md](docs/lighter-setup.md).
- **The rehearsal** (`fuze rehearse`, testnet): opens a small Bitcoin position, places the emergency stop for one
  half and a take profit and stop loss for the other, cancels them and closes the position, confirming every step by
  reading the account, and
  records the account, key index, time, version and each order's transaction hash. Mainnet stays locked until this
  passed on this machine with this version of FUZE: each version changes code that sends orders, so a new version asks
  for a new rehearsal. `fuze mode mainnet` does not trust the record alone: it asks Lighter testnet whether those
  transactions exist, belong to your testnet account and key index, and are from the recorded time, and stays locked
  when testnet cannot confirm it (also when testnet is down).
- **The record's lock**: mainnet also stays locked until more than half of FUZE's own proven trades have won. A proven
  trade has its opening and its closing record time-stamped in a Bitcoin block. Every switch to mainnet (`fuze mode
  mainnet`, `fuze go-live`, `fuze init`) reads `proven` from https://fuze.trade/v1/record and checks the count itself
  before it asks you anything; when the record cannot be read, mainnet stays locked. `fuze mode` and the homepage
  show the live count. An agent already in mainnet keeps running, and leaving mainnet always works.
- **`fuze check`** in testnet or mainnet reads your key and account (balance, positions, protective orders) and sends
  no order.
- **Same rules everywhere**: your sizing, cap per position, exposure cap, daily loss stop and stale-signal behaviour work
  the same in every mode. On Lighter, in addition: after every order the agent reads the account back before doing
  anything else and never sends a blind second order; an order in flight is written to disk first, so a restart reads
  the account instead of sending it again; reductions are reduce-only; every market order has a worst price (0.5%
  past the signal's price to open, 2% to close); sizes and prices are rounded to the decimals and minimum order
  Lighter publishes; each trade rests under its own take profit and stop loss on the exchange, sized to it, re-placed
  when it changes and cancelled when it closes, and if the exchange does not show them, the trade is closed; anything
  no pair covers rests under an emergency stop about 20% from the price, moved with the price while a live signal is
  followed, so a position nobody is watching has an order behind it
  ([docs/agent/following.md](docs/agent/following.md#6-the-emergency-stop)).

## What it is not

- Not a fund and not custody: we never see your keys or your balance. Reading the signal needs no account and sends
  nothing. The agent reports its trades and results to our server (sizes as multiples of your balance, results in
  percent, no dollar amounts): private unless you choose public, with no off switch.
  [docs/agent/sharing.md](docs/agent/sharing.md) lists every field.
- Not advice. The signal is one account's position, and your agent follows it inside the limits you set. That account can lose, and so can yours.
- Not a promise of results. We make no performance claims.

## Install and set up

It takes about five minutes and needs no Python, no exchange account and no money: the agent starts on a simulated
account. There are two ways.

### The short way: ask your AI coding tool

Paste this sentence into Claude Code, Codex, Cursor, GitHub Copilot or any coding tool that can run commands:

```text
Install the FUZE agent from https://github.com/robert-schmidt/fuze and set it up in simulation. Follow the AGENTS.md in that repository.
```

It installs the agent, asks how big your positions should be, and connects itself to it. [AGENTS.md](AGENTS.md) tells
it how, and what it must leave to you: your keys, the mode, and anything that raises risk.

### By hand, step by step

Three programs are involved:

- **uv** is a free, open-source installer for programs written in Python, made by [Astral](https://docs.astral.sh/uv/).
  It fetches the right Python by itself, keeps FUZE in a folder of its own, away from the rest of your system, and
  gives you the command `fuze`.
- **git** is the standard program for downloading code. uv uses it to fetch FUZE from this repository.
- **FUZE** is the agent: the command `fuze`.

Install FUZE only from github.com/robert-schmidt/fuze, with that address in the command, as below.

**macOS and Linux**

1. Open a terminal. On a Mac: press Command + Space, type `Terminal`, press Return.
2. Install uv. Paste this line and press Return, then close the window and open a new one:

   ```sh
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

3. Install FUZE:

   ```sh
   uv tool install "fuze-agent[mcp] @ git+https://github.com/robert-schmidt/fuze"
   ```

If step 2 or 3 says curl or git is missing: on a Mac, a window offers to install the "command line developer tools"
(they contain git); click Install, wait until it has finished, and run the line again. On Ubuntu or Debian, run
`sudo apt update && sudo apt install -y curl git` first (Fedora: `sudo dnf install -y curl git`).

**Windows**

FUZE runs inside WSL, Microsoft's own Linux for Windows 10 and 11, not in PowerShell directly.

1. Open the Start menu, type `PowerShell`, right-click it and choose "Run as administrator". Run this, and restart
   the computer when it asks:

   ```powershell
   wsl --install
   ```

2. Open "Ubuntu" from the Start menu and choose a username and a password for Linux. Nothing shows while you type the
   password.
3. In the Ubuntu window, run `sudo apt update && sudo apt install -y curl git`, then follow the steps above from
   step 2. Every `fuze` command is typed in that window.

**Then, on every system**

```sh
fuze --version   # prints the version; "command not found"? run `uv tool update-shell` and open a new terminal
fuze init        # asks the mode and how big your positions should be; Enter keeps the safe choice each time
fuze run         # starts following on a simulated account; leave this window open, Ctrl+C stops it
```

And in a second terminal window:

```sh
fuze status      # what it holds and why
fuze check       # checks your setup
fuze ui --open   # a page with all of it, on this computer: http://127.0.0.1:3893
fuze share       # what the agent reports to our server; `fuze share public` lists it in the FUZE Fellowship
```

Last, connect your AI coding tool: one step per tool, in
[Use it from an AI coding tool](#use-it-from-an-ai-coding-tool). The same steps with more detail, and what to do when
one fails: [the install guide](https://docs.fuze.trade/agent/start/install.html).

### Other ways to install

With [pipx](https://pipx.pypa.io), if you already use it (Python 3.10 or newer):
`pipx install "fuze-agent[mcp] @ git+https://github.com/robert-schmidt/fuze"`.

To read the code before you run it, install from a clone instead (Python 3.10 or newer; see SECURITY.md for an install
with pinned hashes); then `fuze` is `~/.fuze-venv/bin/fuze`:

```sh
git clone https://github.com/robert-schmidt/fuze && cd fuze
python3 -m venv ~/.fuze-venv && ~/.fuze-venv/bin/pip install '.[mcp]'
```

Later, on Lighter testnet (macOS or Linux: the SDK's signer ships for those), add the `lighter` extra the way you
installed:

```sh
uv tool install "fuze-agent[mcp,lighter] @ git+https://github.com/robert-schmidt/fuze"
# or: pipx install --force "fuze-agent[mcp,lighter] @ git+https://github.com/robert-schmidt/fuze"
# or, in your clone: ~/.fuze-venv/bin/pip install '.[mcp,lighter]'
fuze keys testnet     # account index, key index, then the API key (hidden)
fuze check            # reads the account, sends nothing
fuze rehearse         # optional on testnet, required before mainnet
fuze mode testnet     # type RAISE
fuze run
```

Files live in `~/.fuze` (or `$FUZE_HOME`), private to your user: `config.json`, the simulated account `dry.json`, the
trade and order log `trades.jsonl`, `status.json`, and in live modes the order in flight `pending.json`, the
protective orders placed `lighter-<mode>.json`, the rehearsal `rehearsal.json`, the key file `lighter-<mode>.key`
if there is no OS keyring, `ui.json` (the local page's port while `fuze ui` runs), and for the reports the agent's own
signing key `agent.key`, its counter `report.json` and its result index `equity.json`.

## The local page

`fuze ui` serves a page on this computer only, at **http://127.0.0.1:3893** (3893 is F-U-Z-E on a phone keypad;
`--port` picks another, `--open` opens your browser). It shows, live, whether the agent is running, paused or stopped
and since when; the mode, with real money impossible to miss; your balance and today's result; each position with its
size, entry, price and result; each trade between its take profit and stop loss, with its horizon; the signal (state, revision,
age, signature check, which of our accounts it comes from); your sizing and limits in plain words and how much of
today's loss stop is used; recent orders with explorer links in testnet and mainnet; the setup checks; whether keys are
"set" or "missing". It works without `fuze run` and says so; then it reads the public signal itself.

The page only reads. It never trades and never changes a setting: next to each thing you might change, it shows the
command to type (`fuze pause`, `fuze limits ...`, `fuze mode ...`) or the sentence to say to your AI tool. It
listens on 127.0.0.1 only (there is no option to change that), answers only requests addressed to 127.0.0.1 or
localhost, takes GET only, serves a fixed list of files, loads nothing from anywhere else, and never shows a key or
where a key is stored. Links lead to [fuze.trade](https://fuze.trade) (our public record) and
[docs.fuze.trade](https://docs.fuze.trade).

## How following works

1. Every message is checked in this order: the key is pinned in this code and the signature is valid; protocol
   version 3 (a version 1 or 2 message is refused; a coin this agent does not know is checked like the others, then
   ignored and named once in the log); its time stamp `ts` is later than the last one accepted (kept on disk in `guard.json`, so a restart
   cannot be replayed); it has not expired (a message lives at most 60 s after `ts`) and is not more than 30 s in the
   future. Then every field is checked for type and range. Anything that fails is dropped. See
   [docs/PROTOCOL.md](docs/PROTOCOL.md).
2. The agent acts when our position changes (a new revision), on the first message after it starts, when your
   position no longer matches what it last set, and when your limits change: `fuze limits` or the MCP tool
   `lower_limits` resize the held position within seconds, on the same revision (a lowered limit shrinks every coin,
   even by less than the smallest change below). Every 5 minutes it also compares
   what the signal asks for with what you hold and corrects a coin only when it is more than 10% off (and over the
   smallest change below), so `x` moving with the price alone never causes a trade.
3. Our account holds one short-term trade per coin at most, and since 6 December 2026 nothing else (the signal's trend
   part is 0 on every coin, and this agent ignores it). For each coin among your `coins`, the agent takes our
   short-term trade whole when its risk score at your horizon is at or under your `risk_allowed`, and skips it whole
   otherwise; a coin not among your coins is closed and never opened. With an activity allowed narrower than the
   standard 0 to 100 (`activity_min`, `activity_max`), a short-term trade opened at an activity outside it is skipped
   whole; nothing is closed because of activity. `fuze status` says each skip in plain words. The score says how much
   of the balance a trade can lose on a bad day, in tenths of a percent; it does not say how likely it is to win.
   Your position per coin is sized as you chose (see [How big are my positions](#how-big-are-my-positions)), then
   cut to your cap per position (and HYPE to 20, LIT to 5, XMR to 10 times your balance, the highest leverage Lighter
   allows on them), then the total across coins is cut down to your `max_x` if it is larger. Changes
   smaller than the larger of $10 and 2% of your balance are skipped, unless the target is zero. So a small size can
   mean nothing is held: with a fixed $10 the signal may ask for $17 of Bitcoin, under the $20 step of a $1,000
   balance. `fuze status`, the MCP `status` tool and the local page show, per coin, what the signal asks for and what
   you hold in dollars, and say when the difference is under that step; `fuze limits` warns when a size can never
   open anything at the current signal.
4. Each short-term trade followed gets its own take profit and stop loss, one pair per coin (on Lighter: resting on
   the exchange). If our stop loss is on the wrong side of the price or more than 1.5% away, or our take profit is on
   the wrong side, or the trade is under the exchange's smallest order, it is not opened (the other coins are). Your
   **horizon** (1 to 10, standard 1) decides where the pair rests and how long the position is held:
   - at 1, the scalper, it is our take profit and stop loss, moved when we move them; adds are followed and the
     position closes when ours does;
   - above 1 the agent opens on our trade at a smaller size, with its own take profit and stop loss further out, and
     holds the position until one of them fills, whatever our account does after; our next trade on that coin is not
     followed meanwhile. At horizon 10 the pair rests ten times as far as ours and the size is half: our stop 1% and
     take profit 1.5% become 10% and 15%. A trade's risk score at your horizon grows with the wider stop and shrinks
     with the smaller size (5 times ours at 10), and your `risk_allowed` applies to that score.

   Anything no pair covers rests under an emergency stop 20% from the price, which the agent moves with the price and
   which fills only when the agent is off, paused or without a live signal.
5. Signal says `flat`: close everything and stay out. Signal `offline`, expired, or nothing valid for 60 seconds: hold
   what you have, open nothing new. With `stale_flat_min` set, close everything after that many minutes without a
   live signal.

## How big are my positions

The signal says, per coin, how big our position is compared with our balance: `x`, for example 1.8 when we hold
Bitcoin worth 1.8 times our balance (negative is short). You choose how much of your money follows that, at
`fuze init` (it asks; Enter keeps the default) and later with `fuze limits`:

| Choice | Setting | Your position on a coin | With $1,000 and our position at 1.8 times our balance |
|---|---|---|---|
| **A share of your balance** (default) | `--percent 10` (1 to 100, default 10) | x × 10% × your balance. Grows and shrinks with your balance | $180 of Bitcoin; $360 once your balance is $2,000 |
| **A fixed amount** | `--size-mode fixed --fixed-usd 500` (10 to 1,000,000) | x × $500, whatever your balance is: the size your position has when ours equals our whole balance. Does not grow with your balance | $900 of Bitcoin, also at $2,000 |
| Cap per position (optional) | `--max-position-usd 300` (10 to 1,000,000, or `off`) | no coin above $300 | $300 instead of $900 in the fixed example |
| Exposure cap | `--max-x 3` (0.1 to 25) | everything together at most 3 times your **real** balance, in both choices | a fixed amount larger than your balance is cut down here |
| Daily loss stop | `--daily-loss 10` (percent, 1 to 50) | if the balance falls 10% in a UTC day, everything closes until the next UTC day | |
| Horizon | `--horizon 1` (1 to 10, standard 1) | 1, the scalper: each trade held as ours. Higher: a smaller size (half at 10) under a take profit and stop loss further out (ten times ours at 10), held until one fills | at horizon 10 and 10%: $90 of Bitcoin |
| Risk allowed | `--risk-allowed 60` (0 to 100) | a short-term trade is followed when its risk score at your horizon is at or under this | |
| Coins | `--coins BTC,ETH` (or `all`, standard) | only these coins are followed; any other is closed | |
| Activity allowed | `--activity-min 30`, `--activity-max 100` (0 to 100, standard 0 and 100) | the agent opens a short-term trade only when the activity its coin had when it opened is in this range | |
| Short-term wait | `--scalp-wait 0.3` (0 to 10 percent, standard 0) | a short-term trade opens only once the price has moved this far against it from our entry | |

When a cap cuts a coin's position, its take profit and stop loss are sized to what is held.

There is no "same dollar size for every position" choice, on purpose. When our trade closes, our position goes to 0;
a follower whose every position had the same size whatever our `x` would not know what to hold. So the choice is
between a share of your balance and a fixed amount, and both size on our `x`.

## Your limits

| Setting | Range | Default | Meaning |
|---|---|---|---|
| `size_mode` | `percent` or `fixed` | `percent` | how your size is set (above) |
| `percent` | 1 – 100 | 10 | share of your balance that follows the signal (percent mode) |
| `fixed_usd` | 10 – 1,000,000 | 100 | dollars that follow the signal (fixed mode) |
| `max_position_usd` | off, or 10 – 1,000,000 | off | largest position on one coin, in dollars |
| `max_x` | 0.1 – 25 | 3 | most you hold across coins, as a multiple of your balance |
| `max_balance_usd` | off, or 10 and up | off | balance ceiling: the agent counts no more than this as your balance, whatever the account holds |
| `daily_loss_frac` | 1% – 50% | 10% | if the balance falls this much in a UTC day, close everything until the next UTC day |
| `stale_flat_min` | off, or minutes | off | close everything after this long without a live signal |
| `horizon` | 1 – 10 | 1 | 1, the scalper: each trade held as our account holds it. Higher: opened at a smaller size (half at 10) under its own take profit and stop loss further out (ten times ours at 10) and held until one fills. Not a raise either way: `risk_allowed` applies to the trade's score at the horizon. A new horizon applies to the next trades |
| `risk_allowed` | 0 – 100 | 60 | a short-term trade is followed whole when its risk score at your horizon is at or under this, skipped whole above it |
| `coins` | among BTC, ETH, HYPE, LIT, XMR | all five | the coins followed; any other is wanted at 0 |
| `activity_min`, `activity_max` | 0 – 100, the lowest not above the highest | 0 and 100 | the activity allowed: a coin's activity score (how busy its market is now against its own last six days) when a short-term trade opened must be in this range for the agent to open it. Nothing held is closed because of it. The standard opens at any activity |
| `scalp_wait` | 0 – 10 percent | 0 | open a short-term trade only once the price has moved this far against it from our entry |

`fuze limits` shows them with the worked example at your current balance. Lower any time: `fuze limits --percent 5`,
`fuze limits --max-position-usd 300`; a running agent resizes to it within seconds (a position held at a horizon above
1 stays as it was opened). `fuze limits --horizon 10` makes the agent slow from its next trade on; it asks for nothing. Anything that can raise risk
asks you to type `RAISE` at a terminal, or takes `--confirm RAISE` on the command line, for example when you ask your
AI tool to raise it (it also applies without a restart): a higher percent, fixed amount, `max_x`, daily loss stop, `stale_flat_min` or `risk_allowed`; adding a coin; a lower `activity_min` or a higher `activity_max`; removing or raising the cap per
position or the balance ceiling; switching to the other choice when it gives a larger position at your current balance. `fuze init --force`
replaces an existing config under the same rule. Emergency controls: `fuze pause` (hold, no new orders),
`fuze flatten` (close all and stay out); `fuze resume` and `fuze unflatten` undo them, only at a terminal and after you
type `RESUME` or `UNFLATTEN`, like raising. The signal can never loosen your limits.

Setting up without questions (for scripts, or an AI coding tool doing what you asked):
`fuze init --yes --size-mode percent --percent 5 --max-position-usd 300 --max-x 2 --daily-loss 5`. With no terminal
and no flags it writes the safe defaults. It never replaces an existing config without `--force`, and a new config
is saved in mode `simulation` unless you confirm another mode at a terminal. A config written by an older version
still loads: mode `dry` is `simulation`, `scale` 0.1 becomes 10%.

## Use it from an AI coding tool

`fuze mcp` starts a local MCP server. Its tools: `status`, `signal`, `trades`, `setup_check`, `docs`, `ui`, `pause`,
`flatten`, `lower_limits`. **They can only read or reduce risk.** A tool refuses arguments it does not take (it never
silently ignores `mode` or `api_key`), and `pause`, `flatten` and `lower_limits` answer an error, naming the folder, when
no agent is set up in the folder the server looks at. Ask your AI tool "open the FUZE page": `ui` gives
the local page's address and whether it is running (start it with `fuze ui --open`). No tool resumes, unflattens, raises a limit, removes
the cap per position, switches between a share of your balance and a fixed amount, changes the server or mode, takes
or shows a key, places an order, or touches files outside `~/.fuze`. `status` reports the mode, your exchange
account's public explorer link and whether keys are "set" or "missing"; `setup_check` covers what testnet and mainnet
need; `docs` has a `modes` topic.

Connect your tool with the one step in its row, typed in a terminal, after `fuze init`:

| Your tool | What to do |
|---|---|
| Claude Code | `claude mcp add fuze --scope user -- fuze mcp`. Or the plugin: `claude plugin install fuze --marketplace robert-schmidt/fuze` (on any version: `claude plugin marketplace add robert-schmidt/fuze`, then `claude plugin install fuze@fuze`) |
| Codex: the CLI, the IDE extension and the ChatGPT desktop app share one setting | `codex mcp add fuze -- fuze mcp` |
| GitHub Copilot CLI | `copilot mcp add fuze -- fuze mcp` |
| GitHub Copilot in VS Code | Run `fuze mcp-config --tool copilot` and paste what it prints into `~/.copilot/mcp-config.json` |
| Cursor | Run `fuze mcp-config --tool cursor` and paste what it prints into `~/.cursor/mcp.json`, or use the [Add to Cursor](docs/agent/ai-tools/cursor.md) link |
| OpenCode | `opencode mcp add --global fuze -- fuze mcp` |
| Gemini CLI | `gemini mcp add -s user fuze fuze mcp` |
| Antigravity | Run `fuze mcp-config --tool antigravity` and paste what it prints into `~/.gemini/config/mcp_config.json` |
| Devin Desktop (formerly Windsurf) | `devin mcp add -s user fuze -- fuze mcp`, or run `fuze mcp-config --tool devin` and paste what it prints into `~/.config/devin/mcp_config.json` |
| Cline | Run `fuze mcp-config --tool cline`; in Cline open the MCP Servers panel, Configure, Configure MCP Servers, and paste |
| Claude Desktop | Run `fuze mcp-config --tool claude-desktop`; in the app open Settings, Developer, Edit Config, paste, then quit the app and open it again |
| Zed | Run `fuze mcp-config --tool zed` and paste what it prints into Zed's settings file |
| JetBrains AI Assistant, Junie | Run `fuze mcp-config --tool jetbrains` and paste what it prints under Settings, Tools, AI Assistant, Model Context Protocol (MCP) |
| Kiro | Run `fuze mcp-config --tool kiro` and paste what it prints into `~/.kiro/settings/mcp.json` |

Restart the tool and ask it "What is the FUZE agent doing?": it should answer with your mode and balance. In a
settings file that already has content, add the `"fuze"` entry next to the others; do not replace the file. On
Windows, and for each tool in detail: [docs/agent/ai-tools](docs/agent/ai-tools/README.md).

Why some rows paste and others are one line: a tool you start in a terminal finds `fuze` the way your terminal does.
An app you start from the Dock or a menu does not, and AI tools start MCP servers with a filtered environment, so its
settings need the full path of `fuze` and, when you use another folder, `FUZE_HOME`. **`fuze mcp-config` prints the
settings with both filled in**, for every tool above (`fuze mcp-config --tool cursor` prints one). Use it also for a
virtualenv install, and when a one-line form does not find `fuze`. Ready-made files for the default install are in
[integrations/](integrations/).

[AGENTS.md](AGENTS.md) tells any coding agent how to help you set FUZE up safely.

## What the confirmations protect against

Typing `RAISE`, `REAL MONEY`, `RESUME` or `UNFLATTEN` at a terminal, the terminal check itself and the rehearsal lock
stop three things: the MCP tools (which have no route to them at all), programs that run without a terminal, and
mistakes. They are **not** a barrier against a program that already runs as you with shell access: such a program can
fake a terminal and type the words, edit the files in `~/.fuze`, or change FUZE's own code, and it could equally read
your API key. `AGENTS.md` tells coding agents not to, but that is a request, not a lock. The protection for money is
on the exchange side: give FUZE a Lighter sub-account that holds only what you are willing to lose, and an API key that
cannot withdraw: one restricted to the markets of the coins you follow (BTC, ETH, HYPE, LIT, XMR), which per Lighter's docs can only create, modify and cancel
orders there (an unrestricted key can still withdraw to your own wallet; no API key alone can send funds to another
owner). See [docs/lighter-setup.md](docs/lighter-setup.md). **Do not give an AI tool unattended shell access on a machine that
holds a mainnet key.**

## Risks

- The signal is one account's trading, and your agent follows it by your own settings (size, risk allowed, coins, activity allowed). Your result is your
  own and can be better or worse than the account's. When the account's trades lose, the ones your agent followed
  lose too.
- Most scalping rules we have tested lose money after trading costs. Past results promise nothing about the future.
- Futures use leverage. You can lose everything you put in, and faster than you expect.
- Software, servers, exchanges and networks fail. Limits and stop losses reduce losses; they do not prevent them.
- A stop loss triggers on the mark price. On Lighter its order price is the worst price it may fill at once triggered,
  and what cannot fill at that price or better is cancelled. The short-term stop loss may fill up to 2% past its
  trigger, the emergency stop up to 4%; in a faster move it does not fill and the position stays open.
- Only use money you can afford to lose completely. This is not financial advice.

## More

- [CHANGELOG.md](CHANGELOG.md): what changed in each version, and when mainnet asks for a new rehearsal
- [SECURITY.md](SECURITY.md): threat model, safe installs, reporting a vulnerability
- [docs/lighter-setup.md](docs/lighter-setup.md): a Lighter account and API key, testnet first
- Development: `python3 -m venv .venv && .venv/bin/pip install -e '.[test]' && .venv/bin/python -m pytest -q`

License: MIT.
