# Testnet

This page takes you from simulation to your exchange's test network, Lighter's or Hyperliquid's, where the agent sends
real orders with test money.

> **Warning:** testnet is where you watch the agent place real orders before any real money is at stake. Use small
> sizes and watch every step.

## Steps

1. **Choose the exchange**, if `fuze init` did not: `fuze exchange` shows it, and `fuze exchange hyperliquid` (or
   `lighter`) changes it, in simulation with the agent stopped.

2. **Install the exchange's extra** (macOS or Linux), the way you installed FUZE. For Lighter:

   ```sh
   uv tool install "fuze-agent[mcp,lighter] @ git+https://github.com/robert-schmidt/fuze"
   # pipx: pipx install --force "fuze-agent[mcp,lighter] @ git+https://github.com/robert-schmidt/fuze"
   # a clone: cd fuze && ~/.fuze-venv/bin/pip install '.[mcp,lighter]'
   ```

   For Hyperliquid, the same with `hyperliquid` in place of `lighter` (`[mcp,lighter,hyperliquid]` for both).

3. **Make a testnet account and key.** Step by step:
   [Lighter account and API key](../../lighter-setup.md) (a sub-account of its own, and a key restricted to the markets
   you follow) or [Hyperliquid account and API wallet](../../hyperliquid-setup.md) (a wallet used for
   nothing else, and an API wallet it approved). Hyperliquid's test money needs a deposit on Hyperliquid mainnet from
   the same address first.

4. **Give FUZE the key**, in your terminal (never in a chat):

   ```sh
   fuze keys testnet
   ```

   On Lighter it asks your account index, the API key's index, then the key; on Hyperliquid your account's address, then
   the API wallet's private key. The key is hidden as you type. See [Keys](../keys.md).

5. **Check it**, without sending any order:

   ```sh
   fuze check
   ```

   It reads the account: balance, positions, protective orders.

6. **Rehearse** (optional on testnet, required before mainnet):

   ```sh
   fuze rehearse
   ```

   See [The rehearsal and the mainnet lock](rehearsal.md).

7. **Switch and run.** Stop the agent first (Ctrl+C):

   ```sh
   fuze mode testnet      # closes the simulated positions by itself; type RAISE
   fuze run
   ```

Gold, silver, oil and the Nasdaq 100 are not traded in this mode: on 2 January 2027 Lighter's testnet did not list them, and
too little was traded in them on Hyperliquid's. They trade in simulation and on mainnet.

## How Lighter's testnet differs

Lighter's testnet is a separate chain (chain ID 300; mainnet is 304) that settles on Ethereum's Sepolia test network,
and "A transaction signed for `304` will be rejected by testnet, and vice versa." Its faucet "gives test USDC and LIT
but no ETH" (https://docs.lighter.xyz/developers/getting-started/environments.md). Its markets have other ids and larger
smallest orders than mainnet (testnet's Bitcoin market is 4096); FUZE finds each market by its symbol and reads
the smallest orders from Lighter. A market testnet does not have is said in `fuze run` and `fuze status` and not
traded there. Lighter's own advice to developers is "Default to testnet in
examples and tests." (https://docs.lighter.xyz/developers/ai-and-agents/agent-instructions.md)

## How Hyperliquid's testnet differs

The agent does not trade HYPE there, which takes isolated margin only, nor Zcash, which is delisted there (1 January
2027). Its markets are thin: when a price is more than 1% from the signal's, the agent opens nothing on that market and
says so.

## Watching it

`fuze status` shows the mode, your account's page on the exchange's public testnet explorer, what the agent holds and
why. Every order is logged in `~/.fuze/trades.jsonl` with an explorer link (on Hyperliquid to the account's page: an
order has no page of its own there).

## Leaving testnet

Stop the agent, then `fuze mode simulation`: it reads the account and, if something is open, closes it with market
orders once you type `CLOSE`.
