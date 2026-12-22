"""The Desk: the twice-daily discretionary review on top of the bots (paper / shadow mode).

  python desk/desk.py brief                       market brief + bot status; also scores past calls and checks stops
  python desk/desk.py call ASSET VIEW CONF INVALIDATION ACTION "why"
        VIEW up|down|unclear  CONF 1-5  ACTION none|book50|cut|flip|hold   (shadow: bots are not touched)
  python desk/desk.py open ASSET long|short STOP "why" [RISK%]   Desk paper trade, risking 1-3% (default 3), max 3 open
  python desk/desk.py stop ASSET NEWSTOP          move a Desk trade's stop in its favour
  python desk/desk.py close ASSET "why"
  python desk/desk.py index                       rebuild desk/data/index.json for the journal page

Data: Hyperliquid (prices, candles, funding, open interest), Gate.io (liquidations, taker buy/sell,
long/short ratios), OKX (taker volume), alternative.me (fear & greed), the lab's summary.json (bots).
Liquidation heatmaps and news come from web search during the review, not from here."""
import csv
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lab import market  # noqa: E402

D = Path(__file__).resolve().parent
DATA = D / "data"
CALLS, BOOK, INDEX = DATA / "calls.csv", DATA / "book.json", DATA / "index.json"
HOUR, DAY = 3_600_000, 86_400_000
MARKETS = {"BTC": "BTC", "ETH": "ETH", "SOL": "SOL", "GOLD": "xyz:GOLD", "NASDAQ": "xyz:XYZ100"}
GATE = {"BTC": "BTC_USDT", "ETH": "ETH_USDT", "SOL": "SOL_USDT"}
SUMMARY = "https://navin346.github.io/signal-lab/data/summary.json"
FIELDS = ["t", "utc", "asset", "view", "conf", "invalidation", "action", "bots_net", "price", "px_24h", "px_72h",
          "view_24h_pct", "view_72h_pct", "action_72h_pct", "why"]
START, RISK, FEE = 500.0, 0.03, 0.0006
UA = {"User-Agent": "Mozilla/5.0 (signal-lab desk)"}


def now_ms():
    return int(time.time() * 1000)


def utc(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")


def ema(xs, n):
    k, out = 2 / (n + 1), None
    for x in xs:
        out = x if out is None else out + k * (x - out)
    return out


def atr(bars, n=14):
    tr = [max(b["h"] - b["l"], abs(b["h"] - a["c"]), abs(b["l"] - a["c"])) for a, b in zip(bars, bars[1:])]
    return sum(tr[-n:]) / n


def coin(asset):
    """Desk asset name -> Hyperliquid market: the five core names, or any Hyperliquid coin by its own name (e.g. NEAR)."""
    return MARKETS.get(asset, asset)


def price_now():
    ctx = market.contexts()
    return {a: v["mark"] for a, v in ((a, ctx.get(coin(a))) for a in set(MARKETS) | set(ctx)) if v}, ctx


def etf_flows():
    """Daily net flow of all US spot Bitcoin funds together, $M: [(day, flow)], newest first. DefiLlama, and CoinMarketCap
    if it is down. Both match the published weekly totals (Dec 22). The older source, bitbo.io, shows 0.0 for funds that have
    not reported, and had whole weeks with the wrong sign."""
    try:
        j = requests.get("https://etfs.llama.fi/flows", timeout=30, headers=UA).json()
        rows = [(x["day"][:10], x["total_flow_usd"] / 1e6) for x in j if x["gecko_id"] == "bitcoin"]
    except Exception:
        j = requests.get("https://api.coinmarketcap.com/data-api/v3/etf/overview/netflow/chart?category=btc&range=30d", timeout=30,
                         headers=UA).json()["data"]["points"]
        rows = [(utc(int(x["timestamp"]))[:10], x["btcValue"] / 1e6) for x in j if x["btcValue"]]
    return sorted(rows, reverse=True)


def beta_to_btc(c, days=30):
    """30-day beta and correlation of a coin's daily returns to BTC's."""
    a = [b["c"] for b in market.candles(c, days + 1, "1d", pause=0.2)]
    b = [x["c"] for x in market.candles("BTC", days + 1, "1d", pause=0.2)]
    n = min(len(a), len(b)) - 1
    ra = [a[-i] / a[-i - 1] - 1 for i in range(1, n + 1)]
    rb = [b[-i] / b[-i - 1] - 1 for i in range(1, n + 1)]
    ma, mb = sum(ra) / n, sum(rb) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb)) / n
    va, vb = sum((x - ma) ** 2 for x in ra) / n, sum((y - mb) ** 2 for y in rb) / n
    return cov / vb, cov / (va * vb) ** 0.5


def hourly_since(coin, t0):
    n = min(1000, max(2, int((now_ms() - t0) / HOUR) + 2))
    return [b for b in market.candles(coin, n, "1h", pause=0.2) if b["t"] + HOUR > t0]


# ------------------------------------------------------------------ the Desk's own paper account
def load_book():
    if BOOK.exists():
        return json.loads(BOOK.read_text())
    return {"cash": START, "open": {}, "closed": [], "started": now_ms()}


def book_equity(book, px):
    return book["cash"] + sum(p["side"] * p["qty"] * (px.get(a, p["entry"]) - p["entry"]) for a, p in book["open"].items())


def check_stops(book):
    """Close paper trades whose stop was touched since the last check (on Hyperliquid hourly candles)."""
    for a, p in list(book["open"].items()):
        for b in hourly_since(coin(a), p.get("checked", p["t"])):
            if (p["side"] > 0 and b["l"] <= p["stop"]) or (p["side"] < 0 and b["h"] >= p["stop"]):
                fill = min(b["o"], p["stop"]) if p["side"] > 0 else max(b["o"], p["stop"])
                _close(book, a, fill, b["t"] + HOUR, "stop hit")
                break
        else:
            p["checked"] = now_ms()


def _close(book, a, px, t, why):
    p = book["open"].pop(a)
    pnl = p["side"] * p["qty"] * (px - p["entry"]) - FEE * p["qty"] * (px + p["entry"])
    book["cash"] += pnl
    book["closed"].append(dict(p, exit=px, closed=t, pnl=round(pnl, 2), why_close=why))


# ------------------------------------------------------------------ calls and their scores
def load_calls():
    if not CALLS.exists():
        return []
    return list(csv.DictReader(CALLS.open()))


def save_calls(rows):
    with CALLS.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def score_calls(rows):
    """Fill the price 24h and 72h after each call, and score it: view score = the move in the called direction;
    action score = what the shadow action would have saved (+) or cost (-) on the bots' exposure, in % of it."""
    for r in rows:
        for h, k in ((24, "px_24h"), (72, "px_72h")):
            t = int(r["t"]) + h * HOUR
            if r[k] or t > now_ms():
                continue
            bars = market.candles(coin(r["asset"]), min(1000, int((now_ms() - t) / HOUR) + 3), "1h", pause=0.2)
            b = next((b for b in bars if b["t"] <= t < b["t"] + HOUR), None)
            if b:
                r[k] = f"{b['c']:.6g}"
        p0 = float(r["price"])
        sign = {"up": 1, "down": -1}.get(r["view"], 0)
        for h, k, s in ((24, "px_24h", "view_24h_pct"), (72, "px_72h", "view_72h_pct")):
            if r[k] and sign:
                r[s] = f"{sign * (float(r[k]) / p0 - 1) * 100:.2f}"
        if r["px_72h"]:
            move = float(r["px_72h"]) / p0 - 1
            frac = {"book50": 0.5, "cut": 1.0}.get(r["action"], 0.0)
            r["action_72h_pct"] = f"{-int(r['bots_net'] or 0) * move * frac * 100:.2f}" if frac else "0"
    return rows


def bots_net(summary, coin):
    """Sum of the bots' directions in this market (+1 per long, -1 per short), over the bots that matter."""
    net = 0
    for b in ("trend_2x", "rel_value", "rel_value_14", "confluence"):
        p = (summary.get("positions", {}).get(b) or {}).get(coin)
        if p:
            net += 1 if p["side"] > 0 else -1
    return net


# ------------------------------------------------------------------ the brief
def brief():
    px, ctx = price_now()
    book = load_book()
    check_stops(book)
    BOOK.write_text(json.dumps(book, indent=1))
    rows = score_calls(load_calls())
    save_calls(rows)
    try:
        s = requests.get(SUMMARY + f"?t={now_ms()}", timeout=30, headers=UA).json()
    except Exception:
        s = {}
    out = [f"# Desk brief, {utc(now_ms())} UTC\n"]
    try:
        fg = requests.get("https://api.alternative.me/fng/?limit=8", timeout=20, headers=UA).json()["data"]
        out.append(f"Fear & greed: {fg[0]['value']} ({fg[0]['value_classification']}), a week ago {fg[-1]['value']}\n")
    except Exception as e:
        out.append(f"Fear & greed: unavailable ({str(e)[:60]})\n")
    out.append("## Markets (Hyperliquid)\n| market | price | 24h | 7d | vs 30d range | daily EMA20/50/200 | 4H EMA20/50 | daily ATR | funding (yr) | OI $M |\n|---|---|---|---|---|---|---|---|---|---|")
    for a, c in MARKETS.items():
        try:
            d1 = market.candles(c, 220, "1d", pause=0.2)
            h4 = market.candles(c, 120, "4h", pause=0.2)
            h1 = market.candles(c, 170, "1h", pause=0.2)
            cl = [b["c"] for b in d1]
            p = px.get(a, cl[-1])
            ago = lambda h: next((b["c"] for b in reversed(h1) if b["t"] + HOUR <= now_ms() - h * HOUR), None)   # price h hours ago
            chg = lambda h: f"{(p / ago(h) - 1) * 100:+.1f}%" if ago(h) else "n/a"
            hi, lo = max(b["h"] for b in d1[-30:]), min(b["l"] for b in d1[-30:])
            pos = (p - lo) / (hi - lo) * 100 if hi > lo else 50
            de = " ".join(("above" if p > ema(cl, n) else "below") if len(cl) >= n else "n/a" for n in (20, 50, 200))
            he = " ".join("above" if p > ema([b["c"] for b in h4], n) else "below" for n in (20, 50))
            f = ctx[c]["funding"] * 24 * 365 * 100
            out.append(f"| {a} | {p:,.6g} | {chg(24)} | {chg(168)} | {pos:.0f}% of range "
                       f"({lo:,.6g}-{hi:,.6g}) | {de} | {he} | {atr(d1) / p * 100:.1f}% | {f:+.0f}% | {ctx[c]['oi'] / 1e6:,.0f} |")
        except Exception as e:
            out.append(f"| {a} | error: {str(e)[:80]} |")
    out.append("\n## Flows (Gate.io + OKX, last 24h)\n| market | open interest change | long liquidations | short liquidations | taker buy/sell | top traders long/short |\n|---|---|---|---|---|---|")
    for a, g in GATE.items():
        try:
            x = requests.get(f"https://api.gateio.ws/api/v4/futures/usdt/contract_stats?contract={g}&interval=1h&limit=25",
                             timeout=20, headers=UA).json()
            oi = (x[-1]["open_interest_usd"] / x[0]["open_interest_usd"] - 1) * 100
            ll, sl = sum(r["long_liq_usd"] for r in x[1:]), sum(r["short_liq_usd"] for r in x[1:])
            tb = sum(r["long_taker_size"] for r in x[1:]) / max(1, sum(r["short_taker_size"] for r in x[1:]))
            out.append(f"| {a} | {oi:+.1f}% | ${ll / 1e6:.1f}M | ${sl / 1e6:.1f}M | {tb:.2f} | {x[-1]['top_lsr_size']:.2f} |")
        except Exception as e:
            out.append(f"| {a} | error: {str(e)[:60]} |")
    try:
        o = requests.get("https://www.okx.com/api/v5/rubik/stat/taker-volume?ccy=BTC&instType=CONTRACTS&period=1H",
                         timeout=20, headers=UA).json()["data"][:24]
        buy, sell = sum(float(r[2]) for r in o), sum(float(r[1]) for r in o)
        out.append(f"\nOKX BTC perps, last 24h: taker buys ${buy / 1e9:.2f}B vs sells ${sell / 1e9:.2f}B (buy/sell {buy / sell:.2f})")
    except Exception as e:
        out.append(f"\nOKX taker volume unavailable ({str(e)[:60]})")
    try:
        fl = etf_flows()[:21]
        out.append("\n## Money into (+) or out of (-) the US spot Bitcoin funds, $M (DefiLlama; the newest day may still be incomplete)")
        out.append("| " + " | ".join(datetime.strptime(d, "%Y-%m-%d").strftime("%b %d") for d, _ in fl[:8]) + " |\n" + "|---" * len(fl[:8]) + "|")
        out.append("| " + " | ".join(f"{t:+,.1f}" for _, t in fl[:8]) + " |")
        out.append("Last 5 full days together " + f"{sum(t for _, t in fl[1:6]):+,.1f}, last 10 {sum(t for _, t in fl[1:11]):+,.1f}, last 20 {sum(t for _, t in fl[1:21]):+,.1f}.")
    except Exception as e:
        out.append(f"\nETF flows unavailable ({str(e)[:80]}): say so in the journal rather than quoting news figures.")
    upd = s.get("updated")
    if upd:
        age = (now_ms() - upd) / HOUR
        out.append(f"\nBots last ran {age:.1f} hours ago" + (" -- STALE: flag this in the journal" if age > 8 else ""))
    out.append("\n## Bots (paper)\n| bot | money | open positions |\n|---|---|---|")
    for b in ("trend_2x", "rel_value", "rel_value_14", "confluence"):
        st = s.get("stats", {}).get(b)
        if not st:
            continue
        pos = s.get("positions", {}).get(b) or {}
        desc = ", ".join(f"{'L' if p['side'] > 0 else 'S'} {c}" for c, p in list(pos.items())[:10]) or "none"
        out.append(f"| {b} | ${st['equity']:.0f} ({st['return_pct']:+.1f}%) | {desc} |")
    held = sorted({c for b in ("trend_2x", "rel_value", "rel_value_14", "confluence")
                   for c in (s.get("positions", {}).get(b) or {}) if ":" not in c and c != "BTC"})[:12]
    rows_b = []
    for c in held:
        try:
            be, co = beta_to_btc(c)
            rows_b.append(f"{c} beta {be:.2f} corr {co:.2f}")
        except Exception:
            pass
    if rows_b:
        out.append("\nAltcoins the bots hold, 30-day beta / correlation to BTC: " + "; ".join(rows_b))
    out.append("\nBots' net direction (+ long / - short, 4 bots): " +
               ", ".join(f"{a} {bots_net(s, c):+d}" for a, c in MARKETS.items()))
    eq = book_equity(book, px)
    out.append(f"\n## Desk paper account: ${eq:.2f} (started $500)")
    for a, p in book["open"].items():
        out.append(f"- {'long' if p['side'] > 0 else 'short'} {a} from {p['entry']:,.6g} (stop {p['stop']:,.6g}), now {px.get(a, 0):,.6g}, "
                   f"P&L ${p['side'] * p['qty'] * (px.get(a, p['entry']) - p['entry']):+.2f}")
    for p in book["closed"][-3:]:
        out.append(f"- closed {p['asset']} {p['pnl']:+.2f} ({p['why_close']})")
    done = [r for r in rows if r["view_72h_pct"]]
    if done:
        vs = [float(r["view_72h_pct"]) for r in done if r["view"] in ("up", "down")]
        acts = [float(r["action_72h_pct"]) for r in done if r["action"] in ("book50", "cut")]
        out.append(f"\n## Scorecard: {len(vs)} directional calls scored at 72h, {sum(v > 0 for v in vs)} right, avg {sum(vs) / max(1, len(vs)):+.2f}%"
                   + (f"; {len(acts)} shadow actions, avg {sum(acts) / len(acts):+.2f}% of the exposure saved" if acts else ""))
    pend = [r for r in rows if not r["px_72h"]]
    if pend:
        out.append("\nOpen calls: " + "; ".join(f"{r['utc']} {r['asset']} {r['view']} (invalid at {r['invalidation']})" for r in pend[-8:]))
    try:
        from quant import panel                               # desk/quant.py
        out.append(panel())
    except Exception as e:
        out.append(f"\nQuant panel failed to load: {str(e)[:100]}")
    print("\n".join(out))


def call(asset, view, conf, inval, action, why):
    px, _ = price_now()
    try:
        s = requests.get(SUMMARY + f"?t={now_ms()}", timeout=30, headers=UA).json()
    except Exception:
        s = {}
    rows = load_calls()
    rows.append({"t": now_ms(), "utc": utc(now_ms()), "asset": asset, "view": view, "conf": conf, "invalidation": inval,
                 "action": action, "bots_net": bots_net(s, coin(asset)), "price": f"{px[asset]:.6g}", "px_24h": "",
                 "px_72h": "", "view_24h_pct": "", "view_72h_pct": "", "action_72h_pct": "", "why": why})
    save_calls(rows)
    print("recorded", asset, view, action, "at", px[asset])


def open_(asset, side, stop, why, risk_pct="3"):
    px, _ = price_now()
    book = load_book()
    if asset in book["open"]:
        sys.exit(f"{asset} already open")
    if len(book["open"]) >= 3:
        sys.exit("already 3 open trades (the maximum): close one first")
    risk = min(float(risk_pct), 3.0) / 100
    e, st, s = px[asset], float(stop), 1 if side == "long" else -1
    if s * (e - st) <= 0:
        sys.exit("the stop must be below the entry for a long and above it for a short")
    eq = book_equity(book, px)
    qty = min(eq * risk / abs(e - st), eq * 5 / e)                  # 1-3% risk by conviction, at most 5x the account
    book["open"][asset] = {"asset": asset, "side": s, "qty": qty, "entry": e, "stop": st, "t": now_ms(), "why": why,
                           "risk_pct": risk * 100}
    book["cash"] -= FEE * qty * e
    BOOK.write_text(json.dumps(book, indent=1))
    print(f"opened {side} {asset} {qty:.6g} at {e} stop {st} (size ${qty * e:.0f}, account ${eq:.0f})")


def close(asset, why):
    px, _ = price_now()
    book = load_book()
    _close(book, asset, px[asset], now_ms(), why)
    BOOK.write_text(json.dumps(book, indent=1))
    print("closed", asset, book["closed"][-1]["pnl"])


def move_stop(asset, stop):
    """Move a Desk trade's stop (e.g. to break-even at +2R); only in the trade's favour."""
    book = load_book()
    p = book["open"][asset]
    st = float(stop)
    if p["side"] * (st - p["stop"]) <= 0:
        sys.exit("a stop can only move in the trade's favour")
    p["stop"] = st
    BOOK.write_text(json.dumps(book, indent=1))
    print("stop moved", asset, st)


def index():
    days = sorted((p.stem for p in (D / "journal").glob("20*.md")), reverse=True)
    INDEX.write_text(json.dumps({"days": days, "updated": now_ms()}))
    print(len(days), "journal days")


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    a = sys.argv[1:]
    {"brief": lambda: brief(), "call": lambda: call(*a[1:7]), "open": lambda: open_(*a[1:5]),
     "close": lambda: close(*a[1:3]), "stop": lambda: move_stop(*a[1:3]), "index": lambda: index()}[a[0]]()
