# What the tests found

This page lists the verdicts of our tests of trading rules, direction by direction, in plain numbers. Nearly all of them
are failures, and they are published because they are the most useful thing we know. All the tests are on coins, unless a
section says otherwise.

## Short-term: nothing beats costs

**No rule that holds a position 8 hours or less beat trading costs.** Before costs, almost everything makes about zero;
the loss is the cost.

| Direction | What was tested | Verdict |
|---|---|---|
| Liquidations, open interest, order books, premium | 1,560 variants | Following a liquidation wave: 54% wins and -5.4 bps a trade over a year. Fading a high premium: -10.6 bps |
| Copying the best traders on the leaderboard | 528 variants | Wallets picked on past profit carried no information from 5 minutes to 1 day |
| Altcoins lagging Bitcoin | 5,050 variants | The lag is mostly gone within the minute; what is left is smaller than the costs |
| Prediction-market odds | 290 variants | The market was better calibrated than our estimate; rules lost on fresh data |
| Hours, sessions, weekdays, expiries, central-bank days | 83 variants | Nothing persists |
| Funding rates | 198 variants | Extremes do not predict direction |
| Stops and targets at chart levels | About 70 exit variants on 70,000 candles | None beat the fixed 1.5% / 1% / 8-hour bracket per trade |
| How far the take profit and stop loss are, and for how long | 180 combinations on 77,615 calls, 2021 to 2026, 8 coins | None makes money after costs by more than luck gives. The share of calls won follows the distances: the opposite side of every call wins as often. 2% / 2% / 24 hours without burst rules came out about even (50% won) where 1.5% / 1% / 8 hours lost 1.7 bps a call (37% won): the calls' bracket since 27 December 2026 |
| Moving the stop once a trade is in profit | Over 60 variants on 32,890 trades, 2023 to 2026 | None adds money (0 to 2 bps a trade less); trades closing in profit rise from 43% to between 50% and 76%. The agent's moving stop (`trail`, standard on) is one: see [The bracket](../account/short-term/bracket.md#each-agents-own-bracket) |
| No moving stop on a call opened in a busy, fast market | The standard agent replayed on six years of our algorithm's calls, January 2021 to December 2026, five coins on one account, the rule written down before the run | About a third less lost (825 against 1,261 percentage points of the balance), in each of the four periods; 48% of the trades won instead of 60%, the worst day -16.5% instead of -14.3%. Standard since agent 0.18.0 |
| Calling only in busy or fast markets | Five versions on 77,615 calls, 2021 to 2026, 8 coins | None passed: the best gained about 1 bp a call, no more than luck gives |
| Adding entries to a position | 3 years of calls replayed on an account, 2023 to 2026; 138 added entries on the practice account | An added entry earns the same per dollar as a first entry: adding changes the size, not the quality. Adding at any small profit made the worst month about a third deeper than adding from 50 bps. A replay of the agent on 50,198 calls of our algorithm, 2023 to 2026 (13 December 2026): adds in profit cost money in every period, adds at a loss about broke even; adding only at a loss beat the old standard in all three periods and on 8 of 8 coins, and is the standard since agent 0.15.0. Adding by the repeat's own confidence (1 January 2027, 40 rules, 2022 to 2026): better than adding at any loss in each year, clearly in 2025 and 2026, within luck on 18 coins kept out of the choice; about even with never adding there. Our own account's rule since then: see [Repeats and adding](../account/short-term/adding.md#what-the-tests-found) |
| Reversing on an opposite signal | Graded by signal strength | Reversing lost about 13 bps more than holding |
| Holding the short-term calls longer under wider levels | The agent replayed on 50,198 calls of our algorithm, 2023 to 13 December 2026, at horizons 5, 7 and 10 (take profit and stop loss up to ten times the call's, at a smaller size) | Lost at every horizon tried: summed over the four years, about 625 percentage points of the balance at horizon 5, 317 at 7 and 190 at 10. A short-term call says nothing about the next days. Since agent 0.16.0 the slow horizon follows our slow calls instead |
| Cutting held positions to make room for a new call | The same 50,198 calls with every coin on one account, the rule written down before the run | Not cutting traded about 10% less (63,262 against 70,483 times the balance over four years on five coins) and lost no more: 35 percentage points of the balance better with fills at each minute's close, 130 with fills at the minute's worst price, the same worst day. Standard since agent 0.16.0 |
| Market regime (bull, bear, volatility, mood) | 68,000 triggers by regime | Every regime loses on both sides |
| Day-scale warnings and pauses after stops | 13 flags, several pause rules | None passes; a pause only loses less by trading less |
| Machine learning | 42 walk-forward variants (LightGBM, gradient boosting, Ridge, online learning) on 96 inputs | 0 of 42 pass. Models trained on shuffled labels landed in the same place as the real ones |
| The recorded tape | 8 features decided in advance, three weeks | None predicts the 5, 15 or 60-minute move |

In all, about 10,000 rule variants, plus the machine-learning study.

## Our algorithm's rules over three years

The rules of our algorithm replayed on 68,440 triggers from February 2023 to October 2026, with Hyperliquid's costs:

| Rules | 2023-02 to 2025-10 | 2025-11 to 2026-04 | 2026-05 to 2026-10 |
|---|---|---|---|
| Our algorithm, up to 5 entries | -8.9 bps per dollar | -12.3 bps | -6.2 bps |
| Our algorithm, one entry per position | -8.4 bps | -12.0 bps | -5.9 bps |
| The slow trend's side on every trigger | -8.3 bps | -9.2 bps | -7.4 bps |
| Against the slow trend on every trigger | -10.7 bps | -10.3 bps | -11.3 bps |

At Lighter's costs (no trading fee on a standard account, only the spread) the same rules come to about -1 bps a trade:
close to zero, still not positive. Stacking entries does not change the result per dollar; it changes how many dollars are
traded, and so how fast a balance moves in either direction.

Two short stretches of November 2026:

- **One week in replay** (10 to 16 November 2026, Bitcoin falling from about 74,000 to 64,000): shorting every trigger did
  as well as our algorithm's rules, and buying every trigger lost almost the whole balance. The rules can handle a trend;
  the week does not show that they find good trades.
- **Live, 16 to 24 November 2026**: every position was a short in a falling market, and our practice
  money was made and lost on the trend.

## Gold, silver, oil and stock indices

Before our calls on these markets became public on 2 January 2027 we asked three questions of history.

- **Does our algorithm read them?** We replayed its rules on gold, silver, WTI oil, an S&P 500 fund and a Nasdaq 100 fund,
  up to 387 days to 1 January 2027: 1,798 calls, 51% won, +2.7 bps a call before costs, give or take 4.3 (one standard
  error). That cannot be told from zero.
- **Does the confidence mean anything there?** The model learned on coins only. Trained on earlier dates alone and tried on
  ten markets over nine months, its answers at 0.51 or more came out 12 bps better than those under 0.50, give or take 5.
  On stock indices alone it did nothing: 48% won at 0.51 or more.
- **Should each market have its own distances?** We tried a typical day's movement in place of 2%. It did no better on our
  coins and failed the mark set before on gold and the Nasdaq 100. So 2% and 24 hours hold on every market.

We also tested choosing markets by how much is traded, on 947 of Binance's futures since 2022, the closed ones included.
The 6 busiest made 3.7 bps a call after costs, give or take 1.6: less sure than we had asked for, so it is undecided. The
12 and the 24 busiest failed. The 12 whose volume had jumped most lost 6.9 bps a call, and lost in every year. None of our
ten markets was chosen this way.

One year and five markets that often move together is little. None of this says that the calls make money there. Their
results from 2 January 2027 on, in [the public record](../record/README.md), are the real test.

## A high win rate is not an edge

A take profit of 0.2% with a stop of 0.8% wins about 70% of trades and still lost about 8 bps a trade after costs. The
win rate comes from the bracket, not from any skill.

## The slow trend: the one thing that made money

Rule: every 4 hours, the average sign of the 14, 30 and 60-day returns, sized by volatility (see
[The slow trend and our slow calls](../account/trend.md)).

- Confirmed by three independent re-implementations, no look-ahead, and it beat every placebo.
- It made money in every year from 2020 to 2026 on Bitcoin and Ether in our tests, and on an untouched 2017 to 2020
  stretch.
- Its worst drop was about 30% (up to 40% in some versions), about one position in four made money, and a few large
  ones carried the result.
- Weaknesses: its lookbacks sit on a peak of past results, Bitcoin and Ether were picked after another coin failed, and
  over the last three years the result is not statistically solid.
- On hourly prices from 2023 to 13 December 2026, as the slow calls run it (three quarters of the balance per coin on
  our five coins, a 15% trailing stop, 1 bp a fill), it made about 134 percentage points of the balance a year before
  funding. 2025 was about flat, almost all of the result came from longs, a third of its positions won, and the worst
  month lost about 47 points. This is a test on the history the rule's settings were chosen on, so the future will be
  worse than that.

Our own account holds no slow position since 6 December 2026: it kept netting against the short-term trades on the same
coin (see [Why it stopped](../account/trend.md#why-it-stopped)). Since 18 December 2026 the signal carries the rule's side
on each of the six coins as our slow calls, which an agent follows at horizon 10, apart from the short-term calls.

Past results promise nothing about the future.

## Still open

A handful of small ideas are too thin to decide and are re-checked as data arrives. None trades.
