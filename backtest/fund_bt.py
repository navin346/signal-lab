"""The fund's autopilot over six years, on coin lists nobody could have picked with hindsight.

Every day the bots may only trade the coins that were really the biggest that day (Coin Metrics market caps, dead coins
included): the trend rule the top 5, the chart reader the top 12 + gold, oil, Nasdaq, relative value the top 30. Same
strategy classes, same engine, same fees, slippage and funding as the live bots, and the live fund code itself.

  python -m backtest.fetch_bn --data CACHE                       # once: about 15-20 minutes
  python -m backtest.fund_bt --data CACHE                        # the bots, equal thirds, the playbook, the autopilot
  python -m backtest.fund_bt --data CACHE --set play.broad_rise.breadth=0.6                       # test one idea

--set changes
  the playbook   (up|sideways|down).size, (up|sideways|down).(trend|chart|strong_weak).(weight|side)
  a play         play.(broad_rise|trapped_crowd|stretched_fall|lean_in|rebound).(its trigger or dial), or play.NAME=off
  a bot's rule   bot.(trend|confluence|rel_value).PARAMETER
The changed autopilot runs next to today's and gets a verdict:
  REJECT  it made less in one of the two halves, or its worst drop is more than 5 points deeper
  WATCH   it passed, but the values next to it did not, or several changes were tested at once: probably luck. Paper only
  ADOPT   it passed and so did its neighbours"""
import argparse
import copy
import json
import math
import sys
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lab import engine, fund, ind, strategies as S  # noqa: E402
from lab.main import CONFLUENCE, PARAMS  # noqa: E402

HOUR, DAY = engine.HOUR, 24 * engine.HOUR
XYZ = ["xyz:GOLD", "xyz:CL", "xyz:XYZ100"]
FILES = {"xyz:GOLD": "xyz_GOLD", "xyz:CL": "xyz_CL", "xyz:XYZ100": "xyz_XYZ100"}


def ms(day):
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp() * 1000)


def load(path, ranks, top=45, pad=130):
    """Hourly candles per coin, only around the time it was in the top `top` (keeps memory in check)."""
    first, last = {}, {}
    for d, cs in ranks.items():
        for c in cs[:top]:
            first.setdefault(c, d)
            last[c] = d
    data = {}
    for c in sorted(first) + XYZ:
        f = Path(path) / f"h1_{FILES.get(c, c)}.json"
        if not f.exists():
            continue
        rows = json.loads(f.read_text())
        while rows and rows[-1][5] <= 0:                       # delisted coins keep printing flat candles
            rows.pop()
        if c in first:
            a, b = ms(first[c]) - pad * DAY, ms(last[c]) + 20 * DAY
            rows = [r for r in rows if a <= r[0] <= b]
        if len(rows) > 24 * 30:
            data[c] = [{"t": r[0], "o": r[1], "h": r[2], "l": r[3], "c": r[4], "v": r[5]} for r in rows]
    return data


def load_funding(path, coins):
    """Binance funding as a stand-in for Hyperliquid's, spread over the hours each payment covers."""
    tab = {}
    for c in coins:
        f = Path(path) / f"fund_{FILES.get(c, c)}.json"
        d = tab[c] = {}
        for t, iv, rate in (json.loads(f.read_text()) if f.exists() else []):
            iv, t = int(iv) or 8, int(t) // HOUR * HOUR
            for k in range(iv):
                d[t - (k + 1) * HOUR] = rate / iv
    return lambda c, t: tab.get(c, {}).get(t, 0.0)


class Biggest:
    """The n biggest coins by market cap on any day, as known the day before, with 40+ days of prices."""

    def __init__(self, ranks, data, n):
        span = {c: (b[0]["t"] + 40 * DAY, b[-1]["t"] + DAY) for c, b in data.items()}
        self.by = {}
        for d, cs in ranks.items():
            T = ms(d) + DAY
            self.by[T // DAY] = [c for c in cs if c in span and span[c][0] <= T <= span[c][1]][:n]
        self.last = max(self.by)

    def at(self, T):
        return self.by.get(min(T // DAY, self.last), [])


def _roll(x, n, sign):
    """max (sign 1) or min (-1) of the n values before each index."""
    out, dq = [None] * len(x), deque()
    for i, v in enumerate(x):
        while dq and dq[0] < i - n:
            dq.popleft()
        out[i] = x[dq[0]] if dq else None
        while dq and (x[dq[-1]] - v) * sign <= 0:
            dq.pop()
        dq.append(i)
    return out


class Trend(S.TATrend):
    """The live trend rule (Trend 2x at the fund's 3% risk) on the day's five biggest coins."""
    name = "trend"

    def __init__(self, coins, biggest, **kw):
        super().__init__(coins, **kw)
        self.big = biggest

    def prepare(self, data):                                    # as TATrend.prepare, with a faster rolling high / low
        for c in self.coins:
            if c in data and len(data[c]) >= 300:
                h4 = S.frame(data[c], 4)
                cl, n = [x["c"] for x in h4.b], self.p["slow"]
                self.d[c] = {"h4": h4, "f": cl, "s": cl, "atr": ind.atr(h4.b, 14), "adx": ind.adx(h4.b, 14)[0],
                             "hi": _roll([x["h"] for x in h4.b], n, 1), "lo": _roll([x["l"] for x in h4.b], n, -1)}

    def step(self, T, br, ctx):
        self.allowed = set(self.big.at(T))
        super().step(T, br, ctx)


class Chart(S.Confluence):
    """The live chart reader on the day's twelve biggest coins + gold, oil and the Nasdaq."""

    def __init__(self, coins, biggest, **kw):
        super().__init__(coins, **kw)
        self.big = biggest

    def step(self, T, br, ctx):
        ok, full = set(self.big.at(T)) | set(XYZ) | set(br.acct["positions"]), self.d
        self.d = {c: d for c, d in full.items() if c in ok}
        try:
            super().step(T, br, ctx)
        finally:
            self.d = full


class StrongWeak(S.RelativeValue):
    """The live relative-value bot on the day's thirty biggest coins (a held coin may leave the list, as live)."""

    def __init__(self, coins, biggest, **kw):
        super().__init__(coins, **kw)
        self.big, self.held = biggest, set()

    def _rebalance(self, T, br):
        self.held = set(br.acct["positions"])
        super()._rebalance(T, br)

    def scores(self, T):
        ok = set(self.big.at(T)) | self.held
        return {c: v for c, v in super().scores(T).items() if c in ok}


class Recorder(engine.Strategy):
    name, every_h, coins = "_rec", 24, []

    def __init__(self, accts):
        self.accts, self.rows = accts, []

    def step(self, T, br, ctx):
        self.rows.append((T, {n: engine.equity(a, br.px) for n, a in self.accts.items() if n != "_rec"}))


def fast_run(strategies, accounts, data, funding, t0, t1, log):
    """engine.run, but each hour only visits the coins an account actually holds. Same results (tests/test_fund.py)."""
    dur = {c: engine.bar_ms(b) for c, b in data.items()}
    order = {c: i for i, c in enumerate(data)}
    by, px = {}, {}
    for c, bars in data.items():
        for b in bars:
            end = b["t"] + dur[c]
            if end <= t0:
                px[c] = b["c"]
            else:
                by.setdefault(end, []).append((c, b))
    br = {s.name: engine.Broker(s.name, accounts[s.name], px, log) for s in strategies}
    T = t0 // HOUR * HOUR + HOUR
    while T <= t1:
        now = dict(by.get(T, ()))
        for c, b in now.items():
            px[c] = b["c"]
        for s in strategies:
            a = accounts[s.name]
            for c in sorted((c for c in set(a["positions"]) | set(a["orders"]) if c in now), key=order.get):
                br[s.name].on_bar(c, now[c], funding(c, now[c]["t"]), dur[c])
        for s in strategies:
            if (T // HOUR) % s.every_h == 0:
                s.step(T, br[s.name], {})
        T += HOUR


def day_signals(data, big30, funding, series):
    """The plays' readings on any past day, from what was known then: breadth of the top 30, BTC funding over 72 hours, and
    who was buying (fund.flows_at)."""
    close, days = {}, {}
    for c, b in data.items():
        close[c] = {x["t"] + HOUR: x["c"] for x in b if (x["t"] + HOUR) % DAY == 0}

    def signals(T):
        d = T // DAY * DAY
        if d not in days:
            up = n = 0
            for c in big30.at(d):
                x = [close[c][d - k * DAY] for k in range(50) if d - k * DAY in close[c]]
                if len(x) >= 40 and d in close[c]:
                    n += 1
                    up += close[c][d] > sum(x) / len(x)
            f = [funding("BTC", T - (k + 1) * HOUR) for k in range(72)]
            days[d] = dict(fund.flows_at(d, series), breadth=up / n if n >= 15 else None, funding=sum(f) / 72 * 24 * 365)
        return days[d]
    return signals


def simulate(path, variants, bot_params=None, start="2020-11-15", end=None, cash=500.0):
    """variants: {name: (playbook, plays), or a fixed plan with 'sleeves'}. Returns [(t, {name: equity})] and the accounts."""
    ranks = json.loads((Path(path) / "ranks.json").read_text())
    data = load(path, ranks)
    fnd = load_funding(path, data)
    crypto = [c for c in data if c not in XYZ]
    bp = bot_params or {}
    bots = [Trend(crypto, Biggest(ranks, data, 5), **{**PARAMS["ta_trend"], "risk_pct": 3.0, **bp.get("trend", {})}),
            Chart(crypto + XYZ, Biggest(ranks, data, 12), **{**CONFLUENCE, **bp.get("confluence", {})}),
            StrongWeak(crypto, Biggest(ranks, data, 30), **{**PARAMS["rel_value_14"], **bp.get("rel_value", {})})]
    sleeves = {"trend": {"bot": "trend", "coins": None, "scale": 1.0}, "chart": {"bot": "confluence", "coins": None, "scale": 1.0},
               "strong_weak": {"bot": "rel_value", "coins": None, "scale": 1.0}}
    accts, log, regime = {b.name: engine.new_account(cash) for b in bots}, [], fund.Regime(data["BTC"])
    src, signals = {b.name: accts[b.name] for b in bots}, day_signals(data, Biggest(ranks, data, 30), fnd, json.loads((Path(path) / "outside.json").read_text()))
    funds = []
    for n, v in variants.items():
        accts[n] = engine.new_account(cash)
        fn = (lambda T, day, v=v: v) if isinstance(v, dict) else fund.autopilot(regime, playbook=v[0], plays=v[1])
        funds.append(fund.Fund(n, list(data), src, log, fn, signals, sleeves=sleeves))
    rec = Recorder(accts)
    accts["_rec"] = engine.new_account(0.0)
    for b in bots:
        b.prepare(data)
    t1 = ms(end) if end else max(b[-1]["t"] for b in data.values()) // DAY * DAY
    fast_run(bots + funds + [rec], accts, data, fnd, ms(start), t1, log)
    return rec.rows, accts


def measure(rows, name, a=None, b=None):
    e = [r[1][name] for r in rows if (a or 0) <= r[0] <= (b or 1e18)]
    ret = [y / x - 1 for x, y in zip(e, e[1:])]
    m = sum(ret) / len(ret)
    sd = math.sqrt(sum((x - m) ** 2 for x in ret) / len(ret)) or 1e-9
    peak, dd = e[0], 0.0
    for x in e:
        peak = max(peak, x)
        dd = min(dd, x / peak - 1)
    return {"year": (e[-1] / e[0]) ** (365.25 / len(ret)) - 1 if e[-1] > 0 else -1.0, "drop": dd, "sharpe": m / sd * math.sqrt(365)}


def table(rows, names, mid="2023-11-15"):
    out = {}
    print(f"{'':16s} {'all: a year':>12s} {'worst drop':>11s} {'sharpe':>7s} | {'2020-23':>8s} {'drop':>6s} | {'2023-now':>8s} {'drop':>6s}")
    for n in names:
        r = out[n] = [measure(rows, n), measure(rows, n, b=ms(mid)), measure(rows, n, a=ms(mid))]
        print(f"{n:16s} {r[0]['year']:>+11.0%} {r[0]['drop']:>11.0%} {r[0]['sharpe']:>7.2f} | {r[1]['year']:>+8.0%} {r[1]['drop']:>6.0%} | "
              f"{r[2]['year']:>+8.0%} {r[2]['drop']:>6.0%}")
    return out


def changed(sets):
    """--set items -> (playbook, plays, bot parameters)."""
    pb, plays, bots = copy.deepcopy(fund.PLAYBOOK), copy.deepcopy(fund.PLAYS), {}
    for item in sets:
        key, val = item.split("=", 1)
        try:
            val = json.loads(val)
        except json.JSONDecodeError:
            pass
        k = key.split(".")
        if k[0] == "bot" and len(k) == 3 and k[1] in ("trend", "confluence", "rel_value"):
            bots.setdefault(k[1], {})[k[2]] = val
        elif k[0] == "play" and len(k) == 2 and k[1] in plays and val == "off":
            del plays[k[1]]
        elif k[0] == "play" and len(k) == 3 and k[2] in plays.get(k[1], {}):
            plays[k[1]][k[2]] = float(val)
        elif k[0] in pb and k[1:] == ["size"]:
            pb[k[0]]["size"] = float(val)
        elif k[0] in pb and len(k) == 3 and k[1] in fund.SLEEVES and k[2] in ("weight", "side"):
            pb[k[0]]["sleeves"][k[1]][k[2]] = val
        else:
            raise SystemExit(f"cannot set {key}")
    return pb, plays, bots


def passed(old, new):
    return new[1]["year"] > old[1]["year"] and new[2]["year"] > old[2]["year"] and new[0]["drop"] >= old[0]["drop"] - 0.05


def why_not(old, new):
    return "; ".join(x for x in (None if new[1]["year"] > old[1]["year"] else "made less in 2020-23",
                                 None if new[2]["year"] > old[2]["year"] else "made less in 2023-now",
                                 None if new[0]["drop"] >= old[0]["drop"] - 0.05 else "worst drop too much deeper") if x)


def current(key):
    """Today's value of a --set key."""
    k = key.split(".")
    if k[0] == "bot":
        return {"trend": dict(PARAMS["ta_trend"], risk_pct=3.0), "confluence": CONFLUENCE, "rel_value": PARAMS["rel_value_14"]}[k[1]].get(k[2])
    if k[0] == "play":
        return fund.PLAYS[k[1]].get(k[2]) if len(k) == 3 else None
    return fund.PLAYBOOK[k[0]]["size"] if k[1] == "size" else fund.PLAYBOOK[k[0]]["sleeves"][k[1]][k[2]]


def neighbours(item):
    """One value halfway back to today's and one half a step further, for a single numeric change."""
    key, val = item.split("=", 1)
    try:
        new, old = float(val), float(current(key))
    except (TypeError, ValueError):
        return []
    whole = isinstance(current(key), int) and new == int(new)
    out = []
    for x in ((old + new) / 2, new + (new - old) / 2):
        x = int(round(x)) if whole else round(x, 4)
        if x not in (old, new) and x * new > 0:
            out.append(f"{key}={x}")
    return out


def test(path, sets):
    """The changed autopilot, over six years."""
    pb, plays, bots = changed(sets)
    rows, _ = simulate(path, {"changed": (pb, plays)}, bots)
    return [measure(rows, "changed"), measure(rows, "changed", b=ms("2023-11-15")), measure(rows, "changed", a=ms("2023-11-15"))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--set", action="append", default=[])
    a = ap.parse_args()
    if not a.set:
        rows, _ = simulate(a.data, {"equal": fund.EQUAL, "playbook": (fund.PLAYBOOK, {}), "autopilot": (fund.PLAYBOOK, fund.PLAYS)})
        table(rows, ["trend", "confluence", "rel_value", "equal", "playbook", "autopilot"])
        return
    show = lambda n, r: print(f"{n:42s} {r[0]['year']:+6.0%} a year, worst drop {r[0]['drop']:4.0%}, sharpe {r[0]['sharpe']:.2f} | "
                              f"2020-23 {r[1]['year']:+5.0%} | 2023-now {r[2]['year']:+5.0%}", flush=True)
    old = test(a.data, [])
    show("today", old)
    new = test(a.data, a.set)
    show(" ".join(a.set), new)
    if not passed(old, new):
        print("REJECT:", why_not(old, new))
        return
    if len(a.set) > 1:
        print("WATCH: it passed, but several changes at once can hide a lucky one. Test each on its own.")
        return
    near = {n: test(a.data, [n]) for n in neighbours(a.set[0])}
    for n, r in near.items():
        show("  next to it: " + n, r)
    if near and not all(r[0]["year"] > old[0]["year"] for r in near.values()):
        print("WATCH: it passed, but the values next to it did not. Probably luck: paper only.")
    else:
        print("ADOPT" + ("" if near else " (no neighbours to check)") + ": more money in both halves, worst drop within 5 points.")


if __name__ == "__main__":
    main()
