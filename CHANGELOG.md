# Changes

What changed in each version of the FUZE agent. Every new version asks for a new testnet rehearsal (`fuze rehearse`)
before mainnet unlocks on a computer again, also when nothing changes in how orders are sent: the rehearsal is recorded with
the version that passed it. An agent that already trades real money starts again after an update only once the rehearsal
has passed with the new version. The entries say whether a version changes how orders are sent. A change to our calls
themselves is listed too, by its date: it reaches every agent through the signal.

## 0.30.1 (2 January 2027)

**The local page (`fuze ui`) says what your agent really does with each call and each position,** also on gold, silver, oil
and the Nasdaq 100.

- **A call that is not opened says why, as long as it is so:** our signal has the market on hold, your exchange has too little
  traded there or too wide a book, its price is more than 1% from ours, or there was no room under your caps. `fuze status`
  gives these reasons too. Both said them at the first step only.
- **A position says when it is not simply held until its call ends:** your agent is paused or not running, it is closing it
  and the order has not gone through, there is no fresh signal, our signal has the market on hold, or the exchange does not answer and the figures are
  from the last read. A stop loss the price has jumped past says so.
- **Calls on types of market you do not follow are only counted,** with the command that follows them.
- **An old agent or an old page left running after an update is named,** with what to do. An open page loads itself again.
- **What is not known is not shown as a fact:** an account that was not read yet no longer reads "nothing held", and with a
  `config.json` that cannot be read the page works with the last settings your agent could read, not with the standard ones.
- **With the keyboard** you can walk through the whole page: it no longer loses your place when the figures change.
- **Help texts put right:** what the cap per position cuts, how a stop loss can lose more than its figure, the size at
  confidence 0.51. The way to test or real money is `fuze go-live`, one guided step at a time.
- **An agent that follows none of the six coins** no longer lists them in its log and in the last step it names.
- **An update changes no setting,** and there is no change to which calls are followed or how orders are sent.

## 0.30.0 (2 January 2027)

**Our signal now carries calls on gold, silver, WTI oil and the Nasdaq 100,** beside the six coins, and the agent's own texts
say markets.

- **Your agent follows the new calls only when you chose their types.** Gold (XAU), silver (XAG) and WTI oil (WTI) are of
  the type `commodity`, the Nasdaq 100 (US100) of the type `index`. To follow all four beside the six coins:
  `fuze limits --markets all,commodity,index`, which asks for `RAISE`. An agent of 0.29.0 with these types in its settings
  follows them too. Everyone else's agent goes on as before.
- **The same rules on every market:** take profit and stop loss 2% from the call's price, and a call ends after 24 hours at
  the latest. Our slow calls stay on the six coins, so at horizon 10 the agent opens nothing on the four others.
- **`--markets` is a second name for `--coins`** in `fuze init` and `fuze limits`. Both set the same setting; giving both at
  once is an error. For AI tools, `lower_limits` takes `markets` or `coins` in the same way, and `status` shows the setting
  under both names. In `config.json` the setting keeps its name, `coins`.
- **The setup question says what you can follow:** the six coins, which stay the standard, and the types of other markets,
  with examples and with what a type includes.
- **Names instead of symbols:** the agent and its local page say Gold, Silver, WTI oil and Nasdaq 100. A market without a
  name of its own is called by its symbol. The list of recent orders on the page names the market too.
- **Choosing a type now also says** that the price of such a market can jump past a stop loss when the exchange behind it
  opens again after a night or a weekend.
- **After an update the old program keeps running until you stop it and start it again.** `fuze limits` now says so when the
  running agent is another version than the command: an old one may refuse a setting it does not know, and with it every
  later change.
- **The worked example names a market you follow.** It said Bitcoin to everyone, also to an agent that follows only other
  markets, where an entry is held to 1 times the balance.
- **The local page shows prices under 10 cents with four figures,** and messages point to the setup guides on
  docs.fuze.trade.
- **`server.json` names no package any more.** It pointed to a name on PyPI that is not ours. Install from this repository.
- **An update changes no setting,** and there is no change to how orders are sent, on any market.

## 0.29.0 (2 January 2027)

**Your agent can follow other markets beside the six coins, by their type:** commodities, indices, stocks, currencies and
other coins that the signal may carry.

- **Nothing changes until you ask.** An update keeps your coins, and a new agent starts with the six. To add types:
  `fuze limits --coins all,commodity,index`, which asks for `RAISE`.
- **A type includes what comes later:** every market of that type our signal carries, also one it starts to carry in the
  future, without asking you again.
- **Limits of their own.** All of them together are held at no more than 1 times your balance, inside your exposure cap.
  The agent opens one only when your own exchange lists it open in cross margin, with at least $1,000,000 traded in 24 hours
  and as much open, a fee of at most 0.1% a side, a narrow order book and a price within 1% of the signal's.
- **On Lighter and on Hyperliquid,** there also on the builder exchange `xyz`, with the account in Unified mode. Your agent
  tells you in one line when opening and closing a market costs more than 0.1%. A Lighter API key restricted to markets has to
  allow the new ones.
- **The six coins come first.** An order that does not fill, an exchange that does not answer or a mistake in the message on
  one of these markets never stops them. They can be held up for a moment: 10 seconds by each request that stays without
  an answer, and up to about a minute when several of these markets cannot be closed at once, because the agent keeps its
  reads under the exchange's limit.
- **What you hold of such a market stays under its take profit and stop loss,** also when an order that closes it does not
  go through. The agent then tries again after 60 seconds, and after several in a row later each time, up to 15 minutes, unless
  a new call waits for that close.
- **A mistake in a message:** an entry that cannot be used drops that market; a malformed price, activity or call of one leaves
  the six coins to be read alone until the next good message, and the agent says so.
- **What you hold yourself in such a market** on the agent's account is taken for the agent's and is closed, also in a market
  added later.
- **When this version came out, the signal carried the six coins alone.** What it carries now is listed in
  [The signal](docs/signal/README.md#the-markets-it-carries).
- **The signal:** one optional field, `markets`, in the same version 5 message: see [the protocol](docs/PROTOCOL.md#markets-the-message-describes).
  Older agents do not read it.
- **Closing everything is surer.** With `fuze flatten`, the daily loss stop or a flat signal, a coin whose order does not fill
  no longer keeps the others open until the next try. On Lighter it also works while the market list does not answer.
- **Apart from that, orders on the six coins are sent as before.**
- **Before you go back to an older version,** run `fuze limits --coins all` with this one and wait until `fuze status` shows
  nothing held outside the six coins.

**Real money is your own choice, made when you set up the agent or later.** The record's lock has ended: mainnet no longer
waits until our proven calls have made money after costs, and the agent no longer reads our public record for it.

- **How to choose it:** answer `mainnet` at `fuze init`, or run `fuze go-live` or `fuze mode mainnet` later. `fuze init` now
  leads through the same steps as `fuze go-live`: a testnet account, the rehearsal, your real account, the switch.
- **Everything else that guards real money stays:** the testnet rehearsal on this machine with this version, the switch only
  in a terminal, with the agent stopped and nothing open, the question for a balance ceiling, `RAISE` and `REAL MONEY`.
  Simulation stays the standard, and an update changes nobody's mode.
- **On Lighter the switch now also refuses** an account with a position in a market the agent does not know, or with any open
  order that is not the agent's. Before, it saw only positions in its own markets.
- **At the switch** the agent says, as before, that you can lose everything you put on the account, and now also that past
  results of our calls promise no profit.
- **The entries of 0.6.1, 0.16.1 and 0.27.0 below** describe the lock as it was then. Agents before 0.29.0 keep it.

## 0.28.0 (1 January 2027)

**The standard lowest confidence is now 0.51**, 0.52 before: a new agent opens about five of our calls a day instead of two.

- **Your agent keeps its setting.** An update changes nothing in which calls it opens. Set up before 0.24.0 it opens every
  call; set up since then it asks for 0.52, the standard until today.
- **At 0.52 you now get fewer calls.** One call is open per coin, and from today a call at 0.51 is no longer ended when a
  surer one comes (our limit for that was 0.52). In a replay since 2022 an agent at 0.52 got 35% fewer calls than
  before, and 43% fewer in 2026 alone. To take the new standard: `fuze limits --confidence-min 0.51`, which asks for `RAISE`.
- **The public win rate counts the calls at 0.51 or more**, those since 31 December again. A later change of this limit will
  hold only for the calls opened after it; `/v1/record` lists every limit and when it began.
- **Why:** in that replay, on five of our coins, calls at 0.51 or more won 52.2% and calls at 0.52 or more 52.0%, and there
  are twice as many of them. An entry at 0.51 is half the size of one at 0.52. A replay is no promise.
- **Orders are sent as before.**

## 0.27.0 (1 January 2027)

**Trade on Lighter or on Hyperliquid.** The signal is the same; where your agent opens the positions is now your choice, and
the first question `fuze init` asks.

- **An agent that is already set up stays on Lighter** and trades as before. To change: `fuze exchange hyperliquid`, in
  simulation with the agent stopped, so nothing is ever left open on the other exchange. Each exchange has its own account,
  key and testnet rehearsal. [Hyperliquid account and API wallet](docs/hyperliquid-setup.md) has every step.
- **Hyperliquid takes a trading fee**, about 0.045% of each order's value at its base rate; Lighter takes none from a standard
  account. The simulation now takes the chosen exchange's fee on every fill, and the lock on real money counts it: on
  Hyperliquid FUZE's proven calls must have made money after that fee too. At today's record they have not.
- **The key is an API wallet's**, which can trade for your account and cannot withdraw. FUZE checks with Hyperliquid that your
  account approved it and refuses the account's own key. It lasts at most 180 days, and cannot be restricted to some markets.
- **Prices:** the agent sizes and trades at the exchange's own price, and opens or adds nothing where that is more than 1%
  from the signal's.
- **Not tried by us with an account of our own:** we have none on Hyperliquid yet. It is tested against its public API, its
  official SDK and a stand-in for the exchange; the rehearsal runs every kind of order on your own testnet account first.
- **Sharing:** the settings an agent reports now include the exchange, and a closing trade's result is after its fee. A
  Hyperliquid address is never sent, so `fuze share prove` shows only a Lighter account.
- **On Lighter orders are sent as before**, with one exception: when what is missing of a position is under the exchange's
  smallest order, the agent no longer places the take profit and stop loss again at every step.
- **`fuze keys` in the mode you trade in** refuses another account typed at its question, as it already did for `--account`:
  leave the mode first, which checks that nothing is open. A new key for the same account is taken as before.

## 0.26.0 (1 January 2027)

**Adds can follow the repeat's own confidence.** When our algorithm makes a call again, the signal now carries how likely
that repeat is to win (`repeat_confidence`), and a new setting lets it decide the add:

- **`fuze limits --add-by-confidence on`** takes the place of the add rule: one entry is added when the repeat was measured
  at 0.50 or more and your position is at a loss or less than 100 bps in profit, sized by the repeat's confidence, not the call's.
- **Off for everyone unless turned on.** An update changes nothing in how your agent adds. Turning it on or off asks for `RAISE`.
- **Our own account, FUZE standard, runs it** from today. In our test on history it did better than adding at any loss in each
  year since 2022, and about as well as never adding. [Repeats and adding](docs/account/short-term/adding.md#what-the-tests-found)
  has the test and where it stayed within luck.
- **The `trades` tool and the page read a trades file that a hard stop of the computer left with empty bytes in it.**
- **Orders are sent as before.**

## 0.25.0 (31 December 2026)

**The lower a call's confidence, the smaller the trade.** An entry risks your risk per trade times a factor by the call's
confidence, and that factor now falls steeply under 0.52:

| Confidence | 0.50 | 0.51 | 0.52 | 0.54 | 0.60 or more |
|---|---|---|---|---|---|
| Factor now | 0.25 | 0.6 | 1.2 | 1.4 | 2 |
| Factor before | 1 | 1.1 | 1.2 | 1.4 | 2 |

- **Nothing changes at 0.52 and over,** so an agent at the standard lowest confidence trades as before. An agent that opens
  every call still opens every call, the unsure ones small. No entry is bigger than before.
- **Why:** what a call earns on average grows with its confidence and is about nothing at 0.50. We measured it on 1.4 million answers of
  our algorithm on 36 coins our model never learned from. A replay of the standard rules opening every call since 2022 fell 52%
  at its worst, against 86% with the sizes before. In 2025 and 2026 alone the bigger sizes earned more, with a deeper fall.
- **Slow calls keep their size** (horizon 10): they are not measured, and each risks your risk per trade.
- **What you hold is not resized.** The new sizes count from the next entry. On a small balance or at a low risk per
  trade an entry at 0.50 can fall under the smallest change the agent makes, the larger of $10 and 2% of the balance: it
  is then not opened, and `fuze status` says so.
- The formula is in [Sizing](docs/agent/sizing.md).
- **Orders are sent as before.**

## 0.24.1 (31 December 2026)

**An agent set up before 0.24.0 keeps opening every call.** The standard lowest confidence of 0.52 is for new setups.

- A settings file without `confidence_min` (every agent set up before 0.23.0) now gets 0.50, every call, as it had
  before. 0.24.0 gave it 0.52, so it would have opened about two calls a day where it opened all of them.
- To open only the surer calls: `fuze limits --confidence-min 0.52`. If you chose a value yourself, it is kept.
- **FUZE standard and our tests 1 to 11 open every call again.** Test 12 stays at 0.53.
- **Orders are sent as before.**

## 0.24.0 (31 December 2026)

**The standard lowest confidence is now 0.52** (`confidence_min`, `--confidence-min`), 0.50 before. Our algorithm makes
every call its rules find, and your agent decides which it takes: at 0.52 about two a day, at 0.50 every call.

- **A saved setting is kept.** A settings file without `confidence_min` (every agent set up before 0.23.0) takes 0.52. A
  file that has it saved keeps its value: one that 0.23.0 saved holds 0.50 unless you chose another, and so opens every
  call. To take the standard there: `fuze limits --confidence-min 0.52`.
- **Nothing you hold is closed by the update.** The setting decides only whether a short-term call is opened.
- Lowering it, to 0.50 too, still asks you to type `RAISE`.
- **Orders are sent as before.**

## Our calls (31 December 2026)

**Each short-term call now carries a measured confidence, our algorithm makes every call its rules find, and your agent
decides which it takes.** The confidence is the chance that the call wins, as our model measures it when the call opens,
learned from six years of our algorithm's calls. A call wins when it ends in its own direction: with take profit and
stop loss both 2% away that is close to a coin flip. It runs from 0.50 to 1; a call measured at 0.50 or under, or not
measured, carries 0.50. Few calls are over 0.56 and almost none reach 0.60. Before, every call carried 0.50, which said
nothing.

- **How many:** about fifteen to twenty calls a day over the six coins. A new agent, at a lowest confidence of 0.52,
  opens about two a day. An agent at 0.50, and every agent set up before 0.24.0 unless its user chose a lowest
  confidence, opens every call.
- **From 30 December 2026 22:47 UTC until 0.24.0** our side made only calls at 0.52 or more.
- **A surer call takes the place of a less sure one.** One call is open per coin. A call at 0.52 or more ends an open
  call under 0.52 at the price of that moment (`how` is `replaced` in the record) and opens with a new `id`, on the same
  or the other side. A call at 0.52 or more is never ended that way. An agent holding the ended call treats the new one
  as any new call.
- **Entries are larger on surer calls.** Your agent already sizes an entry by confidence: an entry at 0.52 is 1.2 times
  one at 0.50, so with a risk per trade of 2% it loses 2.4% of the balance at its stop loss, and at 0.54 it loses 2.8%.
  To risk less on each entry, lower your risk per trade with `fuze limits --risk-per-trade`.
- **The signal's format did not change.**
- **The public win rate counts the calls that our model measured at 0.52 or more when they opened.** The other calls
  stay listed and are counted apart. The real-money lock still judges every proven call: unchanged.
- A call's confidence is fixed for its `id` and is part of its time-stamped opening. Slow calls are not measured and
  keep 0.50.
- **What the history says:** in a test on history since 2022, on five of our coins, calls at 0.52 or more won 52.0% and
  all calls 50.2%, and the standard agent's deepest fall was 32% with the surer calls alone against 95% with every call.
  A test on history is no promise. Over any 100 calls the share won can be anywhere from about 45% to 59%.

## 0.23.0 (31 December 2026)

**New setting: the lowest confidence at which the agent opens a call** (`confidence_min`, `--confidence-min`), from
0.50 to 1 with at most two decimals. The standard, 0.50, follows every call.

- **Nothing changes when you update:** a saved config without the setting gets 0.50.
- **It decides only whether a short-term call is opened.** A position or a call the agent holds is never closed, cut or
  dropped because of it, and adds to a held call go on as before. Slow calls are not measured and are always followed.
- **A higher setting means far fewer calls, not more wins:** in our test on history calls at 0.53 to 0.55 and more won
  about as often as those at 0.52 and more. Entries are larger, because size follows confidence: with a risk per trade
  of 2% an entry at 0.54 risks 2.8%.
- **Lowering it counts as raising risk** (it asks you to type `RAISE`, or takes `--confirm RAISE`). Raising it applies
  at once, also through the MCP tool `lower_limits`.
- It is asked by `fuze init`, shown by `fuze limits`, `fuze status`, the local page and the MCP `status` tool, and is
  part of the settings your agent reports.
- The worked example in `fuze init`, `fuze limits` and the status tool is now a call at confidence 0.52, or at your
  lowest confidence if that is higher: with $1,000 at 2% it opens $1,200 and loses $24 at its stop loss.
- Narrowing the activity allowed no longer drops a call that was just ordered and not yet shown by the exchange, or a
  call held under its take profit and stop loss that the agent has no memory of after a start, and no longer cuts what
  you hold to your caps on its own. The same holds for the new setting.
- **Fixed: a cap lowered while the agent was stopped** (largest position, exposure or counted balance), or in the moment a
  new message arrived, was not applied to what the agent held. It now cuts it at the first step, as it does while the
  agent runs.
- Once 0.23.0 has saved your settings with the new one in them, an older agent does not load that file.
- Nothing about how orders are sent changed.

## 0.22.0 (29 December 2026)

**The standard risk per trade is 2% of the balance, 1% before.** The range stays 0.1% to 10%.

- **Your setting stays.** An update never raises your risk: a saved config keeps its own risk per trade, or 1% if it
  names none. Only a new setup starts at 2%. To move yours: `fuze limits --risk-per-trade 2` (it asks you to type
  `RAISE`).
- **What it means:** with our calls' stop loss 2% away, one entry is as large as your balance and loses 2% of it at its
  stop. The standard exposure cap stays at 3 times the balance, so it holds three full entries: a call or an add that finds less than
  half of its room is not taken.
- **What the history says:** over six years of our calls the standard agent's balance ends about where it did at 1%
  (83% down against 84%), with far larger swings on the way: 125 days cost 10% of the balance or more instead of 22. See
  [The bracket](https://docs.fuze.trade/account/short-term/bracket.html#why-these-distances).
- The worked example in `fuze init`, `fuze limits` and the status tool now shows a stop loss 2% away, as our calls have.
- Nothing about how orders are sent changed.

## Our calls (27 December 2026, 16:05 UTC)

**A call's take profit and stop loss are both 2% from its price, and it ends after 24 hours at the latest**, on every
coin. Before: take profit 1.5%, stop loss 1%, 8 hours, and a burst (a call against the slow trend) had a nearer stop loss
and ended after an hour if it was losing then.

- **You need agent 0.21.0 or newer to follow them.** An older agent opens none of these calls.
- **Why:** on 77,615 calls since 2021, 50% won instead of 37%, and the standard agent's daily results added up to
  about zero over six years where they added up to a large loss with the old distances. That is not a profit, and a
  balance that compounds would have lost 84% (added 29 December): see
  [The bracket](https://docs.fuze.trade/account/short-term/bracket.html#why-these-distances).
- **An entry still loses your risk per trade at its stop loss**: it is half as large. There are about 40% fewer calls, each
  held longer.
- **The record counts the calls from before and after together**, in one win rate and one average, and so does the
  real-money lock. Our own agents kept their balances and results too.
- A call that was open at the change kept its levels and its end.

## 0.21.0 (27 December 2026)

The agent accepts our new calls, whose stop loss is 2% away.

- **A call is opened and added to when its stop loss is at most 2.5% from its price** (1.5% before). Our algorithm's
  calls moved to a take profit and a stop loss 2% from their price the same day (above). **An older agent
  opens none of those calls**, so update before you go on following.
- An entry still loses your risk per trade at its stop loss: with the stop twice as far, it is half as large.
- Nothing else about how orders are sent changed.

## 0.20.0 (27 December 2026)

A public agent's page shows its positions in full.

- **A public agent also reports, every 5 minutes, each position's average entry price, its take profit and stop loss
  prices and the leverage Lighter allows on that market.** Its page in the FUZE Fellowship shows them beside the size,
  with how far each position has come. `fuze share` lists them.
- **A private agent's reports are unchanged.** No agent sends a balance, a dollar amount or a number of coins, as
  before.
- Nothing about trading changed.

## 0.19.0 (25 December 2026)

**FUZE now also calls Zcash (ZEC).** It is a sixth coin: Bitcoin, Ether, HYPE, LIT and Solana stay, and the same rules
and settings apply to every coin. It is one more coin to trade, not a better result: on six years of ZEC prices our
algorithm's calls came out around zero before costs, like on the other coins (16,065 calls, -0.98 hundredths of a percent
a call on average before costs).

**A position that lost its stop loss is repaired within seconds, not at the signal's next change.** When Lighter refused a
take profit and stop loss, or the account could not be read right after an opening order, a short-term position could stay
open with only the emergency stop 20% away until the signal changed. The agent now looks again at every step: it places
the pair, or closes the position when its call is over, and tries again every 60 seconds until it is done.

- **Your settings stay.** A config.json that lists its coins keeps exactly those, and an update never adds Zcash to it.
  To add it: `fuze limits --coins all`, or `--coins BTC,ETH,HYPE,LIT,SOL,ZEC` (a raise: it asks you to type `RAISE`). A
  new setup follows all six.
- **If your Lighter API key is restricted to some markets**, add Zcash (market 90) to it before you switch ZEC on, or
  its orders are refused (the other coins carry on).
- **On Lighter, Zcash is market 90**, at up to 20 times leverage (read from Lighter's market list, like every coin). It
  is not on Lighter's testnet, so the rehearsal cannot trade it; the rehearsal trades Bitcoin.
- **An agent before 0.19.0 ignores Zcash calls** (it says once in the log that the signal names a coin it does not
  know) and trades the other coins as before.
- With six coins, up to six short-term positions can be open at once. With the standard settings your caps are the same
  as before: the exposure cap, the 90% margin limit and the daily loss stop.

- **Going back to 0.18.0:** first run `fuze limits --coins BTC,ETH,HYPE,LIT,SOL` and let the agent close any Zcash
  position. 0.18.0 does not read a settings file that names ZEC and does not manage that market.

With the same coins as before, and nothing refused, the orders sent are 0.18.0's. With Zcash on, its positions share your
caps, so another coin's call may be opened smaller or not at all. Like every version it asks for a new testnet rehearsal
before mainnet.

## 0.18.0 (25 December 2026)

**The moving stop no longer runs on a call opened in a busy, fast market.** Such a call keeps its take profit and its
stop loss until one of them fills or the call ends. Every other call has the moving stop as before, and adds at a loss
work the same on both.

- **What counts as busy and fast.** Each call now carries a speed score beside its activity: how far its coin's price
  moved in the hour before the call, from 0 to 100 against the coin's own last six days. A call that opened with both
  scores at 50 or more is busy and fast; about half of our calls are. Both are fixed when the call opens. If the signal
  does not carry one of them, the moving stop runs.
- **Why.** In a fast market the moving stop closed many trades early that went on to their take profit. We replayed the
  standard agent on six years of our calls, with the test written down before it ran: this way it lost about a third
  less, and less in each of the four periods.
- **What it costs.** It wins less often, 48% of the trades instead of 60%, and its worst day was -16.5% of the balance
  instead of -14.3%. Both ways lose over those six years.
- **Your settings stay.** `fuze limits --trail off` still means no moving stop on any call. `fuze status` says when a
  call has none: "No moving stop on the Bitcoin call 4411: it opened in a busy, fast market (activity 71, speed 88, both
  50 or more)." The local page shows each call's speed.
- **If you update while a position is open**, a stop loss the agent had already moved stays where it is. It never moves
  back.

Which orders are sent and their sizes are the same as 0.17.0's. An agent before 0.18.0 keeps working on the same signal,
with the moving stop on every call.

## 0.17.0 (25 December 2026)

**On testnet or mainnet, act before 15 January 2027.** Lighter retires its older API keys (Schnorr, 80 hexadecimal
characters) that day. Agents before 0.17.0 can sign with that kind only. Update, then follow
[Replacing an older key](docs/lighter-setup.md#replacing-an-older-key). Simulation needs no key and is not affected.

Which orders are sent, their sizes and their levels are the same as 0.16.1's; what signs them is Lighter's new SDK, so
the testnet rehearsal every version asks for matters here.

- **Both kinds of Lighter API key work**: the new ECDSA keys (64 hexadecimal characters), which Lighter's own SDK has made
  since December 2026 and the agent refused until now, and the older ones until Lighter retires them. The agent says so
  when you enter an older key and each time it starts with one.
- **A wallet's private key cannot be stored by mistake.** It has 64 hexadecimal characters as well, so the length no longer
  tells them apart. `fuze keys` now saves a 64-character key only once Lighter confirms it is the API key registered at
  that index of your account; otherwise nothing is saved. The key itself never leaves your computer.
- **`lighter-sdk` 1.3.3** (was 1.1.8), the oldest version Lighter names for the new keys.
- **Two messages say what happened.** A call the agent opened and closed at its own stop loss or take profit used to be
  listed as "not opened"; it now reads "the agent's position on call 4411 already closed at its own stop loss or take
  profit; that call is not opened again". And once the moving stop is past the average entry the status says "its stop
  loss now in profit" instead of a percentage of the balance.

## 0.16.1 (18 December 2026)

This version changes only the real-money lock; the orders sent are the same as 0.16.0's. Like every version it asks
for a new testnet rehearsal (`fuze rehearse`) on each computer before mainnet: the rehearsal record carries the version,
and mainnet unlocks only with a rehearsal of the version that will trade. Agents before 0.16.1 keep the old check, more
than half of the proven calls won beside the record's `open`; with calls that win 37% to 41% of the time they stay
locked.

- **Real money opens when FUZE's proven calls have made money after costs by more than luck explains.** Over at least
  500 proven calls, their average result, after 2 bps a call for costs, must be above zero by more than two standard
  errors. A proven call is unchanged: one whose opening and end are both time-stamped in a Bitcoin block. Its result is
  the price's move from the call's price to its end, in the call's direction, in bps. 2 bps a call is the simulated
  account's cost: 1 bp on each of two fills. With no real edge, a rule like this opens by luck about 1 time in 40. On
  18 December 2026 the lock is closed: the live record's average is below zero.
- **Why it changed.** The old rule opened when more than half of the proven calls had won. Our calls set a take profit
  1.5 times as far as the stop loss (150 against 100 bps), so they break even at 40% won; over four years of history
  and in the live record they win 37% to 41% of the time. More than half won could not open even if the calls made
  money, and it said nothing about whether they do.
- **The record gives two more figures, and the agent checks them itself.** `proven` in `/v1/record` now carries `avg`,
  the proven calls' average result in bps after 2 bps a call for costs, and `t`, that average divided by its standard
  error (the results' sample standard deviation over the square root of their number). `won` stays for the homepage
  and is no longer part of the rule. Real money opens only when `n` is a whole number of at least 500, `avg` and `t` are
  numbers, `avg` is above 0, `t` is more than 2 (exactly 2 stays locked) and the record says `open` is true. The 500
  and the 2 are written in the agent, so a record cannot loosen them. A record without `avg` and `t`, an unreachable
  server or a malformed field keeps it locked. As before, the lock only blocks a switch to mainnet: an agent already in
  mainnet keeps running, and leaving mainnet always works.
- **The messages give the new figures**, for example "Real money is locked: FUZE's 520 proven calls averaged -3.5 bps
  a call after costs; it opens when that is above zero by more than luck explains (more than 2 standard errors)." With
  fewer than 500 proven calls: "Real money is locked: FUZE has 120 proven calls, fewer than the 500 the lock asks for",
  with their average so far when the record gives it. `fuze mode`, `fuze go-live`, `fuze init`, the MCP server's modes
  topic and the local page (`fuze ui`) describe the new rule. See
  [The record's lock](docs/agent/modes/rehearsal.md#the-records-lock).

## 0.16.0 (18 December 2026)

This version changes which orders are sent, so it asks for a new testnet rehearsal before mainnet. Agents before
0.16.0 keep working unchanged on the same signal: they do not read the slow calls.

- **The horizon has two settings: 1 (scalper) follows our short-term calls; 10 (slow) follows our slow calls.** Before,
  a horizon above 1 opened our short-term call at a smaller size under a take profit and stop loss up to ten times as
  far, and held it until one of them filled. Replayed on four years of our calls (50,198 calls, 2023 to 13 December
  2026), that lost at every horizon tried: summed over the four years, about 625 percentage points of the balance at
  horizon 5, 317 at 7 and 190 at 10. A short-term call says nothing about the next days; what does carry over days is
  the trend itself, so the slow setting now follows the trend's own calls.
  - A slow call is the side our slow trend rule holds on a coin: its price against its price 14, 30 and 60 days before,
    on hourly prices, decided every 4 hours, the side most of the three agree on. One per coin, for days to weeks. It
    ends when the trend turns or goes flat, when the coin's trend is judged too choppy to trust, or when the price is
    15% worse than the best price since it opened (its trailing stop, checked every hour). The signal carries them
    since 18 December 2026 in an optional field, `slow`; the protocol stays version 5 (see
    [the protocol](docs/PROTOCOL.md#slow-calls)).
  - At horizon 10, when a slow call is live on one of your coins and the agent holds nothing there, it opens one entry
    at the market, also in the middle of a call, sized from your risk per trade on the call's 15% trailing stop: with
    $1,000 at 1%, $66.67 per coin, which loses $10 if the call ends 15% from your entry. The position rests under no
    take profit or stop loss of its own; the emergency stop, 20% from the price, rests on the exchange for it. The agent
    closes it when the call ends and turns it when a slow call on the other side replaces it. It never adds and has no
    moving stop; the activity allowed and the short-term wait do not apply. A position gone from the account (the
    emergency stop filled, or you closed it on the exchange) is not opened again on the same call. A message without
    slow calls says nothing about them: the agent holds what it has and opens nothing.
  - On the same four years of hourly prices, the slow rule, held at three quarters of the balance per coin on our five
    coins with a 15% trailing stop and 1 bp a fill, made about 134 percentage points of the balance a year before
    funding; 2025 was about flat, almost all of it came from longs, a third of its positions won, and the worst month
    lost about 47 points. That is a test on the history the rule's settings were chosen on, so the future will be
    worse than that. Our own account stays at horizon 1 and follows the short-term calls.
  - Changing the horizon closes, at the signal's next revision, what the agent opened on the other kind of call.
- **The caps bound what the agent opens and adds, never what it holds.** Before, when a new call or an add did not fit
  under `max_x` or the margin cap, every position was scaled down together, so held positions were cut to make room.
  Now a new call or an add takes the room left beside what is held; if that room is less than half of what the caps
  would allow it with nothing held, it is not taken at all (a sliver of a position is not worth its fills). A short-term call passed over for room is not opened
  later, even if room frees up; a slow call is opened once the room is there; an add that does not fit is not made and
  not counted. Two calls arriving in the same step share the room in proportion. Only when you lower a cap is what you
  hold cut to it, every coin in proportion. A held position never grows by the caps. Replayed on the same 50,198 calls
  with every coin on one account (the rule written down before the run), not cutting traded about 10% less (63,262
  against 70,483 times the balance over the four years on the five coins) and lost no more: 35 percentage points of
  the balance better with fills at each minute's close, 130 better with fills at the minute's worst price, the same
  worst day. On our own account's first week, cuts were 132 of its 506 trades.
- **Every call our algorithm publishes carries confidence 0.50 since 18 December 2026** (it was 0.55). Nothing in our
  tests ranks one call above another, and at 0.55 every agent sized an entry at 1.5 times its stated risk; at 0.50 an
  entry risks exactly your risk per trade. The confidence factor is unchanged: 1 at 0.50, rising to 2 at 0.60 and
  above. With $1,000, the standard 1% and a call with its stop loss 1% away, an entry is $1,000 and loses $10 if that
  stop loss fills; it was $1,500 and $15. This is a change of the signal, not of the agent.

What you will notice after updating:

- Entries a third smaller than before 18 December: that is the confidence of 0.50, and an agent of any version sees
  it.
- At horizon 1, fewer trades: what you hold is no longer cut to make room, and a call with too little room beside it is
  not opened. A cap per position alone still cuts an entry to it, as before.
- A saved horizon of 2 to 9 reads as 10: the agent follows our slow calls. A position an older agent opened at a
  horizon above 1 keeps the take profit and stop loss it rests under until one of them fills; only then does the agent
  follow the slow call on that coin. `fuze limits --horizon 1` goes back to the short-term calls (lowering, no
  `RAISE`).
- `fuze limits` says the horizon in the new words, and at horizon 10 its worked example is a slow call.

## 0.15.1 (13 December 2026)

This version changes only words; the orders sent are the same as 0.15.0's.

- **The add rule in words follows your settings.** With the standard (adds only at a loss), `fuze limits` no longer
  says what happens after an add in profit, and no longer says "in between it adds nothing". With adds turned off
  both ways, it says "Your add rule allows none".
- **The setting is called "adds in profit".** Its values read "never" or "from +80 bps of the average entry". The line
  after a change reads, for example, "Saved. Adds in profit: never.".
- **A refused raise names both values**, for example "adds in profit (now never, then from +80 bps of the average
  entry)".
- **The local page (`fuze ui`)** shows the standard add rule as "only at a loss, never in profit".

## 0.15.0 (13 December 2026)

This version changes the standard add rule, so a new agent sends different orders than 0.14.3; it asks for a new
testnet rehearsal before mainnet.

- **The standard agent adds only at a loss, never in profit.** `add_from_bps` is now 1,000 as standard, its most,
  which never adds in profit. It was 50. A replay of this agent on 50,198 calls of our algorithm over 2023 to 2026 found:
  - adds in profit cost money in every period;
  - adds at a loss about broke even;
  - adding only at a loss did better than the old standard in all three periods (2023-24, 2025, 2026) and on 8 of 8
    coins, with a smaller worst day. The test rule was written down before the result was computed.
  - Not adding at all did slightly better again, but not by the margin the test asked for.
  Over the whole replay every way of managing the calls lost money, because the calls themselves were about flat
  before costs; adding only at a loss lost less.
- A saved config keeps its own `add_from_bps`: an agent set up before 0.15.0 keeps 50 until you run
  `fuze limits --add-from-bps 1000` (stricter: no confirmation).
- The add rule in words: "only at a loss" when `add_from_bps` is 1,000.

## 0.14.3 (13 December 2026)

This version changes only what the agent reports; the orders sent are the same as 0.14.2's.

- **A closing trade's result is what the account got.** In simulation the agent now reports each close at the price
  it filled at: a market order with its slippage, and a stop loss at the first price seen past it. Before, it used the
  order's price and the stop loss's own level, so every close looked slightly better than it was. On our own account's
  first day the reported results added up to 0.7% of the balance more than the balance moved. On Lighter the result
  is measured as before.

## 0.14.2 (12 December 2026)

This version changes only what the log says; the orders sent are the same as 0.14.1's.

- When a call ends, the log says so: "LIT: call 166 ended; its position is closed." 0.14.1 closed the position with no
  reason given.
- A stop loss or take profit that filled is no longer logged as "Resync: the held position no longer matched what we
  last set". That line is kept for a position changed outside the agent.

## 0.14.1 (12 December 2026)

This version changes which orders are sent, so it asks for a new testnet rehearsal before mainnet. Found in our own
account's first day on 0.14.0: 40 of its 64 trades were the exposure cap resizing positions as other coins' calls opened
and ended, not opens, adds or closes.

- **A held position never grows by the caps.** When the exposure cap (or the margin) is full, a new call still cuts
  what is held to make room, as before; when a call ends, the positions left stay the size they are. 0.14.0 grew them
  back, which was an add outside your add rules, at whatever price, moving the average entry and the pair with it.
  Only an add under your add rules makes a position bigger.
- **The take profit and stop loss cover the whole position.** A step under the smallest change the agent makes is kept
  under the pair too, so the stop loss or take profit closes everything; before, that piece was left under the 20%
  emergency stop and closed on the next step.
- An emergency stop of ours found on Lighter without its record (the file was lost) is removed when nothing needs it.
- The signal sent again when the stream reconnects (every hour) is dropped without a log line; an older message is
  still logged as a replay.

## 0.14.0 (11 December 2026)

This version reads version 5 of the signal and changes which orders are sent, so it asks for a new testnet rehearsal
before mainnet. The signal now carries our algorithm's calls and nothing of any account (owner, 11 December 2026: "the
signal should be agent agnostic"); your agent decides everything else itself, with our own account's rules as the
standard settings. Our own account is a public example: it runs this same agent with the standard settings.

- **Signal version 5** (`/v5/signal`, `/v5/stream`). Each call has its price when it opened (`px`), the take profit and
  stop loss it set then (fixed for the call), and how many times our algorithm has made it (`repeats`), in place of our
  account's entries and average entry. A message of version 4 or earlier is refused in plain words. See
  [the protocol](docs/PROTOCOL.md).
- **Its own take profit and stop loss.** At horizon 1 they rest at the call's distances from your own average entry,
  as the exchange shows it, not at our account's prices. After an add in profit the stop loss is at least the new
  average entry; after an add at a loss both move out with the average.
- **The add rule**, new settings `add_at_loss` (standard on) and `add_from_bps` (standard 50, 0 to 1,000): when the
  call is made again, the agent adds one entry, up to `max_adds`, when its position is at a loss or at least that many
  bps in profit from its own average entry; nothing in between. `fuze limits --add-at-loss off`, `--add-from-bps 80`.
- **The moving stop**, new setting `trail` (standard on): once 50 bps in profit from its own average entry the stop loss
  keeps 25 bps, at 80 keeps 50, then 30 more every 30 bps; it never moves back. The pair is placed again only when its
  levels change. `fuze limits --trail off`.
- **Adds per call: standard 3** (was 4), so a call holds at most 4 entries, as our own account's (owner, 11 December
  2026: "same rules as ours"). A new config (`fuze init`) gets 3.
- Above horizon 1 the wider pair is measured from the call's price; such a position still never adds.
- Updating: a saved config keeps its own `max_adds`: `fuze init` writes every setting to `config.json`, so a config
  made with the old standard still says 4 and keeps 4 adds (5 entries). `fuze limits --max-adds 3` sets the new
  standard (a lower value, no `RAISE`). A saved config gets the three new settings at their standard values; a position held on a call that is
  still open stays as it is: the first version 5 message adds nothing and trades nothing, and its take profit and stop
  loss are placed again at its own levels. Through `lower_limits` an AI tool can turn `add_at_loss` off, raise
  `add_from_bps` and turn `trail` on; the opposite is a raise.

Followed since 12 December 2026, with no new version: each call is our algorithm's own, opened at Lighter's mid price
with a take profit and stop loss fixed for its whole life, and ended by them, after 8 hours, or after an hour for a
losing burst; the record and the real-money lock count the calls' own results. Our own account runs this agent with
the standard settings on practice money. See [the protocol](docs/PROTOCOL.md). Version 4 of the signal is no longer
served since 12 December 2026: an agent before 0.14.0 holds what it has and opens nothing new until it is updated.

## 0.13.2 (6 December 2026)

This version changes which orders are sent at a horizon above 1: the agent's own take profit and stop loss now rest m
times our distances from **our entry**, not from the price at which the agent opens (owner, 6 December 2026). A
position opened after a wait (`scalp_wait`) or a bounce keeps its full width: on our follower at horizon 5 the stop was
0.74% away after a 0.3% wait instead of 1.6%. An entry is sized on the distance to that stop over m, so it risks the
same share of your balance at its stop wherever it opens; closer to the stop, the size is larger. Positions already
held keep the pair they rest under.

## 0.13.1 (6 December 2026)

This version changes which orders are sent in one case. A position opened at a horizon above 1 that a cap cut at its
open (the exposure cap, the cap per position, the market's leverage or the 90% margin) was later grown back to its
size before the cut, beyond what its own take profit / stop loss covered: seen on a follower at horizon 5 with an
exposure cap of 1, which went from 1.0 to 1.9 times its balance at our next change and closed the extra part at
market when its stop filled. A position held at a horizon above 1 now stays at what its own pair covers (since 0.11.0).
An agent holding a larger one cuts it back to its pair with one reduce-only order.

## 0.13.0 (6 December 2026)

This version changes which coins are traded, so it asks for a new testnet rehearsal before mainnet. Lighter testnet
lists Solana, so the rehearsal can trade it there.

- **Monero is no longer called; Solana is.** FUZE's account stopped trading Monero (XMR) and trades Solana (SOL) in its
  place (owner, 6 December 2026). The coins are now BTC, ETH, HYPE, LIT and SOL. On Lighter, Solana is market 2 on
  mainnet, at up to 25x (read from Lighter's market list, like every coin).
- **A saved config's Monero becomes Solana.** If your config.json lists XMR among its coins, this version reads it as
  SOL in the same place (never twice); a list without XMR is left as it is. This is not a raise: the same number of
  coins, one swapped for the other. To leave Solana out, set your coins with `fuze limits --coins`.
- **An agent on 0.12 or older ignores Solana calls** (it logs once that the signal names a coin it does not know), and
  **closes a Monero position at market** as soon as Monero leaves the signal. This version cannot see a Monero
  position at all: close any Monero position before you upgrade, or close it on Lighter yourself.
- If your Lighter API key is restricted to some markets, add Solana (market 2) to it, or the agent's Solana orders
  are refused (the other coins carry on).

## 0.12.0 (6 December 2026)

This version changes which orders are sent on Lighter, so it asks for a new testnet rehearsal before mainnet.

- Leverage on Lighter: before its first opening order on a market, the agent sets that market to the highest leverage
  Lighter allows there (Bitcoin and Ether 50x, HYPE 20x, LIT 5x, Monero 10x as of today, read from Lighter's market
  list), in cross margin, and sets it again if Lighter's maximum changes or the account shows less. Before, every
  market ran at Lighter's default (Bitcoin and Ether 20x, HYPE 15x), so positions your limits allowed could be
  refused. If Lighter refuses the leverage, nothing is opened on that coin and `fuze status` says why.
- Margin: the margin of all positions together (each one's value over its market's leverage) stays within 90% of
  the counted balance; above that, new entries are scaled down. With the standard exposure cap of 3 it never binds.
- The take profit / stop loss pair on Lighter is placed again once it is 14 days old (Lighter's orders expire after
  28): a slow position held longer no longer loses its pair.
- The local page (`fuze ui`): each position with its margin and leverage, entries and adds, its own take profit and
  stop loss, and what it loses at its stop; each of our calls with what your agent does about it and why; the
  settings in the new terms; a "?" beside each term opens its help (hover, tap or Enter).

## 0.11.1 (6 December 2026)

This version sends the same orders as 0.11.0 except in one case: an agent holding positions at a horizon above 1 that
together exceed its most across coins (`max_x`), with no other call to follow, stopped at every step with a division
by zero; it now keeps what it holds and carries on. A position opened at a horizon above 1 by agent 0.10 now reports
what it loses at its own stop loss, in the log, `fuze status` and the trade report, instead of 0%.

## 0.11.0 (6 December 2026)

This version changes which orders are sent: the signal carries our calls and no size, and the agent decides on each
call and sizes it from your own risk per trade. Like every version it asks for a new testnet rehearsal
(`fuze rehearse`) on each computer before mainnet. The real-money locks are unchanged.

- **Signal version 4: calls, never sizes.** FUZE publishes signed trading calls at `/v4/signal` and `/v4/stream`: per
  coin, long or short, a confidence from 0.50 to 1, the entries, the average entry, the take profit and the stop loss,
  in our account's prices, with each coin's price. No amount, no multiple of our balance, no leverage, nothing about any
  follower. Our algorithm makes the calls, and our account trades each one first, as its track record. Versions
  1 to 3 are no longer served (their paths answer 404), and this agent refuses a message of any of them in plain words:
  "a version 3 message: this agent reads version 4 of the signal (/v4/signal)". Every check is in
  [the protocol](docs/PROTOCOL.md).
- **The agent decides: open, add, turn, close.** A call it does not hold is opened with one entry. When our account
  adds to a call, the agent adds one entry, up to your adds per call, at horizon 1 only. A call on the other side is a
  turn at horizon 1: the agent cancels the take profit and stop loss, closes with a reduce-only order, then opens one
  entry. When the call ends, the agent closes. Above horizon 1 a position keeps its own take profit and stop loss until
  one of them fills; our adds, turns and closes do not change it. See
  [How following works](docs/agent/following.md).
- **Sized by your risk per trade.** One entry = risk per trade × your balance ÷ the distance to the call's stop loss
  (at least 0.5%), times 1 at confidence 0.50 rising to 2 at 0.60 and above, times the horizon's size (half at 10).
  With $1,000, the standard 1%, a stop loss 1% away and confidence 0.55, an entry is $1,500; if that stop loss fills it
  loses $15. Then your caps. A size is fixed when its entry is taken: later prices and a changed balance do not resize
  it, and the 5-minute re-check is gone. A lowered cap still applies within seconds. See
  [Sizing](docs/agent/sizing.md).
- **New settings, retired settings.** `risk_per_trade` (0.1 to 10, standard 1) and `max_adds` (0 to 10, standard 4)
  replace `size_mode`, `percent`, `fixed_usd` and `risk_allowed`, in `fuze init`, `fuze limits`, the MCP server and the
  reports. An earlier config loads unchanged and is converted: a share of the balance becomes a risk per trade of a
  tenth of it (10% becomes 1%, clamped to 0.1 to 10); a fixed amount takes the standard 1%; the risk allowed is dropped.
  A position an earlier agent holds under its take profit and stop loss is taken as the call it follows, at its size
  and horizon, and the update itself never adds to it.
- **Raising the horizon is a raise.** A higher horizon loses more at a full stop loss (about 5 times at horizon 10),
  so `fuze limits --horizon N` above your current horizon asks you to type `RAISE` (or `--confirm RAISE` when you
  asked your AI tool). Lowering it needs nothing.
- **Reports.** The hello carries `risk_per_trade` and `max_adds` instead of `percent` and `risk_allowed`. A trade's
  `risk` is what the position loses at its stop loss, in percent of the balance. A take profit or stop loss found
  filled on the exchange carries its result, also one that filled while the agent was off (reported on its first step).
  The result index counts the whole balance change when the coins held changed between two steps, and a new mode starts
  its own index at 1.0. See [What your agent reports](docs/agent/sharing.md).
- **MCP.** `lower_limits` takes `risk_per_trade` and `max_adds` and no longer `percent`, `fixed_usd` or `risk_allowed`.
  `status` adds `calls`, `risk_per_trade`, `max_adds` and `horizon`, and says per coin what the agent aims for.
- **Update.** An agent older than 0.11.0 reads version 3, which is no longer served: it holds what it has and opens
  nothing new until it is updated.

## 0.10.1 (6 December 2026)

Reporting only; orders are sent as in 0.10.0. A changed horizon is reported to the FUZE Fellowship at the running
agent's next step, as a changed limit is, so its page shows the new one without a restart.

## 0.10.0 (6 December 2026)

This version changes which orders are sent: one position per coin, with no slow part, and a new setting, the horizon.
Like every version it asks for a new testnet rehearsal (`fuze rehearse`) on each computer before mainnet. The
real-money locks are unchanged.

- **No slow part.** An exchange account holds one position per coin at one leverage (Lighter's documentation: one
  signed position per market on an account, leverage set per market). So the slow trend part and a short-term trade
  on the same coin only netted against each other, and the short-term trade's stop loss covered only part of what was
  held. Since 6 December 2026 our account holds short-term trades only, and the signal's `trend` is 0 with score 0 on
  every coin (the field stays for version 3; see [the protocol](docs/PROTOCOL.md)). This agent ignores the trend part
  and closes a slow part an earlier agent left, on its first step. Agents 0.9.x keep working: they read the 0 and close
  their slow parts.
- **Horizon: scalper or slow.** A whole number from 1 to 10, asked first at `fuze init` and changed with
  `fuze limits --horizon N`. At 1, the standard, the agent follows each short-term trade as before: our take profit and
  stop loss, our adds, and it closes when we close. Above 1 it opens on our trade at a smaller size with its own take
  profit and stop loss further from the price, and holds the position until one of them fills: 1.29 times as far and
  93% of the size at 2, 2.78 times and 74% at 5, ten times and half at 10 (our stop 1% and take profit 1.5% become 10%
  and 15%). Our next trade on that coin is not followed while it is held. A position keeps the horizon it opened at.
  See [Limits: Horizon](docs/agent/limits.md#horizon).
- **The risk score at your horizon.** A trade's score is ours times the wider stop and the smaller size (5 times at
  horizon 10), and your risk allowed applies to that score. So changing the horizon, either way, is not a raise and
  asks for no `RAISE`. The MCP `lower_limits` tool does not set it.
- **Positions held at a horizon above 1** count first against your exposure cap and are not resized by a changed limit.
  Removing the coin, `fuze flatten`, the daily loss stop, a flat signal and `stale_flat_min` close them.
- **Fewer orders.** With no slow part, the emergency stop rests only for what no take profit and stop loss pair covers,
  such as the few units a pair leaves out within its 2% slack. `waiting` in `status` now lists only short-term trades
  waiting for their price (`scalp_wait`).
- **Reported.** The agent reports its horizon with its other settings (see
  [What your agent reports](docs/agent/sharing.md)), and `fuze status`, the MCP `status` tool and the local page show
  it with each pair.

## 0.9.0 (4 December 2026)

This version changes which orders are sent: far fewer for the slow part. Like every version it asks for a new testnet
rehearsal (`fuze rehearse`) on each computer before mainnet. The real-money locks are unchanged.

- **The slow part is sized once and then held.** The signal now carries `targets[coin].trend.id`, which changes only
  when our own slow part changes (see [the protocol](docs/PROTOCOL.md)). While a coin's `id` and side are the same, the
  agent keeps the units it gave the part, so its entry stays the price it was opened at. Before, it followed the
  multiple `trend.x`, which moves with the price and our balance, and bought and sold small pieces for weeks, so the
  average entry drifted. It sizes the part again on a new `id` or side, on changed limits, or when what is held is over
  twice what the signal asks for (after a withdrawal). Your caps and the daily loss stop work as before. Earlier agents
  keep working: they ignore the field.

## 0.8.3 (30 November 2026)

Orders are sent as in 0.8.2, with fewer of them. Like every version it asks for a new testnet rehearsal
(`fuze rehearse`) on each computer before mainnet. The real-money locks are unchanged.

- **The take profit and stop loss of a short-term trade stay put between revisions.** The size of the short-term part
  moves a little with the price at every new revision of the signal. Before, that was enough to cancel the resting pair
  and place it again, leaving the part without its stop for a moment each time. The pair is now kept while its take
  profit, stop loss and trade are the same and its size is within 2% of what is wanted; what it leaves out rests under
  the emergency stop. A moved stop or take profit still replaces it at once.

## 0.8.2 (30 November 2026)

Orders are sent as in 0.8.1; this version can change when a short-term trade opens. Like every version it asks for a
new testnet rehearsal (`fuze rehearse`) on each computer before mainnet. The real-money locks are unchanged.

- **Short-term wait.** `fuze limits --scalp-wait 0.3` opens a short-term trade only once the price has moved 0.3%
  against it from the signal's entry: a short after a bounce up, a long after a dip. Standard 0: at once, as before.
  See [Limits](docs/agent/limits.md#the-short-term-wait). The signal's `entry` of a short-term trade is now read for it.

## 0.8.1 (30 November 2026)

Orders are sent as in 0.8.0. Like every version it asks for a new testnet rehearsal (`fuze rehearse`) on each computer
before mainnet. The real-money locks are unchanged.

- **Your AI tool may raise a limit when you ask it to.** `fuze limits` and `fuze init --force` take `--confirm RAISE`:
  the raise is shown as before ("You are RAISING ...") and saved without a terminal. Typing `RAISE` at a terminal works
  as before. `AGENTS.md` now lets a coding agent run it only when you asked for that raise in the chat. The MCP server
  still only lowers risk; resuming, unflattening, the mode and your keys are still typed by you.

## 0.8.0 (29 November 2026)

Orders are sent as in 0.7.0; this version changes when the agent opens. Like every version it asks for a new testnet
rehearsal (`fuze rehearse`) on each computer before mainnet. The real-money locks are unchanged.

- **The activity score.** A version 3 message may now carry, on each coin, `activity`: a whole number from 0 to 100,
  how busy that coin's market is now against its own last six days. It is the share, in percent, of the coin's closed
  hours in about the last six days that traded fewer dollars than its last hour (the twelve five-minute slots before
  the current one). 0 means the last hour was quieter than every one of those hours, 100 busier than every one. Each
  coin is ranked against its own hours only. Each short-term trade carries the activity its coin had when it opened,
  fixed for its `id` like its risk score. The coin's activity moves with the hour and makes no new `rev`. Like the risk
  score, it says nothing about how likely a trade is to win. See
  [What the activity score means](docs/PROTOCOL.md#what-the-activity-score-means).
- **Still version 3.** Both fields are optional: the server leaves one out when it does not know the value (a coin with
  under three days of hourly history, or a trade that opened before the score existed). When present it must be a
  whole number from 0 to 100, or the agent refuses the whole message. Agents 0.7.x keep only the fields they know, so
  they ignore it and keep working. Versions 1 and 2 are byte for byte unchanged and never carry it.
- **Activity allowed** (`activity_min`, standard 0, and `activity_max`, standard 100; `--activity-min` and
  `--activity-max` on `fuze init` and `fuze limits`). The standard, 0 to 100, opens at any activity, known or not:
  nothing changes for an agent that never sets it. With a narrower range, a short-term trade is followed whole when
  the activity it opened at is inside the range and skipped whole otherwise (decided once; a trade whose activity the
  signal does not carry is skipped). The trend part is not opened or enlarged while its coin's activity is outside the
  range (or not carried); what is held of it is kept and still made smaller or closed with the signal, and the agent
  catches up when the activity is back inside, at the next revision or the 5-minute re-check. Nothing is closed
  because of activity. Examples: `fuze limits --activity-min 30` stays out of quiet hours,
  `fuze limits --activity-max 40` opens only in quiet hours. See
  [Limits: Activity allowed](docs/agent/limits.md#activity-allowed).
- **Widening is a raise.** Lowering `activity_min` or raising `activity_max` lets the agent open more and asks you to
  type `RAISE` at a terminal, like raising the risk allowed; narrowing applies at once. `fuze init` asks "Lowest
  activity at which the agent opens" and "Highest activity at which the agent opens". The MCP `lower_limits` tool takes
  `activity_min` (only higher) and `activity_max` (only lower).
- **Said in plain words.** `fuze status`, the MCP `status` tool and the local page show the range among the limits,
  each coin's activity, and each wait, for example "Bitcoin: activity 12, under your lowest of 30, so its trend part is
  not opened or enlarged now." A skipped short-term trade reads "The Bitcoin short-term trade opened at activity 12,
  under your lowest of 30: not followed." The MCP `status` tool returns `activity_min`, `activity_max`, `activity` and
  `waiting`.
- **Reports.** The hello also carries `activity_min` and `activity_max`, beside the risk allowed and the coins. Still
  no key, balance or dollar amount. See [What your agent reports](docs/agent/sharing.md).
- A new test vector in `tests/vectors.json`: `activity`, a valid version 3 envelope that carries the activity score on
  two coins and on their short-term trades, and none on the other three coins.

## 0.7.0 (28 November 2026)

This version changes what the agent reads and trades: like every version it asks for a new testnet rehearsal
(`fuze rehearse`) on each computer before mainnet. The rehearsal itself is unchanged (a small Bitcoin position on
testnet), and so are the real-money locks.

- **Version 3 of the signal, five coins.** The agent reads `/v3/signal` and `/v3/stream` and follows Bitcoin, Ether,
  HYPE, LIT and Monero (XMR). A version 3 message has version 2's fields and rules. A version 1 or 2 message is refused
  in plain words, for example "a version 2 message: this agent reads version 3 of the signal (/v3/signal)". The server
  keeps serving versions 1 and 2 unchanged, so agents 0.4.x to 0.6.x keep working on the coins they know; they never
  see Monero. See [the protocol](docs/PROTOCOL.md).
- **A coin the agent does not know is ignored, not refused.** The one new rule of version 3, so the next coin needs a
  newer agent and no version 4. Every coin in a message is still checked by every rule (a name of 1 to 20 ASCII
  letters and digits, at most 32 coins, its target, trend part and short-term trade), and one malformed coin still
  drops the whole message. A well-formed coin outside BTC, ETH, HYPE, LIT and XMR is then left out: the agent wants
  none of it, never opens it, and says so once per run in its log: "The signal names DOGE, which this agent does not
  know; it is ignored. A newer agent may trade it." A live message that names only such coins means none of every
  coin the agent knows.
- **Monero (XMR).** Lighter mainnet market 77 (found by its symbol, like the others): sizes and prices on Lighter's
  3 decimals, its smallest order 0.010 XMR and $10. A position on it is held at no more than 10 times your counted
  balance, the highest leverage Lighter allows on it. Lighter testnet lists no XMR market (nor HYPE or LIT): there the
  agent says so once at start and in `fuze status`, and follows the others.
- **Coins, standard all five.** A new setup follows all five. A settings file that lists its coins keeps them: 0.6.x
  writes the coins into `config.json` with every save, so an agent set up with 0.6.x to follow four coins keeps four.
  Adding Monero is `fuze limits --coins all` and asks you to type `RAISE`, as adding any coin does. A settings file
  with no `coins` at all (written before 0.6.0 and never saved since) keeps the four coins 0.6.x followed for it:
  Bitcoin, Ether, HYPE and LIT.
- **A market Lighter refuses holds up only its own coin.** When Lighter answers an order with an error (for example an
  API key that may not trade that market) and the account shows nothing of it, that coin waits 60 seconds and is tried
  again while the other coins carry on; the log says once that Lighter refused the market and that the API key's
  market list should be checked. A refused order that reduces or closes a position is tried again every 60 seconds and
  reported every time. An order that filled in part, or whose answer was lost, still stops every order until a new
  account read, as before.
- **Going back to 0.6.x:** close any Monero position first. 0.6.x does not manage that market: it would leave the
  position, its take profit, stop loss and emergency stop as they are.
- With five short-term trades resting, each coin's open orders are read every 25 seconds (was 20 with four); a quiet
  minute stays at 30 of Lighter's 60 requests or fewer.
- New test vectors in `tests/vectors.json`: version 3 envelopes on five coins, one that names an unknown coin, and the
  version 2 and 1 envelopes this agent refuses.

## 0.6.1 (28 November 2026)

Orders are sent as in 0.6.0, but the rehearsal record carries the version, so like every version this one asks for a
new testnet rehearsal (`fuze rehearse`) on each computer before mainnet.

- **Real money waits for FUZE's own record.** Mainnet stays locked until more than half of FUZE's proven trades have
  won. A proven trade is one whose opening and closing records are both time-stamped in a Bitcoin block
  (OpenTimestamps). Every switch to mainnet (`fuze mode mainnet`, `fuze go-live`, `fuze init` with mainnet) reads
  `proven` from `/v1/record` on the signal's server and checks it itself before it asks anything: `won` and `n` whole
  numbers, `n` above 0, `won` more than half of `n` (exactly half stays locked), and `open` true. An unreachable
  server, an error or a malformed answer keeps it locked, and the message gives the count when it is known. This lock
  comes on top of the testnet rehearsal. `fuze go-live` still walks through the testnet steps while it is locked.
  `fuze mode` prints the lock's state and the live count; the homepage shows it too. An agent already in mainnet keeps
  running, and leaving mainnet always works. See [The record's lock](docs/agent/modes/rehearsal.md#the-records-lock).
- **Private agents count in the combined figures.** The homepage now shows every agent that has traded, combined:
  how many, their middle result, wins and losses by coin. A private agent's reports count there as one of many;
  it is still never listed or named. The agent reports nothing new: the disclosure (`fuze share`, the first-run
  notice, `docs/agent/sharing.md`) says so.

## 0.6.0 (28 November 2026)

This version changes how orders are sent: mainnet asks for a new testnet rehearsal (`fuze rehearse`) on each computer.

- **Version 2 of the signal, four coins.** The agent reads `/v2/signal` and `/v2/stream` and follows Bitcoin, Ether,
  HYPE and LIT. Each coin's position comes in parts, the slow trend part and at most one short-term trade, and each
  part carries a **risk score** from 0 to 100: how much of our balance it can lose on a bad day, in tenths of a
  percent. The score orders how much a part can lose; it does not say how likely a part is to win. A version 1 message
  is refused with "a version 1 message: this agent reads version 2 of the signal (/v2/signal)". Every rule of version
  2 is checked after the signature (only the four coins, at most one short-term trade per coin, each trend part equal
  to its coin's x less its short-term trade, scores whole numbers from 0 to 100). New test vectors in
  `tests/vectors.json`. See [the protocol](docs/PROTOCOL.md).
- **Risk allowed** (`risk_allowed`, 0 to 100, standard 60; `--risk-allowed`). A part is followed whole when its score
  is at or under it and skipped whole otherwise. **Coins** (`coins`, standard all four; `--coins BTC,ETH` or `all`). A
  coin left out is wanted at 0: what is held of it is closed and it is never opened. Raising the risk allowed or adding
  a coin asks you to type `RAISE` at a terminal; the MCP `lower_limits` tool can only lower the one and drop coins.
  `fuze init` asks both. `fuze status`, the MCP `status` tool, `fuze check` and the local page show them, and say each
  skipped part in plain words. See [Limits](docs/agent/limits.md).
- **A take profit and stop loss per coin.** Up to four short-term trades, each with its own pair on the exchange. Coins
  are handled one at a time (cancel that coin's old pair, trade it, place its new pair); an order that does not fill in
  full stops the step and the coins not reached keep their pairs. A pair that cannot be seen after placing closes that
  short-term part with a reduce-only order. The state of 0.5.0 (one protected trade on Bitcoin) is carried over on the
  first start.
- **Lighter's request limit.** Lighter allows 60 requests a minute per account, orders included. A quiet minute stays
  at 30 requests or fewer, with a short-term trade on all four coins or on one; a coin's open orders are read less often
  when several pairs rest (with four, each every 20 seconds), so an order that went without a fill can go unseen for up
  to 20 seconds. Reads wait when a busy minute reaches 45 requests; orders never wait.
- **Markets by symbol.** The agent finds each coin's Lighter market by its symbol (mainnet: BTC 1, ETH 0, HYPE 24,
  LIT 120; testnet BTC 4096). A coin with no market on a network is said at start and in `fuze status`, and not traded
  there. HYPE is held at no more than 20 times and LIT at no more than 5 times your counted balance, the highest
  leverage Lighter allows on them. FUZE still does not change the leverage set on your account.
- **Reports.** The hello carries the risk allowed and the coins; a trade carries its part (`trend` or `scalp`) and that
  part's risk score when one part explains it. See [What your agent reports](docs/agent/sharing.md).
- Key advice: restrict the Lighter API key to the markets of the coins you follow.
- Orders on Lighter from this version have run only against a fake client in the tests, not on Lighter.

## 0.5.0 (28 November 2026)

- **The agent reports its trades and results to the FUZE server.** Every agent does; there is no off switch, and
  `fuze share` prints exactly what is sent: a hello at start and when a setting changes (the sizing in words, the
  exposure cap, the daily loss stop, yes or no for a balance ceiling and a cap per position), a beat every 5 minutes
  (the result since the start with deposits and withdrawals left out, each position as a multiple of the balance, and
  what the agent is doing), one report per trade (coin, side, why, size as a multiple of the balance, price, the
  signal's price and revision, how late) and a bye at a clean stop. No dollar amount, no balance, no key and nothing
  about the computer is sent. Reports are signed with a key the agent makes on your computer (`agent.key`) and go out
  from a queue on a thread of their own: an error or a slow server changes nothing in trading. See
  [What your agent reports](docs/agent/sharing.md).
- **Public or private.** Private is the default: only FUZE sees the reports. `fuze share public` lists the agent in the
  FUZE Fellowship on the site with your X or GitHub link; `fuze share private` undoes it. `fuze share prove` checks a
  GitHub handle with a gist and, on testnet or mainnet, the Lighter account with a read-only token that lasts a
  minute, sent once after you type `YES`. These commands work only at a terminal; the MCP server has no tool for them,
  and its `status` says public or private.
- `fuze init` says what is reported and asks whether to show the agent publicly; `fuze go-live`, `fuze run` and
  `fuze status` say it in a line.
- A trade report carries the fill price where the agent can work it out from the position's new entry price (opening
  and adding); otherwise the price the order was sent at.

## 0.4.0 (28 November 2026)

- **Emergency stop.** The part of each position with no take profit or stop loss of its own (the slow trend part) now
  rests under one reduce-only stop order on the exchange, 20% from the price. While the agent follows a live signal it
  sets the stop again each time the price has moved 5%, so the price reaches it only when nothing is running to move
  it: the agent is off, paused, or has no fresh signal. It is a safety net, not a trading rule. The agent places it
  for 28 days (Lighter allows an order to rest between 5 minutes and 30 days) and places it again after 14. See
  [The emergency stop](docs/agent/following.md#6-the-emergency-stop).
- **Balance ceiling** (`max_balance_usd`, `fuze limits --max-balance-usd`). An account can hold more than you want to
  trade: with a ceiling the agent counts no more than that amount as your balance, for sizes, the exposure cap and the
  daily loss stop. `fuze go-live` and `fuze mode mainnet` show what the account holds and ask for it before real
  money (an amount, or `all`); it is remembered across mode changes. It limits the size of the positions, not what the
  exchange can take: the docs now say to use an account of its own, a wallet used for nothing else or a sub-account,
  holding only the money to trade.
- Fewer requests to Lighter: the price from its market list is read every 30 seconds instead of every 5 (and fresh
  before an order that needs it). A quiet minute with a short-term trade open takes 27 of a standard account's 60
  requests, down from 35. The read token for open orders is asked for 10 minutes explicitly.
- The emergency stop is told apart from a short-term trade's take profit and stop loss by Lighter's own order type, so
  cancelling one never touches the other.
- `fuze status`, the local page (`fuze ui`) and the MCP tools show each position's emergency stop. In simulation the
  stop is checked while the agent runs.
- **`fuze go-live`**: one guided command from simulation to real money. It asks for a Lighter testnet account and API
  key, runs the rehearsal, asks for the mainnet account and key and makes the switch, skipping what is already done.
  Keys, account numbers and the rehearsal are remembered across mode changes.
- **`fuze mode` closes what is open** in the mode you leave instead of only refusing: simulated positions by itself,
  positions on Lighter with market orders once you type `CLOSE`.
- **The testnet rehearsal has two more steps**: it places the emergency stop beside a take profit and stop loss, checks
  neither is taken for the other, and removes it. **Mainnet asks for a new rehearsal with this version.**

## 0.3.0 (25 November 2026)

- A read-only page about the agent on your own computer (`fuze ui`).
- The documentation book, published at https://docs.fuze.trade.
- Fixes from a new-user test against the public repository: install steps for macOS, Linux and Windows (WSL), one
  sentence to paste into an AI coding tool, clearer messages when something is missing.
- The rehearsal passed on Lighter testnet on 25 November 2026 (open, take profit and stop loss, cancel, close).

Followed since, with no new version: a short-term trade against the trend position is netted with it; a stop loss moved
into profit and an added entry are followed as a new revision.

## 0.2.0 (25 November 2026)

- Three modes on one order path: simulation, Lighter testnet, Lighter mainnet. Mainnet is locked until the testnet
  rehearsal has passed on the same computer with the same version.
- Keys are typed hidden at a terminal (`fuze keys`); moving toward real money asks for typed confirmations.

## 0.1.0 (25 November 2026)

- The agent follows the signed position signal on a simulated account. Protocol v1.
- An MCP server for AI coding tools that can watch the agent and reduce risk, never raise it.
