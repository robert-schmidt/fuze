# Mainnet

This page covers following with real money, on Lighter or on Hyperliquid. Read it to the end before you type anything.

> **Warning:** you can lose everything on the account it trades. The calls carry no money and our own agents trade
> practice money: their results cost nothing, yours cost real money. This is not financial advice. See [Risks, plainly](../../risks.md).

## Before you start

- You ran the agent on testnet and watched it follow, open, protect and close.
- `fuze rehearse` passed on this machine with this version (`fuze mode` tells you), with the same testnet account and
  key index (on Hyperliquid the same account address and API wallet) still set: `fuze mode mainnet` asks the exchange's
  testnet to confirm the rehearsal's orders, and stays locked if testnet cannot confirm them (also when testnet is
  down). The rehearsal must be on the exchange you will trade on.
- You accept that you can lose everything on that account. Past results of our calls
  ([fuze.trade/calls](https://fuze.trade/calls)) promise no profit: our own tests say the short-term trades lose a little
  after costs. Whether you use real money is your own choice; no record of ours opens or closes it.
- You do not give an AI tool unattended shell access on this machine: the typed confirmations do not stop a program
  that runs as you, and it could read the key. See [Security model](../security.md).
- An account **of its own** holds only the money you want to trade and can afford to lose completely: best a wallet
  used for nothing else, or on Lighter a sub-account of the wallet you have. Everything on that account stands behind the
  agent's positions.
- A **balance ceiling**: `fuze go-live` asks how many dollars of the account the agent may count as your balance, and
  sizes on no more than that even if the account holds more. See [Limits](../limits.md#the-balance-ceiling).
- A **separate** mainnet key for that account. On Lighter an API key restricted to the markets you follow (the six coins,
  and the others if you chose their type): see [Lighter account and API key](../../lighter-setup.md). On Hyperliquid an API
  wallet approved on mainnet, which cannot withdraw, cannot be restricted to markets and lasts at most 180 days: see
  [Hyperliquid account and API wallet](../../hyperliquid-setup.md). Hyperliquid's terms exclude persons in the United
  States and Ontario, Canada, among others.
- Small sizes: for example a risk per trade of 0.5%, a cap per position, an exposure cap of 2 and a daily loss stop of 5%.

## Steps

The guided way, which asks for each thing in turn and skips what is done:

```sh
fuze go-live
fuze run
```

Or by hand:

```sh
fuze keys mainnet      # Lighter: account index, key index, then the key (hidden)
                       # Hyperliquid: the account's address, then the API wallet's key (hidden)
fuze check             # reads the mainnet account; sends no order
fuze mode mainnet      # stop the agent first. It asks the exchange's testnet to confirm the rehearsal, closes
                       # what is open in the current mode (on an exchange after you type CLOSE), shows the
                       # account's balance, then you type RAISE and REAL MONEY
fuze run
```

## While it runs

- `fuze status` shows a REAL MONEY warning, the account's explorer link, what it holds and why.
- At horizon 1 each trade rests under its take profit and stop loss on the exchange, so it stays protected while the agent
  is down. A position on one of our slow calls (horizon 10) has no pair of its own. Anything no pair covers rests under its
  [emergency stop](../following.md#6-the-emergency-stop), about 20% from the price the agent last saw. On Lighter the
  agent places it for 28 days (Lighter allows 5 minutes to 30 days) and again after 14, so an agent that is off for more
  than 28 days leaves that part without it.
- A stop loss triggers on the mark price. On Lighter its order price is the worst price it may fill at once triggered,
  and what cannot fill at that price or better is cancelled. The short-term stop loss may fill up to 2% past its
  trigger, the emergency stop up to 4%; in a faster move it does not fill and the position stays open. On Hyperliquid
  both stops may fill up to 10% past their trigger, and the take profit up to 2%.
- If Lighter's app and API are down, Lighter's documentation describes "priority transactions" that your wallet sends
  straight to its contract on Ethereum: cancel all orders, a reduce-only order that fills at once or not at all, a
  withdrawal. "Everything here works even if Lighter's API is unavailable."
  (https://docs.lighter.xyz/developers/reference/priority-transactions.md). FUZE does not send them; your wallet does.
- On Hyperliquid, when the API wallet's days are over, **the agent can no longer trade or close anything**; what rests
  on the exchange stays there. From 14 days before, the agent warns in its log once a day.
- FUZE has not traded on Hyperliquid with an account of its own: see
  [what was tested](../../hyperliquid-setup.md#what-we-did-not-try-ourselves).

## Leaving mainnet

```sh
# stop the agent (Ctrl+C)
fuze mode simulation   # type CLOSE: it closes every position with a market order and cancels the open orders
fuze run               # it follows on the simulated account again
```

Your mainnet key, account number or address and the rehearsal stay on this computer: `fuze mode mainnet` takes you back with the
confirmations only. To remove the key from this computer, `fuze keys mainnet --delete`.
