# Glossary

This page defines the terms used in these docs, in alphabetical order.

| Term | Meaning |
|---|---|
| Account leverage | Everything the account holds, added up, divided by its balance. $2,030 of positions on $1,000 is 2.0x |
| Agent | The FUZE program that runs on your computer and follows the signal on your account |
| API wallet | Hyperliquid's key that may trade for an account and cannot withdraw (also: agent wallet). It lasts at most 180 days |
| Average entry | The average price of all entries in a position |
| Balance | The account's value, including open positions |
| bps (basis points) | Hundredths of a percent. 100 bps = 1% |
| Bracket | The take profit and stop loss set around a trade |
| Burst | A call against the slow trend, made when the last 24 hours, the last hour and the last 15 minutes all moved its way. Since 27 December 2026 it has the same take profit, stop loss and end as any other call; before, a nearer stop loss, and it ended after 60 minutes if it was losing then |
| Call | What the signal publishes per coin: the side our algorithm, or the AI model when it is asked, calls (long or short), its confidence, the price it opened at, the take profit and stop loss it set then, and how many times it has been made (`repeats`). Never a size, nothing of any account. See also Slow call |
| Confidence | A number each call carries, from 0.50 to 1. On a short-term call it is the chance that the call wins, as our model measured it when the call opened (since 31 December 2026; 0.50: at 0.50 or under, or not measured). It also sets the size of an entry: your risk per trade times 0.25 at 0.50, 0.6 at 0.51, 1.2 at 0.52 and 2 at 0.60 and above. Slow calls are not measured and carry 0.50; their factor is 1 |
| Candle | A summary of the price over a fixed period: open, high, low, close and volume |
| Cross margin | All positions share one margin pool, the whole balance |
| Drawdown | A fall from a previous high in the balance |
| Ed25519 | The digital signature scheme the signal uses |
| Edge | A rule that makes money after costs, reliably, on data it was not built on |
| Entry | One order that opens or adds to a position |
| Envelope | The signed wrapper of a signal message: payload, signature, key name |
| Exchange (`exchange`) | Your agent's setting: where it trades, `lighter` (standard) or `hyperliquid`. The calls are the same on both; see `fuze exchange` |
| Exposure cap (`max_x`) | The most the agent may hold across coins, as a multiple of your balance |
| Fear & Greed index | A daily 0 to 100 reading of crypto market mood |
| Flatten | Close everything and stay out |
| Horizon | Your agent's setting, 1 (scalper) or 10 (slow): which of our calls it follows. At 1 our short-term calls, each under its own take profit and stop loss, added to, turned and closed with the call; at 10 our slow calls, one entry each under the emergency stop alone, closed when the call ends. Before 0.16.0 it went from 1 to 10, and above 1 held our short-term calls under wider levels; a saved 2 to 9 now counts as 10 |
| Funding | A payment between longs and shorts every hour that keeps a perpetual's price near the spot price. On Lighter it is "fully peer-to-peer with no fees taken by the exchange" and capped at 4% per 8 hours (0.5% an hour) (https://docs.lighter.xyz/trading/funding.md). On Hyperliquid it is paid every hour too (https://hyperliquid.gitbook.io/hyperliquid-docs/trading/funding) |
| Hyperliquid | A layer one blockchain whose exchange part has perpetual futures. It takes a trading fee, 0.045% of an order's value at its base rate for an order that fills at once. The agent trades there in its testnet and mainnet modes when it is your exchange; see [Hyperliquid account and API wallet](hyperliquid-setup.md) |
| Leverage | How many times bigger a position is than the margin set aside for it |
| Lighter | A decentralized exchange for perpetual futures, built as a zero-knowledge rollup on Ethereum. A standard account pays no trading fee on regular orders; TWAP, advanced orders and RFQ cost 1 bp, and funding and the spread are paid as anywhere (https://docs.lighter.xyz/trading/trading-fees.md). The calls are priced at its mid price. The agent trades there in its testnet and mainnet modes when it is your exchange (the standard) |
| Liquidation | The exchange closing positions by force because the account's margin ran out. Lighter does it in stages on the mark price: below the maintenance margin it cancels the account's open orders and closes its positions at any price, taking up to 1% as a fee for its insurance fund; below the lower close-out margin the fund takes the positions over; when the fund cannot, positions on the other side are cut (auto-deleveraging) (https://docs.lighter.xyz/trading/liquidations-and-llp-insurance-fund.md). Hyperliquid's steps differ: see [Risks](risks.md#leverage) |
| Long / short | A position that gains when the price rises / falls |
| Lowest confidence (`confidence_min`) | Your agent's setting: it opens a short-term call only at this confidence or more (standard 0.51 for a new agent, about five a day; 0.50: every call, which an agent set up before 0.24.0 keeps) |
| Mainnet | The real exchange, with real money |
| Maker / taker | A maker order waits in the book; a taker order trades at once. Many exchanges charge the taker more; on Lighter's standard account neither pays a fee, on Hyperliquid both do |
| Margin | The part of the balance set aside to hold a position |
| Mark price | The price an exchange uses for margin and stop losses. Lighter calls it "the fair price of a perpetual contract" and builds it from its order book, an index of spot prices and other exchanges' mark prices, so it can differ from the last trade (https://docs.lighter.xyz/trading/fair-price-marking.md) |
| MCP (Model Context Protocol) | A standard way for AI tools to call local programs. The agent's MCP server is how your AI tool talks to it |
| Open interest | The value of all futures positions still open |
| Order book | The orders waiting to buy (bids) and sell (asks) |
| Our own account | The practice account that FUZE standard trades: the agent we run ourselves with the standard settings, in the [Fellowship](https://fuze.trade/fellowship) and marked as run by FUZE. Before 12 December 2026, the account a program of ours traded (see [Our previous account](account/netting.md)) |
| Paper (practice money) | Simulated trading at real prices, with no money at stake |
| Perpetual future (perp) | A futures contract with no expiry that tracks the coin's price |
| Placebo | A deliberately meaningless version of a signal, used to check that a test result is not noise |
| Proven call | One of our calls, whoever made it, counted from 12 December 2026, whose opening and end are both time-stamped in a Bitcoin block (OpenTimestamps). Its result is the price's move from its price to its end, in its direction; it won when it ended above its price for a long, below it for a short. Mainnet stays locked until FUZE's proven calls have made money after costs by more than luck explains: over at least 500 of them, their average result after 2 bps a call for costs is above zero by more than two standard errors (until 18 December 2026 the lock asked for more than half won). Until 12 December 2026 the count was over our previous account's trades |
| Rehearsal | The agent's testnet run that opens, protects and closes a small position, required before mainnet |
| Reduce-only | An order that can only shrink a position, never open or grow one |
| Revision (`rev`) | The signal's counter that rises only when a call opens, is made again, or ends, when a slow call opens or ends, or when the state or source changes |
| Risk per trade | Your agent's setting: how much of your balance one entry loses if its stop loss fills, at confidence 0.50 (standard 2%). The agent sizes every entry from it |
| Scalp | A short-term trade with a take profit and a stop loss, held minutes to hours |
| Shadow | Running alongside, logged and graded, without trading |
| Simulation | The agent's default mode: a simulated $1,000 account on your computer, no money |
| Slippage | The difference between the expected price and the price an order actually gets |
| Slow call | What the signal publishes per coin since 18 December 2026 for agents at horizon 10: the side our slow trend rule holds, its confidence (0.50), the price it opened at and how far its trailing stop follows (`stop`, 15%). It lasts days to weeks and has no take profit, stop loss price or repeats |
| Slow trend (trend book) | A rule that follows the direction of the last weeks to months. Until 6 December 2026 the account held a slow position by it; since then our account holds none. It is an input our algorithm reads, and since 18 December 2026 the signal publishes its side on each coin as our slow calls |
| Standard error | How far an average of many results lands from its true value by luck alone: the results' spread (their sample standard deviation) divided by the square root of how many there are. The real-money lock asks for the proven calls' average after costs to be above zero by more than two of them |
| Stop loss | An order that closes a trade when the price moves a set distance against it |
| Take profit | An order that closes a trade when the price reaches a target in its favour |
| Testnet | An exchange's test version, with test money |
| Trailing stop | A stop that follows the best price since a position opened at a set distance and never moves back. Our slow calls end when the price is 15% worse than the best since the call opened, checked every hour |
| Turn | Closing a position and opening the other side on the same coin: at horizon 1 the agent cancels the take profit and stop loss, closes with a reduce-only order, then opens; at horizon 10 it closes and opens when a slow call on the other side replaces the one it holds |
| Trigger | A 5-minute candle that closes on unusually high volume, which makes our algorithm take a look |
| VWAP | The day's average price weighted by volume |
| x | A position's value divided by the balance. Negative is short. The agents' reports use it; the signal carries no size |
| Win rate (public) | The share of calls won among those whose chance of winning our model measured at 0.51 or more when they opened (measured since 31 December 2026; the limit was 0.52 until 1 January 2027, and the calls since 31 December were counted again). The other calls stay listed and are counted apart. The real-money lock judges every proven call |
