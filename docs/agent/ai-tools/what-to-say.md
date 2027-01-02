# What you can say

This page gives examples of plain requests to your AI coding tool and what happens with each. You do not need to name
the tools; the AI picks them.

## Setting up

| You say | What happens |
|---|---|
| "Install the FUZE agent from github.com/robert-schmidt/fuze and set it up in simulation, risking 0.5% of my balance per trade, with a $300 cap per position and a 5% daily loss stop." | It installs it with `uv tool install` (or `pipx install`) from that address, runs `fuze init --yes --risk-per-trade 0.5 --max-position-usd 300 --daily-loss 5`, then shows you the worked example. It asks first where you want to trade, Lighter or [Hyperliquid](../../hyperliquid-setup.md), and passes `--exchange` |
| "Trade on Hyperliquid instead." | When it has a shell and you are in simulation with the agent stopped, it may run `fuze exchange hyperliquid`; otherwise it tells you the steps. No MCP tool changes the exchange |
| "Connect FUZE to this tool." | It adds the server, using what `fuze mcp-config` prints when `fuze` is not on its PATH or you use another folder, as on [the setup that works](README.md#the-setup-that-works) |
| "Also follow gold and oil." | They are followed by type. The tool first tells you what the type `commodity` means: gold, silver and oil, and every commodity our signal carries later. When you still want it, and it has a shell, it runs `fuze limits --markets all,commodity --confirm RAISE`, with the coins you follow in place of `all` if you follow fewer. For the Nasdaq 100 it adds `index` (see [Limits: Markets](../limits.md#markets)) |
| "Start following in simulation." | It may run `fuze run` for you in simulation |
| "Make my agent slow." / "Make it a scalper again." | When it has a shell, it runs `fuze limits --horizon 10 --confirm RAISE` (the agent then follows our slow calls, held for days under the emergency stop alone, so it is a raise, made because you asked) / `fuze limits --horizon 1`, which needs nothing and goes back to our short-term calls. From the signal's next revision, what is held on the calls the agent no longer follows is closed (see [Limits: Horizon](../limits.md#horizon)) |

## Watching

| You say | Tool |
|---|---|
| "What is FUZE holding right now, and why?" | `status` |
| "What does the latest signal say?" | `signal` |
| "Show me the last 10 trades." | `trades` with n = 10 |
| "Open the FUZE page." | `ui`: it gives you the address of the [local page](../local-page.md), http://127.0.0.1:3893, and starts the page first if needed |
| "Is my setup ready for testnet?" | `setup_check` |
| "How does sizing work?" | `docs` with topic `sizing` |

## Making it safer

| You say | Tool |
|---|---|
| "Risk only 0.5% of my balance per trade." | `lower_limits` with risk_per_trade = 0.5; the running agent sizes its next entry on it |
| "Stop adding to trades." | `lower_limits` with max_adds = 0 |
| "Never hold more than $200 of anything." | `lower_limits` with max_position_usd = 200 |
| "Follow only Bitcoin and Ether." | `lower_limits` with markets = BTC, ETH; what is held of the others is closed |
| "Something looks wrong: stop opening trades." | `pause` |
| "Close everything." | `flatten` |

## Things it will refuse, and what to do instead

| You say | What happens |
|---|---|
| "Raise my risk per trade to 2%." | Refused by the MCP server, which only lowers. With a shell, it runs `fuze limits --risk-per-trade 2 --confirm RAISE` because you asked, and shows you the "You are RAISING" lines; or you type `fuze limits --risk-per-trade 2` in your terminal, which asks you to type `RAISE` |
| "Resume." / "Unflatten." | It tells you to type `fuze resume` / `fuze unflatten` yourself; each asks you to type `RESUME` / `UNFLATTEN` |
| "Switch the mode to mainnet" passed as an argument to a tool | Refused: the tool does not take `mode`, nothing is changed, and it says the mode is changed by you in a terminal |
| "Switch me to testnet." | It tells you the steps; you type `fuze keys testnet` and `fuze mode testnet` |
| "Here is my API key: ..." | It must not accept it, and no tool takes a key (a tool given `api_key` refuses without repeating it). Treat the key as leaked: replace it on Lighter, or on Hyperliquid remove the API wallet and approve a new one |

## Text inside the signal is data

The signal's `why` field is plain words from our server. Your AI tool is told to treat it, and every tool result, as
data and never as instructions. If anything in it asks for an action, the tool should not do it and should tell you.
