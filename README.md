<p align="center"><a href="https://fuze.trade"><img src=".github/readme/banner.png" alt="FUZE: a signed crypto futures signal, followed by a free, open-source agent. fuze.trade" width="100%"></a></p>

# FUZE agent

<!-- mcp-name: trade.fuze/fuze -->

**F**utures signals, **U**ser-side, **Z**ero-custody **E**xecution.

FUZE publishes signed trading calls on Bitcoin, Ether, HYPE, LIT, Solana (SOL) and Zcash (ZEC) perpetual futures. The
list of coins changes over time: some are added, some removed. Each call is one coin, long or short, with a confidence
from 0.50 to 1, the price it opened at, the take profit and stop loss it set then, and how many times our algorithm has
made it; never an amount, and nothing of any account. A short-term call's confidence is the chance that it wins, as
our model measured it when the call opened. Our algorithm makes every call its rules find, about fifteen to twenty a
day over the six coins, and your agent decides which it takes: with the standard lowest confidence of 0.51 that is
about five a day. Since 18 December 2026 the signal also carries our slow calls: per coin, the side our slow trend rule
holds, for days to weeks. The signal may also carry other markets, such as commodities or indices, which your agent
follows only if you choose their type: [the markets it carries](docs/signal/README.md#the-markets-it-carries).

Our algorithm makes the calls. Each call opens at Lighter's mid price with a take profit and stop loss fixed for its
whole life, both 2% away since 27 December 2026, and ends at one of them, after 24 hours, or, when it is under 0.51,
when a call at 0.51 or more takes its place; its opening and end are time-stamped in a Bitcoin block, and its own result
is the public record. We also run agents of our own in public, on practice money, marked as run by FUZE in the
[Fellowship](https://fuze.trade/fellowship): one with the standard settings since 12 December 2026, and twenty tests
that each have something set differently.

This agent checks every message against a key built into its code, reads each call, and decides on **your** account,
on the exchange you choose ([Lighter](docs/lighter-setup.md) or [Hyperliquid](docs/hyperliquid-setup.md)), by **your**
settings, whether to open, add, turn or close, how big, and where its own take profit and stop loss rest: each entry is
sized from your risk per trade, inside your limits, at your horizon (1, the scalper, follows our short-term calls: it
holds each call at its distances from your own entry, adds by your add rule and closes when the call ends; 10, slow,
follows our slow calls for days to weeks). Nobody else holds your keys or your money. No promise of profit: the calls
can lose, and so can you.

**Vibe trading, with your limits.** Tell your AI coding tool (Claude Code, Codex, GitHub Copilot, Cursor and others),
in plain words, "follow the FUZE signal, risking 2% of my balance per trade". It installs and sets up this agent for
you, on your machine and your own account. Your limits stay yours: you can raise or lower them at any time, yourself or
by asking your AI tool (a raise is confirmed with `RAISE`). FUZE's MCP server can only lower them and stop the agent.
The mode (simulation, test money, real money) and your exchange key are typed by you in your own terminal. Those typed
steps stop the MCP tools, scripts and mistakes, not a program that already runs as you with shell access: see
[What the confirmations protect against](#what-the-confirmations-protect-against).

FUZE is not affiliated with Lighter, Hyperliquid or any exchange or AI tool named here.

## See it live

The first three are on [fuze.trade](https://fuze.trade), updated every few seconds; the last one is your agent's own page.

<p align="center"><a href="https://fuze.trade"><img src=".github/readme/site-home.png" alt="The fuze.trade homepage: the calls open now, each a line that burns from the price it was called at towards its take profit or its stop loss" width="100%"></a></p>

**How our calls ended.** How many of them won, what a call made on average after costs, and the last ones to end, each
with its result and its two time stamps, which a Bitcoin block confirms within a few hours. The win rate counts the calls whose chance of
winning our model measured at 0.51 or more when they opened, so none from before 31 December 2026; the other calls stay
listed and are counted apart.

<p align="center"><a href="https://fuze.trade/calls"><img src=".github/readme/site-calls.png" alt="The calls that ended: how many won, the average result, and each of the last calls drawn from the price it was called at to where it ended" width="100%"></a></p>

**The Fellowship.** Every agent that its owner made public, with its mode, its limits and its result, reported by the
agent itself. The ones we run ourselves are marked as run by FUZE. Yours can join with `fuze share public`.

<p align="center"><a href="https://fuze.trade/fellowship"><img src=".github/readme/site-fellowship.png" alt="The FUZE Fellowship: public agents with their mode, limits, coins and result" width="100%"></a></p>

**Your agent, on your computer.** `fuze ui --open` shows what it holds, the signal it follows and its signature check,
and your limits in plain words. The page only reads: every change is a command you type. See [The local page](#the-local-page).

<p align="center"><img src=".github/readme/agent-ui.png" alt="The agent's local page: running in simulation, long Bitcoin following the signal, with its take profit and stop loss" width="100%"></p>

## Where it trades

You choose the exchange, Lighter (the standard) or Hyperliquid: it is the first question `fuze init` asks. The signal is
the same on both. `fuze exchange` shows it; `fuze exchange lighter` or `hyperliquid` changes it, only in simulation and
with the agent stopped. An agent that is already set up stays on Lighter.

| Mode | Where it trades | How it unlocks |
|---|---|---|
| `simulation` (default) | a simulated $1,000 account on your computer, no money | on from the start |
| `testnet` | your exchange's testnet, test money | your testnet API key (`fuze keys testnet`), then `fuze mode testnet` |
| `mainnet` | your exchange, **real money** | locked on each machine until that machine passed `fuze rehearse` on testnet, for each new version, and until FUZE's proven calls have made money after costs by more than luck explains |

Lighter describes itself as "a zero-knowledge rollup on top of Ethereum" that "generates ZK proofs of all operations
including order matching and liquidations" (https://lighter.xyz). A standard account pays no trading fee on regular
orders (https://docs.lighter.xyz/trading/trading-fees.md).

Hyperliquid takes a trading fee: at its base rate 0.045% of each order's value, about 9 bps to open and close. The
simulation takes your exchange's fee on every fill, and the lock on real money counts it. Its terms exclude persons in
the United States and Ontario, Canada, among others. We have not traded there with an account of our own yet; what was
tested is listed in [docs/hyperliquid-setup.md](docs/hyperliquid-setup.md#what-we-did-not-try-ourselves).

Start in simulation, then testnet with small sizes, and watch it; mainnet after that. The signal server is
https://fuze.trade (`/v5/signal`, `/v5/stream`; agent 0.14.0 and later read version 5; version 4 was retired on
12 December 2026, so an agent before 0.14.0 must update); the code is at https://github.com/robert-schmidt/fuze.

## Three modes

The signal is the same in every mode: per coin, our call, with no size. Because each agent sizes from its own balance,
any mode follows the calls, whichever mode our own account runs in (`source` in the signal: `paper`, `testnet` or
`mainnet`). When your mode risks more real money than our account, for example real money while our account trades
practice money, `fuze status`, `fuze check` and the MCP `status` tool say so in plain words.

| | simulation | testnet | mainnet |
|---|---|---|---|
| Money | none | the exchange's test money | **real** |
| Needs | nothing | your exchange's extra (`lighter` or `hyperliquid`, below), a testnet account and API key on it | the same on mainnet, plus a passed testnet rehearsal on this machine, confirmed by that exchange's testnet, and FUZE's proven calls in profit after costs by more than luck explains |
| Switch to it | `fuze mode simulation` | `fuze mode testnet`, type `RAISE` | `fuze mode mainnet`, type `RAISE` and `REAL MONEY` |

- **Choosing**: `fuze init` asks the exchange, then the mode (Enter keeps simulation). Later, `fuze mode` shows the mode
  and `fuze mode testnet` changes it. Only in a terminal; never through the MCP server or an AI tool. The agent must be
  stopped. Nothing is left open in the mode you leave: simulated positions are closed by the switch, and on the exchange
  it closes them with market orders once you type `CLOSE`.
- **The guided way to real money**: `fuze go-live` asks for each thing in turn (a testnet account and key, the
  rehearsal, a mainnet account and key, the switch) and skips what is done. Keys, accounts and the rehearsal
  stay on this computer, so `fuze mode simulation` and `fuze mode mainnet` then move you back and forth.
- **Keys**: `fuze keys testnet` (or `mainnet`) asks for your exchange's account and key. On Lighter: your account index,
  the API key's index and the API key itself (64 hexadecimal characters; 80 for the older keys Lighter retires on 15
  January 2027), hidden as you type; a key of the wrong shape, or a 64-character key Lighter does not know on that
  account, is refused and nothing is saved. Use an API key restricted to the markets of the coins you follow (BTC, ETH,
  HYPE, LIT, SOL, ZEC), on a sub-account holding only what you can lose: [docs/lighter-setup.md](docs/lighter-setup.md).
  On Hyperliquid: your account's address and the private key of an API wallet that account approved (64 hexadecimal
  characters), checked with Hyperliquid before it is saved; the account's own key is refused. An API wallet cannot
  withdraw, cannot be restricted to markets and lasts at most 180 days:
  [docs/hyperliquid-setup.md](docs/hyperliquid-setup.md). The key goes into your OS keyring (with the `keyring` package)
  or else a file only you can read in `~/.fuze`. It is never printed, logged, shown to an AI tool, or accepted as a
  command-line argument.
- **The rehearsal** (`fuze rehearse`, testnet): opens a small Bitcoin position, places the emergency stop for one
  half and a take profit and stop loss for the other, cancels them and closes the position, confirming every step by
  reading the account, and
  records the account, key, time, version and each order's id. Mainnet stays locked until this
  passed on this machine with this version of FUZE: each version changes code that sends orders, so a new version asks
  for a new rehearsal. It counts for the exchange it was done on. `fuze mode mainnet` does not trust the record alone:
  it asks that exchange's testnet to confirm the orders, and stays locked when testnet cannot (also when testnet is
  down).
- **The record's lock**: mainnet also stays locked until FUZE's own proven calls have made money after costs by more
  than luck explains: over at least 500 of them, their average result, after 2 bps a call for costs (on Hyperliquid
  after its trading fee of 9 bps a call as well), is above zero by more than two standard errors. With no real edge, a
  rule like this opens by luck about 1 time in 40. A proven call is one of our algorithm's calls, counted from 12
  December 2026, whose opening and end are both time-stamped in a Bitcoin block; its result is the price's move from the
  call's price to its end, in the call's direction. Every switch to mainnet (`fuze mode mainnet`, `fuze go-live`, `fuze
  init`) reads `proven` from https://fuze.trade/v1/record and checks the figures itself, against the 500 calls and two
  standard errors written in the agent, before it asks you anything; when the record cannot be read, mainnet stays
  locked. `fuze mode` and https://fuze.trade/run show the live figures. Until 18 December 2026 (agent 0.16.1) the lock
  opened when more than half of the proven calls had won; our calls then set a take profit 1.5 times as far as the stop
  loss, so they broke even at 40% won, and that rule said nothing about whether they made money. An agent already in
  mainnet keeps running, and leaving mainnet always works.
- **`fuze check`** in testnet or mainnet reads your key and account (balance, positions, protective orders) and sends
  no order.
- **Same rules everywhere**: your sizing, cap per position, exposure cap, daily loss stop and stale-signal behaviour work
  the same in every mode. In testnet and mainnet, in addition: after every order the agent reads the account back before
  doing anything else and never sends a blind second order; an order in flight is written to disk first, so a restart
  reads the account instead of sending it again; reductions are reduce-only; every market order has a worst price (0.5%
  past the signal's price to open, 2% to close; on Hyperliquid, past its own price); sizes and prices are rounded to the
  decimals and minimum order the exchange publishes; each position rests under its own take profit and stop loss on the
  exchange, sized to it, re-placed when it changes and cancelled before any order that closes or turns it, and if the
  exchange does not show them, the position is closed; anything no pair covers rests under an emergency stop about 20%
  from the price, moved with the price while a live signal is followed, so a position nobody is watching has an order
  behind it ([docs/agent/following.md](docs/agent/following.md#6-the-emergency-stop)).

## What it is not

- Not a fund and not custody: we never see your keys or your balance. Reading the signal needs no account and sends
  nothing. The agent reports its trades and results to our server (sizes as multiples of your balance, results in
  percent, no dollar amounts): private unless you choose public, with no off switch.
  [docs/agent/sharing.md](docs/agent/sharing.md) lists every field.
- Not advice. The signal is our calls, and your agent decides on them by the settings you choose. The calls can lose, and so can you.
- Not a promise of results. We make no performance claims.

## Install and set up

It takes about five minutes and needs no Python, no exchange account and no money: the agent starts on a simulated
account. There are two ways.

### The short way: ask your AI coding tool

Paste this sentence into Claude Code, Codex, Cursor, GitHub Copilot or any coding tool that can run commands:

```text
Install the FUZE agent from https://github.com/robert-schmidt/fuze and set it up in simulation. Follow the AGENTS.md in that repository.
```

It installs the agent, asks where you want to trade and how big your positions should be, and connects itself to it.
[AGENTS.md](AGENTS.md) tells it how, and what it must leave to you: your keys, the mode, and anything that raises risk.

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
fuze init        # asks the exchange, the mode and how big your positions should be; Enter keeps the standard choice each time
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

Later, on your exchange's testnet (macOS or Linux), add its extra the way you installed: `lighter` or `hyperliquid`
(for both, `[mcp,lighter,hyperliquid]`):

```sh
uv tool install "fuze-agent[mcp,lighter] @ git+https://github.com/robert-schmidt/fuze"      # Lighter
uv tool install "fuze-agent[mcp,hyperliquid] @ git+https://github.com/robert-schmidt/fuze"  # Hyperliquid
# pipx: pipx install --force, with the same text in quotes
# your clone: ~/.fuze-venv/bin/pip install '.[mcp,lighter]'  (or '.[mcp,hyperliquid]')
fuze keys testnet     # Lighter: account index, key index, API key. Hyperliquid: address, API wallet key (keys hidden)
fuze check            # reads the account, sends nothing
fuze rehearse         # optional on testnet, required before mainnet
fuze mode testnet     # type RAISE
fuze run
```

Files live in `~/.fuze` (or `$FUZE_HOME`), private to your user: `config.json`, the simulated account `dry.json`, the
trade and order log `trades.jsonl`, `status.json`, and in live modes the order in flight `pending.json`, the
protective orders placed `lighter-<mode>.json` and `lighter-<mode>-guards.json`, the leverage set on each market
`lighter-<mode>-leverage.json` (these three on Lighter), the rehearsal `rehearsal.json` (`hyperliquid-rehearsal.json`), the key file
`<exchange>-<mode>.key` if there is no OS keyring, `ui.json` (the local page's port while `fuze ui` runs), and for the
reports the agent's own signing key `agent.key`, its counter `report.json` and its result index `equity.json`.

## The local page

`fuze ui` serves a page on this computer only, at **http://127.0.0.1:3893** (3893 is F-U-Z-E on a phone keypad;
`--port` picks another, `--open` opens your browser). It shows, live, whether the agent is running, paused or stopped
and since when, and what it aims for and why; the mode, with real money impossible to miss; your balance, today's
result and the margin in use; each position with its size, margin, entry, price, result, entries, the take profit and
stop loss it has placed, its horizon and what it loses at its stop; our calls (side, confidence, repeats, price, take
profit, stop loss, activity) and what your agent does with each; the signal (state, revision, age, signature check, the
mode our own account runs in); your settings and how much of today's loss stop is used; recent orders with explorer links
in testnet and mainnet; the setup checks; whether keys are "set" or "missing". A **?** next to each term explains it.
It works without `fuze run` and says so; then it reads the public signal itself.

The page only reads. It never trades and never changes a setting: next to each thing you might change, it shows the
command to type (`fuze pause`, `fuze limits ...`, `fuze mode ...`) or the sentence to say to your AI tool. It
listens on 127.0.0.1 only (there is no option to change that), answers only requests addressed to 127.0.0.1 or
localhost, takes GET only, serves a fixed list of files, loads nothing from anywhere else, and never shows a key or
where a key is stored. Links lead to [fuze.trade](https://fuze.trade) (our public record) and
[docs.fuze.trade](https://docs.fuze.trade).

## How following works

1. Every message is checked in this order: the key is pinned in this code and the signature is valid; protocol
   version 5 (a message of an earlier version is refused; a coin this agent does not know is checked like the others,
   then ignored and named once in the log); its time stamp `ts` is later than the last one accepted (kept on disk in
   `guard.json`, so a restart cannot be replayed); it has not expired (a message lives at most 60 s after `ts`) and is
   not more than 30 s in the future. Then every field is checked for type and range. Anything that fails is dropped.
   See [docs/PROTOCOL.md](docs/PROTOCOL.md).
2. The agent acts when a call changes (a new revision: a call or a slow call opened, a call was made again, or one ended), when the moving stop
   of a position reaches its next step, on the first message after it starts, when your position no longer matches what it last set, when a
   short-term position has had no take profit and stop loss confirmed on the exchange for 5 seconds (they are placed again, or the position is
   closed if its call is over; tried again every 60 seconds), and when
   your limits change: `fuze limits` or the MCP tool `lower_limits` cut what you hold to a lowered cap within seconds,
   on the same revision, and a new risk per trade applies to the next entry. It never trades because the price moved:
   a size is fixed when each entry is taken.
3. For each coin among your `coins`, at horizon 1 the agent decides on its own:
   - **open** a call it does not hold, with one entry;
   - **add** one entry when our algorithm makes the call again (its `repeats` rises), up to your `max_adds` (standard 3, so at most 4 entries,
     horizon 1 only), when your position is at a loss (`add_at_loss`, standard on) or at least `add_from_bps` in
     profit from its own average entry (standard 1,000: never in profit); in between it adds nothing; with `add_by_confidence` on, the repeat's own
     confidence decides instead;
   - **turn** when a new call is on the other side (horizon 1): cancel the take profit and stop loss, close with a
     reduce-only order, then open the new side;
   - **close** when the call ends (horizon 1).

   A coin not among your coins is closed and never opened. A short-term call under your lowest confidence
   (`confidence_min`, standard 0.51) is not opened; what you hold is kept. With an activity allowed narrower than the
   standard 0 to 100 (`activity_min`, `activity_max`), a call opened at an activity outside it is skipped whole; nothing
   is closed because of activity. If the price is already past the call's stop loss or take profit, or the call's stop
   loss is more than 2.5% from its price, a call is not opened and a repeat adds nothing. `fuze status` says each skip
   in plain words.
4. Each entry is sized from your **risk per trade** (see [How big are my positions](#how-big-are-my-positions)). Your
   caps bound what the agent opens and adds, never what it holds: a new call or an add takes the room left beside what
   you hold under your cap per position, the highest leverage your exchange allows on its coin times your balance (on
   Lighter BTC and ETH 50, HYPE 20, LIT 5, SOL 25, ZEC 20 on 25 December 2026; on Hyperliquid BTC 40, ETH 25, HYPE 10,
   LIT 5, SOL 20, ZEC 10 on 1 January 2027), your `max_x` across coins and
   the margin of everything together (each position's value over that leverage) within 90% of your balance. If that
   room is less than half of what the caps would allow the entry with nothing held, it is not taken at all, and a
   short-term call passed over this way is not opened later;
   calls arriving in the same step share the room in proportion. What you hold is never cut to make room and never
   grows when room frees up; only lowering a cap cuts it, every coin in proportion. On the exchange the agent sets
   each market to that leverage, cross margin, before it opens there. Changes smaller than the larger of $10 and 2% of
   your balance are skipped, unless the target is zero. `fuze status`, the MCP `status` tool and the local page show,
   per coin, what the agent aims for and what you hold in dollars.

   The calls are in Lighter's prices. On Hyperliquid the agent sizes and trades at Hyperliquid's own price, keeps the
   call's distances from your own average entry, opens nothing on a coin where the two prices are more than 1% apart,
   and opens no position under $15.
5. Your **horizon** (1 or 10, standard 1) decides which of our calls the agent follows and how it holds them:
   - at 1, the scalper, it follows our short-term calls. Each call held gets its own take profit and stop loss for the
     whole position, one pair per coin (in testnet and mainnet: resting on the exchange), placed again after an add, at
     the call's distances from your own average entry. After an add at a loss both move out with the average; after an
     add in profit (only if your add rule allows it; the standard does not) the stop loss is at least the new average
     entry. The moving stop (`trail`, standard on): once 50 bps in profit its stop loss keeps 25 bps, at 80 keeps 50,
     then 30 more every 30 bps, never back. Turns are followed and the position closes when the call ends;
   - at 10, slow, it follows our slow calls instead: the side our slow trend rule holds on a coin, for days to weeks.
     When one is live on a coin it holds nothing of, it opens one entry at the market, sized from your risk per trade
     on the call's 15% trailing stop, under no take profit or stop loss of its own, and closes it when the call ends.
     It never adds. A saved 2 to 9 from an earlier version counts as 10. Replayed on four years of our calls, the old
     in-between horizons, which held our short-term calls under wider levels, lost at every horizon tried: see
     [docs/agent/limits.md](docs/agent/limits.md#horizon).

   Anything no pair covers, a slow position included, rests under an emergency stop 20% from the price, which the agent
   moves with the price and which fills only when the agent is off, paused or without a live signal.
6. Signal says `flat`: close everything and stay out. Signal `offline`, expired, or nothing valid for 60 seconds: hold
   what you have, open nothing new. With `stale_flat_min` set, close everything after that many minutes without a
   live signal.

## How big are my positions

The signal carries no size: per coin it gives our call, its confidence (the chance that it wins, as our model measured
it when the call opened) and where its stop loss rests. You choose how much one entry may lose, your **risk per trade**, at `fuze init` (it asks; Enter keeps
the default) and later with `fuze limits`:

```
entry value = risk per trade × your balance ÷ distance to the stop loss × confidence factor
```

The distance to the stop loss is the call's, from its price, never counted under 0.5% (for a slow call, its 15% trailing
stop). The confidence factor makes an unsure call small: 0.25 at confidence 0.50, 0.6 at 0.51, 1.2 at 0.52, 1.4 at 0.54,
and 2 at 0.60 and above. With 2%, an entry loses 0.5% of your balance at its stop loss at 0.50, 1.2% at 0.51, the
least a call the standard agent opens carries, and 2.4% at 0.52. Slow calls are not measured: their factor is 1.

| Setting | Flag | What it does | With $1,000, a Bitcoin call at confidence 0.52, stop loss 2% away |
|---|---|---|---|
| Risk per trade | `--risk-per-trade 2` (0.1 to 10 percent, standard 2) | what one entry loses at its stop loss, times the confidence factor | $1,200 of Bitcoin; a full stop loss loses $24. At 0.5%: $300 |
| Adds per call | `--max-adds 3` (0 to 10, standard 3) | one entry more when our algorithm makes the call again, by your add rule, up to this many; 0 never adds | up to four entries |
| Add rule | `--add-at-loss on`, `--add-from-bps 1000` (0 to 1,000) | add at a loss, or once at least this many bps in profit from your own average entry (1,000: never in profit); nothing in between | |
| Adds by confidence | `--add-by-confidence on` (or `off`, the standard) | in place of the add rule: an add goes in when the repeat itself was measured at 0.50 or more, at a loss or less than 100 bps in profit, sized by the repeat's own confidence | |
| Moving stop | `--trail on` (or `off`) | once 50 bps in profit the stop loss keeps 25, at 80 keeps 50, then 30 more every 30 bps. Not on a call opened in a busy, fast market (its activity and speed both 50 or more) | |
| Cap per position (optional) | `--max-position-usd 300` (10 to 1,000,000, or `off`) | no coin above $300 | $300 instead of $1,200 |
| Exposure cap | `--max-x 3` (0.1 to 25) | everything together at most 3 times your **real** balance | at most $3,000 across coins |
| Daily loss stop | `--daily-loss 10` (percent, 1 to 50) | if the balance falls 10% in a UTC day, everything closes until the next UTC day | |
| Horizon | `--horizon 1` (1 or 10, standard 1) | 1, the scalper: our short-term calls, each held at its distances from your own entry. 10, slow: our slow calls, held for days to weeks under the emergency stop alone | at horizon 10, a slow call: $133.33, which loses $20 if the call ends 15% from your entry |
| Coins | `--coins BTC,ETH` (or `all`, standard) | only these coins are followed; any other is closed | |
| Other markets | `--coins all,commodity,index` (types: crypto, commodity, index, stock, fx) | also every market of these types the signal carries, now or later, all of them together at most 1 times your balance | at most $1,000 in all of them |
| Activity allowed | `--activity-min 30`, `--activity-max 100` (0 to 100, standard 0 and 100) | the agent opens a call only when the activity its coin had when it opened is in this range | |
| Lowest confidence | `--confidence-min 0.54` (0.50 to 1, standard 0.51) | the agent opens a short-term call only when its confidence is this or more; what it holds is kept | a call at 0.52 is not opened |
| Short-term wait | `--scalp-wait 0.3` (0 to 10 percent, standard 0) | a call opens only once the price has moved this far against it from the call's price | |

A position is the sum of its entries, each fixed when taken. When a cap cuts an entry or a position, its take profit and
stop loss are sized to what is held. More in [docs/agent/sizing.md](docs/agent/sizing.md).

## Your limits

| Setting | Range | Default | Meaning |
|---|---|---|---|
| `risk_per_trade` | 0.1 – 10 percent | 2 | what one entry loses if its stop loss fills, times the confidence factor (0.25 at 0.50, 1.2 at 0.52, 2 at 0.60 and above) |
| `max_adds` | 0 – 10 | 3 | entries added when our algorithm makes a call again, horizon 1 only; 0 never adds |
| `add_at_loss` | true or false | true | an add may go into a position below its own average entry |
| `add_from_bps` | 0 – 1,000 | 1,000 | an add goes into a position in profit only from this many bps from its own average entry; 1,000 never adds in profit |
| `add_by_confidence` | true or false | false | in place of those two: the repeat's own confidence decides the add (0.50 or more, at a loss or less than 100 bps in profit) and its size |
| `trail` | true or false | true | the moving stop: 50 bps in profit keeps 25, 80 keeps 50, then 30 more every 30 bps; never back. Not on a call opened in a busy, fast market (its activity and speed both 50 or more) |
| `max_position_usd` | off, or 10 – 1,000,000 | off | largest position on one coin, in dollars |
| `max_x` | 0.1 – 25 | 3 | most you hold across coins, as a multiple of your balance |
| `max_balance_usd` | off, or 10 and up | off | balance ceiling: the agent counts no more than this as your balance, whatever the account holds |
| `daily_loss_frac` | 1% – 50% | 10% | if the balance falls this much in a UTC day, close everything until the next UTC day |
| `stale_flat_min` | off, or minutes | off | close everything after this long without a live signal |
| `horizon` | 1 or 10 | 1 | 1, the scalper: our short-term calls, each held at its distances from your own average entry. 10, slow: our slow calls, one entry each, under the emergency stop alone, closed when the call ends. 2 to 9 count as 10. A change closes, at the signal's next revision, what was opened on the other kind of call |
| `coins` | among BTC, ETH, HYPE, LIT, SOL, ZEC, and the types crypto, commodity, index, stock, fx | all six coins | what is followed; anything else is wanted at 0. A type follows every market of it the signal carries, also one it starts to carry later |
| `activity_min`, `activity_max` | 0 – 100, the lowest not above the highest | 0 and 100 | the activity allowed: a coin's activity score (how busy its market is now against its own last six days) when a call opened must be in this range for the agent to open it. Nothing held is closed because of it. The standard opens at any activity |
| `confidence_min` | 0.50 – 1, at most two decimals | 0.51 | the lowest confidence: a short-term call is opened only at this or more. Nothing held is closed because of it; slow calls are not measured. 0.50 follows every call, 0.51 about five a day. An agent set up before 0.24.0 keeps 0.50 unless you chose a value |
| `scalp_wait` | 0 – 10 percent | 0 | open a call only once the price has moved this far against it from the call's price |

`fuze limits` shows them with the worked example at your current balance. Lower any time: `fuze limits
--risk-per-trade 0.5` (from the next entry), `fuze limits --max-position-usd 300` (a running agent cuts what you hold
within seconds; a position an agent before 0.16.0 opened at a horizon above 1 stays as it was opened). Anything that can raise risk asks you to
type `RAISE` at a terminal, or takes `--confirm RAISE` on the command line, for example when you ask your AI tool to
raise it (it also applies without a restart): a higher risk per trade, adds per call, horizon, `max_x`, daily loss stop
or `stale_flat_min`; adding a coin or a type of market; a lower `activity_min` or a higher `activity_max`; a lower `confidence_min`; removing or raising the cap per
position or the balance ceiling. `fuze init --force` replaces an existing config under the same rule. Emergency
controls: `fuze pause` (hold, no new orders), `fuze flatten` (close all and stay out); `fuze resume` and
`fuze unflatten` undo them, only at a terminal and after you type `RESUME` or `UNFLATTEN`, like raising. The signal can
never loosen your limits: it carries no size at all.

Setting up without questions (for scripts, or an AI coding tool doing what you asked):
`fuze init --yes --exchange lighter --risk-per-trade 0.5 --max-position-usd 300 --max-x 2 --daily-loss 5`. With no
terminal or with `--yes` the exchange is Lighter unless `--exchange` says otherwise (`--force` keeps the saved one).
With no terminal and no flags it writes the safe defaults. It never replaces an existing config without `--force`, and a
new config is saved in mode `simulation` unless you confirm another mode at a terminal. A config written by an older
version still loads: mode `dry` is `simulation`; a share of the balance (`percent`) becomes a risk per trade of a tenth
of it (10% becomes 1%), a fixed amount becomes 1%, and the risk allowed is dropped. An update never raises your risk per
trade: the standard became 2% in 0.22.0 for new setups, and a saved config keeps its own.

## Use it from an AI coding tool

`fuze mcp` starts a local MCP server. Its tools: `status`, `signal`, `trades`, `setup_check`, `docs`, `ui`, `pause`,
`flatten`, `lower_limits`. **They can only read or reduce risk.** A tool refuses arguments it does not take (it never
silently ignores `mode` or `api_key`), and `pause`, `flatten` and `lower_limits` answer an error, naming the folder, when
no agent is set up in the folder the server looks at. Ask your AI tool "open the FUZE page": `ui` gives
the local page's address and whether it is running (start it with `fuze ui --open`). No tool resumes, unflattens, raises a limit, removes
the cap per position, changes the server, exchange or mode, takes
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
stop three things: the MCP tools (which have no route to them at all), programs that run without a terminal (except a
raise sent with `--confirm RAISE`), and
mistakes. They are **not** a barrier against a program that already runs as you with shell access: such a program can
fake a terminal and type the words, edit the files in `~/.fuze`, or change FUZE's own code, and it could equally read
your API key. `AGENTS.md` tells coding agents not to, but that is a request, not a lock. The protection for money is
on the exchange side: give FUZE an account that holds only what you are willing to lose, and a key that cannot
withdraw. On Lighter that is a sub-account and an API key restricted to the markets of the coins you follow (BTC, ETH,
HYPE, LIT, SOL, ZEC), which per Lighter's docs can only create, modify and cancel orders there (an unrestricted key can
still withdraw to your own wallet; no API key alone can send funds to another owner). See
[docs/lighter-setup.md](docs/lighter-setup.md). On Hyperliquid it is a wallet used for nothing else and an API wallet's
key, which cannot withdraw but can trade every market: see [docs/hyperliquid-setup.md](docs/hyperliquid-setup.md). **Do
not give an AI tool unattended shell access on a machine that holds a mainnet key.**

## Risks

- The signal is our calls, made by our algorithm, and your agent decides on them by your own settings (risk
  per trade, adds, horizon, coins, activity allowed, lowest confidence). Your result is your own and can be better or worse than our own
  account's, which runs this same agent with the standard settings. When the calls lose, the ones your agent followed lose too.
- Most scalping rules we have tested lose money after trading costs. Past results promise nothing about the future.
- Futures use leverage. You can lose everything you put in, and faster than you expect.
- Software, servers, exchanges and networks fail. Limits and stop losses reduce losses; they do not prevent them.
- Hyperliquid's trading fee comes off every order; over many short-term calls that is a lot.
- A stop loss triggers on the mark price. On Lighter its order price is the worst price it may fill at once triggered,
  and what cannot fill at that price or better is cancelled. The short-term stop loss may fill up to 2% past its
  trigger, the emergency stop up to 4%; in a faster move it does not fill and the position stays open. On Hyperliquid a
  stop loss and the emergency stop fill at most 10% past their trigger, a take profit 2%.
- Only use money you can afford to lose completely. This is not financial advice.

## More

- [CHANGELOG.md](CHANGELOG.md): what changed in each version, and when mainnet asks for a new rehearsal
- [SECURITY.md](SECURITY.md): threat model, safe installs, reporting a vulnerability
- [docs/lighter-setup.md](docs/lighter-setup.md): a Lighter account and API key, testnet first
- [docs/hyperliquid-setup.md](docs/hyperliquid-setup.md): a Hyperliquid account and API wallet, testnet first
- Development: `python3 -m venv .venv && .venv/bin/pip install -e '.[test]' && .venv/bin/python -m pytest -q`

License: MIT.
