# Troubleshooting

This page lists messages and situations you may meet, what they mean, and what to do. Start with `fuze check` and
`fuze status`: most answers are there.

## Installing and starting

| You see | Meaning | Do this |
|---|---|---|
| `uv: command not found` right after installing uv | The terminal was open before uv was installed | Close the terminal and open a new one |
| `Git executable not found` during the install | git is missing | macOS: run `xcode-select --install`, click Install, then run the install line again. Ubuntu or Debian: `sudo apt install -y git` |
| `command not found: fuze` | `~/.local/bin` (uv, pipx) or the virtual environment is not on your PATH | `uv tool update-shell` or `pipx ensurepath` and a new terminal; with a clone, use `~/.fuze-venv/bin/fuze` or link it (see [Install](start/install.md)) |
| `The MCP server needs one extra package` | Installed without `[mcp]` | Run the command the message names: the same install with `[mcp]` (see [The extras](start/install.md#the-extras)) |
| `... already exists; leaving it as it is` (from `fuze init`) | You already have a config | See it with `fuze limits`; change it with `fuze limits` |
| `Another agent is already running on this FUZE folder.` | `fuze run` is already running | Use the running one, or stop it first |
| `[NO] Agent is running` (from `fuze check`) | The agent is not running, or has not stepped for 30 seconds | Start `fuze run` in its own terminal |
| `No status yet. Start the agent with fuze run.` | The agent has never run in this folder | Start it; check `FUZE_HOME` if you use another folder |
| `config.json is not valid: ...` | The file was edited by hand | Run `fuze init --force` to start over, or undo the edit |

## The AI tool

| You see | Meaning | Do this |
|---|---|---|
| The tool cannot start the server, or "file not found" | The command `fuze` is not on the PATH the AI tool sees | Run `fuze mcp-config` and paste its output: it has the full path (see [the setup that works](ai-tools/README.md#the-setup-that-works)) |
| `No FUZE agent is set up in <folder>` (from `status`, `pause`, `flatten` or `lower_limits`) | The MCP server looks in a folder with no `config.json`, usually because the tool passes no `FUZE_HOME` | Run `fuze mcp-config` in the terminal where the agent runs, paste its output, restart the tool. Nothing was paused or changed |
| `status` says "No status yet" while `fuze run` is running | The MCP server looks in a different folder | Run `fuze mcp-config` and use its `FUZE_HOME` |
| `The ... tool does not take ...` | The AI tool passed an argument the tool does not have (for example `mode` or `api_key`) | Nothing was changed. The mode and keys are yours to change in a terminal; never paste a key into a chat |
| "This would raise ... This server can only lower limits" | Working as designed | Type the `fuze limits` command yourself, or let your AI tool run it with `--confirm RAISE` |

## Following

The messages below name Bitcoin, Gold or another market as an example; they read the same on every market.

| You see | Meaning | Do this |
|---|---|---|
| A market is not opened, or the position looks smaller than expected | A change under the larger of $10 and 2% of your balance is skipped; or a cap cut the entry to the room left beside what you hold, or left too little room to open it; or your add rule added nothing on a repeat | `fuze status` shows per market what the agent aims for and what you hold, and says when the difference is under that step; see [Limits](limits.md#when-a-size-is-too-small-to-trade) |
| `Your limits changed: the caps apply now, the rest to the next entry.` | You (or your AI tool) changed a limit | Nothing: a lowered cap cuts what you hold, every position in proportion; a raised cap only leaves more room for the next entries; a changed risk per trade or adds per call applies to the next entry |
| `Resync: the held position no longer matched what we last set.` | Something changed your position outside the agent's last order (a fill, or a trade by hand) | Nothing: the agent brings it back to what it aims for |
| `Bitcoin: held with no take profit and stop loss confirmed on the exchange; they are placed again, or the position is closed if its call is over.` | The agent cannot see this position's take profit and stop loss on the exchange: they were refused, or the account could not be read after placing them | Nothing: the agent tries again every 60 seconds until the position is protected or closed |
| `The Bitcoin take profit and stop loss could not be placed, so the position was closed.` (or `..., and the order that closes the position did not go through yet: it is tried again.`) | The exchange did not take them, and the agent does not keep a position without them | On Lighter, check that your API key may trade that market (Zcash is market 90); on Hyperliquid, that your API wallet is still approved. The agent tries the close again by itself |
| `Bitcoin: call 4411 is over here; what is still held of it is closed.` | The take profit and stop loss of that call are gone from the exchange (one filled, or they were cancelled there) and part of the position is still held | Nothing: the agent closes the rest and does not open that call again |
| `The Bitcoin call 4411 is not opened: ...` | The reason follows: the call's stop loss is more than 2.5% from the price or not on the losing side of it, its take profit is not on the winning side, or less than half of its entry fit under your caps when it was called | Nothing; the other markets are followed |
| `Bitcoin: the agent's position on call 4411 already closed at its own stop loss or take profit; that call is not opened again.` | The agent opened the call and its own stop loss (the moving stop included) or take profit has filled, while the call itself is still open in the signal | Nothing: the next call on that market is followed |
| `The Bitcoin call is not opened: it is under the exchange's smallest order, ...` | Your entry is smaller than the smallest order the exchange takes, so it could not rest under its own stop loss | Nothing, or a higher risk per trade (asks for `RAISE`) |
| `The Bitcoin call 4411 is not opened: less than half of its entry fits under your caps beside what you hold.` | What you hold leaves less room under your exposure cap, the margin, the market's own caps or, for a market outside the six coins, the 1 times your balance that all of them share, than half of what this call would get with nothing held. What you hold is never cut to make room | Nothing: the call is not opened later, even if room frees up. A slow call says "is not opened yet" and opens once the room is there |
| `Bitcoin: our algorithm repeated call 4411; the agent does not add (...)` | The reason is in brackets: you allow no adds, the call has your adds per call already, it is held at a horizon above 1, your position is in profit but under your profit level (`--add-from-bps`; the standard never adds in profit), with `--add-by-confidence` the repeat was measured under 0.50 or your position is 100 bps or more in profit, the price is past the call's take profit or stop loss, or less than half of the entry fits under your caps beside what you hold (that add is not counted) | Nothing, or change `--max-adds`, `--add-at-loss` or `--add-from-bps` (a raise asks for `RAISE`) |
| `Bitcoin: our algorithm repeated call 4411; the agent adds one entry (1 of your 3).` | Our algorithm made the call again and your position passed your add rule; your agent added one entry | Nothing |
| `Bitcoin: the moving stop sets the stop loss at 59,700.` | Your position is in profit: the moving stop lifted its stop loss to keep part of it (`--trail`) | Nothing |
| `No moving stop on the Bitcoin call 4411: it opened in a busy, fast market (activity 71, speed 88, both 50 or more).` | On such a call the agent keeps the take profit and stop loss and does not move the stop as the price gains (see [the moving stop](following.md#5-take-profit-stop-loss-and-your-horizon)) | Nothing |
| `The Bitcoin call opened at activity 12, under your lowest of 30: not followed.` (or above your highest, or activity not known) | The activity its market had when that call opened is outside your activity allowed, or the signal does not carry it | Nothing, or widen the range with `fuze limits --activity-min` or `--activity-max` (asks for `RAISE`) |
| `The Bitcoin call opened at confidence 0.52, under your lowest of 0.54: not followed.` | The call's confidence is under your lowest confidence | Nothing, or lower it with `fuze limits --confidence-min` (asks for `RAISE`) |
| `Bitcoin: the position opened on call 4411 is held until its own take profit or stop loss; call 4420 is not followed.` | An agent before 0.16.0 opened this position at a horizon above 1: it keeps its own take profit and stop loss until one fills | Nothing: the call on that market is followed once it closes. `fuze flatten` closes everything now |
| `Bitcoin: the position on slow call 1798473600 is no longer on the exchange (its emergency stop filled, or it was closed there): that call is not opened again.` | At horizon 10, a position on one of our slow calls left the account outside the agent | Nothing: the next slow call on that coin is opened as usual |
| `This message carries no slow calls, the ones your horizon follows: holding what we have and opening nothing new.` | Your horizon is 10 and the signed message has no slow calls at all, so it says nothing about them | Nothing; check that your server is `https://fuze.trade` |
| `Bitcoin: call 4411 waits for the price to reach 58,294.4 (your wait of 0.3%).` | Your short-term wait: the call opens once the price has moved that far against it | Nothing, or `fuze limits --scalp-wait 0` to open at once |
| `HYPE is not among your markets: ...` | You do not follow this market | Nothing, or add it with `fuze limits --markets all` (asks for `RAISE`); see [Limits: Markets](limits.md#markets) |
| `markets must be among BTC, ETH, HYPE, LIT, SOL, ZEC or the types of other markets, ..., not GOLD.` | Only the six coins are followed by name | Name the type: `fuze limits --markets all,commodity` for gold, silver and oil, `index` for the Nasdaq 100 |
| `Our calls on types of market you do not follow: 1, left out here ...` (in `fuze status`) | The signal has a call on a market such as gold, and you do not follow its type | Nothing, or follow the type: [Limits: Markets](limits.md#markets) |
| `Cut LIT to 5 times your balance, the highest leverage Lighter allows on it.` (or Hyperliquid) | The entry would be larger than the market's highest leverage times your balance | Nothing; see [Limits](limits.md#your-limits) |
| `Scaled down so the margin Lighter holds for all positions together stays within 90% of your balance ...` (or Hyperliquid) | The positions together would need more than 90% of your balance as margin on the exchange (cross margin) | Nothing; see [Sizing](sizing.md#leverage-and-margin-on-lighter) ([on Hyperliquid](sizing.md#leverage-and-margin-on-hyperliquid)) |
| `Lighter did not set the Solana market to 25 times leverage in cross margin (...), so no SOL position is opened.` | Before opening on a market the agent sets it to the highest leverage Lighter allows, cross margin; Lighter refused (the reason is in brackets). Usually the market is in isolated margin with a position or order on it, or your API key may not trade it | In Lighter's app, close what rests on that market and set it to cross margin, or allow the market for your API key. The agent tries again every 60 seconds; the other markets carry on |
| `Hyperliquid did not set the Solana market to 20 times leverage in cross margin (...), so no SOL position is opened.` | The same on Hyperliquid. A market cannot be switched to cross margin while an isolated position is open on it; or the API wallet is no longer approved | Close the isolated position in Hyperliquid's app, or make a new API wallet and `fuze keys testnet` (or `mainnet`) |
| `the exchange's price, ..., is more than 1% from the signal's, ...` (in `The ... call ... is not opened: ...`) | The calls are in Lighter's prices. Hyperliquid's price of that market is further from them than 1% (on its testnet's thin market that happens) | Nothing; the other markets are followed |
| `The Gold call 50 is not opened: only $640,000 traded there in 24 hours, under $1,000,000.` (or how much is open, its fee, that it is closed for trading, takes only closing orders or isolated margin, or is not listed) | A market outside the six coins, and your exchange says it is not fit to trade now (see [Limits](limits.md#other-markets-by-type)) | Nothing: the other markets are followed, and the agent looks at the call again as soon as the exchange says otherwise. It opens it then if the call is still open and the price still between the call's take profit and stop loss |
| `The best bid and offer on XAU are ..., more than 0.2% apart, so no position is opened there now.` | The same, read just before the order | Nothing: the agent tries again after 60 seconds |
| `Gold: our signal has it on hold; what you hold of it is kept as it is.` (or `this message gives no price of it`, or `its exchange does not answer`) | We stopped this one market for a while, our side has no price of it, or your exchange does not answer for it | Nothing: its take profit and stop loss stay on the exchange, and the agent follows it again by itself. `fuze flatten` closes everything now |
| `your Hyperliquid account is in Standard mode, where this market has a balance of its own ...` | Markets of a builder exchange are traded in Unified mode only | Switch the account to Unified in Hyperliquid's app, the button at the top right of the order form |
| `Opening and closing Gold (XAU) costs 0.18% of the position's value on Hyperliquid.` | A market you follow by its type costs more than 0.1% to open and close there | Nothing, or leave its type out of `--markets` |
| `Gold (XAU): Hyperliquid refused the order because its price is past the market's price limit. The next try is in 60 s.` | A builder exchange limits how far its price may move, and the market stands at that limit | Nothing: the agent tries again by itself. Your key is fine |
| `Gold (XAU): the last 6 orders to close it did not go through; the next try is at 14:33 UTC.` | The call on this market is over and the order that closes it does not go through: nobody takes it, as in a market that is shut for the weekend, or the exchange refuses it. From the third such order in a row the agent waits longer before each try, up to 15 minutes, because each one takes the take profit and stop loss away for a moment | Look in the log. If the exchange refused the orders, it says why: put that right, for example an API key that may not trade this market. Otherwise nothing: the take profit and stop loss rest on the exchange until the next try. `fuze flatten` tries every 60 seconds |
| `The WTI oil call 51 waits until what is held of Gold and not wanted any more is closed.` | All markets outside the six coins together are held at no more than 1 times your balance, and one whose call is over counts until it is closed | Nothing: the call is opened at the next step once there is room for it |
| `Gold: the price there is far past its stop loss, which could not fill; what you hold of it is closed.` | The market moved or opened again past the worst price its stop loss takes | Nothing: the agent closes it at the market |
| `Gold (XAU): its exchange does not answer; what you hold of it could not be closed yet.` | Everything is being closed, and the exchange does not say what you hold there | Nothing: the agent tries again until it sees it closed. To be sure, close it in the exchange's app |
| `You follow stock; our signal carries no such market now.` | You chose a type and the signal carries no market of it today | Nothing: see [the markets it carries](../signal/README.md#the-markets-it-carries) |
| `Our last message had a mistake on a market outside the six coins, so it was read for the six coins alone: ...` | The price, activity or call of another market in our message was malformed | Nothing: the six coins are followed, and the others again from the next good message |
| `The signal describes COPPER as a market of the type metal, which this agent does not know; it is ignored. A newer agent may trade it.` | A kind of market added after this version of the agent | Nothing; update the agent to follow it |
| `The exchange lists no LIT market here: LIT is not traded.` | That network has no market for the coin the agent can trade (Lighter testnet lists no HYPE, LIT or ZEC market; on Hyperliquid's testnet HYPE takes isolated margin only and ZEC is delisted) | Nothing; the other markets are followed |
| `The signal names DOGE, which this agent does not know; it is ignored. A newer agent may trade it.` | The signal names a market this version of the agent cannot place | Nothing; the agent never opens it. Update the agent to trade it (see [Install](start/install.md)) |
| `a version 4 message: this agent reads version 5 of the signal (/v5/signal)` (or version 1 to 3) | The server address in your settings serves an older version | Use `https://fuze.trade`, the standard server |
| `No fresh signal: holding what we have and opening nothing new.` | No valid message for 60 seconds | Check your internet connection and [fuze.trade](https://fuze.trade). The agent falls back to polling every 2 seconds |
| `The signal says it is offline` | Our side has no fresh reading of our calls, or of the price of a market with a call | Nothing; it holds. Set `stale_flat_min` if you prefer to close after a while |
| `Daily loss stop: ...` | The balance fell by your daily loss stop since the UTC day began | It stays flat until the next UTC day |
| `PAUSE is on` / `FLATTEN is on` | A switch is on, possibly from your AI tool | `fuze resume` / `fuze unflatten` at a terminal, typing `RESUME` / `UNFLATTEN` |

## Modes and keys

| You see | Meaning | Do this |
|---|---|---|
| `... needs you at a terminal; refusing because input is not a terminal` | A risk-raising action, `fuze resume` or `fuze unflatten` was run by a script or AI tool | Type it yourself in a terminal; a raise can also take `--confirm RAISE` |
| `the Lighter SDK is not installed` (or `the Hyperliquid SDK ...`) | Installed without that exchange's extra | Run the command the message names: the same install with `[mcp,lighter]` or `[mcp,hyperliquid]` (see [The extras](start/install.md#the-extras)) |
| `that is not a Lighter API private key: those are 64 hexadecimal characters, or 80 for an older key ...` | What you pasted has the wrong length or is not hexadecimal; nothing was saved | Paste the API private key, never a wallet key |
| `This is one of Lighter's older API keys (80 hexadecimal characters) ...` | Lighter retires these keys on 15 January 2027 | Before then, register a new key and enter it: [Replacing an older key](../lighter-setup.md#replacing-an-older-key) |
| `the stored ... API key is not a Lighter API private key` or `the Lighter SDK could not use the stored ... API key` | A key stored earlier has the wrong shape | Enter it again with `fuze keys testnet` (or `mainnet`) |
| `Lighter does not accept this API key for account ... at key index ...` | The account index, key index or key do not match on Lighter | Check all three with `fuze keys testnet`; see [Lighter account and API key](../lighter-setup.md) |
| `that is not an API wallet's private key: those are 64 hexadecimal characters ...` | Hyperliquid: what you pasted has the wrong length or is not hexadecimal; nothing was saved | Paste the API wallet's private key |
| `that is the private key of the account itself ...` | Hyperliquid: you pasted your wallet's key; nothing was saved | Make an API wallet and paste its key: [An API wallet](../hyperliquid-setup.md#3-an-api-wallet). Treat a wallet key pasted anywhere else as leaked |
| `... is an API wallet's address. Enter the address of the account it trades for: ...` | Hyperliquid: the address must be the account's | Enter the address the message gives, if it is your account |
| `Hyperliquid has no account ... on testnet yet` (or mainnet) | No money was ever put on that address there | See [An account with money on it](../hyperliquid-setup.md#2-an-account-with-money-on-it) |
| `this key is not an API wallet that ... approved on Hyperliquid ...` / `Your API wallet is no longer approved there ...` | Wrong key, account or network, or the API wallet was removed or its days are over | Make a new API wallet on Hyperliquid's API page and run `fuze keys testnet` (or `mainnet`) |
| `Your Hyperliquid ... API wallet ends in ... days` (in the agent's log) | It lasts at most 180 days; after that the agent cannot trade, nor close what it holds | Make a new one and enter it with `fuze keys` before then |
| `your Hyperliquid account is in portfolio margin ...` | FUZE does not trade such an account: it can borrow | Switch it to Unified or Standard in Hyperliquid's app |
| `You trade in ...: leave it first with fuze mode simulation ... then change the exchange.` | The exchange changes only in simulation | `fuze mode simulation`, then `fuze exchange` |
| `Positions are open in testnet ... A mode change never strands a position.` | Something is still open in the mode you are leaving | Type `CLOSE` to close it there and then with market orders, or close it yourself (`fuze flatten`, let the agent close everything, stop it) and switch again |
| `That account already holds positions or orders that FUZE did not open.` | The exchange account is not empty | Give FUZE an account of its own |
| `the testnet rehearsal has not been done on this machine` | Mainnet is locked | Run `fuze rehearse` on testnet |
| `Real money is locked: FUZE ...` | An agent before 0.29.0 waits for a figure in our public record. Since 0.29.0 real money is your own choice | Update the agent, then run `fuze rehearse` again |
| `the rehearsal was done with FUZE ..., this is ...` | You updated FUZE; every version asks for a new rehearsal | Run `fuze rehearse` again |
| `... stays locked: could not reach Lighter testnet to confirm the rehearsal` (or Hyperliquid) | `fuze mode mainnet` could not ask testnet | Try again later; nothing was changed |
| `... stays locked: Lighter testnet does not confirm ...` (or Hyperliquid) / `... another account or API key ...` / `... no transaction ...` | The rehearsal record does not match what testnet shows (an older record, another account, or an edited file) | Run `fuze rehearse` again |
| `The agent is running on this FUZE folder. Stop it first` | Mode changes, rehearsals and key changes need the agent stopped | Stop it with Ctrl+C |

## Going back to an older version

Before you go back to a version before 0.29.0, run `fuze limits --markets all` with this one and wait until `fuze status`
shows nothing held outside the six coins. Such a version does not start with a type in its settings, and does not see a
position on one of the other markets.

## Still stuck

Look at the agent's terminal output and `~/.fuze/trades.jsonl`. On an exchange, compare with your account on its explorer
(`fuze status` prints the link). If something looks wrong with money at stake, run `fuze flatten` first and investigate
after.
