# Following on Hyperliquid: testnet first, then mainnet

This page walks you through what the agent needs on Hyperliquid (hyperliquid.xyz): a wallet, an account with money on it,
and the key of an API wallet. For Lighter, the other exchange FUZE trades on, see
[Lighter account and API key](lighter-setup.md). The signal is the same on both.

Hyperliquid describes itself as "a layer one blockchain (L1) written and optimized from first principles", whose exchange
part, HyperCore, "includes fully onchain perpetual futures and spot order books"
(https://hyperliquid.gitbook.io/hyperliquid-docs/about-hyperliquid).

FUZE is not affiliated with Hyperliquid. Hyperliquid's own documentation is the authority; the facts below were read from
https://hyperliquid.gitbook.io/hyperliquid-docs, its public API and its official Python SDK on 1 January 2027. **We have not
traded there with an account of our own**: what was tested and what was not is listed at the end. The testnet rehearsal
(step 6) runs the whole order path on your own account before any real money is possible.

## Before you choose it

- **Hyperliquid takes a trading fee, Lighter takes none from a standard account.** Its base rate for an order that fills at
  once, the only kind FUZE sends, is 0.045% of the order's value on the six coins: about 0.09% (9 bps) to open and close
  (https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees). That is a lot for short-term calls. Gold costs twice as
  much, silver, oil and the Nasdaq 100 a fifth of it ([below](#other-markets-and-the-builder-exchange-xyz)). The simulation
  takes the fee on every fill.
- **Who may use it.** Hyperliquid's terms (https://app.hyperliquid.xyz/terms, section 1.6, last updated 15 June 2026) exclude,
  among others, persons who live in or are located in the United States or Ontario, Canada, and in sanctioned territories.
  Read them yourself before you put money there.
- **Its leverage is lower** than Lighter's on most coins, and the same on gold, silver, oil and the Nasdaq 100
  ([the list](agent/sizing.md#each-market-on-each-exchange)). The agent sizes by your risk per trade, not by leverage.
- **Its API keys cannot be restricted to some markets**, so a leaked one could trade away everything on the account. It
  cannot withdraw.

Choose it in `fuze init` (the first question), or later in simulation, with the agent stopped:

```sh
fuze exchange hyperliquid
```

## 1. A wallet used for nothing else

Hyperliquid accounts are wallet addresses. Everything on the account the agent trades stands behind its positions, so make a
new address in your wallet app, whose recovery phrase only you have, and put only the money to trade on it. Hyperliquid has
sub-accounts too, but only after $100,000 of trading volume
(https://hyperliquid.gitbook.io/hyperliquid-docs/trading/sub-accounts); FUZE can trade one when you give it the sub-account's
address, but its API wallet is approved by your main account and can trade that one too.

That wallet's private key never goes into FUZE, a config file, a chat or an AI tool. FUZE refuses it.

## 2. An account with money on it

- **Testnet:** https://app.hyperliquid-testnet.xyz. Connect the wallet, then https://app.hyperliquid-testnet.xyz/drip gives
  1,000 test USDC. Hyperliquid's condition: "you need to have deposited on mainnet with the same address"
  (https://hyperliquid.gitbook.io/hyperliquid-docs/onboarding/testnet-faucet). So the test money needs a small real deposit
  first, on Hyperliquid's mainnet, from the same address. A login by email does not work for this: it makes another address
  on testnet.
- **Mainnet:** https://app.hyperliquid.xyz. Deposit USDC as the app shows; the app names the networks, the smallest deposit
  and the fees of the moment. Hyperliquid's docs: a deposit under 5 USDC over its Arbitrum bridge is lost.
- **The account mode.** FUZE trades accounts in Unified mode (the app's standard) and in Standard mode, where only the
  perpetuals balance counts: money in the spot balance there has to be moved to perps first. It refuses portfolio margin,
  which can borrow. The mode is the button at the top right of the order form.

## 3. An API wallet

An **API wallet** (Hyperliquid also says agent wallet) is a key of its own that signs trades for your account
(https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/nonces-and-api-wallets). It cannot withdraw: a
withdrawal needs the signature of your own wallet. FUZE
needs the private key of one, 64 hexadecimal characters, and checks with Hyperliquid that your account approved it before it
saves anything.

On https://app.hyperliquid-testnet.xyz/API (mainnet: https://app.hyperliquid.xyz/API), with the wallet of step 1 connected:

1. Type a name, for example `fuze`, and press **Generate**.
2. Press **Authorize API Wallet**. The window shows the private key **once**: copy it straight into `fuze keys` (step 4).
3. Set the days it is valid. 180 is the most. When they are over the key stops working and **the agent can no longer
   trade or close anything**; what rests on the exchange stays there. From 14 days before, the agent says it in its
   log once a day.
4. Authorize it. Your wallet signs.

Use one API wallet for FUZE alone: two programs on the same key can get in each other's way.

## 4. Give FUZE the key (your terminal, never a chat)

First add the `hyperliquid` extra, the way you installed FUZE (see [Install](agent/start/install.md#the-extras)):

```sh
uv tool install "fuze-agent[mcp,hyperliquid] @ git+https://github.com/robert-schmidt/fuze"
# pipx: pipx install --force "fuze-agent[mcp,hyperliquid] @ git+https://github.com/robert-schmidt/fuze"
# a clone: ~/.fuze-venv/bin/pip install '.[mcp,hyperliquid]'
```

Then:

```sh
fuze keys testnet      # asks your account's address (the wallet of step 1, not the API wallet), then the key, hidden
fuze check             # reads the account with it: balance, positions, protective orders. No order
```

The key is stored in your OS keyring, or, without one, in `~/.fuze/hyperliquid-testnet.key`, readable only by you.
Orders are signed on your machine with Hyperliquid's own signing code. More in [Keys](agent/keys.md).

## 5. What the agent does on your account

- **Cross margin at the highest leverage.** Before its first order on a market the agent sets that market to the highest
  leverage Hyperliquid allows, in cross margin, and sizes so that the margin of all positions stays within 90% of your
  balance. It reads the setting before each opening, so a change you make in the app is set back. It cannot switch a market
  while an isolated position is open on it.
- **Take profit and stop loss** rest on the exchange as two reduce-only orders, so they work while the agent is off. They
  trigger on Hyperliquid's mark price, and then fill at the market: the stop loss at most 10% past its trigger, which is
  Hyperliquid's own bound for such orders, the take profit at most 2% by the price FUZE sends with it. In a faster move an
  order does not fill in full and the position stays open. When one closes the position, the other is cancelled.
- **Each of its orders carries a mark of its own**, a client order id. Orders without it are yours, and the agent never
  touches them. Positions on the markets it follows are not told apart: what you open there by hand it takes for its own.
- **Prices.** The calls are made on Lighter's prices, and Hyperliquid's are usually a few hundredths of a percent
  away. The agent sizes and trades at Hyperliquid's price and keeps the call's distances from your own average entry.
  When the two are more than 1% apart it opens and adds nothing on that market and says so; on testnet, with its own
  thin market, that happens.
- **The smallest position** it opens is $15 (Hyperliquid's smallest order is $10).

### Other markets, and the builder exchange xyz

Only when you follow a type of other markets, for example with `fuze limits --markets all,commodity,index` (see
[Limits: Other markets, by type](agent/limits.md#other-markets-by-type)). Gold, silver, oil and the Nasdaq 100, and other
commodities, indices, stocks and currencies, are not on Hyperliquid's main list: they are on **builder exchanges**, run by
others inside Hyperliquid, each with its own markets and rules
(https://hyperliquid.gitbook.io/hyperliquid-docs/hyperliquid-improvement-proposals-hips/hip-3-builder-deployed-perpetuals).
FUZE trades one of them, `xyz`; a new one comes only with a new version of the agent. The names there: `xyz:GOLD`,
`xyz:SILVER`, `xyz:CL` (WTI oil) and `xyz:XYZ100` (the Nasdaq 100). What the operator of `xyz` can do, and its price limits:
[Risks](risks.md#gold-silver-oil-and-the-nasdaq-100).

- **Your account has to be in Unified mode**, the app's standard. There one USDC balance stands behind everything. In
  Standard mode each builder exchange has a balance of its own, which the agent does not count: it opens nothing there and
  tells you to switch. The six coins are traded in both modes.
- **An API wallet needs nothing more** for these markets: it cannot be restricted to some, so it trades them as it
  trades the six coins.
- **The fee differs per market.** On 2 January 2027 a market order cost 0.009% of its value on 147 of the 153 markets of
  `xyz`, silver, oil and the Nasdaq 100 among them: 0.018% to open and close. On six it cost 0.09%, gold among them: 0.18%
  to open and close. The agent opens nothing where one order costs more than 0.1%, and tells you in one line when opening
  and closing a market you follow costs more than 0.1%.
- **Many markets there take isolated margin only** (131 of the 153 on that day, most of the stocks). The agent trades in
  cross margin and does not open them.
- **If `xyz` stops answering,** the agent keeps what you hold there as it is, under the take profit and stop loss that rest
  on the exchange, opens nothing there, and asks again after 30 seconds, then less and less often, at least every 5 minutes.
  While it has not seen a take profit and stop loss for something you hold there, or may have just bought, it keeps asking
  every 30 seconds, so that they are placed soon after `xyz` answers again. The six coins carry on; each request that
  `xyz` leaves without an answer can hold them up for 10 seconds.
- **Order numbers.** Hyperliquid numbers these markets by their place in its lists. Before the agent's first opening
  on one since it started, and whenever the number changed, it changes the leverage there and reads back that the
  change reached the market it meant; if not, it sends no order.
- **How many agents fit behind one internet address.** Hyperliquid answers requests worth 1,200 points a minute from
  one address. An agent on the six coins uses about 350, one that follows other types about 440. So there is room for
  three agents on the six coins, or for two that follow other types while all goes well. While a position on another
  market cannot be closed, its agent asks for more: in our tests about 700 in the busiest minute with one such market,
  and about 440 again once its tries are 15 minutes apart. With several markets it can reach 1,000, where the agent
  makes its own reads wait. While a new call waits for that close, or everything is being closed (`FLATTEN`, your
  daily loss stop, a flat signal), it does not come down. Two agents behind one address can then pass the limit
  together, and Hyperliquid refuses some requests, also those for the six coins. An internet address of its own for
  each agent that follows other types avoids that.

## 6. Rehearse, then follow on testnet

```sh
fuze rehearse          # testnet: open a small Bitcoin position, place the emergency stop, a take profit and a stop loss,
                       # cancel them, close it; every step confirmed by reading the account
fuze mode testnet      # the agent must be stopped; type RAISE
fuze run
```

The rehearsal counts for the exchange it was done on: one on Lighter does not unlock Hyperliquid, nor the other way round.

On Hyperliquid's testnet the agent does not trade HYPE, which takes isolated margin only there, nor Zcash, which is
delisted there (1 January 2027). All six coins trade on mainnet. Markets of `xyz` are on testnet too, with thin order
books: on 2 January 2027 gold had no seller there, and two stocks (META and GOOGL) had a few hundred dollars at the
best price. The agent opens none of them there, because too little is traded, and says so for a market you follow by
its type. So gold, silver, oil and the Nasdaq 100 trade in simulation and on mainnet only.

## 7. Mainnet: the same, with real money

Only if you accept the risks in [Risks, plainly](risks.md), and only after the rehearsal on Hyperliquid testnet passed
on this machine with this version (`fuze mode` tells you; `fuze mode mainnet` also asks Hyperliquid's testnet to
confirm its orders). Then:

```sh
fuze keys mainnet      # a separate API wallet, approved on mainnet
fuze check
fuze mode mainnet      # agent stopped, nothing open in the current mode; type RAISE, then REAL MONEY
fuze run
```

You can lose everything on that account. This is not financial advice. To leave: stop the agent, then `fuze mode
simulation`; if something is open it closes it once you type `CLOSE`.

## 8. How to revoke the key

On Hyperliquid's API page press **remove** next to the API wallet; approving a new one under the same name also replaces it.
Hyperliquid advises never to use an old API wallet's address again. If you think a key leaked: remove it at once, close what
is open in the app, and move the money to another wallet. `fuze keys testnet --delete` (or mainnet) removes FUZE's copy from
this machine only.

## 9. Taking money out

Stop FUZE and leave mainnet first, then withdraw in Hyperliquid's app with your wallet. An API wallet cannot do it.

## What we did not try ourselves

Tested on 1 January 2027: reading the market list, prices, balances and positions from Hyperliquid's public API on
accounts in each mode; that Hyperliquid recovers the right signer from every kind of order FUZE sends (on testnet,
with a key made for the test, which it then refused as unknown); and the whole order path against a stand-in for the
exchange that checks each signature, price and size by Hyperliquid's rules. On 2 January 2027 the same for the builder
exchange `xyz`: its market list, fees, prices and order books were read from Hyperliquid on both networks, and every
step of the rehearsal passed on one of its markets against the stand-in.

Not tried by us: an order accepted by the real exchange, on testnet or mainnet; a deposit, the faucet or a withdrawal;
the API page's buttons; a sub-account. The rehearsal does the first of these on your own testnet account, with test
money.
