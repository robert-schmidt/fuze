# FAQ

This page answers common questions in a sentence or two each, with links to the full explanation.

**What does it cost?**
Nothing. The signal is free and public, the agent is open source, and FUZE takes no fee or share. Exchange fees and
funding on your own trades are yours.

**Is it real money today?**
The account trades practice money. The agent's default is a simulated account with no money. Mainnet (real money)
stays locked on each machine until that machine has passed the testnet rehearsal, and until more than half of FUZE's
proven trades have won (`fuze mode` and the homepage show the count). See [The three modes](modes/README.md).

**Will I make money?**
Nobody can say, and we make no claim. Our own tests say the short-term trades lose a little after costs; only the slow
trend made money in history, and the account no longer holds it since 6 December 2026. The account now holds
short-term trades only. See [What the tests found](../research/findings.md).

**Does FUZE see my account, balance or keys?**
Not your balance and not your keys. Your key stays on your machine and orders are signed there. The agent reports its
trades and results to our server: sizes as multiples of your balance, results in percent, never a dollar amount. Only
FUZE sees them unless you choose public; your Lighter account number is sent only if you prove it with
`fuze share prove`. See [What your agent reports](sharing.md).

**Can I turn the reports off?**
No. Every agent reports; you choose private (the default) or public with `fuze share`. Reading the signal on its own
needs no account and sends nothing.

**Which coins?**
Bitcoin, Ether, HYPE, LIT and Monero (XMR): what the account trades, and what the agent trades since 0.7.0. A coin the signal
names that your agent does not know is ignored and said once in its log, so a coin added later never stops the agent;
a newer agent trades it. You can follow fewer with `fuze limits --coins BTC,ETH`; a coin you leave out is closed and
never opened. See [Limits: Coins](limits.md#coins).

**What is the risk score?**
Each short-term trade scores 0 to 100: how much of the balance it can lose on a bad day, in tenths of a percent. At a
horizon above 1 your agent multiplies it by the wider stop and the smaller size (5 times at horizon 10). It follows a
trade whole when that score is at or under your risk allowed (standard 60) and skips it otherwise. The score orders how
much a trade can lose; it does not say how likely it is to win. See [Limits: Risk allowed](limits.md#risk-allowed).

**Scalper or slow?**
That is your horizon, from 1 to 10, asked at `fuze init` and changed with `fuze limits --horizon N`. At 1, the scalper
and the standard, your agent holds each trade as our account does and closes with it. Higher, it opens on our trade at a
smaller size, with its own take profit and stop loss further out (ten times ours and half the size at 10), and holds it
until one of them fills. A new horizon applies to the next trades. Nothing we measured says one horizon does better. See
[Limits: Horizon](limits.md#horizon).

**Can I keep the agent out of quiet hours?**
Yes. Each coin in the signal carries an activity score from 0 to 100: how busy its market is now against its own last
six days. `fuze limits --activity-min 30` makes the agent open trades only while a coin's activity is 30 or more;
`fuze limits --activity-max 40` opens only in quiet hours. Outside your range a short-term trade is skipped whole;
nothing held is closed because of it. The standard, 0 to 100, opens at any
activity. The score says how busy a market is, not how likely a trade is to win: nothing we measured says busy or
quiet hours trade better. See [Limits: Activity allowed](limits.md#activity-allowed).

**Why only Lighter?**
Lighter charges no trading fee on regular orders on a standard account, and costs decide whether short-term trading
loses. See [Why costs decide](../research/costs.md). Lighter describes itself as "a zero-knowledge rollup on top of
Ethereum" and says "All operations including matching and liquidations are proven cryptographically and verified
publicly on Ethereum" (https://lighter.xyz); its sequencer first gives "soft finality", before the proofs land
(https://docs.lighter.xyz/about-lighter/technical-architecture-lighter-core.md). Lighter's terms exclude residents of
some countries; check yours.

**Why does my position differ from the account's?**
Your fills come at a different moment and price, your caps can cut it, and changes under the larger of $10 and 2% of
your balance are skipped: a very small size can mean nothing is held. `fuze status` shows per coin what the signal asks
for and what you hold. See [How following works](following.md).

**I lowered a limit. When does my position shrink?**
Within seconds, if the agent is running: it notices the changed settings on its next step and resizes, on the same
signal revision. A raise you confirmed with `RAISE` applies the same way, without a restart. A position held at a
horizon above 1 is the exception: it stays as it was opened until its own take profit or stop loss fills.

**Can I follow only the slow trend?**
No. Since 6 December 2026 the account holds no slow trend position, and the signal carries none. To hold trades longer,
choose a higher horizon.

**What happens if my computer sleeps or the agent stops?**
Positions stay as they are. On Lighter each trade keeps its take profit and stop loss on the exchange, and anything no
pair covers keeps its [emergency stop](following.md#6-the-emergency-stop), about 20% from the price the agent last
saw. When the agent starts again it reads the account and catches up with the latest signal.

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
No. It is one account's signal, followed by the settings you choose. Read [Risks, plainly](../risks.md).
