# The short-term calls

This section explains how our algorithm makes a call, held for minutes to a day, each with its own take profit and stop
loss. The pages follow one call from start to finish.

## The life of one call

1. **A trigger.** A 5-minute candle closes on unusually high volume. See [What triggers a look](trigger.md).
2. **A question.** A snapshot of the market goes to the decider: our own algorithm. When it names a side on a coin without an open call, the AI, Claude Opus, is asked too, at most once
   every two hours. See [What the AI is shown and asked](ai.md) and [Our own algorithm](algorithm.md).
3. **One decides.** When the AI answers, its side is the call on every coin that has none open; else our algorithm's. See [Who decides](who-decides.md).
4. **A call with a bracket.** When the answer is long or short and the coin has no open call, a call opens at Lighter's
   mid price, with a take profit and stop loss fixed from that price and an end in time. See [The bracket](bracket.md).
   Since 31 December 2026 our model measures the chance that each new call wins; that number is the
   call's [confidence](algorithm.md#the-chance-of-winning).
   A call is not opened while another coin opened one on the same side less than 15 minutes before: one answer that
   picks several coins the same way is one bet. On the 98 trades from 28 November to 2 December 2026, 14 of 21 such
   groups all won or all lost together. The calls of one AI answer are the exception: they all open.
5. **No size.** A call carries no amount and no leverage; each agent sizes it from its own settings, our account's
   included. See [Size and leverage](leverage-size.md).
6. **Maybe repeats.** Each later answer on the same side adds 1 to the call's `repeats`; each agent decides from its own
   add rule whether to add. An answer on the other side is ignored. A call at 0.51 or more takes the place of an open
   call under 0.51. See [Repeats and adding](adding.md).
7. **An end.** The call ends at its take profit, its stop loss, its time limit or a surer call taking its place,
   whichever comes first, and its result is time-stamped and counted in the record.

## In one table

| Question | Answer |
|---|---|
| Coins | Bitcoin, Ether, HYPE, LIT, Solana (SOL) and Zcash (ZEC), at most one open call per coin |
| When it looks | When a 5-minute candle closes on about 1.5 times the average volume of the 20 before |
| Who decides | Our algorithm, on every coin, since 11 December 2026. Before that Claude Opus decided, in one call for every coin whose candle was busy at that 5-minute close, and our algorithm decided a coin when the AI had no answer for it; both answers are kept in the record |
| Sides | Long or short; a call at 0.51 or more is never reversed |
| Confidence | The chance that the call wins, measured when it opens; 0.50 to 1, few over 0.56 |
| How often | About fifteen to twenty calls a day over the six coins; about five at 0.51 or more |
| Price | Lighter's mid price when the call opens (`px`) |
| Take profit / stop loss | 200 / 200 bps from the call's price, fixed for its whole life (150 / 100 until 27 December 2026) |
| Time limit | 24 hours after it opened (8 until 27 December 2026) |
| Repeats | One more for each same-side answer while it is open; its levels and end do not change |
| Size and leverage | None: each agent decides |
