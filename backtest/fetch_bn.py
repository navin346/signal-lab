"""Price history for the backtests: Binance's public archive (hourly candles and funding of USDT perps, dead coins
included) and Coin Metrics' daily market caps, so that a test on any past day can only use the coins that were really
the biggest on that day. Free, no keys. About 15-20 minutes the first time; run again to add the newest days.

  python -m backtest.fetch_bn --data CACHE"""
import argparse
import io
import json
import re
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from lab.fund import last_ratio

ARCHIVE = "https://data.binance.vision/"
LISTING = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
METRICS = "https://community-api.coinmetrics.io/v4/"
START = "2020-06"
# not tradable bets: stablecoins, wrapped and staked copies, exchange tokens without a perp, gold tokens
SKIP = set("""usdt usdc steth wsteth weth wbtc wbeth cbbtc weeth usds usde dai busd leo okb ht cel fdusd usd1 pyusd usdg usdy
    rlusd tusd usdp pax frax ust ustc usdd gusd husd susd susde xaut paxg reth cbeth meth jitosol bnsol lbtc rseth ezeth msol
    sbtc fbtc btcb hbtc renbtc buidl bfusd usd0 usdf gho crvusd eurc eurt sdai susds kcs gt bgb htx nexo wbnb solvbtc ohm xcn
    tel flr leo_eth leo_eos bit ftn beldex""".split())
NAMES = {"miota": "IOTA", "gram": "TON", "shib": "1000SHIB", "pepe": "1000PEPE", "bonk": "1000BONK", "floki": "1000FLOKI",
         "lunc": "1000LUNC", "xec": "1000XEC", "tao_bittensor": "TAO", "bttc": "1000BTTC", "sats": "1000SATS"}
EXTRA = [("spot", "PAXGUSDT", "xyz_GOLD"), ("um", "CLUSDT", "xyz_CL"), ("um", "QQQUSDT", "xyz_XYZ100")]   # stand-ins
_local = threading.local()


def _session():
    if not hasattr(_local, "s"):
        _local.s = requests.Session()
    return _local.s


def _get(url, params=None, tries=6):
    for i in range(tries):
        try:
            r = _session().get(url, params=params, timeout=60)
            if r.status_code == 404:
                return None
            if r.status_code in (429, 503):
                time.sleep(3 * (i + 1))
                continue
            r.raise_for_status()
            return r
        except requests.RequestException:
            _local.s = requests.Session()
            time.sleep(2 * (i + 1))
    raise RuntimeError("failed: " + url)


def listing(prefix, folders=False):
    out, marker = [], ""
    while True:
        t = _get(LISTING, {"prefix": prefix, "delimiter": "/" if folders else "", "marker": marker}).text
        keys = re.findall(r"<Prefix>([^<]+)</Prefix>", t)[1:] if folders else re.findall(r"<Key>([^<]+)</Key>", t)
        out += keys
        if "<IsTruncated>true" not in t or not keys:
            return out
        nm = re.findall(r"<NextMarker>([^<]+)</NextMarker>", t)
        marker = nm[0] if nm else keys[-1]


def _rows(blob):
    z = zipfile.ZipFile(io.BytesIO(blob))
    return [ln.split(",") for ln in z.read(z.namelist()[0]).decode().splitlines() if ln[:1].isdigit()]


def candles(ex, market, sym, old):
    """[t, o, h, l, c, dollar volume] rows, hourly. `old`: rows already saved (their months are skipped)."""
    root = "data/futures/um" if market == "um" else "data/spot"
    last = datetime.fromtimestamp(old[-1][0] / 1000, timezone.utc) if old else None
    have = f"{last:%Y-%m}" if last else START
    months = [k for k in listing(f"{root}/monthly/klines/{sym}/1h/") if k.endswith(".zip") and k[-11:-4] >= have]
    keys = list(months)
    now = datetime.now(timezone.utc)
    newest = months[-1][-11:-4] if months else None         # a month's file appears a day or two after its end
    if not months or newest >= f"{now.replace(day=1) - timedelta(days=40):%Y-%m}":      # still listed: the days since, one by one
        d = (datetime.strptime(newest + "-28", "%Y-%m-%d").replace(tzinfo=timezone.utc) + timedelta(days=4)).replace(day=1) if newest else \
            max(datetime.strptime(have + "-01", "%Y-%m-%d").replace(tzinfo=timezone.utc), now.replace(day=1) - timedelta(days=31))
        while d.date() < now.date():
            keys.append(f"{root}/daily/klines/{sym}/1h/{sym}-1h-{d:%Y-%m-%d}.zip")
            d += timedelta(days=1)

    def one(k):
        r = _get(ARCHIVE + k)
        out = []
        for x in _rows(r.content) if r else []:
            t = int(x[0])
            out.append([t // 1000 if t > 10 ** 14 else t] + [float(x[i]) for i in (1, 2, 3, 4, 7)])
        return out
    rows = {x[0]: x for x in old}
    for part in ex.map(one, keys):
        rows.update({x[0]: x for x in part})
    return [rows[t] for t in sorted(rows)]


def funding(ex, sym, old):
    have = f"{datetime.fromtimestamp(old[-1][0] / 1000, timezone.utc):%Y-%m}" if old else START
    keys = [k for k in listing(f"data/futures/um/monthly/fundingRate/{sym}/") if k.endswith(".zip") and k[-11:-4] >= have]

    def one(k):
        r = _get(ARCHIVE + k)
        return [[int(x[0]), float(x[1] or 8), float(x[2])] for x in (_rows(r.content) if r else [])]
    rows = {x[0]: x for x in old}
    for part in ex.map(one, keys):
        rows.update({x[0]: x for x in part})
    return [rows[t] for t in sorted(rows)]


def market_caps(path, perps):
    """{coin: {day: market cap}} for every coin with a Binance perp that was ever near the top 40."""
    cat = _get(METRICS + "catalog-v2/asset-metrics", {"metrics": "CapMrktEstUSD", "page_size": 10000}).json()["data"]
    names = {}
    for a in sorted(x["asset"] for x in cat):
        c = NAMES.get(a, a.split("_")[0].upper())
        if a not in SKIP and c + "USDT" in perps:
            names[a] = c
    caps, assets = {}, sorted(names)
    for i in range(0, len(assets), 20):
        url, p = METRICS + "timeseries/asset-metrics", {
            "assets": ",".join(assets[i:i + 20]), "metrics": "CapMrktEstUSD", "frequency": "1d", "start_time": "2020-10-01",
            "page_size": 10000}
        while url:
            j = _get(url, p).json()
            for d in j["data"]:
                v = float(d.get("CapMrktEstUSD") or 0)
                if v:
                    day = caps.setdefault(d["time"][:10], {})
                    c = names[d["asset"]]
                    day[c] = max(v, day.get(c, 0))
            url, p = j.get("next_page_url"), None
            time.sleep(0.65)                                    # the free API allows about 10 calls every 6 seconds
    ranks = {d: sorted(v, key=lambda c: -v[c])[:45] for d, v in sorted(caps.items())}
    path.write_text(json.dumps(ranks))
    return ranks


def outside(ex, old):
    """Who was buying, day by day, for the fund's plays (lab/fund.py, flows_at): dollars in stablecoins, fear & greed, what
    Americans pay for Bitcoin against the rest of the world, and small traders' long accounts per short account."""
    iso = lambda ms: datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d")
    out = {"stable": {iso(int(p["date"]) * 1000): p["totalCirculatingUSD"]["peggedUSD"] for p in _get("https://stablecoins.llama.fi/stablecoincharts/all").json()
                      if "peggedUSD" in p.get("totalCirculatingUSD", {})},
           "fear": {iso(int(p["timestamp"]) * 1000): int(p["value"]) for p in _get("https://api.alternative.me/fng/", {"limit": 0}).json()["data"]}}
    world, first = {x[0]: x[4] for x in candles(ex, "spot", "BTCUSDT", [])}, datetime(2020, 10, 1, tzinfo=timezone.utc)

    def hours(t):
        r = _get("https://api.exchange.coinbase.com/products/BTC-USD/candles",
                 {"granularity": 3600, "start": t.isoformat(), "end": (t + timedelta(hours=299)).isoformat()})
        return [(int(x[0]) * 1000, float(x[4])) for x in r.json()] if r else []
    us, days = {}, {}
    with ThreadPoolExecutor(4) as slow:
        for part in slow.map(hours, [first + timedelta(hours=300 * i) for i in range(int((datetime.now(timezone.utc) - first).total_seconds() // 1_080_000) + 1)]):
            us.update(part)
    for t in us:
        if t in world:
            days.setdefault(iso(t), []).append(us[t] / world[t] - 1)
    out["us_price"] = {d: sum(x) / len(x) for d, x in sorted(days.items()) if len(x) >= 18}
    have = old.get("retail") or {}
    want = [d for d in (iso(int(first.timestamp() * 1000) + i * 86_400_000) for i in range((datetime.now(timezone.utc) - first).days + 1)) if d >= "2021-12-01" and d not in have]

    def ratio(d):
        r = _get(ARCHIVE + f"data/futures/um/daily/metrics/BTCUSDT/BTCUSDT-metrics-{d}.zip")
        try:
            return d, last_ratio(r.content)
        except Exception:
            return d, None
    out["retail"] = dict(have, **{d: v for d, v in ex.map(ratio, want) if v})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    out = Path(ap.parse_args().data)
    out.mkdir(parents=True, exist_ok=True)
    perps = {k.split("/")[-2] for k in listing("data/futures/um/monthly/klines/", folders=True)}
    ranks = market_caps(out / "ranks.json", perps)
    seen = {}
    for top in ranks.values():
        for c in top[:40]:
            seen[c] = seen.get(c, 0) + 1
    todo = [("um", c + "USDT", c) for c, n in sorted(seen.items(), key=lambda x: -x[1]) if n >= 5] + EXTRA
    print(f"{len(ranks)} days of market caps; {len(todo)} markets to fetch", flush=True)
    with ThreadPoolExecutor(8) as ex:
        f = out / "outside.json"
        f.write_text(json.dumps(outside(ex, json.loads(f.read_text()) if f.exists() else {})))
        print("who was buying: done", flush=True)
        for i, (mkt, sym, name) in enumerate(todo):
            for f, fn in ((out / f"h1_{name}.json", lambda old: candles(ex, mkt, sym, old)),
                          (out / f"fund_{name}.json", lambda old: funding(ex, sym, old) if mkt == "um" else [])):
                old = json.loads(f.read_text()) if f.exists() else []
                f.write_text(json.dumps(fn(old), separators=(",", ":")))
            if i % 10 == 0:
                print(f"{i + 1}/{len(todo)} {name}", flush=True)
    print("done")


if __name__ == "__main__":
    main()
