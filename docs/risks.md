# Risks, plainly

This page lists what can go wrong if you follow FUZE, in plain words. None of it is small print; read it before you
install anything.

## The strategy

- **You follow one source of calls.** Our algorithm makes every call; our own account is a public example running this
  same agent with the standard settings. There is no second opinion and no hedge: when the calls lose, the ones your
  agent followed lose too. What your agent follows is set by you (risk per trade, adds per call, add rule, moving stop,
  horizon, coins, activity allowed, daily loss stop), so your result is your own and can be better or worse than the
  calls' and than our own account's.
- **The short-term trades have no proven edge.** About 10,000 rule variants and a machine-learning study found nothing
  short-term that beats trading costs. On three years of history the short-term trades lost a little after costs.
  See [What the tests found](research/findings.md).
- **Only the slow trend made money in our tests, and no call is slow.** In history it went through drops
  of up to about 60% at the size it last had (one times the balance a coin) and long stretches below its previous high, and most of its positions lost; a few large ones carried the
  result. Since 6 December 2026 the calls are short-term only. History is not a forecast.
- **A slower horizon is not a slow trend.** It holds the same short-term trades longer, at a smaller size, with a stop
  loss further away: a trade can lose more of your balance before it closes (5 times as much at horizon 10). On
  2023-2026 history of our algorithm's trades, every horizon came out about the same as horizon 1 on Bitcoin and Ether,
  a small loss after costs; on HYPE, LIT and Monero a higher horizon lost less, mostly by trading far less. No horizon
  made money beyond chance. At horizon 10 a position was held a median of 16 days.
- **The calls carry no money, and our own account trades practice money.** Their results cost nothing. If you follow
  with real money, yours do. The agent tells you when this is the case.

## Leverage

- Futures let a position be many times larger than the money behind it. A 1% move against a 50x position is about a
  50% loss of the money set aside for it.
- On Lighter your agent sets each market it trades to the highest leverage Lighter allows there (on 6 December 2026:
  Bitcoin and Ether 50 times, HYPE 20, LIT 5, Solana 25), in cross margin. How big a position is comes from your risk
  per trade and caps; the leverage decides how much of your balance it holds as margin, and the agent keeps the margin
  of all positions together within 90% of the balance. In cross margin every position draws on the same balance: a
  loss on one coin leaves less for the others, and Lighter's liquidation (below) looks at the whole account.
- You can lose everything you put in, quickly. A stop loss limits a loss; it does not guarantee the price you get.
- Your risk per trade is what one entry loses if its stop loss fills at its price, at confidence 0.50; a surer call
  takes up to twice that. A call can hold one entry plus your adds per call (four with the standard 3), and several
  coins can be open at once, so one bad hour can cost several times your risk per trade, and a stop loss can fill past
  its price.
- If your account's margin runs out, Lighter liquidates it in stages on the mark price: it cancels the open orders and
  closes positions at any price, taking up to 1% as a fee for its insurance fund; further down the fund takes the
  positions over. When the fund cannot, Lighter closes positions on the other side, ranked by leverage and unrealized
  profit (auto-deleveraging), so a winning position can be closed without your choice
  (https://docs.lighter.xyz/trading/liquidations-and-llp-insurance-fund.md).

## Following is not the same as holding

- Your fills will differ from the calls' prices and from our own account's: a different moment, a different price,
  different exchange conditions.
- Your settings change what you follow on purpose. Your agent sizes every entry from your own risk per trade, and your
  adds per call, add rule, moving stop, coins, activity allowed, a cap per position, an exposure cap or the rule that skips
  tiny changes all make your result differ from our own account's, in either direction.

## Software and services

- Software, servers, exchanges and networks fail. When the signal stops, the agent holds what it has and opens nothing
  new; it does not know how the calls moved meanwhile.
- The agent has had no independent security review. Start in simulation, then testnet with small sizes; mainnet
  stays locked on each machine until that machine has passed the testnet rehearsal, for each new version, and until
  more than half of FUZE's proven calls have won.
- Lighter itself can stop. Its documentation describes a way out through Ethereum: your wallet can send a withdrawal,
  a cancel of all orders or a reduce-only order straight to its contract, "even if Lighter's API is unavailable", and if
  these are not processed in time the contract freezes and users withdraw from it directly on Ethereum, with open
  positions "assumed to be settled at the latest mark price"
  (https://docs.lighter.xyz/developers/reference/priority-transactions.md, and Lighter's whitepaper,
  https://assets.lighter.xyz/whitepaper.pdf). That route needs your wallet and Ethereum network fees; FUZE does not use
  it.
- A stop loss triggers on the mark price. On Lighter its order price is the worst price it may fill at once triggered,
  and what cannot fill at that price or better is cancelled. The short-term stop loss may fill up to 2% past its
  trigger, the emergency stop up to 4%; in a faster move it does not fill and the position stays open.

## You and your situation

- Nothing here is financial advice. Nobody at FUZE knows your situation.
- Rules on trading futures and on following trading signals differ from country to country, and exchanges exclude
  residents of some countries. Check what applies to you.
- Only use money you can afford to lose completely.
