# Why the short trades still run

This page gives the honest reason our algorithm keeps making short-term calls when our own tests say they lose a little
after costs.

## The reason

The calls carry no money, our own account trades practice money, and the main purpose of the project is to **learn to trade
short-term in the open**: to run a real trading loop with real prices, real delays and real decisions, measure every part
of it, and publish what happens, including the losses.

Three things make that worth doing even without an edge:

1. **Practice money costs nothing.** A losing call or a loss on the practice account loses no one any money.
2. **Live data that history does not have.** Order books, liquidations and every fill are only recorded while the calls
   run. On gold, silver, oil and the Nasdaq 100 there is about a year of history, so the calls made from now on are the
   better test.
3. **A working pipeline.** The same loop is what a future rule would run in, with the same signing, publishing and
   following. A rule that someday passes the tests can be measured live at once.

## What this means for you

> **Warning:** if you follow the calls, you follow short-term trades, and our tests say they lose a little after
> costs. Your limits size them; they do not remove that.

An agent at horizon 10 follows our slow calls on the six coins instead of the short-term calls (see
[The slow trend and our slow calls](../account/trend.md)); our own account stays on the short-term calls. If you follow, do
it in simulation or with test money, and read [Risks, plainly](../risks.md).

## When it would change

If a short-term rule ever passes the standard on [How we test](method.md), it would run in shadow first.
