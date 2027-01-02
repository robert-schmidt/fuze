"""Hyperliquid: the signing, the venue, the agent's whole order path and the commands, against a fake exchange that
recovers every signature as the real one does. No network, no real key: each is made here and thrown away."""

import json
import logging

import pytest

pytest.importorskip("hyperliquid", reason="the hyperliquid extra is not installed")
from eth_account import Account
from hyperliquid.utils import signing

from conftest import call, payload
from fake_hyperliquid import FakeHyperliquid
from fuze import cli, config, hyperliquid_venue, keys, modes, report
from fuze.agent import Agent
from fuze.hyperliquid_venue import GUARD, SL, TP, HyperliquidClient, HyperliquidVenue, confirm, tag, untag
from fuze.venue import LeverageRefused, Venue, open_venue
from test_modes import answers

OWNER = "0x" + "a1" * 20


class Clock:
    def __init__(self, t=1010.0):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def wallet():
    return Account.create()


@pytest.fixture
def fake(monkeypatch, wallet, clock):
    f = FakeHyperliquid(agent=wallet.address, clock=clock)
    monkeypatch.setattr(HyperliquidClient, "post", lambda self, path, body: f.post(path, json.loads(json.dumps(body))))
    return f


@pytest.fixture
def ex(fake, wallet, clock):
    v = HyperliquidVenue(HyperliquidClient(fake.net, OWNER, wallet.key.hex(), clock=clock), clock, net=fake.net)
    v.slip = Venue.slip  # mainnet's price bound
    v.c.pace.cap = 10 ** 9  # the request limit counts real seconds, the tests none
    return v


# --- signing and the key --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind,main,test", [
    ({"limit": {"tif": "Gtc"}}, "0xd65369825a9df5d80099e513cce430311d7d26ddf477f5b3a33d2806b100d78e",
     "0x82b2ba28e76b3d761093aaded1b1cdad4960b3af30212b343fb2e6cdfa4e3d54"),
    ({"trigger": {"isMarket": True, "triggerPx": 103, "tpsl": "sl"}},
     "0x98343f2b5ae8e26bb2587daad3863bc70d8792b09af1841b6fdd530a2065a3f9",
     "0x971c554d917c44e0e1b6cc45d8f9404f32172a9d3b3566262347d0302896a2e4")])
def test_our_orders_sign_to_the_official_sdks_own_vectors(ex, kind, main, test):
    """The two order vectors of hyperliquid-python-sdk's tests/signing_test.py (its public test key)."""
    w = Account.from_key("0x0123456789012345678901234567890123456789012345678901234567890123")
    order = ex.c.order(1, True, 100, 100, kind, False, None)
    del order["c"]  # the vectors carry no client order id
    action = {"type": "order", "orders": [order], "grouping": "na"}
    assert [signing.sign_l1_action(w, action, None, 0, None, m)["r"] for m in (True, False)] == [main, test]


def test_only_an_api_wallet_the_account_approved_is_taken(fake, wallet):
    confirm("testnet", OWNER, wallet.key.hex())
    other = Account.create()
    with pytest.raises(RuntimeError, match="not an API wallet that") as e:
        confirm("testnet", OWNER, other.key.hex())
    assert other.key.hex()[2:] not in str(e.value)
    fake.approve(other.address, owner="0x" + "b2" * 20)  # someone else's API wallet
    with pytest.raises(RuntimeError, match="not an API wallet that"):
        confirm("testnet", OWNER, other.key.hex())
    with pytest.raises(RuntimeError, match="the account itself, which can move all of its money"):
        confirm("testnet", other.address.lower(), other.key.hex())
    with pytest.raises(RuntimeError, match="is an API wallet's address. Enter the address of the account"):
        confirm("testnet", other.address.lower(), wallet.key.hex())
    with pytest.raises(RuntimeError, match="has no account"):
        confirm("testnet", "0x" + "c3" * 20, wallet.key.hex())


def test_a_sub_account_is_traded_through_its_master(fake, wallet, clock):
    fake.roles[OWNER] = {"role": "subAccount", "data": {"master": "0x" + "d4" * 20}}
    fake.approve(wallet.address, owner="0x" + "d4" * 20)
    c = HyperliquidClient("testnet", OWNER, wallet.key.hex(), clock=clock)
    assert c.vault == OWNER
    HyperliquidVenue(c, clock).market("BTC", 0.001, 60030.0)  # the fake recovers the signature with the vault in it
    assert fake.pos == {"BTC": 0.001}


def test_nonces_never_repeat_within_a_millisecond(fake, ex):
    for _ in range(3):
        ex.market("BTC", 0.001, 60030.0)  # the clock stands still; the fake refuses a nonce it has seen
    assert len(fake.nonces) == 4  # the leverage first


def test_an_api_wallet_near_its_end_is_said_once_a_day(fake, wallet, clock, caplog):
    fake.valid_until = (clock.t + 5 * 86400) * 1000
    v = HyperliquidVenue(HyperliquidClient("testnet", OWNER, wallet.key.hex(), clock=clock), clock)
    said = lambda: sum("API wallet ends in" in r.message for r in caplog.records)
    assert said() == 1 and "ends in 5 days" in caplog.text
    clock.t += 3600
    v.account()
    assert said() == 1
    clock.t += 86400
    v.account()
    assert said() == 2
    fake.roles.pop(fake.agent)  # its time ran out
    with pytest.raises(LeverageRefused, match="no longer approved there.*fuze keys testnet"):
        v.market("BTC", 0.001, 60030.0)


# --- the account ----------------------------------------------------------------------------------------------------

def test_markets_come_from_the_list_of_this_network(fake, ex):
    assert {c: {k: v for k, v in f.items() if k != "sym"} for c, f in ex.m.items()} == {"BTC": {"id": 3, "sd": 5, "lev": 40}, "ETH": {"id": 4, "sd": 4, "lev": 25},
                    "SOL": {"id": 0, "sd": 2, "lev": 10}, "LIT": {"id": 201, "sd": 0, "lev": 5}}
    a = ex.account()
    assert a["absent"] == ["HYPE", "ZEC"] and a["leverage"]["BTC"] == 40  # isolated margin only, and delisted
    assert a["prices"]["BTC"] == 60030.0 and a["balance"] == 1000.0 and a["others"] == 0


def test_the_balance_in_each_account_mode(fake, ex, clock):
    fake.mode = "unifiedAccount"
    clock.t += 100  # the mode is read again after a minute
    assert ex.account()["balance"] == 1000.0  # the spot state, not the perps part in use (12.5)
    fake.mode = "portfolioMargin"
    clock.t += 100
    with pytest.raises(RuntimeError, match="portfolio margin"):
        ex.account()


def test_sizes_prices_and_the_smallest_order(fake, ex):
    assert ex.round("BTC", -0.0012345) == -0.00123 and ex.round("LIT", 7.9) == 7 and ex.round("HYPE", 5) == 0
    assert [ex._px(c, p) for c, p in (("BTC", 60123.456), ("ETH", 2001.2345), ("LIT", 2.501234))] == [60123.0, 2001.2, 2.5012]
    assert ex.tradable("BTC", 0.00025, 60000.0) and not ex.tradable("BTC", 0.00024, 60000.0)  # $15
    fake.pos, fake.entry = {"BTC": 0.0001}, {"BTC": 60000.0}
    ex.account(fresh=True)
    assert ex.tradable("BTC", -0.0001, 60000.0) and not ex.tradable("BTC", -0.00005, 60000.0)  # closing all is tried


def test_an_order_sets_cross_margin_at_the_highest_leverage_first(fake, ex):
    fake.lev["ETH"] = ("isolated", 5)
    ex.market("ETH", -0.06, 2001.0)
    ex.market("ETH", -0.06, 2001.0)
    assert [a["type"] for a in fake.actions] == ["updateLeverage", "order", "order"]
    assert fake.actions[0] == {"type": "updateLeverage", "asset": 4, "isCross": True, "leverage": 25}
    assert fake.sent()[0] == ("ETH", "market", -0.06, 1991.0, None, False)  # never under 0.5% from the price
    assert ex.fill("ETH", "market") == 2001.0
    fake.lev["ETH"] = ("cross", 3)  # changed in Hyperliquid's app: seen on the position, set again before the next
    ex.account(fresh=True)
    ex.market("ETH", -0.06, 2001.0)
    assert [a["type"] for a in fake.actions][-2:] == ["updateLeverage", "order"]
    fake.lev_refuse = "Cannot switch leverage type with open position."
    with pytest.raises(LeverageRefused, match="no BTC position is opened"):
        ex.market("BTC", 0.001, 60030.0)
    assert len(fake.sent()) == 3


def test_the_pair_and_the_emergency_stop_are_told_apart_and_nothing_else_is_touched(fake, ex):
    fake.pos, fake.entry = {"BTC": -0.004}, {"BTC": 60030.0}
    fake.orders[1] = {"coin": "BTC", "side": "B", "sz": "0.001", "oid": 1, "cloid": None, "triggerPx": "61000.0", "timestamp": 1}
    ex.account(fresh=True)
    ex.protect("BTC", -0.002, 59400.0, 60420.0, 7)
    ex.guard("BTC", -0.002, 72000.0, 60000.0)
    a = ex.account(fresh=True)
    assert a["brackets"] == {"BTC": 7} and a["others"] == 1
    assert a["guards"]["BTC"]["units"] == -0.002 and a["guards"]["BTC"]["ref"] == pytest.approx(60000.0)
    assert fake.sent() == [("BTC", "tp", 0.002, 60588.0, 59400.0, True), ("BTC", "sl", 0.002, 66462.0, 60420.0, True),
                           ("BTC", "sl", 0.002, 79200.0, 72000.0, True)]
    ex.guard("BTC", -0.002, 73000.0, 60800.0)  # replaces the older one
    ex.cancel("BTC")
    a = ex.account(fresh=True)
    assert a["brackets"] == {} and a["guards"]["BTC"]["stop"] == 73000.0 and len(fake.orders) == 2
    assert ex.unguard("BTC") and not ex.unguard("BTC") and list(fake.orders) == [1]  # the order without our tag stays
    assert untag(tag(SL, 7, 1010_000)) == (SL, 7) and untag("0x" + "12" * 16) is None and untag(None) is None


def test_a_pair_with_one_half_gone_or_refused_is_no_pair(fake, ex):
    fake.pos, fake.entry = {"BTC": -0.002}, {"BTC": 60030.0}
    ex.account(fresh=True)
    fake.refuse[("BTC", "sl")] = "Invalid TP/SL price. asset=3"
    with pytest.raises(RuntimeError, match="take profit and stop loss refused by Hyperliquid: Invalid TP/SL price"):
        ex.protect("BTC", -0.002, 59400.0, 60420.0, 7)
    assert fake.orders == {}  # the half that was taken does not stay behind alone
    fake.refuse.clear()
    ex.protect("BTC", -0.002, 59400.0, 60420.0, 7)
    half = next(i for i, o in fake.orders.items() if untag(o["cloid"])[0] == TP)
    del fake.orders[half]
    assert ex.account(fresh=True)["brackets"] == {}


def test_an_older_state_of_the_account_is_not_taken(fake, ex):
    ex.account(fresh=True)
    ex.market("BTC", 0.001, 60030.0)
    ex.account(fresh=True)
    ex.market("BTC", 0.001, 60030.0)
    assert ex.account(fresh=True)["positions"] == {"BTC": 0.002}
    fake.lag = 1  # the next answer comes from a second server, one order behind
    assert ex.account(fresh=True)["positions"] == {"BTC": 0.002}
    fake.lag, fake.old = 3, {**fake.old, "time": 1}
    with pytest.raises(RuntimeError, match="older state"):
        ex.account(fresh=True)


# --- the agent's whole path -----------------------------------------------------------------------------------------

def agent(ex, signer, clock, **cfg):
    cfg = config.validate({"mode": "testnet", "exchange": "hyperliquid", "testnet_address": OWNER, "max_position_usd": 120.0, **cfg})
    return Agent(cfg, home=config.ensure_home(), keys=signer.keys, clock=clock, exchange=ex, sleep=lambda s: None)


def send(a, signer, clock, **kw):
    t = clock.t - 5
    a.handle(json.dumps(signer.envelope(payload(ts=t, expires=t + 60, **kw))))  # checks it and takes one step


def test_a_call_from_open_to_its_stop_loss(fake, ex, signer, clock):
    a = agent(ex, signer, clock)
    send(a, signer, clock, call=call())  # a Bitcoin short from $60,000, here at $60,030
    assert fake.pos == {"BTC": -0.00199}  # $120 at Hyperliquid's own price
    assert fake.sent()[0] == ("BTC", "market", -0.00199, 59730.0, None, False)
    tp, sl = (next(o for o in fake.sent(k)) for k in ("tp", "sl"))
    assert tp[4] == 59430.0 and sl[4] == 60450.0  # the call's 1% and 0.7%, from the agent's own average entry
    assert ex.account()["brackets"] == {"BTC": 7} and not a.pending
    row = json.loads((config.home() / "trades.jsonl").read_text().splitlines()[-1])
    assert row["result"] == "filled" and row["link"] == f"https://app.hyperliquid-testnet.xyz/explorer/address/{OWNER}"
    n = len(fake.actions)
    clock.t += 6
    send(a, signer, clock, seq=2, call=call())
    assert len(fake.actions) == n  # nothing changes while the call stands
    fake.hit("BTC", "sl")
    clock.t += 6
    send(a, signer, clock, seq=3, call=call())
    assert fake.pos == {} and fake.orders == {} and len(fake.actions) == n  # over, and not opened again


def test_a_call_that_turns_closes_first_and_a_lone_half_closes_the_position(fake, ex, signer, clock):
    a = agent(ex, signer, clock)
    send(a, signer, clock, call=call())
    clock.t += 6
    send(a, signer, clock, seq=2, rev=2, call=call(id=8, side="long", tp=60600.0, sl=59580.0))
    assert fake.pos == {"BTC": 0.00199} and ex.account(fresh=True)["brackets"] == {"BTC": 8}
    assert [(k, r) for _, k, *_, r in fake.sent() if k == "market"] == [("market", False), ("market", True), ("market", False)]
    half = next(i for i, o in fake.orders.items() if untag(o["cloid"])[0] == TP)
    del fake.orders[half]  # the take profit fired and found no buyer
    for _ in range(4):
        clock.t += 6
        send(a, signer, clock, seq=int(clock.t), rev=2, call=call(id=8, side="long", tp=60600.0, sl=59580.0))
    assert fake.pos == {} and fake.orders == {}


def test_flatten_closes_everything_and_leaves_no_order_of_ours(fake, ex, signer, clock):
    a = agent(ex, signer, clock)
    send(a, signer, clock, calls=[call(), call(coin="ETH", id=8, px=2000.0, tp=1980.0, sl=2014.0)])
    assert set(fake.pos) == {"BTC", "ETH"} and len(fake.orders) == 4
    (config.home() / "FLATTEN").touch()
    clock.t += 6
    a.tick()
    assert fake.pos == {} and fake.orders == {}


def test_an_order_whose_answer_was_lost_is_not_sent_again(fake, ex, signer, clock):
    a, fake.fill = agent(ex, signer, clock), "lost"
    send(a, signer, clock, call=call())
    assert fake.pos == {"BTC": -0.00199} and len(fake.sent("market")) == 1


def test_a_refused_coin_waits_and_is_named_with_the_exchange(fake, ex, signer, clock, caplog):
    a = agent(ex, signer, clock)
    fake.refuse[("BTC", "market")] = "Insufficient margin to place order. asset=3"
    with caplog.at_level(logging.ERROR, "fuze"):
        send(a, signer, clock, calls=[call(), call(coin="ETH", id=8, px=2000.0, tp=1980.0, sl=2014.0)])
    assert set(fake.pos) == {"ETH"} and "Hyperliquid refused the BTC order" in caplog.text
    assert any("Hyperliquid refused the Bitcoin order" in n for n in a.notes)


def test_a_price_far_from_the_signals_opens_nothing(fake, ex, signer, clock):
    fake.px["BTC"] = 61000.0  # 1.7% over the signal's: a testnet's own market
    a = agent(ex, signer, clock)
    send(a, signer, clock, call=call())
    assert fake.pos == {} and "more than 1% from the signal's" in a.last_reason


# --- the rehearsal, the way to real money and the commands ----------------------------------------------------------

@pytest.fixture
def setup(fake, wallet, monkeypatch):
    monkeypatch.setenv("FUZE_NO_KEYRING", "1")
    monkeypatch.setattr(hyperliquid_venue.HyperliquidVenue, "settle_s", 0.0)
    config.save({**config.DEFAULTS, "exchange": "hyperliquid"})
    return "0x" + wallet.key.hex().removeprefix("0x")


def test_from_the_first_question_to_testnet(fake, setup, wallet, clock, monkeypatch, capsys):
    import time
    clock.t = time.time()  # the rehearsal is checked against this computer's clock
    (config.home() / "config.json").unlink()
    answers(monkeypatch, "hyperliquid", *[""] * 13)
    assert cli.main(["init"]) == 0 and config.load()["exchange"] == "hyperliquid"
    answers(monkeypatch, OWNER.upper().replace("0X", "0x"), secret=setup)
    assert cli.main(["keys", "testnet"]) == 0 and config.load()["testnet_address"] == OWNER
    assert keys.state("testnet", "hyperliquid") == "set" and keys.state("testnet") == "missing"
    answers(monkeypatch, "yes")
    assert cli.main(["rehearse"]) == 0 and fake.pos == {} and fake.orders == {}
    rec = config.read_json(config.home() / "hyperliquid-rehearsal.json")
    assert rec["exchange"] == "hyperliquid" and rec["account"] == OWNER and rec["key_index"] == wallet.address.lower()
    assert modes.rehearsal_problem("hyperliquid") == ""
    assert "has not been done" in modes.rehearsal_problem("lighter")  # each exchange has its own
    cfg = config.load()
    assert modes.confirm_on_testnet(cfg, hyperliquid_venue.connect(cfg, "testnet")) == ""
    fake.log.clear()
    assert "Hyperliquid testnet does not confirm" in modes.confirm_on_testnet(cfg, hyperliquid_venue.connect(cfg, "testnet"))
    capsys.readouterr()
    answers(monkeypatch, "RAISE")
    assert cli.main(["mode", "testnet"]) == 0 and config.load()["mode"] == "testnet"
    assert cli.main(["exchange", "lighter"]) == 2 and config.load()["exchange"] == "hyperliquid"  # only in simulation
    assert cli.main(["check"]) in (0, 1)
    out = capsys.readouterr().out
    assert "[ok] Hyperliquid testnet account read (no order sent): balance $" in out
    for f in config.home().iterdir():  # the key is in its own file and nowhere else
        assert setup[2:] not in f.read_text() or f.name == "hyperliquid-testnet.key", f
    assert setup[2:] not in out


def test_real_money_on_hyperliquid_is_its_users_choice(fake, setup, wallet, clock, monkeypatch, capsys, asked):
    """From nothing with one command; no record is asked, whatever the exchange's fee leaves of a call."""
    import time
    clock.t = time.time()
    real = FakeHyperliquid("mainnet", agent=wallet.address, clock=clock, balance=500.0)
    monkeypatch.setattr(HyperliquidClient, "post", lambda self, path, body: (
        real if self.net == "mainnet" else fake).post(path, json.loads(json.dumps(body))))
    answers(monkeypatch, OWNER, "yes", "mainnet", OWNER, "300", "RAISE", "REAL MONEY", secret=setup)
    assert cli.main(["go-live"]) == 0 and config.load()["mode"] == "mainnet" and config.load()["max_balance_usd"] == 300
    out = capsys.readouterr().out
    assert "Confirmed by Hyperliquid testnet" in out and "Mode: Hyperliquid mainnet (REAL MONEY)" in out
    assert "promise no profit" in out and setup[2:] not in out and asked == []
    assert real.pos == {} and real.orders == {} and not real.sent("market")


def test_a_wrong_key_saves_nothing(fake, setup, monkeypatch, capsys):
    answers(monkeypatch, OWNER, secret="0x" + Account.create().key.hex().removeprefix("0x"))
    assert cli.main(["keys", "testnet"]) == 2
    assert "Nothing was saved" in capsys.readouterr().out
    assert config.load()["testnet_address"] is None and keys.state("testnet", "hyperliquid") == "missing"


def test_changing_the_exchange_and_what_the_simulation_takes(capsys):
    config.save({**config.DEFAULTS, "testnet_account": 77})
    assert cli.main(["exchange", "hyperliquid"]) == 0
    cfg = config.load()
    assert cfg["exchange"] == "hyperliquid" and cfg["testnet_account"] == 77 and report.settings_of(cfg)["exchange"] == "hyperliquid"
    ex = open_venue(cfg, config.home())
    ex.market("BTC", 0.01, 60000.0)
    ex.market("BTC", -0.01, 60000.0, reduce_only=True)
    lost = 1000 - ex.account()["balance"]
    assert lost == pytest.approx(0.12 + 2 * 600 * 0.00045, abs=1e-3)  # the slippage and the fee on both orders
    assert -lost == pytest.approx(sum(json.loads(r)["pnl"] for r in open(config.home() / "trades.jsonl")))  # the page's results
    assert cli.main(["init", "--force", "--yes"]) == 0 and config.load()["exchange"] == "hyperliquid"  # kept
    assert cli.main(["exchange", "lighter"]) == 0 and open_venue(config.load(), config.home()).fee == 0


# --- what the review of 0.27.0 found --------------------------------------------------------------------------------

def test_a_part_too_small_to_order_does_not_move_the_stops_again(fake, ex, signer, clock):
    fake.cash, fake.px["SOL"], fake.fill = 300.0, 900.5, 0.75  # one size step is $9: under the smallest order
    a, sol = agent(ex, signer, clock, max_position_usd=39.9), call(coin="SOL", px=900.0, tp=891.0, sl=906.3)
    for i in range(30):
        send(a, signer, clock, seq=i + 1, call=sol, prices={"SOL": 900.0})
        clock.t += 6
        fake.fill = 1.0
        if i == 14:
            n = len(fake.actions)
    assert fake.pos == {"SOL": -0.03} and len(fake.orders) == 2  # $12.9 is missing, of which $9 could be ordered
    assert len(fake.actions) == n  # before: the pair was cancelled and placed again at every step


def test_what_is_held_keeps_its_stops_under_the_smallest_opening(fake, ex, signer, clock):
    a, fake.fill = agent(ex, signer, clock, max_position_usd=20.0), 0.6
    send(a, signer, clock, call=call())
    assert fake.pos == {"BTC": -0.0002} and len(fake.orders) == 2  # $12 of $20
    for i in range(3):
        clock.t += 61
        send(a, signer, clock, seq=i + 2, rev=i + 2, call=call(), prices={"BTC": 60000.0})
        assert len(fake.orders) == 2
    assert ex.tradable("BTC", -0.0002, 60030.0) and not ex.tradable("ETH", -0.006, 2001.0)  # $12: kept, never opened


def test_a_market_that_turns_isolated_or_an_account_that_borrows_can_still_be_closed(fake, ex, signer, clock):
    a = agent(ex, signer, clock)
    send(a, signer, clock, calls=[call(), call(coin="ETH", id=8, px=2000.0, tp=1980.0, sl=2014.0)])
    fake.isolated, fake.mode = {"ETH"}, "portfolioMargin"
    clock.t += 65
    acct = ex.account()
    assert set(acct["positions"]) == {"BTC", "ETH"} and "ETH" in acct["absent"] and acct["balance"] > 990
    with pytest.raises(RuntimeError, match="portfolio margin"):
        ex.market("SOL", 1.0, 100.0)
    (config.home() / "FLATTEN").touch()
    a.tick()
    assert fake.pos == {} and fake.orders == {}


@pytest.mark.parametrize("old,new", [("disabled", "unifiedAccount"), ("unifiedAccount", "disabled")])
def test_a_change_of_the_account_mode_is_no_loss(fake, ex, signer, clock, old, new, monkeypatch):
    spot = fake.i_spotClearinghouseState
    monkeypatch.setattr(fake, "i_spotClearinghouseState", lambda b: spot(b) if fake.mode == "unifiedAccount" else {"balances": []})
    fake.mode = old
    clock.t += 61
    a = agent(ex, signer, clock)
    send(a, signer, clock, call=call())
    fake.mode = new
    clock.t += 6
    a.tick()
    assert a.acct["balance"] == pytest.approx(1000, abs=1) and fake.pos and not a.memory.get("stopped_day")


def test_an_order_that_adds_ends_before_it_is_called_unfilled_and_margin_is_read_while_flat(fake, ex):
    ex.market("BTC", 0.001, 60030.0)
    ex.account(fresh=True)
    ex.market("BTC", -0.001, 60030.0, reduce_only=True)
    ex.account(fresh=True)
    assert [(a["type"], s) for a, s in zip(fake.actions, fake.lasts)] == [("updateLeverage", 15), ("order", 4), ("order", 15)]
    fake.lev["BTC"] = ("isolated", 40)  # in Hyperliquid's app, with nothing open
    ex.market("BTC", 0.001, 60030.0)
    assert fake.lev["BTC"] == ("cross", 40)


class Reports:
    def __init__(self):
        self.trades = []

    def hello(self, *a, **kw):
        pass

    beat = hello

    def trade(self, coin, side, why, x, px, **kw):
        self.trades.append((why, px, kw["result"]))


@pytest.mark.parametrize("kind,px", [("tp", 59430.0), ("sl", 60450.0)])
def test_a_fill_is_reported_by_its_own_price_and_after_the_fee(fake, ex, signer, clock, kind, px):
    a = agent(ex, signer, clock)
    a.reporter = Reports()
    send(a, signer, clock, call=call())
    fake.hit("BTC", kind)
    fake.px["BTC"] += 20 if kind == "tp" else -20  # read a moment later
    clock.t += 6
    send(a, signer, clock, seq=2, call=call(), prices={"BTC": 59500.0 if kind == "tp" else 60400.0})
    why, at, result = a.reporter.trades[-1]
    assert (why, at) == (kind, pytest.approx(px, rel=1e-4))
    assert result == pytest.approx((0.00199 * (60030 - at) - 2 * 0.00045 * 0.00199 * at) / 1000 * 100, abs=2e-4)


def test_no_add_while_the_prices_are_apart():
    from fuze.follow import add_problem
    cfg, cur = config.validate({}), {"h": 1, "adds": 0}
    k = {**call(), "repeats": 1}
    assert add_problem(cfg, cur, k, 59900.0, 60030.0, 60000.0) == ""
    assert "more than 1% from the signal's" in add_problem(cfg, cur, k, 59900.0, 60700.0, 60000.0)


def test_another_account_typed_at_the_prompt_is_refused_where_it_trades(fake, setup, wallet, monkeypatch, capsys):
    other = "0x" + "b2" * 20
    fake.roles[other] = {"role": "user"}
    fake.approve(wallet.address, owner=other)
    config.save({**config.load(), "testnet_address": OWNER, "mode": "testnet"})
    answers(monkeypatch, other, secret=setup)
    assert cli.main(["keys", "testnet"]) == 2 and "leave it first" in capsys.readouterr().out
    assert config.load()["testnet_address"] == OWNER and keys.state("testnet", "hyperliquid") == "missing"


def test_an_agent_that_stays_on_lighter_has_a_file_earlier_versions_read():
    saved = config.save({**config.DEFAULTS, "max_x": 1.0})
    assert saved["exchange"] == "lighter" and not {"exchange", "testnet_address", "mainnet_address"} & set(
        config.read_json(config.home() / "config.json"))


def test_init_does_not_change_the_exchange_under_a_running_agent(capsys):
    config.save(config.DEFAULTS)
    config.write_json(config.home() / "status.json", {"mode": "testnet", "account": {"balance": 5.0}})
    lock = cli._lock()
    assert cli.main(["init", "--force", "--yes", "--exchange", "hyperliquid"]) == 2
    assert "agent is running" in capsys.readouterr().out and config.load()["exchange"] == "lighter"
    lock.close()
    assert cli.main(["init", "--force", "--yes", "--exchange", "hyperliquid"]) == 0
    assert not (config.home() / "status.json").exists()  # the other exchange's balance


def test_the_end_of_a_slow_call_is_not_told_as_its_stop_filling(fake, ex, signer, clock):
    a = agent(ex, signer, clock, horizon=10)
    slow = {"coin": "ETH", "id": 1700000000, "side": "long", "confidence": 0.5, "px": 2000.0, "stop": 0.15, "opened": 900.0}
    send(a, signer, clock, slow=[slow])
    assert fake.pos.get("ETH", 0) > 0 and [o["coin"] for o in fake.orders.values()] == ["ETH"]  # under its emergency stop
    clock.t += 6
    send(a, signer, clock, seq=2, rev=2, slow=[])
    assert fake.pos == {} and fake.orders == {} and "no longer on the exchange" not in a.last_reason
