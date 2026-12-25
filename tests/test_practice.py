"""Practice calls (manager/practice.py): python -m pytest tests/test_practice.py"""
import copy
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from manager import practice as P  # noqa: E402
from manager import run as M  # noqa: E402

H, D = P.HOUR, P.DAY
T0 = 1_800_000_000_000 // D * D + 15 * H + 600_000          # ten past: a call counts from the next full hour
START = T0 // H * H + H
A = {"coin": "NEAR", "side": -1, "bot": "rel_value_14", "opened": 5, "qty": 10.0}
B = dict(A, coin="HBAR")
PK = {"id": "x", "t": T0, "held": {"NEAR": dict(A, entry=2.0, value=20.0, called=False), "HBAR": dict(B, entry=1.0, value=10.0, called=False)}}


def prices(**kw):
    """candles() where each coin costs 100 at the start and moves in a line by the given share a day."""
    def candles(coin, n, interval):
        return [{"t": START + (k - 1) * H, "c": 100 * (1 + kw[coin] * k / 24)} for k in range(24 * 12)]
    return candles


free = lambda c, n: []


def state(now, pos, trades=()):
    return {"updated": now, "engine_T": now, "positions": {"rel_value_14": {p["coin"]: dict(p, entry=1) for p in pos}}, "trades": list(trades), "marks": {}}


def trade(x, day, exit, qty):
    return {"strategy": x["bot"], "asset": x["coin"], "opened": x["opened"], "closed": START + int(day * D), "exit": exit, "qty": qty}


def test_a_call_is_scored_against_leaving_the_trade_alone():
    up, now = prices(NEAR=0.02), START + 3 * D
    r = P.result(A, T0, state(now, [A]), now, up, free)
    assert abs(r[0] - 6) < 1e-9 and not r[1], "a short closed before a 6% rise saved 6%, still running"
    r = P.result(A, T0, state(START + 9 * D, [A]), START + 9 * D, up, free)
    assert abs(r[0] - 14) < 1e-9 and r[1], "it stops counting after 7 days"
    assert abs(P.result(dict(A, side=1), T0, state(now, [dict(A, side=1)]), now, up, free)[0] + 6) < 1e-9, "a long would have made 6%"
    paid = lambda c, n: [(START + k * H, 0.0001) for k in range(1, 73)]
    assert abs(P.result(A, T0, state(now, [A]), now, up, paid)[0] - (6 - 0.72)) < 1e-9, "the short was paid funding: closing gives that up"
    assert P.result(A, T0, state(START, [A]), START, up, free) is None, "nothing to score in the first hour"


def test_the_bots_own_exits_end_the_count():
    now, up = START + 5 * D, prices(NEAR=0.02)
    assert P.result(A, T0, state(now, [], [trade(A, 1, 110, 10)]), now, up, free) == (10.000000000000009, True)
    half = P.result(A, T0, state(now, [dict(A, qty=5)], [trade(A, 1, 104, 5)]), now, up, free)
    assert abs(half[0] - (0.5 * 4 + 0.5 * 10)) < 1e-9 and not half[1], "a half closed at 104, the other half runs at 110"
    assert P.result(A, T0, state(now, []), now, up, free) is None, "the trade vanished without a record: never guess"
    assert P.result(A, T0, state(now, [dict(A, opened=99)]), now, up, free) is None, "a new trade in the coin is another trade"
    assert P.result(A, T0, state(now, [], [dict(trade(A, 0, 110, 10), closed=START - H // 2)]), now, up, free) == (0.0, True), "out before the call could count"
    lag = dict(state(now, [A]), engine_T=START + 2 * D)
    assert abs(P.result(A, T0, lag, now, up, free)[0] - 4) < 1e-9, "only as far as the bots' own clock"


def test_edge_takes_the_market_out():
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "practice.json"
        P.file([{"coin": "NEAR", "broken": "b", "wrong_if": "w"}], PK, T0, f)
        now = START + 8 * D
        same = P.update(P.load(f), state(now, [A, B]), now, prices(NEAR=0.01, HBAR=0.01), free)[0]
        assert same["done"] and abs(same["made_pct"] - 7) < 1e-9 and same["edge_pct"] == 0 and same["made_usd"] == 1.4, "everything rose: no skill"
        good = P.update(P.load(f), state(now, [A, B]), now, prices(NEAR=0.02, HBAR=0.0), free)[0]
        assert good["edge_pct"] == 7
        keep = copy.deepcopy(good)
        assert P.update([good], state(now + D, []), now + D, prices(NEAR=1, HBAR=1), free) == [keep], "a finished call never changes"

        def dead(*a):
            raise OSError
        assert "made_pct" not in P.update(P.load(f), state(now, [A, B]), now, dead, free)[0], "a dead source: no result, no crash"


def test_the_bar():
    call = lambda m, e=1.0: {"done": True, "made_pct": m, "edge_pct": e, "made_usd": m / 10}
    assert not P.tally([call(2)] * 29)["earned"] and P.tally([call(2)] * 30)["earned"]
    assert not P.tally([call(2, -1)] * 30)["earned"], "no better than closing anything"
    assert not P.tally([call(40)] * 3 + [call(-0.5)] * 27)["earned"], "three lucky ones are not a skill"
    assert "ask Naveen" in P.line([call(2)] * 30) and "stays practice" in P.line([call(-2)] * 30) and "No practice calls" in P.line([])


def test_calls_are_checked():
    c = {"coin": "NEAR", "broken": "It rose 18.4% in 14 days", "wrong_if": "below 2.10"}
    text = "| short NEAR | +18.4% | 14 days"
    bad = lambda calls, pk=PK, draft=None, news=(): " ".join(M.check_practice({"practice": calls, "news": list(news)}, pk, text, draft))
    assert bad([]) == "" and bad([c]) == "" and "missing" in " ".join(M.check_practice({}, PK, text))
    assert "doesn't hold BTC" in bad([dict(c, coin="BTC")]) and "called twice" in bad([c, c]) and "at most 2" in bad([c] * 3)
    assert "already has a call" in bad([c], dict(PK, held={"NEAR": dict(PK["held"]["NEAR"], called=True)}))
    assert "not in the packet: 77" in bad([dict(c, broken="It rose 77%")]) and "needs a number" in bad([dict(c, broken="It feels strong")])
    item = lambda what: {"what": what, "date": "January 4", "sources": ["https://a.com/1", "https://b.com/2"]}
    assert bad([dict(c, broken="Its main exchange listed it")], news=[item("Near was listed")]) == ""
    assert "names NEAR" in bad([dict(c, broken="Its main exchange listed it")], news=[item("Bitcoin rose")])
    assert bad([], draft={"practice": [c]}) == "" and "never add" in bad([c], draft={"practice": []}) and "never add" in bad([dict(c, wrong_if="x")], draft={"practice": [c]})


def test_a_broken_record_is_not_an_empty_one():
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "practice.json"
        assert P.load(f) == []
        f.write_text("{oops")
        try:
            P.load(f)
        except ValueError:
            return
        raise AssertionError("the count restarted in silence")
