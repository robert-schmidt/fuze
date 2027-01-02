# How to read these docs

This page explains how the book is organised and the conventions it uses, so you can find what you need quickly.

## Two parts

| Part | Answers | Read it if |
|---|---|---|
| [Part 1: The signal and its track record](signal/README.md) | What the calls say and how to check them; where they come from (our algorithm) and which data it reads; our own agents, which run in public; how ideas are tested; how to read the public record | You want to know what the calls are and how they have done, or you only want to read the signal |
| [Part 2: The agent and its MCP server](agent/README.md) | How the agent decides on each call, how to install and run it, its modes, keys, sizing and limits, how to use it from an AI coding tool | You want to follow the calls |

Each page covers one idea and opens with a sentence or two saying what it covers. Pages link to each other where one
idea depends on another.

## Conventions

- **Numbers are examples.** Worked examples use a $1,000 balance. Numbers that describe the calls (stop distance,
  time limit and so on) are the rules on 2 January 2027; the signal and the public record always show what is true now.
- **Market** is anything we make calls on: a coin, gold, silver, oil, a stock index. **Coin** means a coin. The **six coins**
  are Bitcoin, Ether, HYPE, LIT, Solana and Zcash. In the signal and in the settings the field for a market is named
  `coin`, for gold too.
- **bps** means basis points: 1 bps is 0.01%. A 200 bps stop is 2% from the entry price.
- **x** is a position's value divided by the balance. Short positions are negative: x = -1.7 means a short worth
  1.7 times the balance. The agents' reports use it; the signal does not, since it carries no size.
- **Commands** are shown as you type them. Where a command lives in a virtual environment, the docs say so.
- **Warnings** are set apart like this:

> **Warning:** a real warning about money or safety looks like this. Other notes are plain text.

## Words

New terms are explained the first time they appear and collected in the [Glossary](terms.md).

## What these docs do not cover

- How our servers are run. The signal is designed so that you do not need to trust them: you check the signature.
- Advice about whether to trade. There is none here.
