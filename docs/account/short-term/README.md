# The short-term calls

This section explains how our algorithm makes a short-term call: a side on one market, held for minutes to a day, with
its own take profit and stop loss. The pages follow one call from start to finish. The rules are the same on all ten
markets; what differs on gold, silver, oil and the Nasdaq 100 is in
[On gold, silver, oil and the Nasdaq 100](algorithm.md#on-gold-silver-oil-and-the-nasdaq-100).

## The life of one call

1. **A trigger.** A 5-minute candle closes on unusually high volume. See [What triggers a look](trigger.md).
2. **A question.** Our algorithm answers for that market: long, short or skip? See [Our algorithm](algorithm.md).
3. **A wider look, at times, on the six coins.** At most once every two hours, when the answer is a side on a coin without
   an open call, our algorithm looks at all six coins at once and names a side for each. See
   [All six coins at once](algorithm.md#all-six-coins-at-once).
4. **A call with a bracket.** When the answer is long or short and the market has no open call, a call opens at Lighter's
   mid price, with a take profit and stop loss fixed from that price and an end in time. See [The bracket](bracket.md).
   Our model measures the chance that the call wins; that number is the call's
   [confidence](algorithm.md#the-chance-of-winning). What can keep a call from opening is in
   [What holds a call back](algorithm.md#what-holds-a-call-back).
5. **No size.** A call carries no amount and no leverage; each agent sizes it from its own settings, our account's
   included. See [Size and leverage](leverage-size.md).
6. **Maybe repeats.** Each later answer on the same side adds 1 to the call's `repeats` (on a call at 0.51 or more, a
   less sure one does not count); each agent decides from its own
   add rule whether to add. An answer on the other side is ignored. See [Repeats and adding](adding.md).
7. **An end.** The call ends at its take profit, its stop loss, its time limit or a surer call taking its place,
   whichever comes first, and its result is time-stamped and counted in the record.

## In one table

| Question | Answer |
|---|---|
| Markets | The six coins (Bitcoin, Ether, HYPE, LIT, Solana, Zcash), and since 2 January 2027 gold, silver, WTI oil and the Nasdaq 100; at most one open call per market |
| When it looks | When a 5-minute candle closes on about 1.5 times the average volume of the 20 before |
| Who decides | Our algorithm, on every market |
| Sides | Long or short; a call at 0.51 or more is never reversed |
| Confidence | The chance that the call wins, measured when it opens; 0.50 to 1, few over 0.56 |
| How often | About fifteen to twenty calls a day over the six coins, about five of them at 0.51 or more; about seven more a day over the four others |
| Price | Lighter's mid price when the call opens (`px`) |
| Take profit / stop loss | 200 / 200 bps from the call's price, fixed for its whole life (150 / 100 until 27 December 2026) |
| Time limit | 24 hours after it opened (8 until 27 December 2026) |
| Repeats | One more for each same-side answer while it is open (on a call at 0.51 or more, a less sure one does not count); its levels and end do not change |
| Size and leverage | None: each agent decides |
