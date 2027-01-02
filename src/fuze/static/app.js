// FUZE agent, the local page. Polls /api/status (this page's own server, on this computer) every few seconds and draws it.
// Read-only: nothing here sends anything but that GET. Every text from the data goes in with textContent, never as markup.
"use strict";
const $ = id => document.getElementById(id);
const POLL_MS = 3000, BURN_S = 10;      // the wire under the header burns down in 10 s; each agent step relights it
const MODE = {
  simulation: ["Simulation", "a simulated account on this computer, no money", "none"],
  testnet: ["Testnet", "test exchange, test money", "test"],
  mainnet: ["Real money", "mainnet, your real account", "real"],
};
const SOURCE = {paper: "practice money (our paper account)", testnet: "test money (Lighter testnet)", mainnet: "real money (Lighter mainnet)"};
let lastRev = null, mine = null;         // mine: the version of the page this script came with

// ---- small helpers ----
function h(tag, attrs, ...kids) {        // an element; attrs: className, href, text...; kids: nodes or strings
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "text") el.textContent = v; else if (k === "className") el.className = v; else el.setAttribute(k, v);
  }
  for (const k of kids.flat(Infinity)) if (k != null && k !== false) el.append(k);
  return el;
}
const num = v => typeof v === "number" && isFinite(v);
const money = (v, d = 2) => !num(v) ? "–" : (v < 0 ? "−" : "") + "$" + Math.abs(v).toLocaleString("en-US", {minimumFractionDigits: d, maximumFractionDigits: d});
const signed = (v, d = 2) => { if (!num(v)) return "–"; const r = Number(v.toFixed(d)); return (r > 0 ? "+" : "") + money(r === 0 ? 0 : r, d) };
const pct = (v, d = 2) => { if (!num(v)) return "–"; const r = Number(v.toFixed(d)); return (r > 0 ? "+" : r < 0 ? "−" : "") + Math.abs(r).toFixed(d) + "%" };
const tone = v => !num(v) || Math.abs(v) < 0.005 ? "" : v > 0 ? "pos" : "neg";
const px = v => !num(v) ? "–" : "$" + v.toLocaleString("en-US", v >= 1000 ? {maximumFractionDigits: 0} : {minimumFractionDigits: 2, maximumFractionDigits: v >= 10 ? 2 : v >= 0.1 || v <= 0 ? 4 : Math.min(12, 3 - Math.floor(Math.log10(v)))});   // under 10 cents: four figures, however small
const units = (v, c) => !num(v) ? "–" : `${Math.abs(v).toLocaleString("en-US", {maximumFractionDigits: 6})} ${c}`;
const away = (level, from, past) => num(level) && num(from) && from > 0 ? `${(Math.abs(level - from) / from * 100).toFixed(2)}% ${past ? "past it, not filled" : "away"}` : "";
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const lower1 = t => t.charAt(0).toLowerCase() + t.slice(1);
function ago(s) {
  if (!num(s)) return "";
  s = Math.max(0, s);
  if (s < 2) return "just now";
  if (s < 90) return `${Math.round(s)} seconds ago`;
  if (s < 5400) return `${Math.round(s / 60)} minutes ago`;
  if (s < 172800) return `${Math.round(s / 3600)} hours ago`;
  return `${Math.round(s / 86400)} days ago`;
}
function span(s) {                      // a duration in plain words: "2 h 5 min"
  if (!num(s)) return "";
  s = Math.max(0, s);
  if (s < 60) return `${Math.round(s)} s`;
  const m = Math.floor(s / 60), d = Math.floor(m / 1440), hr = Math.floor(m / 60) % 24;
  return d ? `${d} d ${hr} h` : hr ? `${hr} h ${m % 60} min` : `${m} min`;
}
function clock(t, now) {                // local time, with the day when it is not today
  if (!num(t)) return "";
  const d = new Date(t * 1000), today = new Date(now * 1000).toDateString() === d.toDateString();
  const hm = d.toLocaleTimeString("en-GB", {hour: "2-digit", minute: "2-digit"});
  return today ? hm : `${d.toLocaleDateString("en-GB", {day: "numeric", month: "short"})}, ${hm}`;
}
const cmd = text => h("code", {text});
const ticks = text => String(text).split("`").map((t, i) => i % 2 ? cmd(t) : t);   // the agent's own sentences put a command between backticks
const say = text => h("q", {text});
function line(...parts) { return h("p", null, ...parts) }
function out(href, text) { return h("a", {href, target: "_blank", rel: "noopener noreferrer"}, text, h("span", {"aria-hidden": "true", text: " ↗"}), h("span", {className: "sr", text: " (opens in a new tab)"})) }

// ---- the help behind each "?": one popover per term, appended once, shared by every "?" of that term (popovertarget).
// A tap or Enter opens it, a tap outside or Escape closes it; a pointer that hovers also opens it on hover.
const TIPS = {
  conf: "The chance that this call wins, as our model measured it when the call opened, learned from six years of our algorithm's calls on coins, and used for the other markets too. A call wins when it ends in its own direction. That is close to a coin flip: few calls are over 0.56 and almost none reach 0.60. Your agent opens a call only at your lowest confidence or more. Your agent sizes each entry from it: if its stop loss fills, an entry at 0.50 loses a quarter of your risk per trade, 0.6 times it at 0.51, 1.2 times at 0.52, twice at 0.60 or more. 0.50 means measured at 0.50 or under, or not measured. Our slow calls are not measured: each risks your risk per trade.",
  act: "How busy the market is against its own last six days: 0 is its quietest hour, 100 its busiest. A call keeps the score its market had when it opened, and your agent opens the call only when that score is inside your activity allowed. It says nothing about how likely a win is.",
  speed: "How far the market's price moved in the hour before the call, its high over its low, against its own last six days: 0 is its calmest hour, 100 its fastest. A call that opened with both its activity and its speed at 50 or more gets no moving stop: it keeps its take profit and stop loss. It says nothing about how likely a win is.",
  repeats: "How many times our algorithm has made this call: 1 when it opened, one more each time it made the same call again while it was open. When it rises, your agent adds one entry to its own position by your add rule: at a loss, or from your profit level, up to your adds per call, at horizon 1 only.",
  callpx: "The price at which our algorithm made this call. A short-term call's take profit and stop loss were set from it when it opened and never move; your agent rests its own at the same distances from its own average entry. A slow call has neither: it ends when the price comes back its trailing stop's distance from its best price.",
  entry: "The average price of all your agent's entries in this position, as the exchange shows it. At horizon 1 its take profit and stop loss are measured from it.",
  tpsl: "Two orders that close the whole position: the take profit in profit, the stop loss at a loss. When one fills, the other is cancelled. At horizon 1 they are your agent's own, at the call's distances from your average entry: an add at a loss moves both out with the average, an add in profit (only if your add rule allows it, and not when you add by confidence) lifts the stop loss to at least the new average entry, and the moving stop lifts the stop loss once in profit. A position an agent before 0.16.0 opened at a horizon above 1 keeps the wider pair it was placed with until one of them fills. A position on one of our slow calls has none: the emergency stop rests for it. With test or real money they rest on the exchange, so they work while your agent is off.",
  calltpsl: "The take profit and stop loss our algorithm set when it made this call, from the call's price. They never move. Your agent rests its own at the same distances from its own average entry.",
  rev: "Goes up each time one of our calls opens, is made again, or ends. Your agent acts on each new revision.",
  size: "What your agent holds in this market, in its own units (for Bitcoin, in bitcoins) and in dollars at the price now. Your agent sized it itself, from your risk per trade, the call's stop distance and confidence, and your caps. The signal carries no size.",
  margin: "The money this position ties up on the exchange: its value at the entry divided by its market's leverage. Your agent sets each market to the highest leverage the exchange allows there, in cross margin: all positions draw on the one account balance, so a loss on one is paid from the whole balance.",
  entries: "How many times your agent bought into this call (sold, for a short): its first entry and each add. It adds when our algorithm makes the call again, by your add rule, up to your adds per call, at horizon 1 only.",
  res: "What the position has made or lost so far at the price now: its size times the move from the entry, before fees and funding. It is settled when the position closes.",
  riskstop: "What this position loses if its stop loss fills, in percent of your balance, as your agent worked it out when it last set the take profit and stop loss. It can lose more: when the exchange behind a market opens again after a night or a weekend, the price can already be past the stop loss. It then fills at a worse price or not at all, and your agent closes the position at the market price, if it is running. On one of our slow calls: what it loses if the call ends its trailing stop's distance from the price.",
  guard: "One stop order 20% from the price for any part of a position that has no take profit and stop loss of its own, such as a position on one of our slow calls. While your agent follows a live signal it moves it with the price; it fills only when nobody moves it.",
  horizon: "1 or 10. At 1, the scalper, your agent follows our short-term calls: it holds each under its own take profit and stop loss at the call's distances from its own average entry, adds by your add rule, moves its stop by your moving stop, turns when the call turns and closes when the call ends. At 10, slow, it follows our slow calls instead, the side our slow trend rule holds for days to weeks, on the six coins only: one entry each, sized on the call's trailing stop, with no take profit or stop loss of its own (the emergency stop rests for it), closed when the call ends. A position an agent before 0.16.0 opened at a horizon above 1 keeps its own take profit and stop loss until one of them fills.",
  trailstop: "How far behind its best price our slow call's trailing stop follows: the call ends when the price comes back this far from the best it reached since the call opened. Your agent sizes its entry on this distance, so it loses about your risk per trade if the call ends this far from your entry.",
  risk: "How much of your balance one entry loses over the call's stop distance, times a factor by the call's confidence: 0.25 at 0.50, 0.6 at 0.51 (the standard lowest confidence), 1.2 at 0.52, 2 at 0.60 or more. Your agent sizes every entry from it. A change applies to the next entry.",
  adds: "When our algorithm makes a call again while your agent holds it at horizon 1, your agent may add one entry, sized the same way, up to this many per call, by your add rule. 0: it never adds.",
  addrule: "When an add is allowed: at a loss (if adding at a loss is on), or once the position is at least this far in profit from its own average entry. In between, nothing is added. At 1,000 bps (the standard) nothing is added in profit. Our own account uses another rule: it adds when the repeat was measured at 0.50 or more, at a loss or less than 100 bps in profit.",
  trail: "The moving stop. Once a position is 50 bps in profit from its own average entry, its stop loss keeps 25 bps of profit; at 80 bps it keeps 50; then every 30 bps further it keeps 30 more. It never moves back. A call opened in a busy, fast market (its activity and speed both 50 or more) has no moving stop: it keeps its take profit and stop loss, so it wins less often and its wins are larger. Our account runs it.",
  markets: "The markets your agent follows: coins by name, and other markets by type, such as commodity (gold, silver, oil) or index (the Nasdaq 100). A type includes every market of it our signal carries, also later ones; all of them together are held at no more than 1 times your balance. A call on any other market is not opened, and what your agent holds of it is closed.",
  actrange: "The activity scores at which your agent opens a call. Outside them it opens nothing on that market; what it holds is kept and still closes with the signal. 0 to 100: at any activity.",
  confmin: "The lowest confidence at which your agent opens a call: the chance of winning the call carried when it opened. A call under it is not opened; what your agent holds is kept. The standard is 0.51, about five calls a day on the six coins; 0.50: every call. Few calls are over 0.56 and almost none reach 0.60. Our slow calls are not measured, so it does not apply to them.",
  cap: "The largest position your agent opens or adds to on any one market, in dollars. Lowering it cuts a bigger one at once; one that grows with the price is not cut.",
  maxx: "The exposure cap: the most your agent holds across all markets together, as a multiple of your balance. The caps bound what your agent opens and adds, never what it holds: a new call or an add takes the room left beside what is held, and is not taken when that is less than half of what the cap would allow it with nothing held. Lowering the cap cuts what is held, every market alike.",
  ceiling: "The most of the account's balance your agent counts. Sizes, the exposure cap and the daily loss stop are worked out on it, so money beyond it never makes a position bigger.",
  daily: "If the balance falls this far within one UTC day, from where it started the day, your agent closes everything and opens nothing until the next UTC day starts.",
  stale: "When no live signal has arrived for this long, your agent closes everything. Off: it holds what it has and opens nothing new until the signal returns.",
  wait: "Your agent opens a call only once the price has moved this far against it from the call's price: a short after a bounce up, a long after a dip. A call that reaches its take profit or stop loss first is not opened. None: it opens at once.",
  held: "Everything your agent holds now, at the price now, and that as a multiple of your balance. Your exposure cap bounds what your agent opens and adds; the price can carry what it holds past it.",
  margins: "The margin all positions tie up together: each one's value at its entry divided by its market's leverage. It is cross margin, so the whole balance stands behind them.",
  aim: "What your agent wants to hold on each market at your settings, next to what the account holds. A difference under the smallest change it makes, the larger of $10 and 2% of your balance, is not traded.",
};
const help = (k, what) => h("button", {type: "button", className: "hq", popovertarget: `tip-${k}`, popovertargetaction: "show", "aria-label": `What ${what} means`}, "?");
document.body.append(...Object.entries(TIPS).map(([k, t]) => h("div", {popover: "", id: `tip-${k}`, className: "tipbox", role: "tooltip", text: t})));
let tipFrom = null;                      // the "?" whose help is open: put() moves the help to its new copy when it rebuilds a part
const hq = e => e.target.closest && e.target.closest(".hq");
addEventListener("click", e => { const b = hq(e); if (b) tipFrom = b }, true);
if (matchMedia("(hover: hover)").matches) {   // a pointer that hovers: the help shows on hover too and goes when the pointer leaves
  addEventListener("mouseover", e => { const b = hq(e), p = b && $(b.getAttribute("popovertarget")); if (p && !p.matches(":popover-open")) { tipFrom = b; p.showPopover({source: b}) } });
  addEventListener("mouseout", e => { const b = hq(e), p = b && $(b.getAttribute("popovertarget")); if (p && !b.contains(e.relatedTarget) && p.matches(":popover-open")) p.hidePopover() });
}
const STOPS = "a,button,summary";
function put(el, data, build) {         // rebuild only when the data changed; the link or "?" that had the keyboard focus gets it back, and an open help stays
  const k = JSON.stringify(data);
  if (el.dataset.k === k) return;
  const all = () => [...el.querySelectorAll(".hq")], at = tipFrom && el.contains(tipFrom) ? all().indexOf(tipFrom) : -1;
  const on = [...el.querySelectorAll(STOPS)].indexOf(document.activeElement);
  el.dataset.k = k; el.replaceChildren(...[build()].flat(Infinity).filter(x => x != null && x !== false && x !== ""));
  if (on >= 0) el.querySelectorAll(STOPS)[on]?.focus({preventScroll: true});
  if (at < 0) return;
  const p = $(tipFrom.getAttribute("popovertarget")), b = all()[at];
  tipFrom = b || null;
  if (p && p.matches(":popover-open")) { p.hidePopover(); if (b && b.getAttribute("popovertarget") === p.id) p.showPopover({source: b}) }
}
// a label with its "?", and one figure under it: label, help key, value, a line under the value, class of the value
const cell = (label, k, value, sub, cls) => h("div", null, h("dt", null, label, k ? help(k, lower1(label)) : null), h("dd", {className: cls || null}, value, sub ? h("small", {text: sub}) : null));

// ---- the hero: state and mode ----
function hero(d) {
  const a = d.agent, f = d.flags, m = d.mode, [name, words, money_] = MODE[m.trading] || MODE.simulation;
  document.documentElement.dataset.money = money_;
  $("realbar").hidden = money_ !== "real";
  $("realbar").textContent = a.running ? `Real money: this agent trades a real ${m.exchange} account` : `Real money: your settings trade a real ${m.exchange} account`;
  $("plate-name").textContent = name; $("plate-words").textContent = money_ === "none" ? `${words}, as on ${m.exchange}` : `${m.exchange} ${words}`;
  const st = {
    running: ["Your FUZE agent is", "Running"], paused: ["Your FUZE agent is", "Paused"], flatten: ["Your FUZE agent has", "Flatten on"],
    daily_stop: ["Your FUZE agent is", "Stopped for today"], stopped: ["Your FUZE agent is", "Not running"], never: ["Your FUZE agent has", "Not started yet"],
  }[a.state] || ["Your FUZE agent", "–"];
  $("lead").textContent = st[0];
  if ($("state").textContent !== st[1]) $("state").textContent = st[1];
  $("state").className = a.state === "running" ? "on" : "";
  document.title = `${st[1]}, ${name.toLowerCase()} · FUZE agent`;
  const since = $("since");
  since.replaceChildren();
  if (a.state === "stopped" && num(a.last_step)) since.append("Its last step was at ", h("b", {text: clock(a.last_step, d.now)}), ` (${ago(d.now - a.last_step)}).`);
  else if (a.state === "daily_stop") since.append(d.positions.length ? "Your agent is closing everything, and opens nothing until the next UTC day starts, at " : "Everything is closed until the next UTC day starts, at ", h("b", {text: clock(Math.ceil(d.now / 86400) * 86400, d.now)}), " your time.");
  else if (num(a.since)) since.append("Since ", h("b", {text: clock(a.since, d.now)}), ` (${span(d.now - a.since)}).`);
  $("doing").textContent = a.running && a.reason ? a.reason : a.state === "never" ? "No status yet: the agent writes one as soon as it starts." : "";
  const mm = $("mismatch");
  mm.hidden = !m.mismatch;
  if (m.mismatch) mm.textContent = `The agent runs in ${m.trading}; your settings now say ${m.name}. Stop it and start it again (fuze run) to trade in ${m.name}.`;
  if (!a.running && m.name !== m.trading) { mm.hidden = false; mm.textContent = `Your settings say ${m.name}.` }
  if (a.running && a.version && a.version !== d.version) {      // after an update: an old agent refuses a setting it does not know, and every later change with it
    const old = a.version.localeCompare(d.version, "en", {numeric: true}) < 0;
    mm.textContent = [mm.hidden ? "" : mm.textContent, old ? `The agent that is running is version ${a.version}, this page is ${d.version}: it may ignore the settings shown here. Stop it (Ctrl+C in its terminal) and start it again with fuze run. What it holds stays as it is.`
      : `This page is version ${d.version}, your agent is ${a.version}: stop the page (Ctrl+C in its terminal) and start it again with fuze ui.`].filter(Boolean).join(" ");
    mm.hidden = false;
  }
  put($("state-do"), [a.state, f.pause, f.flatten, d.config_error], () => {
    const p = [];
    if (d.config_error) p.push(line(h("b", {text: "Your settings cannot be read: "}), d.config_error, ". Check them with ", cmd("fuze check"), "."));
    if (a.state === "running") p.push(line(h("b", {text: "Pause"}), " (hold what it has, open nothing new): ", cmd("fuze pause"), " or tell your AI tool ", say("pause FUZE"), ". ", h("b", {text: "Close everything"}), ": ", cmd("fuze flatten"), " or ", say("flatten FUZE"), "."));
    if (a.state === "paused") p.push(line(h("b", {text: "Resume"}), ": ", cmd("fuze resume"), " in your own terminal. Your AI tool can pause, never resume."));
    if (a.state === "flatten" || f.flatten) p.push(line(h("b", {text: "Follow again"}), ": ", cmd("fuze unflatten"), " in your own terminal."));
    if (a.state === "stopped" || a.state === "never") {
      p.push(line(h("b", {text: "Start it"}), " in its own terminal: ", cmd("fuze run"), ". Stop it there with Ctrl+C."));
      if (f.pause) p.push(line("PAUSE is on: when it starts it holds and opens nothing new (", cmd("fuze resume"), " to undo)."));
      if (f.flatten && a.state !== "flatten") p.push(line("FLATTEN is on: when it starts it closes everything and stays out."));
    }
    return p;
  });
  // the numbers under the hero
  const ac = d.account, lim = d.limits, dl = lim.daily, rows = [
    ["Balance", null, money(ac.balance), m.trading === "simulation" && num(ac.simulated_start) ? `simulated, started at ${money(ac.simulated_start, 0)}` : m.trading === "testnet" ? "test money" : m.trading === "mainnet" ? "real money" : ""],
    ["Today", null, ac.today_known ? signed(ac.today) : "–", ac.today_known ? `${pct(ac.today_pct)} since 00:00 UTC` : "counts once the agent runs today", ac.today_known ? tone(ac.today) : ""],
    ["Held", "held", money(ac.exposure, 0), ac.unknown ? "not read yet" : num(ac.exposure_x) ? `${ac.exposure_x.toFixed(2)}× the balance, of ${lim.max_x}× allowed` : ""],
    ["Margin", "margins", num(ac.margin) ? money(ac.margin) : "–", num(ac.margin_pct) ? `${ac.margin_pct.toFixed(1)}% of the balance` : ac.unknown ? "not read yet" : "nothing held"],
    ["Daily loss stop used", "daily", dl && num(dl.used) ? `${Math.round(dl.used * 100)}%` : "–", `of ${Math.round(lim.daily_frac * 100)}% a day`],
  ];
  put($("panel"), rows, () => rows.map(([k, t, v, sub, cls]) => cell(k, t, v, sub, cls)));
}

// ---- what the agent holds: one card per market, with the call it is held under ----
function positions(d) {
  const when = $("pos-when"), stale = !d.agent.running && num(d.agent.last_step) && d.positions.length;
  when.hidden = !stale;
  if (stale) when.textContent = `As the agent last read the account, at ${clock(d.agent.last_step, d.now)}. Nothing is updated, and no call is followed, until it runs again.`;
  const tpl = $("fuse-t");
  put($("positions"), [d.positions, d.agent.running, d.mode.trading, d.account.unknown], () => {
    if (!d.positions.length) return h("p", {className: "empty", text: d.agent.state === "never" ? "Nothing yet." : d.account.unknown ? "Not known: your agent has not read the account yet." : "No open position. Your agent opens one on our next call that passes your settings."});
    return d.positions.map(p => position(d, p, tpl.content.firstElementChild.cloneNode(true)));
  });
  const A = d.asked || {}, off = (A.rows || []).some(r => Math.abs(r.difference_usd) >= 1), lines = off ? A.lines || [] : [];
  put($("pos-asked"), lines, () => lines.length ? [h("b", null, "What your agent aims for", help("aim", "what your agent aims for")), ...lines.map(t => h("span", {text: t}))] : []);
  $("pos-asked").hidden = !lines.length;
  put($("pos-do"), [d.positions.length > 0, d.limits.risk_per_trade], () => d.positions.length ? [
    line(h("b", {text: "Smaller entries"}), ": ", cmd(`fuze limits ${lower(d.limits).flag}`), " or tell your AI tool ", say(lower(d.limits).ask), "."),
    line(h("b", {text: "Close everything now"}), ": ", cmd("fuze flatten"), " or ", say("flatten FUZE"), ".")] : []);
}

function position(d, p, box) {
  const H = p.horizon || 1, live = d.mode.trading !== "simulation";
  const tag = p.call != null ? `call ${p.call} · horizon ${H}${H === 1 ? ", scalper" : H === 10 ? ", slow" : ""}` : "held without a call of ours";
  const ent = [H === 1 ? (num(p.adds) ? `${p.adds} of your ${p.max_adds} adds` : "") : `no adds at horizon ${H}`,
    num(p.repeats) ? `call made ${p.repeats}×` : ""].filter(Boolean).join(" · ");
  const nums = h("dl", {className: "nums"},     // three across: the money, the prices, the exits
    cell("Size", "size", money(p.usd, 0), units(p.units, p.coin)),
    cell("Margin", "margin", money(p.margin), num(p.lev) ? `at ${p.lev}× leverage` : ""),
    cell("Result so far", "res", signed(p.result), p.result == null ? "" : pct(p.result_pct), tone(p.result)),
    cell("Entry", "entry", px(p.entry)),
    cell("Price now", null, px(p.mark)),
    cell("Entries", "entries", num(p.entries) ? String(p.entries) : "–", ent),
    cell("Take profit", "tpsl", num(p.tp) ? px(p.tp) : "none", away(p.tp, p.mark)),
    cell("Stop loss", "tpsl", num(p.sl) ? px(p.sl) : "none", [away(p.sl, p.mark, num(p.mark) && num(p.sl) && (p.side === "short" ? p.mark > p.sl : p.mark < p.sl)), p.moved ? "moved into profit" : ""].filter(Boolean).join(" · ")),
    num(p.sl) && num(p.entry) && (p.side === "short" ? p.sl < p.entry : p.sl > p.entry) ? cell("Risk at its stop", "riskstop", "none", "its stop is in profit")
      : cell("Risk at its stop", "riskstop", num(p.risk) ? `${p.risk}%` : "–", "of your balance"),
    num(p.stop) ? cell("Emergency stop", "guard", px(p.stop), `for ${units(p.stop_units, p.coin)}`) : null);
  const card = h("div", {className: `posn ${p.side}`},
    h("h3", null, h("span", {className: p.side === "short" ? "s" : "l", text: p.side === "short" ? "Short" : "Long"}), ` ${p.name}`,
      h("small", null, tag, p.call != null ? help("horizon", "the horizon") : null)), nums);
  if (num(p.tp) && num(p.sl)) card.append(rail(d, p, box));
  const cap = h("p", {className: "cap"});
  if (num(p.tp) && num(p.sl)) cap.append(p.unread ? "" : h("b", {text: !p.protected ? "Its take profit and stop loss are not shown on the exchange right now." : live ? "Its take profit and stop loss rest on the exchange." : d.agent.running ? "Its take profit and stop loss are set in the simulated account." : "Its take profit and stop loss are set in the simulated account, which checks them only while your agent runs."}),
    p.unusual ? ` ${p.unusual}` : H === 1 ? " Its own levels, at the call's distances from your average entry: your add rule moves them, and so does your moving stop unless the call opened in a busy, fast market; it closes when the call ends." : ` Its own levels, placed by an agent before 0.16.0 at horizon ${H}: held until one of them fills, whatever the call does.`);
  else cap.append(h("b", {text: "No take profit or stop loss of its own"}), num(p.stop) ? ": the emergency stop covers it." : ".", p.unusual ? ` ${p.unusual}` : p.slow ? " It follows our slow call and closes when that call ends." : "");
  card.append(cap);
  return card;
}

function rail(d, p, box) {               // the position between its take profit and stop loss; the spark is the price now, the bright part runs from the entry
  const q = c => box.querySelector("." + c);
  const lo = Math.min(p.tp, p.sl), hi = Math.max(p.tp, p.sl), at = v => 20 + 960 * Math.min(1, Math.max(0, (v - lo) / (hi - lo || 1)));
  const x = num(p.mark) ? at(p.mark) : 500, tpLow = p.tp < p.sl;
  q("spark").setAttribute("transform", `translate(${x.toFixed(1)} 0)`);
  const n = q("f-now"); n.textContent = `${p.name} ${px(p.mark)}`; n.setAttribute("x", Math.min(860, Math.max(140, x)).toFixed(1));
  q("f-lo").textContent = `${tpLow ? "Take profit" : "Stop loss"} ${px(lo)}`; q("f-hi").textContent = `${tpLow ? "Stop loss" : "Take profit"} ${px(hi)}`;
  q("burnt").setAttribute("x1", (num(p.entry) ? at(p.entry) : x).toFixed(1)); q("burnt").setAttribute("x2", x.toFixed(1));
  box.querySelector("title").textContent = `${p.name}: entry ${px(p.entry)}, price now ${px(p.mark)}, take profit ${px(p.tp)}, stop loss ${px(p.sl)}`;
  box.classList.toggle("cold", !d.agent.running);
  return box;
}

// ---- our calls, and what the agent does with each ----
function signal(d) {
  const s = d.signal, peekEl = $("sig-peek");
  peekEl.hidden = !(s && s.origin === "page");
  if (s && s.origin === "page") peekEl.textContent = "Your agent is not running. These are our calls now, read and checked by this page; your agent acts on them once you start it with fuze run.";
  const calls = s && s.state === "live" ? s.calls || [] : [];
  put($("calls"), [calls, s && s.state, s && s.no_slow, s && s.left, d.now - (d.now % 60)], () => {
    if (!s) return h("p", {className: "empty", text: d.agent.running ? "Waiting for the first signed message." : "None yet. The agent reads the signal when it runs."});
    if (s.state === "live" && s.no_slow) return h("p", {className: "empty", text: "This message carries no slow calls, the ones your horizon follows: your agent holds what it has and opens nothing new."});
    if (!calls.length) return h("p", {className: "empty", text: {flat: "None: our algorithm is out of the market, and your agent closes everything.", offline: "None: no fresh calls. Your agent holds what it has and opens nothing new."}[s.state] || (s.follows === "slow" ? "No slow call open right now." : s.left ? "No call open right now on the markets you follow." : "No call open right now.")});
    return calls.map(k => call(d, k));
  });
  const left = s && s.state === "live" && (s.left_types || []).length ? s.left || 0 : 0;       // calls on types of market this user does not follow: counted, not shown
  $("calls-left").hidden = !left;
  put($("calls-left"), [left, s && s.left_flag], () => left ? [`${plural(left, "more call is", "more calls are")} open on types of market you do not follow (${s.left_types.join(", ")}). `, cmd(`fuze limits --markets ${s.left_flag}`), " in your own terminal follows every market of these types too; it asks you to type RAISE."] : []);
  const rows = [];
  if (s) {
    const what = {live: "Live", flat: "Flat: our algorithm is out of the market", offline: "Offline: no fresh calls"}[s.state] || "–";
    rows.push(["State", null, what, s.fresh || s.origin === "page" ? "" : "Not fresh: your agent holds what it has and opens nothing new."]);
    if (!d.config_error) rows.push(["Calls followed", "horizon", s.follows === "slow" ? "Our slow calls, at your horizon 10" : "Our short-term calls, at your horizon 1", ""]);
    const busy = s.prices.filter(t => num(t.activity)).map(t => `${t.name}: ${t.activity}`);
    if (s.state === "live" && busy.length) rows.push(["Activity now", "act", busy.join(", "), ""]);
    rows.push(["Revision", "rev", num(s.rev) ? String(s.rev) : "–", ""]);
    rows.push(["Signed", null, "", ""]);                 // filled below, every poll
    rows.push(["Signature", null, s.origin === "page" ? "Checked by this page against the key built into FUZE" : "Checked against the key built into FUZE before use", d.agent.last_drop ? `Last message dropped: ${d.agent.last_drop}.` : ""]);
    rows.push(["Our account", null, SOURCE[s.source] || "–", ""]);
  }
  put($("signal"), rows, () => rows.map(([k, t, v, sub]) => [h("dt", null, k, t ? help(t, lower1(k)) : null), h("dd", {"data-row": k}, v, sub ? h("small", {text: sub}) : null)]));
  const sg = document.querySelector('#signal dd[data-row="Signed"]');
  if (sg && s) sg.textContent = num(s.age) ? ago(s.age) : "–";
  const note = $("sig-note");
  note.hidden = !(s && s.note);
  if (s && s.note) note.textContent = s.note;
  const why = $("sig-why");
  why.hidden = !(s && s.why);
  if (s && s.why) put(why, s.why, () => ["In our words (text from the signal, for reading only): ", say(s.why)]);
  if (s && s.state === "live" && lastRev != null && s.rev !== lastRev) { const m = $("mark"); m.classList.remove("lit"); void m.offsetWidth; m.classList.add("lit") }   // a call changed: the spark flares once
  lastRev = s ? s.rev : null;
}

function call(d, k) {                   // a slow call (num(k.stop)) has no repeats, activity, speed, take profit or stop loss
  const v = k.agent || {do: "", why: ""}, opened = num(k.opened) ? `opened ${ago(d.now - k.opened)}` : "", slow = num(k.stop);
  return h("div", {className: `call ${k.side || ""}`},
    h("h3", null, h("span", {className: k.side === "short" ? "s" : "l", text: k.side === "short" ? "Short" : "Long"}), ` ${k.name}`, h("small", {text: [`${slow ? "slow call" : "call"} ${k.id}`, opened].filter(Boolean).join(" · ")})),
    h("dl", {className: "nums"},
      cell("Confidence", "conf", slow ? "not measured" : num(k.confidence) ? k.confidence.toFixed(2) : "–"),
      slow ? null : cell("Repeats", "repeats", num(k.repeats) ? String(k.repeats) : "–"),
      slow ? null : cell("Activity", "act", num(k.activity) ? String(k.activity) : "not known", "when it opened"),
      slow ? null : cell("Speed", "speed", num(k.speed) ? String(k.speed) : "not known", "when it opened"),
      cell("Call price", "callpx", px(k.open_px), num(k.px) ? `price now ${px(k.px)}` : ""),
      slow ? cell("Trailing stop", "trailstop", `${+(k.stop * 100).toFixed(1)}%`, "behind its best price") : cell("Take profit", "calltpsl", px(k.tp), away(k.tp, k.px)),
      slow ? null : cell("Stop loss", "calltpsl", px(k.sl), away(k.sl, k.px))),
    v.why ? h("p", {className: `verdict ${v.do || "none"}`}, h("b", {text: "Your agent"}), ` ${v.why}`) : null);
}

// ---- the settings it decides by ----
function settings(d) {
  const L = d.limits, V = L.values, any = L.activity_min === 0 && L.activity_max === 100, dl = L.daily;
  const rows = [
    ["Risk per trade", "risk", `${L.risk_per_trade}% of the balance at the stop loss`, L.horizon > 1 ? "on every slow call" : `times the call's confidence factor: ${+(0.25 * L.risk_per_trade).toFixed(3)}% at 0.50, ${+(0.6 * L.risk_per_trade).toFixed(2)}% at 0.51, ${+(1.2 * L.risk_per_trade).toFixed(2)}% at 0.52, ${+(2 * L.risk_per_trade).toFixed(2)}% at 0.60 or more`],
    ["Adds per call", "adds", L.max_adds ? `up to ${L.max_adds}` : "none: never adds", L.horizon > 1 ? "followed at horizon 1 only" : ""],
    ["Add when", "addrule", L.add_by_confidence ? "the repeat was measured at 0.50 or more" : L.add_from_bps >= 1000 ? (L.add_at_loss ? "only at a loss, never in profit" : "never") : L.add_at_loss ? `at a loss, or from +${L.add_from_bps} bps` : `from +${L.add_from_bps} bps, never at a loss`, L.add_by_confidence ? "at a loss or less than 100 bps in profit; sized by the repeat's own confidence" : L.add_from_bps >= 1000 ? "from your own average entry" : "from your own average entry; nothing in between"],
    ["Moving stop", "trail", L.trail ? "on" : "off", L.trail ? "50 bps in profit keeps 25, 80 keeps 50, then 30 more every 30; not on calls opened in a busy, fast market" : "the stop loss stays where it was set"],
    ["Horizon", "horizon", V.horizon, L.horizon > 1 ? "one entry on each, under the emergency stop, closed when the call ends" : "each under the call's take profit and stop loss, from your own average entry"],
    ["Markets", "markets", V.coins, [L.horizon > 1 && L.types_words ? "The types are followed at horizon 1 only: our slow calls are on the six coins." : "", L.types_words].filter(Boolean).join(" ")],
    ["Activity allowed", "actrange", any ? "any (0 to 100)" : `${L.activity_min} to ${L.activity_max}`, L.horizon > 1 ? "followed at horizon 1 only" : ""],
    ["Lowest confidence", "confmin", L.confidence_min > 0.5 ? V.confidence_min : "0.50: opens every call", L.horizon > 1 ? "followed at horizon 1 only" : ""],
    ["Cap per position", "cap", V.max_position_usd, ""],
    ["Exposure cap", "maxx", V.max_x, `${money(L.exposure_usd, 0)} at the balance counted now`],
    ["Balance counted", "ceiling", num(L.max_balance_usd) ? money(L.max_balance_usd, 0) : "the whole account", num(L.max_balance_usd) && L.balance > L.max_balance_usd ? `of ${money(L.balance, 0)} on the account` : ""],
    ["Daily loss stop", "daily", V.daily_loss_frac, dl ? `${money(dl.allowed)} today` : ""],
    ["Close after no signal for", "stale", V.stale_flat_min, ""],
    ["Short-term wait", "wait", L.scalp_wait ? `${L.scalp_wait}%` : "none: opens at once", L.horizon > 1 ? "followed at horizon 1 only" : ""],
  ];
  if (d.config_error) {                                          // what stands in its place are the standard settings, not the user's
    put($("sizing"), ["unreadable", d.agent.running], () => line(d.agent.running ? "Not shown: your settings file cannot be read. Your agent keeps the last ones it could read." : "Not shown: your settings file cannot be read, and your agent cannot start until it can."));
    put($("daily"), "", () => []); put($("lim-do"), "", () => []);
    return;
  }
  put($("sizing"), [rows, L.example], () => [h("dl", {className: "kv"}, rows.map(([k, t, v, sub]) => [h("dt", null, k, help(t, lower1(k))), h("dd", null, v, sub ? h("small", {text: sub}) : null)])),
    h("p", {className: "ex"}, h("b", {text: "At your settings: "}), lower1(L.example))]);
  const frac = Math.round(L.daily_frac * 100);
  put($("daily"), [dl, frac], () => {
    if (!dl) return [h("p", null, h("b", {text: `Daily loss stop, ${frac}%`})), h("small", {text: "It measures from the balance at the start of the UTC day, once the agent runs today."})];
    const used = Math.max(0, Math.min(1, dl.used || 0)), bar = h("div", {className: "val" + (used >= 0.75 ? " hot" : "")});
    bar.style.width = (used * 100).toFixed(1) + "%";
    return [h("p", null, h("b", {text: `Daily loss stop, ${frac}%: ${Math.round(used * 100)}% used`})),
      h("div", {className: "trk", role: "img", "aria-label": `${Math.round(used * 100)} percent of today's loss stop used`}, bar),
      h("small", {text: `Lost today ${money(dl.lost)} of ${money(dl.allowed)}. Everything closes until the next UTC day if the balance reaches ${money(dl.floor)}.`})];
  });
  put($("lim-do"), [L.risk_per_trade], () => {
    const lo = lower(L);
    return [line(h("b", {text: "Lower"}), " (applies at once): ", cmd(`fuze limits ${lo.flag}`), " or tell your AI tool ", say(lo.ask), "."),
      line(h("b", {text: "Raise"}), " in your own terminal, with ", cmd("fuze limits"), " and the new value; it asks you to type RAISE. Your AI tool raises one only when you ask it to, adding --confirm RAISE to the same command."),
      line(h("b", {text: "Markets"}), ": ", cmd("fuze limits --markets all,commodity,index"), " follows the six coins and, at horizon 1, every market of these types, such as gold, oil and the Nasdaq 100 (it asks you to type RAISE when it adds one); ", cmd("fuze limits --markets all"), " the six coins alone: what your agent holds on other markets is then closed."),
      line(h("b", {text: "Horizon"}), ": ", cmd("fuze limits --horizon 1"), " follows our short-term calls (scalper), ", cmd("fuze limits --horizon 10"), " our slow calls. From the signal's next revision, what is held on the calls it no longer follows is closed. ", cmd("fuze limits -h"), " lists every setting.")];
  });
}

function lower(L) {                      // an example of a smaller risk per trade than the current one, as a flag and as a sentence
  const v = Math.max(0.1, Math.round(L.risk_per_trade * 5) / 10); return {flag: `--risk-per-trade ${v}`, ask: `lower my FUZE risk per trade to ${v}%`};
}

// ---- recent orders ----
function ordersNote(d) {                 // test and real money: what fills while resting on the exchange is not in the agent's own list
  const live = d.mode.trading !== "simulation";
  $("orders-note").hidden = !live;
  put($("orders-note"), [live, d.mode.explorer], () => live ? ["A take profit or stop loss that fills on the exchange is not listed here", d.mode.explorer ? [": see ", out(d.mode.explorer, "your account there"), "."] : "."] : []);
}
const KIND = {market: "market order", stop_loss: "stop loss", take_profit: "take profit", emergency_stop: "emergency stop"};
function orders(d) {
  put($("orders"), d.trades, () => {
    if (!d.trades.length) return h("li", {className: "empty", text: "No orders yet."});
    return d.trades.map(t => {
      const u = num(t.units) ? t.units : 0, verb = u > 0 ? "Bought" : u < 0 ? "Sold" : "No fill:", name = t.coin === "XMR" ? "Monero" : t.name;   // Monero: only in the orders of an agent before 0.13.0
      const head = `${verb} ${units(u || t.asked, t.coin)}${num(t.px) ? ` at ${px(t.px)} (${money(Math.abs(u) * t.px, 0)})` : ""}`;
      const sub = [name !== t.coin ? name : "", KIND[t.kind] || t.kind, t.result && t.result !== "filled" ? t.result : "", num(t.asked) && t.asked !== u ? `asked ${units(t.asked, t.coin)}` : "", num(t.worst) ? `worst price ${px(t.worst)}` : "", t.mode && t.mode !== "simulation" ? t.mode : ""].filter(Boolean).join(", ");
      const res = num(t.pnl) && Math.abs(t.pnl) >= 0.005 ? h("span", {className: `res ${tone(t.pnl)}`, text: signed(t.pnl)}) : t.link ? h("span", {className: "res"}, out(t.link, "explorer")) : h("span", {className: "res"});
      return h("li", null, h("time", {text: clock(t.t, d.now)}), h("span", {className: "what"}, head, h("small", {text: sub})), res);
    });
  });
}

// ---- setup ----
function setup(d) {
  const item = c => h("li", {className: c.ok ? "ok" : "no"}, h("i", {"aria-hidden": "true", text: c.ok ? "✓" : "✕"}), h("span", null, h("span", {className: "sr", text: c.ok ? "OK: " : "Not OK: "}), c.check, c.detail ? h("small", null, ticks(c.detail)) : null));
  put($("checks"), d.checks, () => {         // what fails is always shown; what passes sits behind one line
    const bad = d.checks.filter(c => !c.ok), good = d.checks.filter(c => c.ok);
    return [bad.length ? h("ul", {className: "checks"}, bad.map(item)) : null,
      good.length ? h("details", null, h("summary", {text: bad.length ? `${good.length} more checks pass` : `All ${good.length} checks pass`}), h("ul", {className: "checks"}, good.map(item))) : null];
  });
  const rows = [];
  for (const net of ["testnet", "mainnet"]) {
    const k = d.keys[net];
    rows.push([`${d.mode.exchange} ${net}`, `API key ${k.key}`, k.account != null ? `account ${k.account}` : "no account set", k.link]);
  }
  rows.push(["Mainnet unlock", d.rehearsal === "passed" ? "Testnet rehearsal passed on this machine" : "Locked", d.rehearsal === "passed" ? "" : d.rehearsal]);
  rows.push(["Signal server", d.server, ""]);
  put($("keys"), rows, () => rows.map(([k, v, sub, link]) => [h("dt", {text: k}), h("dd", null, v, sub || link ? h("small", null, ticks(sub || ""), link ? [", ", out(link, "explorer")] : null) : null)]));
  put($("set-do"), [d.mode.name], () => [
    d.mode.name === "simulation" ? line(h("b", {text: "Mode"}), ": test money or real money, one guided step at a time, with ", cmd("fuze go-live"), " in your own terminal, with the agent stopped (it asks you to type RAISE, and REAL MONEY for real money). Your AI tool cannot change the mode.")
      : line(h("b", {text: "Mode"}), ": back to no money with ", cmd("fuze mode simulation"), " in your own terminal, once nothing is open (", cmd("fuze flatten"), ", let the agent close everything, stop it).", d.mode.name === "testnet" ? [" Real money: ", cmd("fuze go-live"), " (it asks you to type RAISE and REAL MONEY)."] : null, " Your AI tool cannot change the mode."),
    line(h("b", {text: "Keys"}), ": ", cmd(`fuze keys ${d.mode.name === "mainnet" ? "mainnet" : "testnet"}`), " in your own terminal, typed hidden. Never paste a key into a chat. ", h("b", {text: "Check everything"}), ": ", cmd("fuze check"), "."),
    line("Step by step: ", out("https://docs.fuze.trade", "docs.fuze.trade"), ".")]);
}

// ---- the wire under the header: how long ago the agent's last step was ----
function beat(d) {
  const a = d.agent, b = $("beat"), fresh = a.running && num(a.age);
  const f = fresh ? Math.min(1, a.age / BURN_S) : 1;
  b.classList.toggle("cold", !fresh); $("mark").classList.toggle("cold", !fresh || !(d.signal && d.signal.fresh));
  b.style.setProperty("--burn", (f * 100).toFixed(1) + "%");
}

function draw(d) {
  hero(d); positions(d); signal(d); settings(d); orders(d); ordersNote(d); setup(d); beat(d);
  $("version").textContent = `FUZE ${d.version}`;
}

async function poll() {
  try {
    const r = await fetch("/api/status", {cache: "no-store"});
    if (!r.ok) throw new Error(String(r.status));
    const d = await r.json();
    mine = mine || d.version;
    if (d.version !== mine) return location.reload();     // the page was updated and started again: an old script would show its old texts
    $("down").hidden = true;
    draw(d);
  } catch (e) {
    $("down").hidden = false;
    $("beat").classList.add("cold"); $("mark").classList.add("cold");
  }
}
poll();
setInterval(poll, POLL_MS);
