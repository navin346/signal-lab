"""The fund (lab/fund.py), its backtest and the manager's rule checks: python tests/test_fund.py"""
import copy
import json
import math
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backtest import fund_bt  # noqa: E402
from lab import engine, fund  # noqa: E402
from lab.engine import HOUR  # noqa: E402
from manager import run as M  # noqa: E402

DAY = 24 * HOUR
T = 1 / 3


def bars(prices, t0=0, step=HOUR, wick=0.0):
    out, prev = [], prices[0]
    for i, c in enumerate(prices):
        out.append({"t": t0 + i * step, "o": prev, "h": max(prev, c) * (1 + wick), "l": min(prev, c) * (1 - wick), "c": c, "v": 1.0})
        prev = c
    return out


class Script(engine.Strategy):
    """A pretend bot that trades on a timetable: {hour: (coin, side, share of equity, stop) or (coin, 'close')}."""
    every_h = 1

    def __init__(self, name, coins, orders):
        self.name, self.coins, self.orders = name, coins, orders

    def step(self, T_, br, ctx):
        for o in self.orders.get(T_ // HOUR, ()):
            if o[1] == "close":
                br.close(o[0], T_, "done")
            else:
                br.market(o[0], o[1], br.equity() * o[2] / br.px[o[0]], T_, o[3])


THREE = {"trend": fund.SLEEVES["trend"], "chart": {"bot": "confluence", "coins": None, "scale": 1.0}, "strong_weak": fund.SLEEVES["strong_weak"]}   # the engine copies any number


def plan(size=1.0, trend=("both", T), chart=("both", T), sw=("both", T)):
    return {"regime": None, "size": size, "sleeves": {"trend": {"weight": trend[1], "side": trend[0]},
                                                      "chart": {"weight": chart[1], "side": chart[0]},
                                                      "strong_weak": {"weight": sw[1], "side": sw[0]}}}


def play_out(bots, data, plan_fn, hours, with_fund=True, runner=engine.run, broken=False):
    accts = {b.name: engine.new_account(500.0) for b in bots}
    log, strat = [], list(bots)
    if with_fund:
        accts["f"] = engine.new_account(500.0)
        strat.append(fund.Fund("f", list(data), {b.name: accts[b.name] for b in bots}, log, lambda t, day: plan_fn(t), sleeves=THREE))
    runner(strat, accts, data, lambda c, t: 0.0, 0, hours * HOUR, log)
    assert not with_fund or bool(strat[-1].error) == broken, strat[-1].error
    return accts, log


def test_a_broken_fund_never_stops_the_bots():
    def bad_plan(t):
        raise KeyError("no such plan")
    px = {"BTC": bars([100, 101, 102, 104, 108, 112])}
    make = lambda: [Script("trend_2x", ["BTC"], {2: [("BTC", 1, 1.0, 90.0)]})]
    a, la = play_out(make(), px, bad_plan, 6, broken=True)
    b, lb = play_out(make(), px, None, 6, with_fund=False)
    assert a["trend_2x"] == b["trend_2x"] and la == lb


def test_a_bad_plan_entry_is_left_out():
    good = {"t": 5, "dials": {"size": 1.25}, "call": None, "call_until": None}
    assert fund.valid_plan(good) and fund.valid_plan(dict(good, call="up", call_until=9.0))
    for bad in (None, [], {}, dict(good, t="5"), dict(good, t=None), dict(good, dials=[1]), dict(good, dials={"size": None}), dict(good, dials={"size": "1"}),
                dict(good, dials={"size": 9}), dict(good, dials={"other": 1}), dict(good, call="moon"), dict(good, call_until="soon"), dict(good, dials={"size": float("nan")})):
        assert not fund.valid_plan(bad), bad


def test_stops_are_booked_before_the_margin_check():
    px = {"SOL": bars([100, 100, 100, 100, 79, 79])}
    make = lambda n: Script(n, ["SOL"], {2: [("SOL", 1, 6.0, 96.0)]})
    a, log = play_out([make("trend_2x"), make("confluence")], px, lambda t: plan(size=2.0), 6)
    assert a["f"]["mem"].get("liquidations", 0) == 0 and not a["f"]["positions"] and a["f"]["cash"] > 0
    assert all(abs(t["exit"] - 96 * (1 - 2e-4)) < 1e-9 for t in log if t["strategy"] == "f")


def test_nothing_is_lost_when_data_is_missing():
    flat = {"BTC": bars([100.0] * 12), "ETH": bars([50.0] * 12)}
    gone = dict(flat, ETH=[b for b in flat["ETH"] if b["t"] // HOUR not in (3, 4)])
    # ETH has no price in the very hour the plan turns: it is closed as soon as there is one
    bot = lambda: Script("confluence", ["BTC", "ETH"], {2: [("ETH", 1, 1.0, 10.0)]})
    a, log = play_out([bot()], gone, lambda t: plan(chart=("short" if t >= 4 * HOUR else "both", T)), 9)
    assert not a["f"]["positions"] and [t["reason"] for t in log if t["strategy"] == "f"] == ["the plan changed"]
    # an hour in which the fund did not run: what the bot opened then is still followed
    accts, log = {n: engine.new_account(500.0) for n in ("confluence", "f")}, []
    b = Script("confluence", ["BTC"], {5: [("BTC", 1, 1.0, 10.0)]})
    f = lambda: fund.Fund("f", ["BTC"], {"confluence": accts["confluence"]}, log, lambda t, day: plan(), sleeves=THREE)
    go = lambda strat, t0, t1: engine.run(strat, accts, {"BTC": flat["BTC"]}, lambda c, t: 0.0, t0 * HOUR, t1 * HOUR, log)
    go([b, f()], 0, 4), go([b], 4, 6), go([b, f()], 6, 9)
    assert accts["f"]["positions"]["BTC"]["qty"] > 0
    # Bitcoin's own prices are missing: the fund keeps the plan it has
    assert fund.Regime([]).at(5 * DAY) is None and fund.autopilot(fund.Regime([]))(5 * DAY, QUIET) is None


def test_market_rule_uses_only_the_past():
    up = [100 * 1.004 ** i for i in range(200)]
    rg = fund.Regime(bars(up, step=DAY))
    assert rg.at(50 * DAY) is None and rg.at(150 * DAY)["regime"] == "up"
    down = up + [up[-1] * 0.98 ** i for i in range(1, 80)]
    r2 = fund.Regime(bars(down, step=DAY))
    assert r2.at(150 * DAY) == rg.at(150 * DAY), "later prices must not change an earlier reading"
    assert r2.at(275 * DAY)["regime"] == "down"
    assert "sideways" in {r2.at(d * DAY)["regime"] for d in range(200, 260)}


def test_fund_follows_a_trade_at_the_bots_own_prices():
    px = [100, 100, 100, 104, 108, 112, 109, 100, 100, 100]           # in at hour 2, out at hour 6
    bot = Script("trend_2x", ["BTC"], {2: [("BTC", 1, 1.0, 90.0)], 6: [("BTC", "close")]})
    a, log = play_out([bot], {"BTC": bars(px)}, lambda t: plan(size=2.0), 9)
    b, f = [t for t in log if t["strategy"] == "trend_2x"][0], [t for t in log if t["strategy"] == "f"][0]
    assert b["entry"] == f["entry"] and b["exit"] == f["exit"] and b["opened"] == f["opened"] and b["closed"] == f["closed"]
    # trend sleeve: 1.5 (scale) x 1/3 (weight) x 2 (size) = the same share of the account as the bot
    assert abs(f["qty"] - b["qty"]) < 1e-3 * b["qty"] and abs(f["pnl"] - b["pnl"]) < 0.1
    assert abs(a["f"]["cash"] - 500 - f["pnl"]) < 1e-3 and not a["f"]["positions"]


def test_stops_fill_at_the_stop_not_at_the_close():
    px = [100, 100, 100, 100, 80, 80]
    bot = Script("confluence", ["ETH"], {2: [("ETH", 1, 0.9, 95.0)]})
    a, log = play_out([bot], {"ETH": bars(px)}, lambda t: plan(), 6)
    f = [t for t in log if t["strategy"] == "f"][0]
    assert abs(f["exit"] - 95 * (1 - 2e-4)) < 1e-9 and "stop" in f["reason"] and not a["f"]["positions"]


def test_opposite_analysts_net_out_and_coin_filter_holds():
    flat = {"BTC": bars([100] * 8), "DOGE": bars([1.0] * 8)}
    trend = Script("trend_2x", list(flat), {2: [("BTC", 1, 1.0, 50.0), ("DOGE", 1, 1.0, 0.5)]})
    chart = Script("confluence", list(flat), {2: [("BTC", -1, 1.0, 150.0)]})
    a, _ = play_out([trend, chart], flat, lambda t: plan(), 4)
    p = a["f"]["positions"]
    assert set(p) == {"BTC"} and p["BTC"]["side"] == 1                  # DOGE isn't one of the trend sleeve's five coins
    assert abs(p["BTC"]["qty"] * 100 / 500 - (0.5 - T)) < 0.01          # 1.5 x 1/3 long minus 1/3 short
    assert len(a["f"]["mem"]["held"]) == 2


def test_a_new_plan_resizes_and_a_banned_side_is_closed():
    data = {"BTC": bars([100.0] * 12)}
    bot = Script("confluence", ["BTC"], {2: [("BTC", -1, 1.0, 150.0)]})
    size = lambda a: a["f"]["positions"].get("BTC", {"qty": 0})["qty"]
    one, _ = play_out([bot], data, lambda t: plan(), 6)
    two, _ = play_out([bot], data, lambda t: plan(size=2.0 if t >= 4 * HOUR else 1.0), 6)
    gone, log = play_out([bot], data, lambda t: plan(chart=("long" if t >= 4 * HOUR else "both", T)), 6)
    assert abs(size(two) / size(one) - 2) < 0.01 and size(gone) == 0
    assert [t for t in log if t["strategy"] == "f"][-1]["reason"] == "the plan changed"
    back, _ = play_out([bot], data, lambda t: plan(chart=("both" if t >= 4 * HOUR else "off", T)), 6)
    assert abs(size(back) / size(one) - 1) < 0.01                       # joins a trade the bot already holds


def test_the_bots_never_notice_the_fund_and_the_books_add_up():
    rnd = random.Random(5)
    data = {}
    for c, p0 in (("BTC", 100.0), ("ETH", 50.0), ("SOL", 20.0)):
        x = [p0]
        for _ in range(400):
            x.append(x[-1] * math.exp(rnd.gauss(0, 0.012)))
        data[c] = bars(x, wick=0.004)

    def make():
        r = random.Random(9)
        out = []
        for n in ("trend_2x", "confluence", "rel_value_14"):
            od = {}
            for h in range(5, 395, 7):
                c, s = r.choice(list(data)), r.choice((1, -1))
                od.setdefault(h, []).append((c, s, r.uniform(0.3, 1.2), 1e-9 if s > 0 and r.random() < 0.3 else data[c][h - 1]["c"] * (1 - s * 0.03)))
                od.setdefault(h + r.randint(2, 30), []).append((c, "close"))
            out.append(Script(n, list(data), od))
        return out
    pf = lambda t: plan(size=1.5 if (t // DAY) % 3 else 0.75, trend=("long" if (t // DAY) % 4 == 1 else "both", T))
    a, la = play_out(make(), data, pf, 400)
    b, lb = play_out(make(), data, pf, 400, with_fund=False)
    for n in ("trend_2x", "confluence", "rel_value_14"):
        assert a[n] == b[n] and [t for t in la if t["strategy"] == n] == lb_n(lb, n)
    f, mark = a["f"], {c: data[c][399]["c"] for c in data}
    held = f["mem"]["held"].values()
    net = {}
    for h in held:
        net[h["coin"]] = net.get(h["coin"], 0) + h["side"] * h["qty"]
    for c in data:
        p = f["positions"].get(c)
        assert abs(net.get(c, 0) - (p["side"] * p["qty"] if p else 0)) < 1e-9
    booked = sum(t["pnl"] for t in la if t["strategy"] == "f")
    paper = sum(h["side"] * h["qty"] * (mark[h["coin"]] - h["entry"]) - h["fee_in"] for h in held)
    assert abs(engine.equity(f, mark) - (500 + booked + paper)) < 0.05
    c, lc = play_out(make(), data, pf, 400, runner=fund_bt.fast_run)     # the backtest's faster loop: same money, same trades
    assert c == a and lc == la


def lb_n(log, n):
    return [t for t in log if t["strategy"] == n]


QUIET = {"breadth": 0.5, "funding": 0.1, "below_peak": -0.05, "rv20": 0.02, "stable": 0.0, "us_price": 0.0, "retail": 1.5, "fear": 50}      # no play is on


def test_plays_switch_on_and_off():
    up, dn = {"regime": "up", "price": 110.0, "avg100": 100.0}, {"regime": "down", "price": 90.0, "avg100": 100.0}
    on = lambda r, **kw: fund.active_plays(r, dict(QUIET, **kw))
    assert on(up) == [] and on(up, breadth=0.7) == ["broad_rise"] and on(up, breadth=None) == [] and on(dn, breadth=0.9) == []
    assert on(dn) == [] and on(dn, funding=-0.01) == ["stretched_fall"] and on(dict(dn, price=75.0)) == ["stretched_fall"] and on(up, funding=-0.01) == []
    assert on(dn, below_peak=-0.2, rv20=-0.1) == ["lean_in", "rebound"] and on(dn, rv20=None, funding=None) == []
    crowd = dict(retail=2.3, fear=12)
    other = dict(fund.PLAYS, stretched_fall=dict(fund.PLAYS["stretched_fall"], below=0.6))
    assert fund.active_plays(dict(dn, price=70.0), dict(QUIET, **crowd), other) == ["trapped_crowd"], "the version under test draws its own line"
    assert fund.active_plays(dict(dn, price=70.0), dict(QUIET, **crowd), {"trapped_crowd": fund.PLAYS["trapped_crowd"]}) == []
    assert on(dn, **crowd) == ["trapped_crowd"] and on(dn, retail=2.3) == [] and on(dn, retail=2.3, us_price=-0.001) == ["trapped_crowd"]
    assert on(dict(dn, price=75.0), **crowd) == ["stretched_fall"] and on(up, **crowd) == [] and on(dn, retail=None, fear=12, us_price=None) == []
    d = fund.play_dials(["stretched_fall", "lean_in", "rebound"])
    assert d == {"size": 0.75, "trend": 1.0, "strong_weak": 1.5}
    p = fund.compose("up", {"size": 1.5}, ["broad_rise", "lean_in"])
    assert p["size"] == 1.5 * fund.MAX_SIZE and fund.compose("up", {"size": 0.75}, ["broad_rise", "lean_in"])["size"] == 0.75 * fund.MAX_SIZE, "a dial always counts, at the cap too"
    assert fund.compose("up", None, ["broad_rise", "lean_in"])["size"] == fund.MAX_SIZE and fund.compose("down", None, ["rebound"])["sleeves"]["strong_weak"]["weight"] == 0.75


def test_who_is_buying_uses_only_published_days():
    days = {fund.iso(d * DAY): d for d in range(100)}                    # each day's value is its own number
    f = fund.flows_at(50 * DAY, {"stable": {k: 100.0 + v for k, v in days.items()}, "fear": days, "us_price": days, "retail": days})
    assert f["fear"] == 50 and f["us_price"] == 49 and f["retail"] == 48 and abs(f["stable"] - (148 / 141 - 1)) < 1e-12
    assert fund.flows_at(50 * DAY, {"fear": {fund.iso(49 * DAY): 33}}) == {"stable": None, "fear": 33, "us_price": None, "retail": None}


def test_the_manager_multiplies_the_autopilot_and_goes_stale():
    rg = fund.Regime(bars([100 * 1.004 ** i for i in range(200)], step=DAY))
    now, hot = 160 * DAY, dict(QUIET, breadth=0.8)
    f = fund.managed([{"t": now, "dials": dict(fund.NEUTRAL, size=0.5, trend=0.5), "call": "down", "call_until": now + 2 * DAY}], rg)
    auto = fund.autopilot(rg)
    assert auto(now, QUIET)["size"] == fund.PLAYBOOK["up"]["size"] and auto(now, hot)["size"] == min(fund.MAX_SIZE, 1.5 * fund.PLAYBOOK["up"]["size"])
    assert f(now - HOUR, hot) == auto(now - HOUR, hot)                                              # before the first review
    p = f(now + HOUR, dict(QUIET, funding=-0.1))
    assert p["by"] == "manager" and p["regime"] == "down" and p["plays"] == ["stretched_fall"]
    assert p["size"] == 0.25 * fund.PLAYBOOK["down"]["size"] and abs(p["sleeves"]["trend"]["weight"] - 0.25) < 1e-9
    q = f(now + 2 * DAY + HOUR, hot)
    assert q["regime"] == "up" and q["size"] == 1.5                                                  # the call ran out, the dials still count
    assert f(now + 3 * DAY, hot) == auto(now + 3 * DAY, hot)                                         # two missed reviews
    for pb in fund.PLAYBOOK.values():
        assert abs(sum(v["weight"] for v in pb["sleeves"].values()) - 1) < 1e-9


def test_both_ai_and_autopilot_books_read_the_same_day_once_a_day():
    data = {"BTC": bars([100.0] * 60)}
    bot = Script("rel_value_14", ["BTC"], {})
    accts = {n: engine.new_account(500.0) for n in ["rel_value_14", "trend_2x"] + fund.BOOKS}
    asked, log = [], []

    def signals(t):
        asked.append(t)
        return {"breadth": 0.5, "funding": 0.1}
    fb = fund.books({k: accts[k] for k in ("rel_value_14", "trend_2x")}, ["BTC"], data["BTC"], log, [], signals)
    assert [b.name for b in fb][0] == "fund_auto", "the autopilot goes first: the manager's book copies its readings"
    accts["fund_auto"]["mem"]["peak"] = 1000.0                                                       # half its peak: lean in
    engine.run([bot] + fb, accts, data, lambda c, t: 0.0, 0, 55 * HOUR, log)
    assert asked[1:] == [DAY, 2 * DAY] and asked[0] <= HOUR, "read at the start, then once at every daily close"
    assert accts["fund_manager"]["mem"]["plan"] == accts["fund_auto"]["mem"]["plan"] and accts["fund_auto"]["mem"]["plan"]["plays"] == []
    assert accts["fund_auto"]["mem"]["day"]["below_peak"] == -0.5 and fb[1].day["below_peak"] == -0.5


PK = {"id": "2027-01-04-2107", "t": 10 ** 12, "regime": "up", "active": ["broad_rise"], "plays_ask": dict(fund.NEUTRAL, size=1.5), "books": {},
      "market": {"regime": "up", "price": 110.0, "avg100": 100.0}, "day": dict(QUIET, breadth=0.76)}
TEXT = "76% of the top 30, BTC +9.4% from the average, funding +33.8% a year, 71,200 and 14%"
OK = {"practice": [], "packet": PK["id"], "market": {"call": "up", "why": "up 14% in 30 days"}, "dials": dict(fund.NEUTRAL), "confidence": 3, "likelier_mistake": "too small",
      "reason": "The autopilot already presses", "evidence": ["76% are above their average", "BTC 9% above"], "against": "funding is hot", "wrong_if": "below 71,200",
      "yesterday": "first review", "analysts": {"trend": "fine", "strong_weak": "fine"}}


def with_(**kw):
    return dict(copy.deepcopy(OK), **kw)


def test_the_managers_plan_is_checked():
    dial = lambda **kw: dict(fund.NEUTRAL, **kw)
    bad = lambda p, past=(), pk=PK: " ".join(M.check_plan(p, pk, list(past), TEXT))
    assert bad(OK) == "" and bad(with_(dials=dial(trend=1.25))) == ""
    assert "steps of 0.25" in bad(with_(dials=dial(size=1.4))) and "between" in bad(with_(dials=dial(size=3)))
    assert "at most two" in bad(with_(dials={"size": 1.25, "trend": 0.5, "strong_weak": 0.5}))
    assert "missing" in bad(with_(against="")) and "missing" in bad(with_(yesterday="")) and "packet must be" in bad(with_(packet="old"))
    assert "say it in 80" in bad(with_(reason="word " * 81)) and bad(with_(reason="word " * 80)) == ""
    assert "one line each" in bad(with_(analysts={"trend": "fine"})) and "too small" in bad(with_(likelier_mistake="none"))
    # evidence: real numbers from the packet, and more proof the further the plan is from what was tested
    assert "two facts" in bad(with_(dials=dial(trend=0.5, strong_weak=1.5), evidence=["it feels weak", "BTC is 9% above"]))
    assert "not in the packet: 82" in bad(with_(evidence=["82% are above their average"])) and bad(with_(evidence=["funding 34% a year"])) == ""
    cut = with_(dials=dial(size=0.5))
    assert "works against a tested play" in bad(cut)
    assert bad(dict(cut, confidence=4, evidence=["76% broad", "BTC 9% above", "funding 34%"])) == ""
    fall = dict(PK, regime="down", active=[], plays_ask=dict(fund.NEUTRAL), market={"regime": "down", "price": 90.0, "avg100": 100.0}, day=QUIET)
    assert "1.5 is the most" in bad(with_(dials=dial(size=1.5, trend=1.5), confidence=5, evidence=["76% broad", "BTC 9% above", "funding 34%"]))
    assert "1.25 times the autopilot's risk in a falling market" in bad(with_(market={"call": "down", "why": "x"}, dials=dial(size=1.25)), pk=fall)
    assert "in a falling market" in bad(with_(market={"call": "down", "why": "x"}, dials=dial(trend=1.5, strong_weak=1.5)), pk=fall), "the same through the back door"
    assert "only 0.25 times" in bad(with_(market={"call": "down", "why": "x"}, dials=dial(trend=0.25, strong_weak=0.25)), pk=fall)
    assert bad(with_(market={"call": "down", "why": "x"}, dials=dial(strong_weak=1.5, trend=0.5)), pk=fall) == "", "moving risk from one analyst to another is not more risk"
    # dates are not facts, news needs two sites, and the reason is held to the packet too
    two = [{"what": "x", "date": "Dec 21", "sources": ["https://a.com/1", "https://www.b.org/2"]}]
    dated = with_(dials=dial(trend=1.25), evidence=["the vote is on December 21", "it was due 2026-12-20 at 7:00 PM"])
    assert "two facts" in bad(dated) and bad(dict(dated, news=two * 2)) == "" and "two sources" in bad(dict(dated, news=[dict(two[0], sources=["https://a.com/1", "https://a.com/2"])]))
    assert "not in the packet: 55" in bad(with_(reason="55 coins say so")) and "not in the packet: 12.5" in bad(with_(market={"call": "up", "why": "12.5% up"}))
    assert bad(with_(market={"call": "down", "why": "x"}, dials=dial(size=0.75)), pk=fall) == ""
    # no fidgeting
    past, calm = [{"t": PK["t"] - DAY, "regime": "up", "dials": dial(strong_weak=1.5)}], dict(PK, active=[], plays_ask=dict(fund.NEUTRAL), day=QUIET)
    blocked = [dict(past[0], dials=dial(strong_weak=0.5), t=PK["t"] - 2 * DAY), dict(past[0], dials=dial(), verdict="block")]
    assert bad(with_(dials=dial(strong_weak=0.5)), blocked, calm) == "", "a block was the judge's move, not his"
    assert "other way" in bad(with_(dials=dial(strong_weak=0.5)), past, calm) and bad(with_(dials=dial(strong_weak=1.5)), past) == "" and bad(OK, past) == ""
    older = [dict(past[0], t=PK["t"] - 5 * DAY), dict(past[0], t=PK["t"] - DAY)]
    assert bad(with_(dials=dial(strong_weak=0.5)), older, calm) == "", "the last move was five days ago"
    assert M.numbers("Dec 21, 2026: 1,234.50 at 9:05 PM, -3% by 5 January") == [(1234.5, 2), (3.0, 0)]
    assert M.unknown("15% and 14%", [14.5]) == [] and M.unknown("16%", [14.5]) == ["16"]
    assert M.numbers("declined 77.7%, market 88.8%, on 3 May") == [(77.7, 1), (88.8, 1)], "words that only start like a month"
    test_only = with_(evidence=["funding 34% a year", "it made 212% in the tests"])
    assert "not in the packet: 212" in " ".join(M.check_plan(test_only, PK, [], TEXT, "212%")) and M.check_plan(with_(reason="212% in the tests"), PK, [], TEXT, "212%") == []
    # overruling the rule
    down = with_(market={"call": "down", "why": "x"})
    assert "overruling" in bad(down) and bad(dict(down, confidence=4, evidence=["76%", "9% above", "34% a year"])) == ""
    assert bad(down, pk=dict(PK, running_call="down")) == "", "a running overrule may be repeated"
    ended = [{"t": PK["t"] - 5 * DAY, "regime": "up", "dials": dial(), "call": "down", "call_until": PK["t"] - 2 * DAY}]
    assert "speak first" in bad(dict(down, confidence=5, evidence=["76%", "9% above", "34% a year"]), ended)


def test_the_judge_is_checked_and_a_full_review_is_filed():
    v = {"packet": PK["id"], "draft": M.digest(OK), "scores": {k: 4 for k in M.SCORES}, "verdict": "revise",
         "must_fix": [{"point": "ignores 34% funding", "fix": "name the cost"}], "one_line": "Good, explain funding."}
    assert M.check_verdict(v, OK, PK) == []
    assert M.check_verdict(dict(v, draft="x"), OK, PK) and M.check_verdict(dict(v, must_fix=[]), OK, PK) and M.check_verdict(dict(v, scores={"truth": 9}), OK, PK)
    assert M.check_answers(OK, v, OK) and M.check_answers(dict(OK, answers=[{"response": "reject", "because": "I disagree"}]), v, OK)
    turned = with_(dials=dict(fund.NEUTRAL, size=1.5), answers=[{"response": "reject", "because": "it costs 0.1% a day"}])
    assert M.check_answers(dict(turned, dials=OK["dials"]), v, OK) == [] and "must be the draft's" in M.check_answers(turned, v, OK)[0]
    assert M.check_answers(dict(turned, answers=[{"response": "accept", "because": "x"}]), v, OK) == [], "an accepted point may change the plan"
    assert "must be the draft's" in M.check_answers(with_(market={"call": "down", "why": "x"}), dict(v, verdict="pass", must_fix=[]), OK)[0]
    with tempfile.TemporaryDirectory() as d:
        d, keep = Path(d), {k: getattr(M, k) for k in ("TODAY", "DATA", "PLANS", "DECISIONS", "JOURNAL", "DESK_INDEX")}
        M.TODAY, M.DATA, M.JOURNAL, M.DESK_INDEX = d / "today", d / "data", d / "journal", d / "index.json"
        M.PLANS, M.DECISIONS = M.DATA / "plans.json", M.DATA / "decisions.jsonl"
        M.TODAY.mkdir()
        put = lambda n, x: (M.TODAY / f"{n}.json").write_text(json.dumps(x))

        def refused(word):
            try:
                M.submit()
            except SystemExit as e:
                return word in str(e)
            return False
        try:
            (M.TODAY / "packet.md").write_text(TEXT)
            call = with_(market={"call": "down", "why": "x"}, confidence=4, evidence=["76% broad", "9% above", "34% a year"], dials=dict(fund.NEUTRAL, trend=0.5))
            put("packet", dict(PK, t=M.now_ms())), put("draft", OK), put("verdict", v), put("final", call)
            assert refused("answers"), "a revise verdict without answers must not be filed"
            put("final", dict(call, answers=[{"point": "funding", "response": "accept", "because": "costs 0.1% a day"}]))
            M.submit()
            plans = json.loads(M.PLANS.read_text())
            assert plans[-1]["dials"]["trend"] == 0.5 and plans[-1]["call"] == "down" and refused("already filed")
            page = next(M.JOURNAL.glob("*.md"))
            assert "Fund manager" in page.read_text() and "\n\n**Plan:** Breakout x0.5" in page.read_text() and json.loads(M.DESK_INDEX.read_text())["days"]
            assert M.naveens_notes() == []
            page.write_text(page.read_text() + "Press harder when\nit rises.\n")
            assert M.naveens_notes() == [f"- **Naveen wrote on {page.stem}:** Press harder when it rises."]
            t0 = plans[-1]["t"]
            again = lambda days: M.running_call(M.decisions(), t0 + days * DAY)[0]
            assert [again(x) for x in (1, 2, 2.98, 3.01)] == ["down", "down", None, None], "three evenings, not a fourth that dies the same night"
            assert abs(M.decisions()[-1]["share"] - fund.risk(fund.compose("down", {"trend": 0.5})) / fund.risk(fund.compose("up", None, ["broad_rise"]))) < 1e-3, "an overrule counts as risk"
            # the next evening: the overrule goes on and keeps its end date; a blocked plan puts the fund on autopilot
            pk2 = dict(PK, id="next", t=M.now_ms(), running_call="down", running_until=plans[-1]["call_until"])
            nxt = with_(packet="next", market={"call": "down", "why": "x"})
            put("packet", pk2), put("draft", nxt), put("final", nxt), put("verdict", dict(v, packet="next", draft=M.digest(nxt), verdict="pass", must_fix=[]))
            M.submit()
            assert json.loads(M.PLANS.read_text())[-1]["call_until"] == plans[-1]["call_until"]
            third = dict(nxt, packet="third", dials=dict(fund.NEUTRAL, trend=1.25))
            put("packet", dict(pk2, id="third")), put("draft", third), put("final", dict(third, answers=[{"response": "accept", "because": "x"}]))
            put("verdict", dict(v, packet="third", draft=M.digest(third), verdict="block"))
            M.submit()
            last = json.loads(M.PLANS.read_text())[-1]
            assert last["dials"] == fund.NEUTRAL and last["call"] is None and len(M.DECISIONS.read_text().splitlines()) == 3
        finally:
            for k, x in keep.items():
                setattr(M, k, x)


def test_the_packet_measures_honestly():
    H, D = HOUR, DAY
    curve = [{"t": i * H, "eq": {"a": 100.0 + i}} for i in range(0, 200, 4)]
    assert abs(M.moves(curve, "a", 1, 196 * H) - (296 / 272 - 1)) < 1e-9 and M.moves(curve, "a", 30, 196 * H) is None and M.moves(curve, "b", 1, 0) is None
    pos = lambda side, stop, entry=100.0, opened=0: {"side": side, "stop": stop, "opened": opened, "entry": entry}
    s = {"updated": 40 * H, "engine_T": 40 * H, "marks": {"BTC": 100.0}, "positions": {"rel_value_14": {"BTC": pos(1, 101.0)}, "trend_2x": {"BTC": pos(-1, 105.0, 99.0, 38 * H)}},
         "trades": [{"strategy": "trend_2x", "side": "long", "asset": "BTC", "pnl": 12.5, "reason": "stop", "closed": 39 * H, "entry": 90.0, "exit": 100.5},
                    {"strategy": "rel_value_14", "side": "short", "asset": "BTC", "pnl": -3, "reason": "rebalance", "closed": 39 * H, "entry": 90.0, "exit": 140.0}]}
    did, odd = M.activity(s, 40 * H, candles=lambda *a, **k: bars([100.0] * 40, wick=0.01))
    assert "closed long BTC, 90 to 100.5" in did[0] and "opened short BTC at 99" in did[0] and "$12.50" in did[0]
    assert len(odd) == 2 and "past its stop" in odd[0] + odd[1] and "Strong vs Weak 14 closed BTC at 140" in odd[0] + odd[1]
    bs = bars([100 - 0.3 * i for i in range(200)], step=DAY)
    ms = M.market_state(bs)
    nxt = lambda c: fund.Regime(bs + [{"t": 200 * DAY, "o": c, "h": c, "l": c, "c": c, "v": 1}]).at(201 * DAY)
    assert nxt(ms["up_above"] * 1.001)["regime"] == "up" and nxt(ms["down_below"] * 0.999)["regime"] == "down"
    for c in (40.0, 60.0, 75.0, 90.0):
        a, b = nxt(c), M.if_close(ms, c)
        assert a["regime"] == b["regime"] and abs(a["avg100"] - b["avg100"]) < 1e-9 and abs(a["chg30_pct"] - b["chg30_pct"]) < 1e-9
    lo, hi = nxt(ms["stretched_at"] * 0.999), nxt(ms["stretched_at"] * 1.001)
    assert lo["price"] / lo["avg100"] < fund.PLAYS["stretched_fall"]["below"] < hi["price"] / hi["avg100"]


def test_only_facts_with_a_known_worth_are_shown():
    day = {"stable": 0.014, "us_price": -0.0011, "funds": -900.0, "retail": 2.3, "fear": 12}
    up, stretched = {"regime": "up", "price": 110, "avg100": 100}, {"regime": "down", "price": 60, "avg100": 100}
    rows, where = M.facts_table(day, up)
    assert where.startswith("a rising market, where its usual day is +0.93%") and len(rows) == 5 and "+0.61% a day | likely | 394" in rows[0] and "nothing" in rows[2] and "never measured" in rows[4]
    rows, where = M.facts_table(dict(day, stable=-0.01), stretched)
    assert where.startswith("a stretched fall") and len(rows) == 5 and sum("| nothing |" in x for x in rows) == 2 and "never measured" in rows[2] and M.facts_table({}, up)[0] == []
    assert "already in Trapped crowd" in M.facts_table({"fear": 12}, dict(stretched, price=90))[0][0]


def test_the_packet_says_what_each_line_would_do():
    ms = M.market_state(bars([100 - 0.2 * i for i in range(300)], step=DAY))
    ms = M.if_close(ms, 30.0)                                            # deep in a fall, with the crowd trapped
    out = M.switches(ms, dict(QUIET, retail=2.3, fear=12))
    assert len(out) == 3 and "Trapped crowd on, total size 2x" in out[0] and "sideways" in out[1] and "rising" in out[2]


def test_the_score_separates_judgement_from_size():
    d = lambda sh, auto, mgr: {"days": 1, "share": sh, "auto_pct": auto, "vs_auto_pct": mgr - auto}
    always_bigger = M.score([d(1.5, 2.0, 3.0), d(1.5, -1.0, -1.5), d(1.5, 4.0, 6.0)])
    assert abs(always_bigger["total"] - 2.5) < 1e-9 and abs(always_bigger["judgement"]) < 1e-9, "running bigger is not skill"
    well_timed = M.score([d(1.5, 2.0, 3.0), d(0.5, -1.0, -0.5)])
    assert abs(well_timed["share"] - 1) < 1e-9 and abs(well_timed["judgement"] - 1.5) < 1e-9 and M.score([])["judgement"] == 0


def test_two_bots_and_every_one_is_followed_and_watched():
    from lab import main
    assert sorted(main.ACTIVE) == ["rel_value_14", "trend_2x"] == sorted(d["bot"] for d in fund.SLEEVES.values()) == sorted(M.WATCH.values())
    new, = main.build(["BTC", "ETH"], {"rel_value_14": ["TAO"]})
    assert (new.name, new.p["lookback_d"], new.coins) == ("rel_value_14", 14, ["BTC", "ETH", "TAO"])
    assert set(main.RETIRED_V2) >= {"confluence", "rel_value"} and not set(main.RETIRED_V2) & set(main.ACTIVE)
    assert all("chart" not in p["dials"] for p in main.load_plans()) and len(main.load_plans()) >= 2, "the reviews filed before the change still count"
    assert set(fund.PLAYBOOK["up"]["sleeves"]) == set(fund.SLEEVES) == set(fund.DIALS) - {"size"}


def test_the_replay_is_loaded_once_and_leaves_the_bots_alone(tmp_path=None):
    import copy
    import tempfile
    from lab import engine, main
    H = engine.HOUR
    seed = {"from": 10 * H, "until": 20 * H, "accounts": {"fund_auto": engine.new_account(480)}, "curve": [{"t": t * H, "eq": {"fund_auto": 500 - t}} for t in range(10, 21)],
            "trades": [{"strategy": "fund_auto", "closed": 15 * H, "replayed": True}]}
    f = Path(tempfile.mkdtemp()) / "seed.json"
    f.write_text(json.dumps(seed))
    state = {"engine_T": 21 * H, "accounts": {"trend_2x": engine.new_account(700), "fund_auto": engine.new_account(5000)},
             "trades": [{"strategy": "trend_2x", "closed": 12 * H}, {"strategy": "fund_auto", "closed": 19 * H}],
             "curve": [{"t": t * H + 5, "eq": {"trend_2x": 700, "fund_auto": 5000}} for t in (5, 12, 20)]}
    late = dict(copy.deepcopy(state), engine_T=40 * H)
    main.seed_replay(state, f)
    assert state["accounts"]["fund_auto"]["cash"] == 480 and state["accounts"]["trend_2x"]["cash"] == 700
    assert [(t["strategy"], t["closed"] // H) for t in state["trades"]] == [("trend_2x", 12), ("fund_auto", 15)]
    assert [p["eq"].get("fund_auto") for p in state["curve"]] == [None, 488, 480] and all(p["eq"]["trend_2x"] == 700 for p in state["curve"])
    state["accounts"]["fund_auto"]["cash"] = 1
    main.seed_replay(state, f)
    assert state["accounts"]["fund_auto"]["cash"] == 1, "only once"
    main.seed_replay(late, f)
    assert "replay" not in late and late["replay_error"] and late["accounts"]["fund_auto"]["cash"] == 5000


def test_idea_settings_are_parsed_safely():
    keep = copy.deepcopy((fund.PLAYBOOK, fund.PLAYS))
    pb, plays, bots = fund_bt.changed(["up.size=2.5", "down.trend.side=both", "bot.rel_value.lookback_d=14", "play.lean_in=off", "play.broad_rise.breadth=0.6"])
    assert pb["up"]["size"] == 2.5 and pb["down"]["sleeves"]["trend"]["side"] == "both" and bots == {"rel_value": {"lookback_d": 14}}
    assert "lean_in" not in plays and plays["broad_rise"]["breadth"] == 0.6 and (fund.PLAYBOOK, fund.PLAYS) == keep, "today's rules stay as they are"
    line = fund.PLAYS["trapped_crowd"]["us_price"]
    assert len(fund_bt.neighbours(f"play.trapped_crowd.us_price={line * 1.5}")) == 2, "negative settings have neighbours too"
    assert fund_bt.neighbours("bot.rel_value.lookback_d=20") == ["bot.rel_value.lookback_d=17", "bot.rel_value.lookback_d=23"]
    for wrong in ("everything=1", "play.lean_in.typo=1", "play.nothing=off"):
        try:
            fund_bt.changed([wrong])
        except SystemExit:
            continue
        raise AssertionError(f"{wrong} must be refused")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
