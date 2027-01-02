# FAQ

This page answers common questions in a sentence or two each, with links to the full explanation.

**What does it cost?**
Nothing. The signal is free and public, the agent is open source, and FUZE takes no fee or share. Exchange fees and
funding on your own trades are yours: Hyperliquid takes a trading fee on every order, Lighter takes none from a
Standard account.

**Is it real money today?**
The calls carry no money, and our own agents trade practice money. The agent's default is a simulated account with no money.
Mainnet (real money) is your own choice: each machine first passes the testnet rehearsal on your exchange, and then you
switch it yourself in a terminal. See [The three modes](modes/README.md).

**How do I get to real money?**
Run `fuze go-live` in a terminal, or answer `mainnet` when `fuze init` asks with which money. It leads through a testnet
account, the rehearsal, your real account and the switch. You can lose everything on that account, and past results of our
calls promise no profit. See [Mainnet](modes/mainnet.md).

**Will I make money?**
Nobody can say, and we make no claim. Our own tests say the short-term trades lose a little after costs; only the slow
trend made money in history, in tests on the same history its settings were chosen on, so the future will be worse.
The signal carries it as our slow calls, on the six coins, which an agent follows at horizon 10; our own account stays on
the short-term calls. See [What the tests found](../research/findings.md).

**Does FUZE see my account, balance or keys?**
Not your balance and not your keys. Your key stays on your machine and orders are signed there. The signal knows
nothing about you either: it carries our calls, never a size, and each agent sizes on its own. The agent reports its
trades and results to our server: sizes as multiples of your balance, results in percent, never a dollar amount. Only
FUZE sees them unless you choose public; your Lighter account number is sent only if you prove it with
`fuze share prove`, and a Hyperliquid address is never sent. See [What your agent reports](sharing.md).

**Can I turn the reports off?**
No. Every agent reports; you choose private (the default) or public with `fuze share`. Reading the signal on its own
needs no account and sends nothing.

**Which markets?**
Ten: Bitcoin, Ether, HYPE, LIT, Solana, Zcash, gold, silver, WTI oil and the Nasdaq 100, all as onchain perpetual futures
(see [the markets it carries](../signal/README.md#the-markets-it-carries)). A new agent follows the six coins. To follow the
others too, run `fuze limits --markets all,commodity,index`, which asks you to type `RAISE`; for fewer,
`fuze limits --markets BTC,ETH`. What you leave out is closed and never opened. See [Limits: Markets](limits.md#markets).

**What is different about gold, oil and the Nasdaq 100?**
The calls and their rules are the same. The exchange behind them closes at night and on weekends, and when it reopens the
price can jump past your stop loss, so all of them together are held at no more than 1 times your balance. You follow them by
type, and a type includes every market of it the signal carries later. They have no slow calls: at horizon 10 nothing is
opened on them. See [Limits: Other markets, by type](limits.md#other-markets-by-type).

**Can I follow single stocks or currencies?**
The signal carries none. The agent knows the types `stock` and `fx` and would follow such a market once you choose its type.

**How big are my trades?**
You choose your risk per trade: how much of your balance one entry loses if its stop loss fills (standard 2%, from 0.1
to 10). The agent sizes each entry from it and the call's stop loss: with $1,000 at 2% and a stop loss 2% away, an
entry is $1,200 at confidence 0.52 and loses $24, 2.4% of the balance, at its stop loss ($250 at 0.50, $600 at 0.51, the
standard lowest confidence, $1,400 at 0.54, $2,000 at 0.60 or more). When our algorithm makes a call again, your agent adds
one entry if its position is at a loss from its own average entry (never in profit, the standard), up to your adds per call
(standard 3, so at most 4 entries). With `--add-by-confidence on` the repeat's own confidence decides instead. See
[Sizing](sizing.md).

**What is the confidence?** On a short-term call it is the chance that the call wins, as our model measures it when the
call opens, learned from six years of our algorithm's calls on coins. A call wins when it ends in its own direction: with take
profit and stop loss both 2% away that is close to a coin flip: few calls are over 0.56 and almost none reach 0.60. It
is an estimate, not a promise: over any 100 calls the share won can easily be anywhere from about 42% to 62%. Your agent sizes
each entry from it: your risk per trade times 0.25 at 0.50, 0.6 at 0.51, 1.2 at 0.52, 1.4 at 0.54 and 2 at 0.60 or more.
Slow calls are not measured and carry 0.50; each risks your risk per trade.

**Why is an unsure call so small?** Because what a call earns on average grows with its confidence and is about nothing
at 0.50. We measured it on 1.4 million answers of our algorithm on 36 coins our model never learned from, 2022 to 2026: after costs of
2 bps, -5 bps at 0.48, 0 at 0.50, +2.5 at 0.505, +7 at 0.52, +11 at 0.54. A replay of the standard rules opening every call
since 2022 fell 52% at its worst with these sizes, against 86% with the sizes before 0.25.0. In 2025 and 2026 alone the
bigger sizes earned more, with a deeper fall.

**Why does my agent open so few calls?** Our algorithm makes every call it finds, about fifteen to twenty a day over the six
coins and about seven more on gold, silver, oil and the Nasdaq 100. Your agent opens those on your markets at its lowest
confidence or more: the standard for a new agent, 0.51, is about five a day on the six coins.

**Can I follow only calls with a higher confidence?** Yes, since agent 0.23.0: `fuze limits --confidence-min 0.54`. The
standard for a new agent is 0.51, and 0.50 follows every call; an agent set up before 0.24.0 keeps 0.50. A higher setting
opens far fewer, and each entry is larger. Nothing you hold is closed because of it. See
[Limits: Lowest confidence](limits.md#lowest-confidence).

**What happens when the calls turn from short to long?**
While a short call is open, a long answer on that market is ignored, with one exception: a call at 0.51 or more ends an
open call under 0.51 and takes its place. Once it has ended, the next call may be a long. At horizon 1 your agent closes when
the call ends; if it sees the new long call before it has closed, it turns: it cancels the take profit and stop loss, closes
the short with a reduce-only order, then opens one long entry. At horizon 10 your agent follows our slow calls instead, which
turn only when the trend turns: it closes the slow short and opens one long entry. See [How following works](following.md#3-choose-what-to-do-on-each-market).

**Scalper or slow?**
That is your horizon, 1 or 10, asked at `fuze init` and changed with `fuze limits --horizon 10` or
`fuze limits --horizon 1`. At 1, the scalper and the standard, your agent follows our short-term calls: it holds each
call under its own take profit and stop loss at the call's distances from your own average entry, adds by your add
rule, turns when the call turns and closes when it ends. At 10, slow, it follows our slow calls, on the six coins only: the
side our slow trend rule holds for days to weeks, one entry each, sized on the call's 15% trailing stop, under the emergency
stop alone, closed when the call ends. Raising the horizon asks you to type `RAISE`. Why there is nothing in between:
[Limits: Horizon](limits.md#horizon).

**Can I keep the agent out of quiet hours?**
Yes. A market in the signal can carry an activity score from 0 to 100: how busy it is now against its own last six days.
`fuze limits --activity-min 30` makes the agent open a call only when its market's activity was 30 or more when we opened it; `fuze limits --activity-max 40` opens only in quiet hours. Outside your range a call is skipped whole;
nothing held is closed because of it. The standard, 0 to 100, opens at any
activity. The score says how busy a market is, not how likely a trade is to win, and nothing we measured says busy or
quiet hours trade better. See [Limits: Activity allowed](limits.md#activity-allowed).

**Lighter or Hyperliquid?**
Your choice, asked first at `fuze init` (Lighter is the standard) and changed with `fuze exchange`, in simulation with
the agent stopped. The signal is the same on both, and both trade all ten markets. The main difference is cost: Lighter
charges no trading fee on regular orders on a Standard account. Hyperliquid's base rate depends on the market: to open and
close costs 0.09% of the position's value on the six coins, 0.18% on gold and 0.018% on silver, oil and the Nasdaq 100.
Costs decide whether short-term trading loses. See [Why costs decide](../research/costs.md).

Lighter describes itself as "a zero-knowledge rollup on top of Ethereum" and says
"All operations including matching and liquidations are proven cryptographically and verified publicly on Ethereum"
(https://lighter.xyz); its sequencer first gives "soft finality", before the proofs land
(https://docs.lighter.xyz/about-lighter/technical-architecture-lighter-core.md). Lighter's terms exclude residents of
some countries; Hyperliquid's exclude persons in the United States and Ontario, Canada, among others; check yours. We
have not traded on Hyperliquid with an account of our own. See [Hyperliquid account and API
wallet](../hyperliquid-setup.md).

**Why does my position differ from FUZE standard's?**
FUZE standard is the agent we run ourselves with the standard settings, apart from two: it opens every
call (lowest confidence 0.50, a new agent's is 0.51) and it adds by the repeat's confidence. So it holds calls yours does not
open. Your position is sized from your own balance and
risk per trade, not from its. Your fills also come at a different moment and price, your take profit and stop loss rest at
the call's distances from your own entry, your caps can cut it, your add rule decides each add, you may follow other markets,
and changes under the larger of $10 and 2% of your balance are skipped. `fuze status` shows per market what the agent aims
for and what you hold. See [How following works](following.md).

**I lowered a limit. When does my position shrink?**
A lowered cap (cap per position, exposure cap, balance ceiling) applies within seconds, if the agent is running: it
notices the changed settings on its next step and cuts what you hold, on the same signal revision. A lowered risk per
trade or adds per call applies to the next entry; what is held keeps its size. A raise you confirmed with `RAISE`
applies without a restart, and a raised cap never grows what you hold: it leaves more room for the next entries. A
position an agent before 0.16.0 opened at a horizon above 1 is the exception: it stays as it was opened until its own
take profit or stop loss fills.

**Can I follow only the slow trend?**
Yes, on the six coins: at horizon 10 (`fuze limits --horizon 10`) your agent follows our slow calls, the side our slow trend
rule holds on each coin, and not the short-term calls. Our own account holds no slow position. A slow
position is held for days to weeks under the emergency stop alone, and the rule went through deep drops in history. See
[The slow trend and our slow calls](../account/trend.md).

**What happens if my computer sleeps or the agent stops?**
Positions stay as they are. On the exchange each position keeps its take profit and stop loss on the exchange, and
anything no pair covers, a slow position included, keeps its [emergency stop](following.md#6-the-emergency-stop), about
20% from the price the agent last saw. When the agent starts again it reads the account, reports a take profit or stop
loss that filled meanwhile, and catches up with the latest signal.

**What happens if the FUZE server goes down?**
After 60 seconds without a valid message the agent holds and opens nothing new. Set `stale_flat_min` to close everything
after a while instead. See [Freshness and states](../signal/states.md).

**Can my AI tool raise my limits or switch to real money?**
Not through the MCP server. With shell access it could do anything you can, typed confirmations included, and read your
key: the confirmations are not a barrier against a program running as you. Do not give an AI tool unattended shell
access on a machine that holds a mainnet key. See [Security model](security.md) for why the exchange-side setup is what
protects the money.

**Where do I install it from?**
Only from its repository, https://github.com/robert-schmidt/fuze: `uv tool install` or `pipx install` with that address
in the command, or a clone. See [Install](start/install.md).

**Can I run it on a server?**
Yes, on Linux, in a terminal or a service you control. Set `FUZE_NO_KEYRING=1` if there is no keyring. Typing the key and
the confirmations still need a terminal.

**How do I stop everything right now?**
`fuze flatten` (or ask your AI tool to flatten). Then stop the agent once it is flat.

**Is this financial advice?**
No. It is our calls, decided on by the settings you choose. Read [Risks, plainly](../risks.md).
