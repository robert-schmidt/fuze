# The local page

This page describes `fuze ui`, a read-only page on your own computer that shows everything the agent is doing. It is
part of FUZE since version 0.3.0.

## Starting it

```sh
fuze ui --open
```

It serves the page at **http://127.0.0.1:3893** (3893 spells F-U-Z-E on a phone keypad). `--port` picks another port,
`--open` opens your browser. It works whether or not `fuze run` is running; when the agent is stopped it says so and
reads the public signal itself. Your AI tool can give you the address too: ask it to "open the FUZE page". It answers with the link to click, and
starts the page first if it is not running.

## What it shows

- Whether the agent is running, paused or stopped, and since when, and its last step in its own words: what it aims
  for on each market and why.
- The mode and the exchange, with real money impossible to miss.
- Your balance and today's result; what you hold in all, as a multiple of your balance; the margin all positions tie
  up; and how much of today's loss stop is used.
- **Each position**, with the call it is held under: its size in the market's own units (for Bitcoin, in bitcoins) and in dollars, its margin (its value at the entry
  over its market's leverage, "at 50× leverage" under the amount), its entry, the price now, its result so far, the
  take profit and stop loss it has placed (at the call's distances at horizon 1; the wider pair an agent before 0.16.0
  placed at a horizon above 1) with how far each is from the price, its entries and adds, and what it loses at its stop
  in percent of your balance. A line between the take profit and the stop loss shows where the price is, and an
  emergency stop is shown when one rests. A position on one of our slow calls has no take profit or stop loss of its
  own: the page says the emergency stop covers it and that it closes when the call ends. Each position says so when it is not
  simply held until its call ends: your agent is paused or not running, it is closing it, there is no fresh signal, our signal has the
  market on hold, or the exchange does not answer.
- **Our calls**, the ones your horizon follows: at horizon 1, per market, the side, call number, confidence, repeats,
  the call's price, take profit, stop loss and the activity and speed it opened at; at horizon 10 our slow calls, with the side,
  call number, the price it opened at and its trailing stop (their confidence is not measured). For each, what your agent does with it at
  your settings: holds it, does not open it (and why: your activity allowed, your lowest confidence, your markets, what your exchange
  says against the market, our signal has it on hold, too little room under your caps, under the smallest change), waits for its
  price, or no longer holds it. Calls on [types of market](../limits.md#markets) you do not follow are only counted, with
  the command that follows them. The signal carries no size: your agent decides from your own settings.
- The signal itself: state, which calls your horizon follows, each market's activity now, revision, age, whether the
  signature checked out, and the mode our own account runs in (`source`).
- **Your settings**, one per line: risk per trade, adds per call, add when, moving stop, horizon, markets, activity allowed, lowest confidence, cap per position,
  exposure cap, balance counted, daily loss stop, close after no signal, short-term wait, and what one entry
  would be at your balance, on a market you follow.
- Recent orders, with explorer links in testnet and mainnet. A take profit or stop loss that fills on the exchange is listed
  on your account's page there, which this page links to.
- The setup checks, and whether keys are "set" or "missing".

Each term has a **?** next to it. Its help opens when you point at it, or when you tap it on a phone (Enter with the
keyboard); a tap anywhere else or Escape closes it.

## What it does not do

It only reads. It never trades and never changes a setting: every change is a command you type (`fuze limits -h` lists the
settings). It never shows a key
or where a key is stored.

It listens on 127.0.0.1 only (there is no option to change that), answers only requests addressed to 127.0.0.1 or
localhost, accepts only GET requests, serves a fixed list of files and loads nothing from anywhere else. No other web
page can show it inside a frame (`frame-ancestors 'none'` in its Content-Security-Policy and `X-Frame-Options: DENY`),
so a page you visit cannot overlay it. Its links lead
to [fuze.trade](https://fuze.trade) and these docs.
