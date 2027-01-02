# Risks, plainly

This page lists what can go wrong if you follow FUZE, in plain words. None of it is small print; read it before you
install anything.

## The strategy

- **You follow one source of calls.** Our algorithm makes the calls; the agents we run ourselves follow the same ones. There
  is no second opinion on a call and no hedge: when the calls lose, the ones your agent followed lose too. What your agent
  follows is set by you (risk per trade, adds per call, add rule, moving stop, horizon, markets, activity allowed, lowest
  confidence, daily loss stop), so your result is your own and can be better or worse than the calls' and than our own
  agents'.
- **The short-term trades have no proven edge.** About 10,000 rule variants and a machine-learning study found nothing
  short-term that beats trading costs. On three years of history of coins the short-term trades lost a little after
  costs. See [What the tests found](research/findings.md).
- **Only the slow trend made money in our tests, on the history its settings were chosen on.** In history it went
  through drops of up to about 60% at the size it last had (one times the balance a coin) and long stretches below its
  previous high, and most of its positions lost; a few large ones carried the result. On 2023 to 13 December 2026, at
  three quarters of the balance a coin, 2025 was about flat, almost all of the result came from longs, a third of its
  positions won and the worst month lost about 47 percentage points of the balance. The future will be worse than such
  a test. History is not a forecast.
- **Horizon 10 follows our slow calls.** They carry the slow trend's side on each of the six coins, and an agent at
  horizon 10 follows them instead of the short-term calls. A slow position is held for days to weeks, so funding counts,
  and it has no take profit or stop loss of its own: the agent closes it when its call ends, and on the exchange only the
  emergency stop, 20% from the price, rests for it. FUZE standard, our own agent, stays at horizon 1. Before 0.16.0 the
  horizons above 1 held our short-term trades longer under wider levels; replayed on four years of our calls, that lost
  at every horizon tried.
- **The calls carry no money, and our own agents trade practice money.** Their results cost nothing. If you follow
  with real money, yours do. The agent tells you when this is the case.
- **Real money is your own choice, and nothing in the agent waits until the calls make money.** Past results of the calls
  ([fuze.trade/calls](https://fuze.trade/calls)) promise no profit.

## Leverage

- Futures let a position be many times larger than the money behind it. A 1% move against a 50x position is about a
  50% loss of the money set aside for it.
- Your agent sets each market it trades to the highest leverage your exchange allows there, in cross margin: on
  Lighter between 5 times on LIT and 50 on Bitcoin and Ether ([the list](agent/sizing.md#each-market-on-each-exchange)).
  How big a position is comes from your risk per trade and caps; the leverage decides how much of your balance it holds as
  margin, and the agent keeps the margin of all positions together within 90% of the balance. In cross margin every
  position draws on the same balance: a loss on one market leaves less for the others, and the exchange's liquidation
  (below) looks at the whole account.
- You can lose everything you put in, quickly. A stop loss limits a loss; it does not guarantee the price you get.
- Your risk per trade is what one entry loses if its stop loss fills at its price, times a factor by the call's
  confidence: 0.6 at 0.51, the standard lowest confidence, 1.2 at 0.52, up to 2 at 0.60 or more, and down to a quarter at
  0.50. A call can hold one entry plus your adds per call (four with the standard 3), and several markets can be open at
  once, so one bad hour can cost several times your risk per trade, and a stop loss can fill past its price.
- If your account's margin runs out, Lighter liquidates it in stages on the mark price: it cancels the open orders and
  closes positions at any price, taking up to 1% as a fee for its insurance fund; further down the fund takes the
  positions over. When the fund cannot, Lighter closes positions on the other side, ranked by leverage and unrealized
  profit (auto-deleveraging), so a winning position can be closed without your choice
  (https://docs.lighter.xyz/trading/liquidations-and-llp-insurance-fund.md).
- Hyperliquid liquidates on the mark price too. It starts when the account falls below the maintenance margin, half the
  initial margin at the market's highest leverage: it closes the positions with market orders (of a position over
  100,000 USDC, 20% first). Below two thirds of the maintenance margin without that succeeding, a backstop vault takes
  over the cross positions and their margin, and the maintenance margin is not returned
  (https://hyperliquid.gitbook.io/hyperliquid-docs/trading/liquidations). As a last safeguard it closes positions on
  the other side, ranked by unrealized profit and leverage (auto-deleveraging,
  https://hyperliquid.gitbook.io/hyperliquid-docs/trading/auto-deleveraging).

## Gold, silver, oil and the Nasdaq 100

Your agent follows these only when you choose their type, `commodity` or `index`
([Other markets, by type](agent/limits.md#other-markets-by-type)). They carry risks the six coins do not. The same goes for
any other market of a type you choose.

- **The market behind them closes, the onchain one does not.** You can trade them around the clock on Lighter and
  Hyperliquid. The markets their price comes from are closed from Friday 17:00 to Sunday 18:00 New York time, for an hour
  from 17:00 on the other days, and on holidays
  (https://docs.trade.xyz/consolidated-resources/specifications-and-schedules/specification-index). Meanwhile each onchain
  exchange works out its price from its own order book (https://docs.lighter.xyz/trading/internal-pricing-mechanism.md).
- **When it reopens the price can jump, past a stop loss too.** The stop loss then fills at a worse price, or not at all.
  We measured the first five minutes after the Sunday reopening up to 1 January 2027, on Binance's futures: oil moved more
  than 1% on 10 of 39 weekends, 2.4% at most, silver on 8 of 51, 2.6% at most. Gold and a Nasdaq 100 fund stayed under 1%.
  From Friday's close to half an hour after the reopening oil moved up to 7.2%, silver 5.7%, gold 2.8% and the fund 2.0%.
  This is why your agent holds all these markets together at no more than 1 times your balance.
- **Fewer people trade them at night and on weekends.** On Lighter in November and December 2026 a typical weekend day had
  13% of a weekday's trading on the Nasdaq 100, 23% on silver, 30% on gold and 41% on oil. With few orders waiting, yours
  fill at a worse price, and a few orders of others can move the price.
- **Oil changes its contract every month.** Its price follows a futures contract that ends, so the exchanges move it to the
  next one, over five working days near the start of each month: 8 to 14 January 2027, for example. The next contract can
  cost more or less, and the price then moves without any news about oil
  (https://docs.lighter.xyz/trading/real-world-assets-rwas/futures-contract-price-rolling-mechanism.md,
  https://docs.trade.xyz/consolidated-resources/specifications-and-schedules/roll-schedules).
- **On Hyperliquid they are on a builder exchange, `xyz`.** A separate operator runs it inside Hyperliquid. It defines the
  markets, sets the prices they are measured by, and can stop one: that cancels all orders there and settles what you hold
  at the mark price
  (https://hyperliquid.gitbook.io/hyperliquid-docs/hyperliquid-improvement-proposals-hips/hip-3-builder-deployed-perpetuals).
  If `xyz` stops answering, your agent cannot close what you hold there until it answers again.
- **`xyz` sets price limits.** It refuses a trade too far from the price outside. Stop losses like your agent's, allowed to
  fill up to 10% past their trigger, are accepted there and fill: in public order records we read on 2 January 2027, 129 such
  stops of other people had triggered and all 129 had filled. While the market behind is closed, the price there stays within 3.5% of the last outside price on the Nasdaq 100, 4% on gold and silver and 5% on
  oil. The limits can then step further out by the same width: at most one step from the last outside price on the Nasdaq 100,
  two on the others (2 January 2027,
  https://docs.trade.xyz/protocol/mechanics/market-safeguards/discovery-bounds). Past a limit nothing fills: until it
  moves, a position may not close, and its stop loss may not fill.
- **Gold costs more there:** 0.18% to open and close on Hyperliquid, against 0.018% on silver, oil and the Nasdaq 100
  (2 January 2027). On short-term calls 0.18% is a lot. The agent opens nothing on a market that costs more than 0.2%
  to open and close.
- **A market can change under you.** An exchange can close it, settle it, or list it again under another number, as after
  the split of a stock. A position is then closed at the exchange's price, not at yours.
- **A type includes markets the signal carries later,** without asking you again.
- **We know less about our calls on them.** Almost all our tests are on coins, and the model that measures the confidence
  learned on coins. The public record of these four begins on 2 January 2027. What we tested on them:
  [What the tests found](research/findings.md#gold-silver-oil-and-stock-indices).

## Fees and keys

- Hyperliquid takes a trading fee: on the six coins at its base rate 0.045% of each order's value for the orders FUZE
  sends, about 0.09% to open and close (https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees), twice that on gold
  and a fifth of it on silver, oil and the Nasdaq 100. On short-term calls 0.09% is a lot. A Lighter standard account pays
  none.
- A Hyperliquid API wallet cannot withdraw, but cannot be restricted to some markets either (a Lighter key can), so a
  leaked one could trade away everything on the account.
- It lasts at most 180 days. When it ends **the agent can no longer trade or close anything**; what rests on the
  exchange stays there. From 14 days before, the agent says it in its log once a day. See
  [Hyperliquid account and API wallet](hyperliquid-setup.md).

## Following is not the same as holding

- Your fills will differ from the calls' prices and from our own agents': a different moment, a different price,
  different exchange conditions.
- Your settings change what you follow on purpose. Your agent sizes every entry from your own risk per trade, and your
  adds per call, add rule, moving stop, markets, activity allowed, lowest confidence, a cap per position, an exposure cap
  or the rule that skips tiny changes all make your result differ from our own agents', in either direction.

## Software and services

- Software, servers, exchanges and networks fail. When the signal stops, the agent holds what it has and opens nothing
  new; it does not know how the calls moved meanwhile.
- The agent has had no independent security review. Start in simulation, then testnet with small sizes; mainnet
  stays locked on each machine until that machine has passed the testnet rehearsal, for each new version.
- Lighter itself can stop. Its documentation describes a way out through Ethereum: your wallet can send a withdrawal,
  a cancel of all orders or a reduce-only order straight to its contract, "even if Lighter's API is unavailable", and if
  these are not processed in time the contract freezes and users withdraw from it directly on Ethereum, with open
  positions "assumed to be settled at the latest mark price"
  (https://docs.lighter.xyz/developers/reference/priority-transactions.md, and Lighter's whitepaper,
  https://assets.lighter.xyz/whitepaper.pdf). That route needs your wallet and Ethereum network fees; FUZE does not use
  it.
- We have not traded on Hyperliquid with an account of our own; what was tested there and what was not is listed in
  [Hyperliquid account and API wallet](hyperliquid-setup.md#what-we-did-not-try-ourselves).
- A stop loss triggers on the mark price. On Lighter its order price is the worst price it may fill at once triggered,
  and what cannot fill at that price or better is cancelled. The short-term stop loss may fill up to 2% past its
  trigger, the emergency stop up to 4%; in a faster move it does not fill and the position stays open. On Hyperliquid
  both stops may fill up to 10% past their trigger, on its builder exchange only inside the price limits above.

## You and your situation

- Nothing here is financial advice. Nobody at FUZE knows your situation.
- Rules on trading futures and on following trading signals differ from country to country, and futures on commodities
  and stock indices can fall under other rules than futures on coins. Check what applies to you before you choose a type
  of market.
- Exchanges exclude people in some countries. Lighter's terms exclude, among others, those in the United States, Canada,
  the United Kingdom, China, Russia and Turkey (https://lighter.xyz/terms). Hyperliquid's exclude those in the United
  States and in Ontario, Canada, among others. The operator of the builder exchange `xyz` keeps people in the United
  States, Canada and the United Kingdom, among others, off its own website (https://trade.xyz/terms).
- Only use money you can afford to lose completely.
