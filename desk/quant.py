"""The Desk's quant panel: indicators beyond price and the bots, from free public data.
Each block is independent; a failed source prints a line saying so instead of a number.

  python desk/quant.py        (also printed at the end of `desk.py brief`)

Spot demand    Coinbase premium (US buyers), Korea premium (retail), stablecoin supply
Positioning    OI vs price quadrant, OKX retail long/short, Deribit options (put/call OI, max pain, next expiry)
Volatility     Deribit implied vol (DVOL) vs 30-day realized: cheap or expensive insurance, regime
Valuation      MVRV (market value / realized value), distance from the 200-day average
Macro          dollar index, VIX, US 10-year yield, BTC's 30-day correlation to the Nasdaq-100
Breadth        BTC dominance, ETH/BTC trend, share of the 30 most-traded Hyperliquid coins above their 50-day average
Liquidity      Hyperliquid order book depth within 1% of the price (bid vs ask)"""
import math
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lab import market  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
DAY = 86_400_000


def get(url, **kw):
    r = requests.get(url, timeout=25, headers=UA, **kw)
    r.raise_for_status()
    return r.json()


def yahoo(sym, rng="1mo"):
    j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1d&range={rng}")["chart"]["result"][0]
    return [c for c in j["indicators"]["quote"][0]["close"] if c is not None]


def closes(coin, n):
    return [b["c"] for b in market.candles(coin, n, "1d", pause=0.15)]


def rets(x):
    return [x[i] / x[i - 1] - 1 for i in range(1, len(x))]


def corr(a, b):
    n = min(len(a), len(b))
    a, b = a[-n:], b[-n:]
    ma, mb = sum(a) / n, sum(b) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    return cov / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))


def block(title, fn, out):
    try:
        out.append(f"- **{title}:** " + fn())
    except Exception as e:
        out.append(f"- **{title}:** unavailable ({type(e).__name__}: {str(e)[:60]})")


def spot_premiums():
    cb = float(get("https://api.exchange.coinbase.com/products/BTC-USD/ticker")["price"])
    okx = float(get("https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT")["data"][0]["last"])
    krw = float(get("https://api.upbit.com/v1/ticker?markets=KRW-BTC")[0]["trade_price"])
    usdkrw = yahoo("KRW%3DX", "5d")[-1]
    return (f"Coinbase premium {(cb / okx - 1) * 1e4:+.0f} bps (US spot buyers {'paying up' if cb > okx * 1.0005 else 'selling' if cb < okx * 0.9995 else 'neutral'}); "
            f"Korea premium {(krw / usdkrw / okx - 1) * 100:+.1f}% (retail {'hot' if krw / usdkrw > okx * 1.02 else 'cold' if krw / usdkrw < okx * 0.995 else 'normal'})")


def stablecoins():
    d = get("https://stablecoins.llama.fi/stablecoincharts/all")
    v = [x["totalCirculatingUSD"]["peggedUSD"] for x in d]
    return (f"${v[-1] / 1e9:,.0f}B in circulation; 7 days {(v[-1] - v[-8]) / 1e9:+.1f}B, 30 days {(v[-1] - v[-31]) / 1e9:+.1f}B "
            f"(new dollars entering crypto {'yes' if v[-1] > v[-31] else 'no, shrinking'})")


def onchain():
    j = get("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics", params={
        "assets": "btc", "metrics": "CapMVRVCur", "frequency": "1d", "page_size": 31})["data"]
    m, m30 = float(j[-1]["CapMVRVCur"]), float(j[0]["CapMVRVCur"])
    return (f"MVRV {m:.2f}, 30 days ago {m30:.2f} ({'below 1: the average holder is under water, historically near cycle lows' if m < 1 else 'above 3.5: historically near tops' if m > 3.5 else 'mid-range'}), "
            f"as of {j[-1]['time'][:10]}. (Exchange net flows are left out: the free feed has 200,000+ BTC one-day spikes from "
            f"exchanges moving their own wallets.)")


def options():
    s = get("https://www.deribit.com/api/v2/public/get_book_summary_by_currency", params={"currency": "BTC", "kind": "option"})["result"]
    pc = sum(x["open_interest"] for x in s if x["instrument_name"].endswith("-P")) / max(1e-9, sum(
        x["open_interest"] for x in s if x["instrument_name"].endswith("-C")))
    by = {}
    for x in s:
        _, exp, k, t = x["instrument_name"].split("-")
        by.setdefault(exp, []).append((float(k), t, x["open_interest"]))
    months = {m: i for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
    key = lambda e: (int(e[-2:]), months[e[-5:-2]], int(e[:-5]))
    exps = sorted(by, key=key)
    big = max(exps[:4], key=lambda e: sum(o for _, _, o in by[e]))          # the largest of the next four expiries
    ks = sorted({k for k, _, _ in by[big]})
    pain = min(ks, key=lambda p: sum(o * max(0, p - k) for k, t, o in by[big] if t == "C") +
               sum(o * max(0, k - p) for k, t, o in by[big] if t == "P"))
    dv = get("https://www.deribit.com/api/v2/public/get_volatility_index_data", params={
        "currency": "BTC", "resolution": 86400, "start_timestamp": int(time.time() * 1000) - 10 * DAY,
        "end_timestamp": int(time.time() * 1000)})["result"]["data"]
    c = closes("BTC", 31)
    rv = (sum(r * r for r in rets(c)) / 30) ** 0.5 * math.sqrt(365) * 100
    iv = dv[-1][4]
    return (f"put/call open interest {pc:.2f} ({'hedging demand high' if pc > 0.8 else 'calls dominate' if pc < 0.5 else 'balanced'}); "
            f"biggest near expiry {big} ({sum(o for _, _, o in by[big]):,.0f} BTC) with max pain {pain:,.0f}; "
            f"implied vol (DVOL) {iv:.0f} vs 30-day realized {rv:.0f} ({'options cheap: expect bigger moves' if iv < rv * 0.9 else 'options rich: market braced for moves' if iv > rv * 1.3 else 'fair'}), "
            f"DVOL a week ago {dv[-8][4] if len(dv) >= 8 else dv[0][4]:.0f}")


def macro():
    dxy, vix, tnx = yahoo("DX-Y.NYB"), yahoo("%5EVIX"), yahoo("%5ETNX")
    b, n = closes("BTC", 31), closes("xyz:XYZ100", 31)
    return (f"dollar index {dxy[-1]:.1f} ({(dxy[-1] / dxy[-6] - 1) * 100:+.1f}% in a week); VIX {vix[-1]:.1f} "
            f"({'stress' if vix[-1] > 25 else 'calm' if vix[-1] < 15 else 'normal'}); US 10-year {tnx[-1]:.2f}% "
            f"({tnx[-1] - tnx[-6]:+.2f} in a week); BTC-Nasdaq 30-day correlation {corr(rets(b), rets(n)):.2f}")


def breadth():
    g = get("https://api.coingecko.com/api/v3/global")["data"]
    eb = [e / b for e, b in zip(closes("ETH", 31), closes("BTC", 31))]
    ctx = market.contexts()
    top = sorted((c for c in ctx if ":" not in c), key=lambda c: -ctx[c]["vol"])[:30]
    above = 0
    for c in top:
        x = closes(c, 60)
        k, e = 2 / 51, x[0]
        for v in x:
            e += k * (v - e)
        above += x[-1] > e
    return (f"BTC dominance {g['market_cap_percentage']['btc']:.1f}%; ETH/BTC {eb[-1]:.4f} ({(eb[-1] / eb[0] - 1) * 100:+.1f}% in 30 days: "
            f"{'alts gaining' if eb[-1] > eb[0] else 'BTC leading'}); {above} of the 30 most-traded Hyperliquid coins above their 50-day average "
            f"({'broad strength' if above >= 20 else 'broad weakness' if above <= 8 else 'mixed'})")


def book_depth():
    j = requests.post("https://api.hyperliquid.xyz/info", json={"type": "l2Book", "coin": "BTC"}, timeout=20).json()
    bids, asks = j["levels"]
    mid = (float(bids[0]["px"]) + float(asks[0]["px"])) / 2
    bd = sum(float(x["px"]) * float(x["sz"]) for x in bids if float(x["px"]) >= mid * 0.99)
    ad = sum(float(x["px"]) * float(x["sz"]) for x in asks if float(x["px"]) <= mid * 1.01)
    return f"Hyperliquid BTC book within 1%: bids ${bd / 1e6:.1f}M vs asks ${ad / 1e6:.1f}M (imbalance {(bd - ad) / (bd + ad) * 100:+.0f}%; visible top levels only)"


def oi_quadrant():
    import json as _j
    x = get("https://api.gateio.ws/api/v4/futures/usdt/contract_stats", params={"contract": "BTC_USDT", "interval": "4h", "limit": 7})
    dp = x[-1]["mark_price"] / x[0]["mark_price"] - 1
    doi = x[-1]["open_interest_usd"] / x[0]["open_interest_usd"] - 1
    q = ("price up, OI up: new longs (trend fuel, crowding risk)" if dp > 0 and doi > 0 else
         "price up, OI down: short covering (weaker rally)" if dp > 0 else
         "price down, OI up: new shorts (squeeze fuel if it turns)" if doi > 0 else
         "price down, OI down: longs liquidating / capitulation")
    ls = get("https://www.okx.com/api/v5/rubik/stat/contracts/long-short-account-ratio", params={"ccy": "BTC", "period": "1H"})["data"]
    return (f"24h: price {dp * 100:+.1f}%, open interest {doi * 100:+.1f}% -> {q}; OKX accounts long/short {float(ls[0][1]):.2f} "
            f"({'retail crowded long' if float(ls[0][1]) > 2 else 'retail crowded short' if float(ls[0][1]) < 0.8 else 'normal'})")


def panel():
    out = ["\n## Quant panel"]
    for title, fn in (("Positioning", oi_quadrant), ("Options and volatility", options), ("Spot demand", spot_premiums),
                      ("Stablecoin liquidity", stablecoins), ("On-chain", onchain), ("Macro", macro),
                      ("Breadth and rotation", breadth), ("Order book", book_depth)):
        block(title, fn, out)
    return "\n".join(out)


if __name__ == "__main__":
    print(panel())
