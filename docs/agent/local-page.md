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

- Whether the agent is running, paused or stopped, and since when.
- The mode, with real money impossible to miss.
- Your balance and today's result, and how much of today's loss stop is used.
- Each position with its size, entry, current price, result and emergency stop; each call (one per coin at most)
  between its take profit and stop loss, with what it loses at its stop loss in percent of your balance, and whether it
  is held at horizon 1 (our levels, added to, turned and closed with us) or at a higher horizon (its own levels, held
  until one fills). A call of ours you do not hold shows its side and confidence.
- Per coin, what the agent aims for at your settings next to what you hold, in dollars, and a note when the difference
  is under the smallest change the agent makes.
- The signal: state, our calls (side, call number, confidence, entries, take profit and stop loss), revision, age,
  whether the signature checked out, and which of our accounts it comes from.
- Your sizing and limits in plain words, with your risk per trade, adds per call, horizon, coins and activity allowed,
  each coin's activity score, each call skipped and why, and each call waiting for its price.
- Recent orders, with explorer links in testnet and mainnet.
- The setup checks, and whether keys are "set" or "missing".

## What it does not do

It only reads. It never trades and never changes a setting: next to each thing you might change, it shows the command
to type (`fuze pause`, `fuze limits ...`, `fuze mode ...`) or the sentence to say to your AI tool. It never shows a key
or where a key is stored.

It listens on 127.0.0.1 only (there is no option to change that), answers only requests addressed to 127.0.0.1 or
localhost, accepts only GET requests, serves a fixed list of files and loads nothing from anywhere else. No other web
page can show it inside a frame (`frame-ancestors 'none'` in its Content-Security-Policy and `X-Frame-Options: DENY`),
so a page you visit cannot overlay it. Its links lead
to [fuze.trade](https://fuze.trade) and these docs.
