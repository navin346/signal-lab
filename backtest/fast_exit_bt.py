"""Should Snowball react within the hour when the reason for a trade is gone? Two rules, written down before the first run (Dec 24, 2026).

  python -m backtest.fast_exit_bt --data CACHE            # CACHE from backtest/fetch_bn.py

A. Fast market switch. Today the market (rising / sideways / falling) is read once a day at 5:30 AM India time. Here it is
   also read every hour: if BTC has crossed the line that decides it by more than `buffer`, the new market counts at once, until
   the next daily close decides again. `full` switches the whole plan; `exit` only closes or shrinks, it never adds.
B. Coin jump. If a coin has moved against our trade by more than `k` of its own normal days within 24 hours (counted from the
   entry if that is later), the fund closes that coin. `gone`: until the bot opens a new trade in it. `day`: until the next
   daily close. The trigger is the coin's move, never the size of our own loss.

Same engine, costs and coin lists as backtest/fund_bt.py. A rule is adopted only by fund_bt's own test: more money in both
halves, the worst fall at most 5 points deeper, and its neighbours pass too."""
import argparse
import json
import math
import random
from pathlib import Path

from backtest import fund_bt as F
from lab import engine, fund
from lab.main import PARAMS

HOUR, DAY = F.HOUR, F.DAY


class Prices:
    """Hourly closes by the time they were known, and each coin's normal day (30-day standard deviation of daily moves)."""

    def __init__(self, data):
        self.c = {c: {b["t"] + HOUR: b["c"] for b in bars} for c, bars in data.items()}
        self.sd = {}

    def normal_day(self, coin, T):
        d = T // DAY * DAY
        if (coin, d) not in self.sd:
            x = [self.c[coin].get(d - k * DAY) for k in range(31)]
            r = [a / b - 1 for a, b in zip(x, x[1:]) if a and b]
            self.sd[coin, d] = math.sqrt(sum(v * v for v in r) / len(r)) if len(r) >= 20 else None
        return self.sd[coin, d]


def fast_plan(regime, prices, buffer, how):
    """The autopilot, but the market is also read every hour. Once switched it stays switched until the next daily close."""
    st = {"day": None, "r": None, "n": 0}
    slow = fund.autopilot(regime)

    def plan(T, day):
        r = regime.at(T)
        if not r:
            return None
        if st["day"] != r["t"]:
            st.update(day=r["t"], r=None)
        px, avg, then = prices.c["BTC"].get(T), r["avg100"], r["price"] / (1 + r["chg30_pct"] / 100)
        if st["r"] is None and T % DAY and px:
            # a line only counts as crossed when the price is past it by the buffer; otherwise it keeps its reading at the close
            side = lambda line: px > line * (1 - buffer) if r["price"] > line else px > line * (1 + buffer)
            above, higher = side(avg), side(then)
            name = "up" if above and higher else "down" if not above and not higher else "sideways"
            if name != r["regime"]:
                st["r"] = dict(r, regime=name, price=px)
                st["n"] += 1
        if st["r"] is None:
            return slow(T, day)
        new = fund.compose(st["r"]["regime"], None, fund.active_plays(st["r"], day))
        if how == "full":
            return new
        old = slow(T, day)                                       # exit: the smaller of the two, and only sides both allow
        out = {"regime": new["regime"], "by": "fast", "plays": new["plays"], "size": 1.0, "sleeves": {}}
        for k in old["sleeves"]:
            a, b = old["sleeves"][k], new["sleeves"][k]
            sides = set(fund.SIDES[a["side"]]) & set(fund.SIDES[b["side"]])
            side = {(-1, 1): "both", (1,): "long", (-1,): "short", (): "off"}[tuple(sorted(sides))]
            out["sleeves"][k] = {"weight": min(a["weight"] * old["size"], b["weight"] * new["size"]), "side": side}
        return out
    plan.st = st
    return plan


class JumpFund(fund.Fund):
    """The fund with rule B. slip: how much worse than the hour's close a jump exit is filled. late: hours until it is filled.
    chance: instead of the rule, close a held coin at random with this chance an hour (the comparison: is the timing worth anything?)."""

    def __init__(self, *a, prices=None, k=3.0, back="gone", slip=0.0002, late=0, chance=None, seed=0, **kw):
        super().__init__(*a, **kw)
        self.prices, self.k, self.back, self.slip, self.n, self.saved = prices, k, back, slip, 0, []
        self.late, self.chance, self.rng, self.due, self.hours = late, chance, random.Random(seed), {}, 0

    def _want_k(self, br, sleeve, bot, coin, side, plan):
        b = br.acct["mem"].get("blocked", {}).get(f"{sleeve}|{coin}")
        p = self.src[bot]["positions"].get(coin)
        if b is not None and p and p["opened"] == b:
            return 0.0
        return super()._want_k(br, sleeve, bot, coin, side, plan)

    def _step(self, T, br):
        mem = br.acct["mem"]
        blocked = mem.setdefault("blocked", {})
        if self.back == "day" and T % DAY == 0 and blocked:
            blocked.clear()
            mem["plan_key"] = None
        super()._step(T, br)
        for key, h in list(mem["held"].items()):
            p, x = self.src[h["bot"]]["positions"].get(h["coin"]), self.prices.c[h["coin"]]
            sd, now = self.prices.normal_day(h["coin"], T), x.get(T)
            if not p or not sd or not now:
                continue
            self.hours += 1
            then = h["entry"] if T - h["opened"] < DAY else x.get(T - DAY)
            hit = then and -h["side"] * (now / then - 1) > self.k * sd if self.chance is None else self.rng.random() < self.chance
            if hit and self.late:
                self.due.setdefault((key, p["opened"]), T + self.late * HOUR)
            due = self.due.get((key, p["opened"]))
            if due is not None and T >= due:
                del self.due[key, p["opened"]]
            if hit and not self.late or due is not None and T >= due:
                blocked[key] = p["opened"]
                self.n += 1
                self.saved.append((T, h["coin"], h["side"], now))
                self._close_part(br, key, h["qty"], now * (1 - h["side"] * self.slip), T, "jump against us")


def simulate(path, specs, start="2020-11-15"):
    """specs: {name: {} | {"buffer", "how"} and / or {"k", "back", "slip"}}."""
    ranks = json.loads((Path(path) / "ranks.json").read_text())
    data = F.load(path, ranks)
    fnd, prices = F.load_funding(path, data), Prices(data)
    crypto = [c for c in data if c not in F.XYZ]
    bots = [F.Trend(crypto, F.Biggest(ranks, data, 5), **{**PARAMS["ta_trend"], "risk_pct": 3.0}),
            F.StrongWeak(crypto, F.Biggest(ranks, data, 30), **PARAMS["rel_value_14"])]
    sleeves = {"trend": {"bot": "trend", "coins": None, "scale": 1.0}, "strong_weak": {"bot": "rel_value", "coins": None, "scale": 1.0}}
    accts, log, regime = {b.name: engine.new_account(500.0) for b in bots}, [], fund.Regime(data["BTC"])
    src = dict(accts)
    signals = F.day_signals(data, F.Biggest(ranks, data, 30), fnd, json.loads((Path(path) / "outside.json").read_text()))
    funds, plans = {}, {}
    for n, s in specs.items():
        accts[n] = engine.new_account(500.0)
        plans[n] = fast_plan(regime, prices, s["buffer"], s["how"]) if "how" in s else fund.autopilot(regime)
        args = (n, list(data), src, log, plans[n], signals)
        jump = {x: s[x] for x in ("k", "back", "slip", "late", "chance", "seed") if x in s}
        funds[n] = JumpFund(*args, sleeves=sleeves, prices=prices, **jump) if "k" in s else fund.Fund(*args, sleeves=sleeves)
    rec = F.Recorder(accts)
    accts["_rec"] = engine.new_account(0.0)
    for b in bots:
        b.prepare(data)
    F.fast_run(bots + list(funds.values()) + [rec], accts, data, fnd, F.ms(start), max(b[-1]["t"] for b in data.values()) // DAY * DAY, log)
    bad = {n: f.error for n, f in funds.items() if f.error}
    assert not bad, bad
    count = {n: (plans[n].st["n"] if hasattr(plans[n], "st") else 0) + getattr(funds[n], "n", 0) for n in specs}
    return rec.rows, count, funds, prices, log


SPECS = {"today": {}}
SPECS.update({f"A {h} {b:.0%}": {"buffer": b, "how": h} for h in ("full", "exit") for b in (0.0, 0.01, 0.02, 0.03, 0.05)})
SPECS.update({f"B {w} {k}": {"k": float(k), "back": w} for w in ("gone", "day") for k in (2, 3, 4, 5)})

STRESS = {"today": {}}                                          # trying to break the one that looked best: B day 4
STRESS.update({f"B day {k}": {"k": k, "back": "day"} for k in (3.0, 3.25, 3.5, 3.75, 4.0, 4.25, 4.5, 4.75, 5.0)})
STRESS.update({f"fill -{x:.1%}": {"k": 4.0, "back": "day", "slip": x} for x in (0.003, 0.005, 0.01, 0.02)})
STRESS.update({f"{x}h late": {"k": 4.0, "back": "day", "late": x} for x in (1, 2, 3, 6)})
CHANCE = {"today": {}}
CHANCE.update({f"random {i}": {"k": 4.0, "back": "day", "chance": 131 / 446_965, "seed": i} for i in range(100)})          # as many exits as B day 4 made, at any held hour
SETS = {"first": SPECS, "stress": STRESS, "random": CHANCE}


def show(rows, count, names):
    old = [F.measure(rows, "today"), F.measure(rows, "today", b=F.ms("2023-11-15")), F.measure(rows, "today", a=F.ms("2023-11-15"))]
    print(f"{'':14s} {'times':>6s} {'a year':>8s} {'worst':>6s} {'2020-23':>8s} {'2023-26':>8s}  verdict")
    for n in names:
        r = [F.measure(rows, n), F.measure(rows, n, b=F.ms("2023-11-15")), F.measure(rows, n, a=F.ms("2023-11-15"))]
        v = "" if n == "today" else "passed" if F.passed(old, r) else F.why_not(old, r)
        print(f"{n:14s} {count[n]:6d} {r[0]['year']:+8.0%} {r[0]['drop']:6.0%} {r[1]['year']:+8.0%} {r[2]['year']:+8.0%}  {v}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--part", default="0/1", help="i/n: only every n-th variant, to run several at once")
    ap.add_argument("--which", default="first", choices=list(SETS))
    a = ap.parse_args()
    specs = SETS[a.which]
    i, n = map(int, a.part.split("/"))
    names = ["today"] + [x for x in specs if x != "today"][i::n]
    rows, count, *_ = simulate(a.data, {x: specs[x] for x in names})
    show(rows, count, names)


if __name__ == "__main__":
    main()
