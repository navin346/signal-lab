"""Sarathi's Fund and Strong vs Weak 14, replayed from November 22 to December 22, 2026 as $500 accounts.

Both were built on December 22, so their month before that day is a replay, not a live record. It is as close to live as it can get:
- Breakout and Signal Vote are not simulated. Their real paper trades (same hours, prices and sizes) are read from the live log.
- Strong vs Weak 14 runs the live strategy code on Hyperliquid's hourly prices and the top-30 list the lab really used on each day.
- The fund runs the live fund code with the readings that were public at each daily close.
- Sarathi did not exist yet, so his dials are at 1: this is what the fixed rules would have done, not his judgement.
A check runs along: Strong vs Weak 7 is replayed the same way from its saved state and compared with its real trades.

  python -m backtest.replay_fund --pages GH_PAGES_CLONE --cache DIR --out lab/seed_fund.json"""
import argparse
import copy
import io
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lab import engine, fund, market, strategies as S, universe  # noqa: E402
from lab.main import PARAMS, load_plans  # noqa: E402

HOUR, DAY = engine.HOUR, 24 * engine.HOUR
T0 = int(datetime(2026, 11, 22, tzinfo=timezone.utc).timestamp() * 1000)
SEEDED = ["rel_value_14"] + fund.BOOKS


class Recorded(engine.Strategy):
    """A bot whose real trades are played back from the live log."""
    every_h, coins = 1, []

    def __init__(self, name, state, acct, log):
        self.name, self.acct, self.log = name, acct, log
        self.done = sorted((t for t in state["trades"] if t["strategy"] == name), key=lambda t: t["closed"])
        self.open = [dict(p, asset=c) for c, p in state["accounts"][name]["positions"].items()]

    def step(self, T, br, ctx):
        pos = {}
        for t in self.done:
            if t["opened"] <= T < t["closed"]:
                p = pos.setdefault(t["asset"], {"side": 1 if t["side"] == "long" else -1, "qty": 0.0, "entry": t["entry"], "opened": t["opened"]})
                p["qty"] += t["qty"]
        for q in self.open:
            if q["opened"] <= T:
                p = pos.setdefault(q["asset"], {"side": q["side"], "qty": 0.0, "entry": q["entry"], "opened": q["opened"]})
                p["qty"] += q["qty"]
        self.acct["positions"].clear()
        self.acct["positions"].update(pos)
        self.acct["cash"] = 500 + sum(t["pnl"] for t in self.done if t["closed"] <= T)
        self.log.extend(copy.deepcopy([t for t in self.done if t["closed"] == T and T > T0]))


def cached(cache, name, fn):
    f = Path(cache) / f"{name.replace(':', '_')}.json"
    if not f.exists():
        f.write_text(json.dumps(fn()))
    return json.loads(f.read_text())


def funding(c):
    out, a = {}, T0 - 5 * DAY
    while a < time.time() * 1000:
        j = market._post({"type": "fundingHistory", "coin": c, "startTime": a})
        time.sleep(0.4)
        if not j:
            break
        out.update({str(x["time"] // HOUR * HOUR): float(x["fundingRate"]) for x in j})
        if len(j) < 400:
            break
        a = j[-1]["time"] + 1
    return out


def outside():
    """The daily outside facts, with the same sources and definitions as fund.read_series, for the whole month."""
    ua = {"User-Agent": "Mozilla/5.0"}
    get = lambda u, **p: requests.get(u, params=p or None, timeout=40, headers=ua)
    out = {"stable": {fund.iso(int(p["date"]) * 1000): p["totalCirculatingUSD"]["peggedUSD"]
                      for p in get("https://stablecoins.llama.fi/stablecoincharts/all").json()[-60:]},
           "fear": {fund.iso(int(p["timestamp"]) * 1000): int(p["value"]) for p in get("https://api.alternative.me/fng/", limit=60).json()["data"]},
           "us_price": {}, "retail": {}}
    for k in range(-3, 32):
        T = T0 + k * DAY
        if T + DAY > time.time() * 1000:
            break
        iso = lambda x: datetime.fromtimestamp(x / 1000, timezone.utc).isoformat()
        us = {int(x[0]) * 1000: float(x[4]) for x in get("https://api.exchange.coinbase.com/products/BTC-USD/candles", granularity=3600,
                                                         start=iso(T), end=iso(T + 23 * HOUR)).json()}
        w = {int(x[0]) * 1000: float(x[2]) for x in get("https://api.gateio.ws/api/v4/spot/candlesticks", currency_pair="BTC_USDT", interval="1h",
                                                        **{"from": T // 1000, "to": (T + 23 * HOUR) // 1000}).json()}
        x = [us[t] / w[t] - 1 for t in us if t in w]
        if len(x) >= 18:
            out["us_price"][fund.iso(T)] = sum(x) / len(x)
        r = get(f"https://data.binance.vision/data/futures/um/daily/metrics/BTCUSDT/BTCUSDT-metrics-{fund.iso(T)}.zip")
        if r.ok:
            out["retail"][fund.iso(T)] = fund.last_ratio(r.content)
        time.sleep(0.2)
    return out


def main():
    ap = argparse.ArgumentParser()
    for k in ("--pages", "--cache", "--out"):
        ap.add_argument(k, required=True)
    a = ap.parse_args()
    Path(a.cache).mkdir(parents=True, exist_ok=True)
    state = json.loads((Path(a.pages) / "data" / "state.json").read_text())
    end = state["engine_T"]
    back = {f.stem[6:]: json.loads(f.read_text()) for f in sorted((Path(a.pages) / "data" / "backups").glob("state-*.json"))}
    first = min(back)
    lists = {d: back.get(d, back[first])["top30"] for d in (fund.iso(T) for T in range(T0, end + 1, DAY))}
    coins = sorted({c for x in lists.values() for c in x} | set(universe.DIRECTIONAL) | {c for x in back.values() for c in x["accounts"]["rel_value"]["positions"]})
    data = {}
    for c in coins:
        x = cached(a.cache, f"c_{c}", lambda: market.candles(c, 24 * (200 if c == "BTC" else 90), "1h", pause=0.5))
        data[c] = [b for b in x if b["t"] + HOUR <= end]
    rates = {c: cached(a.cache, f"f_{c}", lambda: funding(c)) for c in coins}
    series = cached(a.cache, "outside", outside)
    rate = lambda c, t: rates[c].get(str(t), 0.0)
    print(f"{len(coins)} coins, {fund.iso(T0)} to {datetime.fromtimestamp(end / 1000, timezone.utc)}; lists that changed: {sum(lists[x] != lists[y] for x, y in zip(list(lists), list(lists)[1:]))}")

    def signals(T):
        T = T // DAY * DAY
        if fund.iso(T) in state["fund_signals"]:                # what the live run itself read that day
            return state["fund_signals"][fund.iso(T)]
        up = n = 0
        for c in lists[fund.iso(T)]:
            x = [b["c"] for b in data[c] if (b["t"] + HOUR) % DAY == 0 and b["t"] + HOUR <= T][-50:]
            if len(x) >= 40:
                n, up = n + 1, up + (x[-1] > sum(x) / len(x))
        f = [r for t, r in rates["BTC"].items() if T - 72 * HOUR <= int(t) < T]
        return dict(fund.flows_at(T, series), breadth=up / n if n >= 15 else None, funding=sum(f) / len(f) * 24 * 365 if f else None)

    def run(name, acct, t_from, others=(), accts=None, log=None, curve=None):
        """One relative-value bot, day by day, with that day's coin list and the 20 days of prices the live bot gets."""
        accts, log = accts if accts is not None else {}, log if log is not None else []
        accts[name] = acct
        T = t_from
        while T < end:
            nxt = min(end, (T + HOUR) // DAY * DAY + DAY - HOUR)
            day = fund.iso(T + HOUR)
            b = S.RelativeValue(list(dict.fromkeys(lists[day] + list(acct["positions"]))), **PARAMS[name])
            b.name = name
            b.prepare({c: x if c in universe.DIRECTIONAL else [q for q in x if q["t"] >= T - 480 * HOUR] for c, x in data.items()})
            part = {c: [q for q in x if T - 48 * HOUR <= q["t"] < nxt] for c, x in data.items()}
            engine.run([*others[:2], b, *others[2:]], accts, {c: x for c, x in part.items() if len(x) > 1}, rate, T, nxt, log, curve=curve, curve_every_h=1)
            T = nxt
        return log

    # ---- the check: Strong vs Weak 7 from its saved state against what it really did
    s0 = back[first]
    log7 = run("rel_value", copy.deepcopy(s0["accounts"]["rel_value"]), s0["engine_T"])
    key = lambda t: (t["asset"], t["side"], t["opened"], t["closed"])
    real = {key(t): t for t in state["trades"] if t["strategy"] == "rel_value" and t["closed"] > s0["engine_T"]}
    mine = {key(t): t for t in log7}
    print(f"check, Strong vs Weak 7: {len(real)} real trades, {len(mine)} replayed, {len(set(real) & set(mine))} identical in coin, side and hours; "
          f"money {sum(t['pnl'] for t in real.values()):+.2f} real, {sum(t['pnl'] for t in mine.values()):+.2f} replayed")
    print("  only real:", sorted(set(real) - set(mine))[:6], "\n  only replayed:", sorted(set(mine) - set(real))[:6])

    # ---- the replay
    log, curve, accts = [], [], {"trend_2x": engine.new_account(500), "confluence": engine.new_account(500)}
    accts["rel_value_14"] = engine.new_account(500)
    rec = [Recorded(n, state, accts[n], log) for n in ("trend_2x", "confluence")]
    for n in fund.BOOKS:
        accts[n] = engine.new_account(fund.START)
    books = fund.books({n: accts[n] for n in ("trend_2x", "confluence", "rel_value_14")}, coins, data["BTC"], log, load_plans(), signals)
    run("rel_value_14", accts["rel_value_14"], T0 - HOUR, [*rec, *books], accts, log, curve)
    assert not any(b.error for b in books), [b.error for b in books]
    for t in log:
        t["replayed"] = True
    out = {"from": T0, "until": end, "accounts": {n: accts[n] for n in SEEDED}, "trades": [t for t in log if t["strategy"] in SEEDED],
           "curve": [{"t": p["t"], "eq": {n: p["eq"][n] for n in SEEDED}} for p in curve]}
    Path(a.out).write_text(json.dumps(out, separators=(",", ":")))
    live = {n: state["curve"][-1]["eq"][n] for n in ("trend_2x", "confluence")}
    print("money at the end:", curve[-1]["eq"], "| the live page says", live)
    last = None
    for T in range(T0, end + 1, DAY):
        p = next(p for p in curve if p["t"] == T)
        r = books[0].plan_fn(T, {}) or {}
        print(fund.iso(T), r.get("regime"), {k: (round(v, 3) if v is not None else None) for k, v in signals(T).items()}, p["eq"])
    print("trades:", {n: sum(t["strategy"] == n for t in log) for n in SEEDED})


if __name__ == "__main__":
    main()
