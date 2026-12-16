"""Would the Desk's playbook have helped the bots? Rules-only replay of its book-50% setups on the bots' real trades.
  python backtest/desk_replay.py STATE_JSON   (state.json from the gh-pages branch)"""
import json, sys, time, datetime as dt
from collections import defaultdict
sys.path.insert(0, "/home/user/signal-lab")
import requests
from lab import market
H, DAY = 3_600_000, 86_400_000
st = json.load(open(sys.argv[1]))
T0 = st["v2_started"]; NOW = st["last_tick"]
BOTS = ["trend_2x", "rel_value", "confluence"]
# ---- market history: Gate BTC hourly (price, open interest, liquidations, funding) and BTC daily for ATR/EMA
gate = {}
f = T0 // 1000 - 2 * 86400
while f < NOW // 1000:
    for x in requests.get("https://api.gateio.ws/api/v4/futures/usdt/contract_stats", params={"contract": "BTC_USDT", "interval": "1h", "from": f, "limit": 100}, timeout=30).json():
        gate[x["time"] * 1000] = x
    f += 100 * 3600; time.sleep(0.2)
d1 = market.candles("BTC", 120, "1d", pause=0.2)
def daily_ctx(t):
    bars = [b for b in d1 if b["t"] + DAY <= t]
    cl = [b["c"] for b in bars]; k = 2 / 21; e = cl[0]
    for v in cl: e += k * (v - e)
    tr = [max(b["h"] - b["l"], abs(b["h"] - a["c"]), abs(b["l"] - a["c"])) for a, b in zip(bars, bars[1:])][-14:]
    return e, sum(tr) / len(tr)
def signals(T):
    """Market state at a Desk review time T, from data known at T."""
    h = T // H * H - H
    a, b = gate.get(h), gate.get(h - 24 * H)
    if not a or not b: return set(), {}
    win = [gate[h - k * H] for k in range(24) if h - k * H in gate]
    dp = a["mark_price"] / b["mark_price"] - 1
    doi = a["open_interest_usd"] / b["open_interest_usd"] - 1
    ll, sl = sum(x["long_liq_usd"] for x in win), sum(x["short_liq_usd"] for x in win)
    fund = float(a.get("last_funding_rate") or 0) * 3 * 365 * 100          # Gate funding is per 8h
    ema, atr = daily_ctx(T)
    stretch = (a["mark_price"] - ema) / atr
    sig = set()
    if dp <= -0.04 and doi < 0 and ll >= 3 * max(sl, 1): sig.add("capitulation")          # book shorts
    if dp < 0 and doi >= 0.03 and fund < 0: sig.add("squeeze_fuel")                          # book shorts
    if stretch >= 3 and fund > 20: sig.add("euphoria")                                       # book longs
    if dp >= 0.04 and doi < 0 and sl >= 3 * max(ll, 1): sig.add("short_squeeze")             # book longs
    if stretch <= -3: sig.add("stretched_down")                                              # book shorts (variant B)
    w72 = [gate[h - k * H]["mark_price"] for k in range(72) if h - k * H in gate]
    for pct in (4, 6, 8):
        if a["mark_price"] >= min(w72) * (1 + pct / 100): sig.add(f"bounce{pct}")          # book shorts after a confirmed bounce
        if a["mark_price"] <= max(w72) * (1 - pct / 100): sig.add(f"drop{pct}")            # book longs after a confirmed drop
    return sig, dict(dp=dp, doi=doi, ll=ll, sl=sl, fund=fund, stretch=stretch, px=a["mark_price"])
reviews = [t for t in range(T0 // DAY * DAY, NOW, DAY) for t in (t + 95 * 60000, t + (15 * 60 + 35) * 60000) if T0 < t < NOW]
SIG = {t: signals(t) for t in reviews}
fired = [(dt.datetime.utcfromtimestamp(t / 1000).strftime("%b %d %H:%M"), sorted(s)) for t, (s, _) in SIG.items() if s]
print(f"{len(reviews)} Desk review times; setups fired at {len(fired)}:", fired[:40])
# ---- the bots' positions (closed trades grouped by position, plus open ones at the last tick)
pos = defaultdict(lambda: {"exits": []})
for t in st["trades"]:
    if t["strategy"] not in BOTS: continue
    p = pos[(t["strategy"], t["asset"], t["opened"])]
    p.update(bot=t["strategy"], asset=t["asset"], side=1 if t["side"] == "long" else -1, entry=t["entry"], opened=t["opened"])
    p["exits"].append((t["closed"], t["qty"], t["exit"], t["pnl"]))
marks = st.get("marks", {})
for b in BOTS:
    for c, q in st["accounts"][b]["positions"].items():
        p = pos[(b, c, q["opened"])]
        p.update(bot=b, asset=c, side=q["side"], entry=q["entry"], opened=q["opened"])
        if c in marks: p["exits"].append((NOW, q["qty"], marks[c], q["side"] * q["qty"] * (marks[c] - q["entry"])))
candles = {}
def px_at(c, t):
    if c not in candles:
        candles[c] = {b["t"] + H: b["c"] for b in market.candles(c, min(5000, (NOW - T0) // H + 48), "1h", pause=0.15)}
    k = t // H * H
    return candles[c].get(k) or candles[c].get(k - H)
BOOK = {"shorts": {"capitulation", "squeeze_fuel"}, "longs": {"euphoria", "short_squeeze"}}
def replay(book_shorts, book_longs, frac=0.5):
    res = defaultdict(lambda: [0.0, 0.0, 0, []])                        # bot -> actual, desk, bookings, notes
    for p in pos.values():
        if not p["exits"] or ":" in p["asset"]: 
            for e in p["exits"]: res[p["bot"]][0] += e[3]; res[p["bot"]][1] += e[3]
            continue
        actual = sum(e[3] for e in p["exits"]); res[p["bot"]][0] += actual
        first_exit = min(e[0] for e in p["exits"])
        trig = next((t for t in reviews if p["opened"] < t < first_exit and (SIG[t][0] & (book_shorts if p["side"] < 0 else book_longs))), None)
        if trig is None or px_at(p["asset"], trig) is None:
            res[p["bot"]][1] += actual; continue
        qty = sum(e[1] for e in p["exits"]); bq = qty * frac; pt = px_at(p["asset"], trig)
        booked = p["side"] * bq * (pt - p["entry"]) - 0.0006 * bq * pt
        rest = actual * (1 - frac)
        res[p["bot"]][1] += booked + rest; res[p["bot"]][2] += 1
        res[p["bot"]][3].append(f"{p['asset']} {'S' if p['side'] < 0 else 'L'} {dt.datetime.utcfromtimestamp(trig / 1000):%b%d}: {booked - actual * frac:+.1f}")
    return res
for label, bs, bl in (("C4. book after a confirmed 4% bounce / drop off the 72h extreme", {"bounce4"}, {"drop4"}),
                      ("C6. ... 6%", {"bounce6"}, {"drop6"}), ("C8. ... 8%", {"bounce8"}, {"drop8"}),
                      ("A. playbook setups (capitulation, squeeze fuel / euphoria, short squeeze)", BOOK["shorts"], BOOK["longs"]),
                      ("B. A + book shorts when BTC is 3+ ATR below its 20-day average", BOOK["shorts"] | {"stretched_down"}, BOOK["longs"])):
    r = replay(bs, bl)
    print("\n" + label)
    for b in BOTS:
        a, d, n, notes = r[b]
        print(f"  {b:10s} actual ${a:+8.2f} | with Desk ${d:+8.2f} | difference {d - a:+7.2f} | bookings {n} | {'; '.join(notes[:8])}")
    print(f"  total: actual ${sum(r[b][0] for b in BOTS):+.2f}, with Desk ${sum(r[b][1] for b in BOTS):+.2f}")
