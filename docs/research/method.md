# How we test

This page describes the standard a new trading rule has to meet before our algorithm uses it. Most ideas fail it; that is
the point.

## The rules of a test

1. **Write the pass mark down first.** What counts as a pass (how large, how consistent, how significant) is written
   before the first result is seen.
2. **Count every cost.** Fees, the spread, slippage and funding are in every result. An idea that only works before
   costs is not an idea.
3. **Test on data the idea never saw.** History is split by time. Rules are chosen on one stretch and run once, frozen,
   on later stretches. Where possible, an older stretch nobody looked at is used too.
4. **Walk forward.** For anything that learns, it is refitted on the past only, month by month, with a gap between
   training and testing so nothing leaks from the future.
5. **Beat a placebo.** The same test on shifted, flipped, random or shuffled versions of the signal must do clearly
   worse. If a placebo lands in the same place, the "edge" is noise.
6. **Hold in every period.** A result must keep its sign and size in each part of history, not just on average.
7. **Attack it independently.** Each candidate result is re-implemented from scratch by a separate checker on untouched
   data, audited for look-ahead and leakage, and audited for how it would really have been filled.

## The data

- **Candles**: Bitcoin and Ether candles back to 2017 for the trend, and every busy 5-minute candle from February 2023 to
  October 2026 (about 68,000 triggers) for the short-term rules, replayed on 1-minute candles.
- **Gold, silver, oil and stock indices**: Binance's futures candles, up to 387 days to 1 January 2027; there is no longer
  history of these futures.
- **Logged live calls**: every trigger our algorithm saw, with the answer it gave.
- **The tape**: second-by-second order-book, flow and liquidation data recorded since early November 2026 (see
  [Research recorders](../data/recorders.md)).

## How the work is done

Each direction is tested on its own against the standard above, and every candidate is then re-checked independently.
Results are written up with their scripts and data, and the dead ends are listed so nobody tests them again.

## What a pass allows

A pass earns a forward test, nothing more. It runs alongside the calls, logged, before it may change one. No short-term
rule has reached that stage.
