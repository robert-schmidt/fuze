# The short-term trades

This section explains the short-term book: the part of the account that opens Bitcoin trades held for minutes to
hours, each with its own take profit and stop loss. The pages follow one trade from start to finish.

## The life of one short-term trade

1. **A trigger.** A 5-minute candle closes on unusually high volume. See [What triggers a look](trigger.md).
2. **A question.** A snapshot of the market goes to the decider: our own algorithm (the AI, Claude Opus, decided until
   11 December 2026 and is paused). Both answer
   the same question in the same form: long, short or skip, and how sure. See [What the AI is shown and asked](ai.md)
   and [Our own algorithm](algorithm.md).
3. **One decides.** Which one trades the account is a switch. While both ran, the other answered the same candle on a
   second practice wallet so the two could be compared; with the AI paused, only our algorithm answers. See
   [Who decides](who-decides.md).
4. **An entry with a bracket.** A trade opens at once with a market order, with a take profit, a stop loss and a time
   limit. See [The bracket](bracket.md).
5. **A size.** Each entry sets aside a fixed share of the balance as margin; the decider's confidence sets the leverage.
   See [Leverage and size](leverage-size.md).
6. **Maybe more entries.** A later call on the same side adds to a position that is at a loss or at least 50 bps in
   profit, up to four entries. See [Adding to a position](adding.md).
   A new position is not opened while another coin opened one on the same side less than 15 minutes before: one call
   that picks several coins the same way is one bet. On the 98 trades from 28 November to 2 December 2026, 14 of 21 such
   groups all won or all lost together.
7. **An end.** The trade ends at its take profit, its stop loss or its time limit, whichever comes first.

## In one table

| Question | Answer at the time of writing |
|---|---|
| Coins | Bitcoin, Ether, HYPE, LIT and Solana (SOL), each with its own trade (at most one per coin) |
| When it looks | When a 5-minute candle closes on about 1.5 times the average volume of the 20 before |
| Who decides | Our algorithm, on every coin, since 11 December 2026. Before that Claude Opus decided, in one call for every coin whose candle was busy at that 5-minute close, and our algorithm decided a coin when the AI had no answer for it; both answers are kept in the record |
| Sides | Long or short |
| Take profit / stop loss | About 1.5% / 1% from the average entry by default; never a stop more than 1% from it |
| Time limit | 8 hours |
| Leverage | Bitcoin and Ether 20x to 40x, from the decider's confidence (Lighter allows 50x); HYPE 20x; LIT 5x; Solana 25x (the most Lighter allows on each of these three) |
| Margin per entry | A fixed share of the balance (5% at the time of writing) |
| Entries per position | Up to 5 |
