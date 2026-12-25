"""The fund manager's tools. The manager and the judge think; this file briefs them, checks them and files the result.

  python manager/run.py packet            tonight's brief -> manager/today/packet.md
  python manager/run.py check draft       is manager/today/draft.json complete, true to the packet and inside the rules?
  python manager/run.py check verdict     the same for the judge's manager/today/verdict.json
  python manager/run.py check final       the same for the final plan, with an answer to every point of the judge
  python manager/run.py submit            final.json -> the plan the fund follows, the decision log, the journal
  python manager/run.py verify            did tonight's decision really reach GitHub?
  python manager/run.py audit             the numbers for the Sunday self-audit
  python manager/run.py report            all bots and books since the trial began: for the January 10 decision

If any step fails, nothing breaks: the fund simply flies on the autopilot (lab/fund.py) until the next review."""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lab import fund, market  # noqa: E402
from manager import practice  # noqa: E402

TODAY, DATA = ROOT / "manager" / "today", ROOT / "manager" / "data"
PLANS, DECISIONS, LESSONS = DATA / "plans.json", DATA / "decisions.jsonl", DATA / "lessons.md"
JOURNAL, DESK_INDEX = ROOT / "desk" / "journal", ROOT / "desk" / "data" / "index.json"
SUMMARY = "https://navin346.github.io/signal-lab/data/summary.json"
CALENDAR = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
HOUR, DAY = 3_600_000, 86_400_000
IST = timezone(timedelta(hours=5, minutes=30))
NAMES = {"trend": "Breakout", "strong_weak": "Strong vs Weak 14"}
BOT = {"trend": "trend_2x", "strong_weak": "rel_value_14"}
WATCH = dict(BOT)                                         # every bot is followed by the fund
MARKET = {"up": "rising", "sideways": "sideways", "down": "falling"}
SIDE = {"both": "longs and shorts", "long": "longs only", "short": "shorts only", "off": "off"}
# name, on when, what it made in six years when added to the playbook alone (+197% a year, worst fall 54%): EVIDENCE.md
PLAYS = {
    "broad_rise": ("Broad rise", "market rising, and 70%+ of the top 30 coins above their 50-day average", "+237% a year, worst fall 62%"),
    "trapped_crowd": ("Trapped crowd", "market falling but not stretched, and two of three: small traders 2+ to 1 long, fear & greed at 20 or below, Americans paying 0.05%+ less for Bitcoin",
                      "+241% a year, worst fall 59%: nearly all the money of falling markets"),
    "stretched_fall": ("Stretched fall", "market falling, and BTC 25%+ below its 100-day average or BTC funding negative over three days",
                       "+212% a year, worst fall 51%: so late in a fall, rebounds are violent"),
    "lean_in": ("Lean in", "the autopilot's fund 20%+ below its own peak", "+257% a year, worst fall 62%"),
    "rebound": ("Rebound", "Strong vs Weak 14 lost 10%+ in 20 days", "+212% a year, worst fall 50%"),
}
# Facts the autopilot doesn't use: when is each one true, and what was the autopilot's next day worth then, against its usual
# day in that market, %, over how many days, and how sure that is. Six years; the full table is in EVIDENCE.md.
USUAL = {"up": 0.93, "sideways": 0.37, "down": 0.51, "stretched": -0.09}          # the autopilot's average day, %
FACTS = [
    ("Fewer stablecoins than a week ago", "stable", lambda x: x < 0, {"up": (-0.97, 204, "likely"), "sideways": (0, 240, ""), "down": (0.32, 298, "weak"), "stretched": (0, 48, "")}),
    ("Stablecoins grew 1%+ in a week", "stable", lambda x: x >= 0.01, {"up": (0.61, 394, "likely"), "sideways": (0, 125, ""), "down": (0, 109, ""), "stretched": (-0.18, 41, "weak")}),
    ("Americans pay 0.05%+ more for Bitcoin", "us_price", lambda x: x >= 0.0005, {"up": (0.56, 235, "weak"), "sideways": (0, 84, ""), "down": (0, 47, ""), "stretched": (-0.20, 26, "weak")}),
    ("Americans pay 0.05%+ less for Bitcoin", "us_price", lambda x: x <= -0.0005, {"up": (0.93, 70, "weak"), "sideways": (0, 122, ""), "stretched": (0, 56, "")}),
    ("US Bitcoin funds took in 500M+ dollars in 5 days", "funds", lambda x: x >= 500, {"up": (0, 300, ""), "sideways": (0.35, 78, "weak"), "down": (-0.96, 40, "weak")}),
    ("US Bitcoin funds lost 500M+ dollars in 5 days", "funds", lambda x: x <= -500, {"up": (0, 35, ""), "sideways": (0.38, 44, "weak"), "down": (0.59, 151, "weak")}),
    ("Small traders 2+ to 1 long", "retail", lambda x: x >= 2, {"up": (0, 31, ""), "sideways": (0, 93, ""), "stretched": (0.20, 27, "weak")}),
    ("More small traders short than long", "retail", lambda x: x < 1, {"up": (0, 345, ""), "sideways": (0, 57, "")}),
    ("Fear & greed at 20 or below", "fear", lambda x: x <= 20, {"sideways": (-0.55, 34, "weak"), "stretched": (-0.10, 92, "weak")}),
    ("Fear & greed at 75 or above", "fear", lambda x: x >= 75, {"up": (0.32, 253, "weak")}),
    ("The average Bitcoin holder is under water", "mvrv", lambda x: x < 1, {"sideways": (0, 48, ""), "down": (-0.67, 95, "weak"), "stretched": (-0.14, 46, "weak")}),
]
IN_PLAY = {"Americans pay 0.05%+ less for Bitcoin", "Small traders 2+ to 1 long", "Fear & greed at 20 or below"}      # used by Trapped crowd
SHOW = {"mvrv": lambda x: f"worth {x:.2f} times its cost", "stable": lambda x: f"{x:+.1%} in a week", "us_price": lambda x: f"{x:+.2%}", "funds": lambda x: f"{x:+,.0f}M dollars", "retail": lambda x: f"{x:.2f} long per short", "fear": lambda x: f"{x:.0f}"}
# Nine times in ten, each bot's trailing 30-day return was inside this range (%) when the market was in that state: six
# years, coins as they really ranked each day.
NORMAL = {"trend": {"up": (-18, 45), "sideways": (-20, 9), "down": (-22, 61)},
          "strong_weak": {"up": (-16, 58), "sideways": (-14, 33), "down": (-11, 31)}}


def now_ms():
    return int(time.time() * 1000)


def ist(ms, fmt="%b %d, %I:%M %p IST"):
    return datetime.fromtimestamp(ms / 1000, IST).strftime(fmt)


def read(path, default=None):
    try:
        return json.loads(Path(path).read_text())
    except Exception:
        return default


def decisions():
    try:
        out = [json.loads(x) for x in DECISIONS.read_text().strip().splitlines()]
        for d in out:                                       # the dial of Signal Vote, closed on Dec 22
            for k in ("dials", "draft_dials"):
                (d.get(k) or {}).pop("chart", None)
        return out
    except Exception:
        return []


def summary():
    src = os.environ.get("SUMMARY", SUMMARY)                # a local file for a dry run
    if not src.startswith("http"):
        return json.loads(Path(src).read_text())
    r = requests.get(f"{src}?t={now_ms()}", timeout=60)
    r.raise_for_status()
    return r.json()


def pct(x, d=1):
    return "n/a" if x is None else f"{x * 100:+.{d}f}%"


def label(s, c):
    """A market's name in words: xyz:XYZ100 -> NASDAQ-100."""
    return ((s.get("config") or {}).get("labels") or {}).get(c, c.replace("xyz:", ""))


def usd(x):
    if x is None:
        return "n/a"
    return ("-" if x < 0 else "") + (f"${abs(x):,.0f}" if abs(x) >= 1000 else f"${abs(x):,.2f}")


# ------------------------------------------------------------------------------------------------ the market by rule
def market_state(bars=None):
    """The rule's reading, since when, and the BTC closes that would change it at the next daily close."""
    bars = bars or market.candles("BTC", 260, "1d", pause=0.2)
    rg = fund.Regime(bars)
    now, i = rg.at(rg.t[-1]), len(rg.t) - 1
    while i > 101 and (rg.at(rg.t[i - 1]) or {}).get("regime") == now["regime"]:
        i -= 1
    s99, back, q = sum(rg.c[-99:]), rg.c[-30], fund.stretched_line()
    a = s99 / 99                                            # a close above this is above its own new 100-day average
    return dict(now, since=rg.t[i], up_above=max(a, back), down_below=min(a, back), stretched_at=q * s99 / (100 - q), s99=s99, back=back)


def if_close(ms, price):
    """The rule's reading if the next daily close were at this price."""
    avg, chg = (ms["s99"] + price) / 100, price / ms["back"] - 1
    name = "up" if price > avg and chg > 0 else "down" if price < avg and chg < 0 else "sideways"
    return dict(ms, regime=name, price=price, avg100=avg, vs_avg_pct=(price / avg - 1) * 100, chg30_pct=chg * 100)


def switches(ms, day):
    """What the autopilot would do if the day closed beyond each of its price lines, all other readings as they are now."""
    out = []
    for p in sorted({ms["stretched_at"], ms["down_below"], ms["up_above"]}, key=lambda x: abs(x / ms["price"] - 1)):
        above = p > ms["price"]
        q = if_close(ms, p * (1.001 if above else 0.999))
        on = fund.active_plays(q, day)
        out.append(f"- A close {'above' if above else 'below'} {usd(p)} ({(p / ms['price'] - 1) * 100:+.0f}% from here): {MARKET[q['regime']]}, "
                   f"{', '.join(PLAYS[x][0] for x in on) or 'no play'} on, {plan_text(fund.compose(q['regime'], None, on))}.")
    return out


def moves(curve, name, days, now):
    """Return over the last `days`. None when the record has no point near that moment (within a tenth of the span)."""
    pts = [(p["t"], p["eq"][name]) for p in curve if p["eq"].get(name) is not None]
    if len(pts) < 2:
        return None
    t0 = now - days * DAY
    t, e = min(pts, key=lambda x: abs(x[0] - t0))
    return pts[-1][1] / e - 1 if abs(t - t0) <= max(0.1 * days * DAY, 5 * HOUR) else None


def below_peak(curve, name):
    e = ([fund.START] if name in fund.BOOKS else []) + [p["eq"][name] for p in curve if p["eq"].get(name) is not None]
    return e[-1] / max(e) - 1 if e else 0.0


def reading(play, day, ms):
    """The number behind a play, in words."""
    g, n = day.get, "n/a"
    if play == "broad_rise":
        return f"{MARKET[ms['regime']]}, {n if g('breadth') is None else format(g('breadth'), '.0%')} of the top 30"
    if play == "trapped_crowd":
        w = [n if g(k) is None else SHOW[k](g(k)) for k in ("retail", "fear", "us_price")]
        near = "stretched" if ms["price"] / ms["avg100"] <= fund.stretched_line() else "not stretched"
        return f"{MARKET[ms['regime']]}, {near}; small traders {w[0]}, fear & greed {w[1]}, Americans pay {w[2]}"
    if play == "stretched_fall":
        return f"{MARKET[ms['regime']]}, BTC {ms['price'] / ms['avg100'] - 1:+.0%} from the average, funding {n if g('funding') is None else format(g('funding'), '+.1%')} a year"
    return pct(g("below_peak" if play == "lean_in" else "rv20"))


def plan_text(p):
    """A plan in words."""
    on = [f"{NAMES[k]} {v['weight'] * p['size']:.2f}x ({SIDE[v['side']]})" if v["side"] != "off" and v["weight"] else f"{NAMES[k]} off" for k, v in p["sleeves"].items()]
    return f"total size {p['size']:g}x: " + ", ".join(on)


def dials_text(d):
    off = [f"{'whole fund' if k == 'size' else NAMES.get(k, k)} x{v:g}" for k, v in d.items() if v != 1]
    return ", ".join(off) if off else "all at 1 (same as the autopilot)"


# ------------------------------------------------------------------------------------------------ the analysts' day
def naveens_notes(days=3):
    """What Naveen wrote under "Naveen's notes" in the last journal entries."""
    out = []
    for f in sorted(JOURNAL.glob("20*.md"))[-days:]:
        for part in f.read_text().split("**Naveen's notes:**")[1:]:
            note = " ".join(part.split("\n## ")[0].split())
            if note:
                out.append(f"- **Naveen wrote on {f.stem}:** {note}")
    return out


def activity(s, now, hours=24, candles=market.candles):
    """What the bots did since yesterday, and anything that doesn't look right: every trade is held against the
    exchange's own candle of that hour, every open trade against its stop."""
    did, odd, marks, bars = [], [], s.get("marks", {}), {}
    who_is = {v: NAMES[k] for k, v in WATCH.items()}
    nm = lambda c: label(s, c)
    side = lambda x: "long" if x in (1, "long") else "short"

    def real(who, what, c, px, t):                          # was this price really traded in the hour that ended at t?
        if c not in bars:
            try:
                bars[c] = {b["t"] + HOUR: b for b in candles(c, hours + 8, "1h", pause=0.2)}
            except Exception:
                bars[c] = {}
        b = bars[c].get(t // HOUR * HOUR)
        if b and not b["l"] * 0.997 <= px <= b["h"] * 1.003:
            odd.append(f"{who} {what} {nm(c)} at {px:,.6g}, but it traded between {b['l']:,.6g} and {b['h']:,.6g} in that hour")

    for b, who in who_is.items():
        pos, parts = (s.get("positions") or {}).get(b) or {}, []
        for t in s.get("trades", []):
            if t["strategy"] == b and t.get("booked", t["closed"]) > now - hours * HOUR:
                parts.append(f"closed {side(t['side'])} {nm(t['asset'])}, {t['entry']:,.6g} to {t['exit']:,.6g} at {ist(t['closed'], '%I:%M %p')}, {usd(t['pnl'])} ({t['reason']})")
                real(who, "closed", t["asset"], t["exit"], t["closed"])
        for c, p in pos.items():
            if p["opened"] > now - hours * HOUR:
                parts.append(f"opened {side(p['side'])} {nm(c)} at {p['entry']:,.6g}")
                real(who, "opened", c, p["entry"], p["opened"])
            m = marks.get(c)
            if m is None:
                odd.append(f"{who} holds {nm(c)}, which has no price")
            elif p["side"] * (m - p["stop"]) < -0.002 * m:
                odd.append(f"{who}'s {nm(c)} is past its stop ({p['stop']:,.6g}, price {m:,.6g}) and still open")
        did.append(f"- {who}: " + ("; ".join(parts) if parts else "no trades") + ".")
    lag = (s["updated"] - s.get("engine_T", s["updated"])) / HOUR
    if lag > 3:
        odd.append(f"the bots' clock is {lag:.0f} hours behind")
    return did, odd


def events(hours=48):
    """Scheduled US events that can move everything, from a free public calendar."""
    try:
        r = requests.get(CALENDAR, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        now, out = now_ms(), []
        for e in r.json():
            t = int(datetime.fromisoformat(e["date"]).timestamp() * 1000)
            if e["country"] == "USD" and e["impact"] in ("High", "Medium", "Holiday") and now - HOUR <= t <= now + hours * HOUR:
                more = ", ".join(f"{k} {e[k]}" for k in ("forecast", "previous") if e.get(k))
                out.append(f"- {ist(t)}: {e['title']} ({e['impact'].lower()} impact{', ' + more if more else ''})")
        return out or [f"- none in the next {hours} hours (the calendar ends on Saturday: check next week by web search on Fridays and Saturdays)"]
    except Exception as e:
        return [f"- calendar unavailable ({str(e)[:60]}): check today's and tomorrow's US events by web search"]


# ------------------------------------------------------------------------------------------------ results of past decisions
def results(curve, decs, now):
    """What each decision made against the autopilot, from its hour to the next decision."""
    def at(name, t):
        return next((p["eq"][name] for p in curve if p["t"] >= t and p["eq"].get(name) is not None), None)
    out = []
    last = {n: next((p["eq"][n] for p in reversed(curve) if p["eq"].get(n) is not None), None) for n in fund.BOOKS}
    for i, d in enumerate(decs):
        t1 = decs[i + 1]["t"] if i + 1 < len(decs) else None
        a = {n: at(n, d["t"]) for n in ("fund_manager", "fund_auto")}
        b = {n: (at(n, t1) if t1 else last[n]) for n in a}
        if all(a.values()) and all(b.values()):
            m, p = b["fund_manager"] / a["fund_manager"] - 1, b["fund_auto"] / a["fund_auto"] - 1
            out.append(dict(d, auto_pct=round(p * 100, 3), vs_auto_pct=round((m - p) * 100, 2), days=round(((t1 or now) - d["t"]) / DAY, 2)))
    return out


def share(dials, pk, call=None):
    """How much of the autopilot's risk a plan takes: 1 = the same, 0.5 = half. call: the manager's own reading of the market."""
    r, day = pk["market"], pk["day"]
    auto = fund.compose(r["regime"], None, fund.active_plays(r, day))
    mine = dict(r, regime=call or r["regime"])
    return fund.risk(fund.compose(mine["regime"], dials, fund.active_plays(mine, day))) / fund.risk(auto)


def score(decs):
    """The manager against the autopilot, % of the fund: in total, what its average size alone would have made (anyone can
    run bigger), and the rest, which is judgement."""
    days = sum(d["days"] for d in decs)
    avg = sum(d.get("share", 1) * d["days"] for d in decs) / days if days else 1.0
    total, size = sum(d["vs_auto_pct"] for d in decs), sum((avg - 1) * d["auto_pct"] for d in decs)
    return {"total": total, "size": size, "judgement": total - size, "share": avg}


def running_call(decs, now):
    """The manager's own reading of the market, while it can still be repeated: (call, until) or (None, None). In its last
    hours it counts as over, or a repeated call would be filed and die the same night."""
    last = decs[-1] if decs else {}
    return (last["call"], last["call_until"]) if last.get("call") and (last.get("call_until") or 0) > now + 12 * HOUR else (None, None)


# ------------------------------------------------------------------------------------------------ the packet
def brief():
    """The market brief from desk/desk.py, without the parts about the old Desk and the bots (they are below)."""
    try:
        t = subprocess.run([sys.executable, str(ROOT / "desk" / "desk.py"), "brief"], capture_output=True, text=True, timeout=420).stdout
        a, b = t.find("Fear & greed"), t.find("\nBots last ran")
        q = t.find("## Quant panel")
        return (t[a:b if b > 0 else None].strip() + "\n\n" + t[q:].strip()) if a >= 0 and q >= 0 else t or "unavailable"
    except Exception as e:
        return f"unavailable: {str(e)[:120]}"


def fund_flow_5d():
    """Money into or out of the US spot Bitcoin funds over the last five full trading days, $M."""
    try:
        sys.path.insert(0, str(ROOT / "desk"))
        import desk
        return sum(t for _, t in desk.etf_flows()[1:6])
    except Exception:
        return None


def holders():
    """Bitcoin's market value over what its holders paid (Coin Metrics); below 1 the average holder is under water."""
    try:
        r = requests.get("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics", timeout=30,
                         params={"assets": "btc", "metrics": "CapMVRVCur", "frequency": "1d", "page_size": 1, "paging_from": "end"})
        return float(r.json()["data"][-1]["CapMVRVCur"])
    except Exception:
        return None


def facts_table(day, ms):
    """The outside facts that are true today and what each has been worth in this kind of market."""
    stretched = ms["regime"] == "down" and ms["price"] / ms["avg100"] <= fund.stretched_line()
    state = "stretched" if stretched else ms["regime"]
    rows = []
    for name, key, test, worth in FACTS:
        x = day.get(key)
        if x is None or not test(x):
            continue
        if state in worth:
            v, n, sure = worth[state]
            rows.append(f"| {name} | {SHOW[key](x)} | {'nothing' if not v else f'{v:+.2f}% a day'} | {sure or 'measured'} | {n} |")
        else:
            seen = "already in Trapped crowd" if state == "down" and name in IN_PLAY else "never measured here"
            rows.append(f"| {name} | {SHOW[key](x)} | {seen} | - | - |")
    where = "a stretched fall" if stretched else "a falling market that isn't stretched" if state == "down" else f"a {MARKET[ms['regime']]} market"
    return rows, f"{where}, where its usual day is {USUAL[state]:+.2f}%"


def practice_table(held, now):
    """What a practice call can rest on, coin by coin: is the reason for the trade still there?"""
    if not held:
        return ["The fund holds nothing, so there is nothing to call."]

    def coin(c, n=31):
        x = [b["c"] for b in market.candles(c, n, "1d", pause=0.2)]
        r = [b / a - 1 for a, b in zip(x, x[1:])]
        return x[-1] / x[-15] - 1, (sum(v * v for v in r) / len(r)) ** 0.5
    try:
        btc = pct(coin("BTC")[0])
    except Exception:
        btc = "n/a"
    L = ["", f"| position | bot | open since | price against us since then | last 24 hours, against us | a normal day | 14 days (Bitcoin {btc}) | funding a year, 3 days | called? |", "|---|---|---|---|---|---|---|---|---|"]
    for name, h in held.items():
        try:
            m14, day = coin(h["coin"])
            hr = [b["c"] for b in market.candles(h["coin"], 25, "1h", pause=0.2)]
            f = [r for _, r in market.funding_history(h["coin"], 72)]
            cells = [pct(-h["side"] * (hr[-1] / h["entry"] - 1)), pct(-h["side"] * (hr[-1] / hr[0] - 1)), f"{day:.1%}", pct(m14), pct(sum(f) / len(f) * 24 * 365, 0) if f else "n/a"]
        except Exception:
            cells = ["n/a"] * 5
        L.append(f"| {'long' if h['side'] > 0 else 'short'} {name} | {NAMES[next(k for k, b in BOT.items() if b == h['bot'])]} | {ist(h['opened'], '%b %d')} | " + " | ".join(cells) + f" | {'yes' if h['called'] else 'no'} |")
    return L


def practice_log(calls, n=6):
    """The last calls and what became of them."""
    if not calls:
        return []
    L = ["", "| called | position | because | closing made | against closing any | state |", "|---|---|---|---|---|---|"]
    for c in calls[-n:]:
        num = lambda k: f"{c[k]:+.2f}%" if c.get(k) is not None else "not known yet"
        L.append(f"| {ist(c['t'], '%b %d')} | {'long' if c['side'] > 0 else 'short'} {c['name']} | {c['broken']} | {num('made_pct')} | {num('edge_pct')} | {'finished' if c.get('done') else 'running'} |")
    return L


def packet(s=None, ms=None, live=None, brief_text=None, cal=None):
    now, s = now_ms(), s or summary()
    ms = ms or market_state()
    curve, st, marks = s["curve"], s["stats"], s.get("marks", {})
    books = (s.get("fund") or {}).get("books") or {}
    live = dict(live or fund.read_signals((s.get("config") or {}).get("top30") or []))
    live.update(below_peak=below_peak(curve, "fund_auto"), rv20=moves(curve, BOT["strong_weak"], 20, now))
    day = (books.get("fund_auto") or {}).get("day") or live  # what the autopilot read at the last daily close
    btc = marks.get("BTC", ms["price"])
    ms_now = if_close(ms, btc)
    active, soon = fund.active_plays(ms, day), fund.active_plays(ms_now, live)
    past = decisions()
    decs, (call, until) = results(curve, past, now), running_call(past, now)
    plan = fund.compose(ms["regime"], None, active)
    age, to_close = (now - s["updated"]) / HOUR, (DAY - now % DAY) / HOUR
    did, odd = activity(s, now)
    pid = datetime.fromtimestamp(now / 1000, IST).strftime("%Y-%m-%d-%H%M")
    L = [f"# Packet {pid}", f"Written {ist(now)}. Every number in your evidence must come from here. Web search is for news and dates only.", ""]

    bad = [f"{k}: {v}" for k, v in (s.get("errors") or {}).items() if not k.startswith("news")]
    L += ["## 1. Pipes", f"- The bots last ran {age:.1f} hours ago" + (" -- **STALE, say so first**" if age > 8 else " (fine: GitHub is often 4 hours late)") + ".",
          "- Data problems: " + ("; ".join(bad) if bad else "none") + ".",
          "- Every trade of the last 24 hours against the exchange's own prices, every open trade against its stop: " + ("; ".join(odd) if odd else "all fine") + ".",
          f"- Fund books running: {len(books)} of 3" + ("" if books else " (the fund starts on the next bot run)") + ".", *naveens_notes(), ""]

    L += ["## 2. The market, by the rule",
          f"- **{MARKET[ms['regime']].upper()}** since {ist(ms['since'], '%b %d')} ({(ms['t'] - ms['since']) / DAY:.0f} days). BTC closed the day at {usd(ms['price'])}, is at {usd(btc)} now; "
          f"100-day average {usd(ms['avg100'])} ({ms['vs_avg_pct']:+.0f}%); 30-day change {ms['chg30_pct']:+.0f}%.",
          f"- At the next daily close (5:30 AM IST, in {to_close:.0f} hours): above {usd(ms['up_above'])} it becomes RISING, below {usd(ms['down_below'])} it is FALLING, in between SIDEWAYS."]
    if call:
        L.append(f"- You are overruling the rule: you called the market {MARKET[call]} until {ist(until)}. Repeat the call to keep it, or go back to the rule.")
    L.append("")

    L += ["## 3. What the autopilot does with it", f"- Right now: {plan_text(plan)}.",
          f"- Plays that are on: {', '.join(PLAYS[p][0] for p in active) if active else 'none'}." +
          (f" If the day closed right now: {MARKET[ms_now['regime']]}, with {', '.join(PLAYS[p][0] for p in soon) or 'no play'} on." if (soon, ms_now['regime']) != (active, ms['regime']) else " Nothing would change if the day closed right now.")]
    if "stretched_fall" in active:
        why = [x for x, y in ((f"BTC is below {usd(ms['stretched_at'])}", ms["price"] / ms["avg100"] <= fund.stretched_line()),
                              ("funding is negative over three days", day.get("funding") is not None and day["funding"] < 0)) if y]
        L.append(f"- Stretched fall is on because {' and '.join(why)}.")
    L += ["", "**What would change it** (at a daily close, with today's other readings)", *switches(ms_now, live)]
    L += ["", "| play | on when | at the last daily close | with Bitcoin's price right now | on? | it does | tested on top of the playbook |", "|---|---|---|---|---|---|---|"]
    for k, (name, when, tested) in PLAYS.items():
        does = dials_text({d: v for d, v in fund.play_dials([k]).items()})
        L.append(f"| {name} | {when} | {reading(k, day, ms)} | {reading(k, live, ms_now)} | {'**ON**' if k in active else 'off'} | {does} | {tested} |")
    week = sorted(((s.get("fund") or {}).get("signals") or {}).items())[-8:]
    if len(week) > 1:
        cell = lambda v, k, f: "n/a" if v.get(k) is None else format(v[k], f)
        L += ["", "| day by day | " + " | ".join(k[5:] for k, _ in week) + " |", "|---" * (len(week) + 1) + "|"]
        for lab, k, f in (("top 30 above their average", "breadth", ".0%"), ("BTC funding a year", "funding", "+.1%"), ("small traders long per short", "retail", ".2f"),
                          ("fear & greed", "fear", ".0f"), ("Americans pay for Bitcoin", "us_price", "+.2%"), ("stablecoins over a week", "stable", "+.1%")):
            L.append(f"| {lab} | " + " | ".join(cell(v, k, f) for _, v in week) + " |")
    L += ["\nYour dials multiply this. 1 = leave it to the autopilot.", ""]
    rows, where = facts_table(dict(live, funds=fund_flow_5d(), mvrv=holders()), ms_now)
    L += [f"**Facts the autopilot doesn't use here, and what they did to its next day in {where}**", ""]
    L += (["| true today | reading | worth | how sure | days behind it |", "|---|---|---|---|---|"] + rows if rows else ["None of the measured facts is true today."]) + [""]

    L += ["## 4. Scoreboard", "| book | money | since it began | 24 hours | 7 days | 30 days | from its peak |", "|---|---|---|---|---|---|---|"]
    t0 = next((p["t"] for p in curve if p["eq"].get("fund_auto") is not None), None)
    for n, lab in (("fund_manager", "**Your fund**"), ("fund_auto", "Snowball: the autopilot, no AI"), ("fund_equal", "Equal halves, never touched")):
        if n in books:
            L.append(f"| {lab} | {usd(books[n]['equity'])} | {pct(books[n]['equity'] / fund.START - 1)} | {pct(moves(curve, n, 1, now))} | {pct(moves(curve, n, 7, now))} | {pct(moves(curve, n, 30, now))} | {pct(below_peak(curve, n))} |")
    if len(books) == 3 and t0:
        h = [p["eq"]["hold_btc"] for p in curve if p["t"] >= t0 and p["eq"].get("hold_btc")]
        sc = score(decs)
        L.append(f"\nJust holding Bitcoin over the same time: {pct(h[-1] / h[0] - 1) if h else 'n/a'}. "
                 f"You against the autopilot: **{usd(round(books['fund_manager']['equity'] - books['fund_auto']['equity'], 2))}**" +
                 (f" ({sc['total']:+.2f}%): {sc['size']:+.2f}% from running {sc['share']:.2f} times its size on average, {sc['judgement']:+.2f}% from judgement." if decs else "."))
    L.append("")

    L += ["## 5. Your analysts", "| analyst | its own account | 7 days | 30 days | from its peak | normal 30 days in this market | made for your fund, before funding | holds |", "|---|---|---|---|---|---|---|---|"]
    made = (books.get("fund_manager") or {}).get("by_bot") or {}
    for k, b in WATCH.items():
        lo, hi = NORMAL[k][ms["regime"]]
        m30 = moves(curve, b, 30, now)
        flag = "" if m30 is None or lo <= m30 * 100 <= hi else " **OUTSIDE**"
        pos = (s.get("positions") or {}).get(b) or {}
        holds = ", ".join(f"{'long' if p['side'] > 0 else 'short'} {label(s, c)}" for c, p in list(pos.items())[:10]) or "nothing"
        L.append(f"| {NAMES[k]} | {usd(st[b]['equity'])} | {pct(moves(curve, b, 7, now))} | {pct(m30)}{flag} | {pct(below_peak(curve, b))} | {lo:+.0f}% to {hi:+.0f}% | {usd(made.get(b, 0.0)) if k in BOT else 'not followed'} | {holds} |")
    L += ["", "- The fund follows Breakout only on BTC, ETH, SOL, XRP and BNB, at 1.5 times its size. It follows Strong vs Weak 14 in full.",
          "- Strong vs Weak 14 opens no new longs while BTC is under its 100-day average, so in a fall it is a pure short bet too.",
          "- Changes under $1 are skipped on paper. The real exchange's smallest order is $10.", "", "**What they did in the last 24 hours** (entry to exit, India time)", *did, ""]

    held = (books.get("fund_manager") or {}).get("held") or []
    L += ["## 6. What your fund holds"]
    oneway = False
    if held:
        eq = books["fund_manager"]["equity"]
        val = lambda h: h["qty"] * marks.get(h["coin"], h["entry"])
        net, gr = sum(h["side"] * val(h) for h in held), sum(val(h) for h in held)
        oneway, loss = abs(net) / gr > 0.8, 0.0
        for h in held:
            p = ((s.get("positions") or {}).get(h["bot"]) or {}).get(h["coin"])
            if p and h["sleeve"] != "strong_weak":
                loss += min(0.0, h["side"] * h["qty"] * (p["stop"] - marks.get(h["coin"], h["entry"])))
        L += ["| coin | side | size | of the fund | from |", "|---|---|---|---|---|"]
        L += [f"| {label(s, h['coin'])} | {'long' if h['side'] > 0 else 'short'} | {usd(val(h))} | {val(h) / eq:.0%} | {NAMES[h['sleeve']]} |" for h in held]
        turn = {k: sum(val(h) for h in held if h["sleeve"] == k) / 4 for k in BOT}
        L += [f"\nTotal {gr / eq:.2f}x the fund, net {net / eq:+.2f}x: a **{'one-way bet' if oneway else 'two-way book'}**. If every market rises 10%: {net / eq * 10:+.1f}% of the fund; if every market falls 10%: {-net / eq * 10:+.1f}%.",
              f"If every Breakout stop is hit: {usd(round(loss, 2))} ({loss / eq:+.1%}). Strong vs Weak 14 has no stops; it halves itself after a 5% day.",
              f"A quarter turn of `size` moves about {usd(sum(turn.values()))} of these positions: " + ", ".join(f"{NAMES[k]} {usd(v)}" for k, v in turn.items()) + "."]
        have = {(h["sleeve"], h["coin"]) for h in held}
        now_plan = (books["fund_manager"].get("plan") or plan)["sleeves"]
        miss = [f"{label(s, c)} from {NAMES[k]}" for k, b in BOT.items() for c, p in ((s.get("positions") or {}).get(b) or {}).items()
                if (k, c) not in have and p["side"] in fund.SIDES[now_plan[k]["side"]] and now_plan[k]["weight"] and (not fund.SLEEVES[k]["coins"] or c in fund.SLEEVES[k]["coins"])]
        if miss:
            L.append("In a bot but not in your fund, because the order was under $10: " + ", ".join(miss) + ".")
        L.append("")
    else:
        L += ["Nothing.", ""]

    calls, pheld, lost = [], {}, ""
    try:
        calls = practice.update(practice.load(), s, now, market.candles, market.funding_history)
        if calls:
            practice.save(calls)
    except Exception as e:                                   # practice must never stop the review: no calls tonight, and say so
        lost = f"**manager/data/practice.json can't be read ({type(e).__name__}): make no practice calls and tell Naveen.**"
    pheld = {} if lost else {label(s, h["coin"]): dict(h, called=any((c["bot"], c["coin"], c["opened"]) == (h["bot"], h["coin"], h["opened"]) for c in calls)) for h in practice.holdings(s)}
    L += ["### Practice calls: close this position?", lost or practice.line(calls), *practice_table(pheld, now), *practice_log(calls), ""]

    L += ["## 7. US events in the next 48 hours", *(cal or events()), ""]
    L += ["## 8. Your last decisions"]
    L += [f"- {ist(d['t'], '%b %d')}: {dials_text(d['dials'])}; confidence {d['confidence']}; judge: {d['verdict']}; against the autopilot {d['vs_auto_pct']:+.2f}% over {d['days']} days. {d['reason'][:160]}"
          for d in decs[-7:]] or ["- none yet"]
    if past:
        L.append(f"\nLast time you said it would be wrong if: \"{past[-1]['wrong_if']}\" Did that happen?")
    L += ["", "## 9. Your lessons", (LESSONS.read_text().strip() if LESSONS.exists() else "none yet"), ""]
    L += ["## 10. Market detail", "Neutral funding on Hyperliquid is about +11% a year: below that, shorts are the crowded side. This section shows this moment and several "
          "exchanges; section 3 shows the daily averages that the plays read, so the same thing can differ a little.", brief_text or brief(), ""]
    text = "\n".join(L)
    TODAY.mkdir(parents=True, exist_ok=True)
    for f in ("draft.json", "verdict.json", "final.json"):
        (TODAY / f).unlink(missing_ok=True)
    (TODAY / "packet.md").write_text(text)
    (TODAY / "packet.json").write_text(json.dumps({
        "id": pid, "t": now, "regime": ms["regime"], "active": active, "plays_ask": fund.play_dials(active), "one_way": oneway,
        "market": {k: ms[k] for k in ("regime", "price", "avg100")}, "day": day,
        "stale_h": round(age, 1), "held": pheld, "running_call": call, "running_until": until, "books": {n: v.get("equity") for n, v in books.items()}}))
    return text


# ------------------------------------------------------------------------------------------------ checking the work
NEED = {"market": dict, "dials": dict, "confidence": int, "likelier_mistake": str, "reason": str, "evidence": list, "against": str,
        "wrong_if": str, "analysts": dict, "yesterday": str}
WORDS = 80                                                  # the most any one text in a plan may have
NUMBER = re.compile(r"(?<![\w.])[-+$]*\d[\d,]*(?:\.\d+)?")
_M = "(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
DATE = re.compile(rf"\b{_M}\.? \d{{1,2}}(?:st|nd|rd|th)?\b(?:,? \d{{4}})?|\b\d{{1,2}}(?:st|nd|rd|th)? {_M}\b(?:,? \d{{4}})?|\b\d{{4}}-\d\d-\d\d|\b\d{{1,2}}:\d\d(?: ?[ap]m)?|\b\d{{1,2}} ?[ap]m\b", re.I)


def numbers(text):
    """[(value, decimals)] of every number in a text. Signs and separators are dropped; dates and times don't count."""
    out = []
    for m in NUMBER.findall(DATE.sub(" ", text)):
        x = m.lstrip("-+$").replace(",", "").rstrip(".")
        out.append((float(x), len(x.split(".")[1]) if "." in x else 0))
    return out


def unknown(text, pool):
    """Numbers in the text that are not in the packet, not even rounded. Single digits are not checked."""
    return [f"{x:,.{d}f}" for x, d in numbers(text) if (x >= 10 or d) and not any(abs(y - x) <= 0.5 * 10 ** -d + 1e-9 for y in pool)]


def news_facts(p):
    """News counts as a fact when two different sites report it. Returns (how many count, problems)."""
    good, bad = 0, []
    for n in p.get("news") or []:
        urls = [u for u in n.get("sources") or [] if isinstance(u, str)] if isinstance(n, dict) else []
        hosts = {re.sub(r"^(?:https?://)?(?:www\.)?", "", u).split("/")[0] for u in urls}
        if isinstance(n, dict) and n.get("what") and n.get("date") and len(hosts) >= 2:
            good += 1
        else:
            bad.append("each news item needs what, date and two sources from different sites")
    return good, bad[:1]


def check_plan(p, pk, past, packet_text=None, tests=""):
    """Problems with a draft or final plan; an empty list means it is fine. Numbers in the evidence must come from tonight's
    packet; the explanations may also quote the six-year tests. Whether a number means what the plan says is the judge's job."""
    bad = []
    if p.get("packet") != pk["id"]:
        bad.append(f"packet must be {pk['id']}")
    bad += [f"{k} is missing" for k, t in NEED.items() if not isinstance(p.get(k), t) or not p[k]]
    if bad:
        return bad
    m, d, conf = p["market"], p["dials"], p["confidence"]
    if m.get("call") not in fund.PLAYBOOK or not m.get("why"):
        bad.append("market needs call (up, sideways or down) and why")
    if conf not in (1, 2, 3, 4, 5):
        bad.append("confidence is 1 to 5: how sure you are that this is the best plan for the coming week")
    if p["likelier_mistake"] not in ("too small", "too big"):
        bad.append('likelier_mistake is "too small" or "too big"')
    if set(p["analysts"]) != set(WATCH) or not all(p["analysts"].values()):
        bad.append(f"analysts needs one line each for {', '.join(WATCH)}")
    long = {"market.why": m.get("why"), **{k: p[k] for k in ("reason", "against", "wrong_if", "yesterday")}, **{f"analysts.{k}": v for k, v in p["analysts"].items()}}
    bad += [f"{k} has {len(str(v).split())} words: say it in {WORDS} (Naveen reads this on his phone)" for k, v in long.items() if len(str(v).split()) > WORDS]
    if set(d) != set(fund.DIALS):
        return bad + [f"dials must be exactly {', '.join(fund.DIALS)}"]
    for k, v in d.items():
        lo, hi = fund.DIALS[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi or abs(v * 4 - round(v * 4)) > 1e-9:
            bad.append(f"{k} must be between {lo:g} and {hi:g} in steps of 0.25")
    if bad:
        return bad
    # --- the evidence: numbers from the packet, and more of it the further the plan is from what was tested
    news, bad = news_facts(p)
    facts = len([e for e in p["evidence"] if isinstance(e, str) and numbers(e)]) + news
    if packet_text:
        tonight = [x for x, _ in numbers(packet_text)]
        both = tonight + [x for x, _ in numbers(tests)]
        for where, text, pool in [("evidence", e, tonight) for e in p["evidence"] if isinstance(e, str)] + [("market.why", m["why"], both), ("reason", p["reason"], both)]:
            if unknown(text, pool):
                bad.append(f"not in the packet: {', '.join(unknown(text, pool))} (in {where}: \"{text[:60]}\")")
    ask, sh, eps = pk["plays_ask"], share(d, pk), 1e-9
    gets = {k: d["size"] * d[k] for k in BOT}               # what each analyst really gets, against the autopilot
    why = None
    if (ask["size"] - 1) * (sh - 1) < -eps or any((ask[k] - 1) * (gets[k] - 1) < -eps for k in BOT):
        why = "this works against a tested play that is on"
    elif sh > 1 + eps and pk["regime"] != "up":
        why = f"this takes {sh:.2f} times the autopilot's risk in a {MARKET[pk['regime']]} market, which added risk but hardly any money in the tests"
    elif sh < 0.5 - eps:
        why = f"this takes only {sh:.2f} times the autopilot's risk"
    if sh > 1.5 + eps:
        bad.append(f"together the dials take {sh:.2f} times the autopilot's risk: 1.5 is the most")
    off = [k for k in d if d[k] != 1]
    if why and (conf < 4 or facts < 3):
        bad.append(f"{why}: that needs confidence 4 or 5 and three facts (numbers from the packet, or news with two sources)")
    elif off and facts < 2:
        bad.append("a dial away from 1 needs two facts (numbers from the packet, or news with two sources)")
    elif not facts:
        bad.append("evidence needs at least one fact with a number (dates don't count)")
    # --- no fidgeting: every reversal costs fees and a missed move. Going back to 1 is always allowed
    old = past[-1]["dials"] if past else fund.NEUTRAL
    moved = [k for k in off if d[k] != old[k]]
    if len(moved) > 2:
        bad.append(f"at most two dials may move in one review (moved: {', '.join(moved)}); going back to 1 is always allowed")
    past_own = [x for x in past if x.get("verdict") != "block"]       # what the judge blocked was never his own move
    recent = [x for x in past_own if pk["t"] - x["t"] < 3 * DAY]
    for k in moved:
        before = past_own[-len(recent) - 1]["dials"][k] if len(past_own) > len(recent) else 1
        path = [before] + [x["dials"][k] for x in recent]
        step = next((b - a for a, b in zip(path[-2::-1], path[:0:-1]) if b != a), 0)
        if step * (d[k] - old[k]) < 0:
            bad.append(f"{k} was moved the other way less than 3 days ago: leave it, or put it back to 1")
    # --- overruling the market rule: rare, with proof, for three days, and then the rule speaks first
    if m["call"] not in (pk["regime"], pk.get("running_call")):
        if conf < 4 or facts < 3:
            bad.append("overruling the market rule needs confidence 4 or 5 and three facts")
        if any(x.get("call") and pk["t"] - (x.get("call_until") or 0) < 3 * DAY for x in past):
            bad.append("the rule was overruled less than 3 days ago: let it speak first")
    return bad


def check_practice(p, pk, packet_text=None, draft=None):
    """The practice calls, and that each rests on a number of tonight's packet or on news with two sources."""
    bad = practice.check(p, pk, draft)
    if not bad and p["practice"]:
        tonight, news = [x for x, _ in numbers(packet_text or "")], [n for n in p.get("news") or [] if news_facts({"news": [n]})[0]]
        for c in p["practice"]:
            wrong = unknown(c["broken"], tonight) if packet_text else []
            if wrong:
                bad.append(f"practice {c['coin']}: not in the packet: {', '.join(wrong)}")
            if not numbers(c["broken"]) and not any(re.search(rf"\b{re.escape(c['coin'])}\b", n["what"], re.I) for n in news):
                bad.append(f"practice {c['coin']}: broken needs a number from the packet, or a news item with two sources that names {c['coin']}")
    return bad


def check_answers(f, v, draft):
    """The final plan against the judge: every point answered, and nothing changed that no accepted point asked for."""
    bad, points, ans = [], v.get("must_fix") or [], f.get("answers") or []
    if points and (len(ans) != len(points) or any(not isinstance(a, dict) or a.get("response") not in ("accept", "reject") or not a.get("because") for a in ans)):
        bad.append(f"answers must take each of the judge's {len(points)} points in order: response accept or reject, and because")
    elif points and any(a["response"] == "reject" and not re.search(r"\d", a["because"]) for a in ans):
        bad.append("rejecting a point of the judge needs a number in because")
    same = f.get("dials") == draft.get("dials") and (f.get("market") or {}).get("call") == (draft.get("market") or {}).get("call")
    if not same and not (points and any(isinstance(a, dict) and a.get("response") == "accept" for a in ans)):
        bad.append("the dials and the call must be the draft's: only an accepted point of the judge may change them")
    return bad


def digest(p):
    keys = ("market", "dials", "confidence", "likelier_mistake", "reason", "evidence", "news", "against", "wrong_if", "practice")
    return hashlib.sha256(json.dumps({k: p.get(k) for k in keys}, sort_keys=True).encode()).hexdigest()[:10]


SCORES = ("truth", "edge", "money", "discipline", "clarity")


def check_verdict(v, draft, pk):
    bad = []
    if v.get("packet") != pk["id"]:
        bad.append(f"packet must be {pk['id']}")
    if v.get("draft") != digest(draft):
        bad.append(f"the draft changed or you copied its id wrongly: read manager/today/draft.json again (its id is now {digest(draft)}) and judge that one")
    if v.get("verdict") not in ("pass", "revise", "block"):
        bad.append("verdict must be pass, revise or block")
    if not isinstance(v.get("scores"), dict) or any(v["scores"].get(k) not in range(0, 6) for k in SCORES):
        bad.append(f"scores needs {', '.join(SCORES)}, each 0 to 5")
    fix = v.get("must_fix")
    if not isinstance(fix, list) or len(fix) > 3 or any(not isinstance(x, dict) or not x.get("point") or not x.get("fix") for x in fix):
        bad.append("must_fix is a list of at most three {point, fix}")
    elif v.get("verdict") in ("revise", "block") and not fix:
        bad.append(f"a {v['verdict']} verdict needs at least one must_fix")
    if not v.get("one_line"):
        bad.append("one_line is missing")
    if v.get("notes") and (not isinstance(v["notes"], list) or len(v["notes"]) > 3):
        bad.append("notes is a list of at most three remarks that need no change")
    return bad


def sources():
    """Where numbers may come from: (tonight's packet, the six-year tests)."""
    f, e = TODAY / "packet.md", ROOT / "manager" / "EVIDENCE.md"
    return (f.read_text() if f.exists() else None), (e.read_text() if e.exists() else "")


def check(what):
    pk = read(TODAY / "packet.json")
    if not pk:
        return ["no packet: run `python manager/run.py packet` first"]
    p = read(TODAY / f"{what}.json")
    if not isinstance(p, dict):
        return [f"manager/today/{what}.json is missing or is not valid JSON"]
    if what == "draft":
        return check_plan(p, pk, decisions(), *sources()) + check_practice(p, pk, sources()[0])
    if what == "verdict":
        d = read(TODAY / "draft.json")
        return check_verdict(p, d, pk) if d else ["there is no draft to judge"]
    d = read(TODAY / "draft.json", {})
    return check_plan(p, pk, decisions(), *sources()) + check_answers(p, read(TODAY / "verdict.json", {}), d) + check_practice(p, pk, sources()[0], d)


# ------------------------------------------------------------------------------------------------ filing it
def submit():
    pk, d, v, f = (read(TODAY / f"{x}.json") for x in ("packet", "draft", "verdict", "final"))
    now = now_ms()
    if not (pk and d and v and f):
        raise SystemExit("submit needs packet, draft, verdict and final in manager/today")
    if now - pk["t"] > 6 * HOUR:
        raise SystemExit("the packet is more than 6 hours old: start again with a fresh one")
    past = decisions()
    if past and past[-1]["id"] == pk["id"]:
        raise SystemExit("this packet was already filed: for a new decision, start with a new packet")
    bad = [f"verdict: {x}" for x in check_verdict(v, d, pk)] + [f"final: {x}" for x in check_plan(f, pk, past, *sources()) + check_answers(f, v, d) + check_practice(f, pk, sources()[0], d)]
    if bad:
        raise SystemExit("not filed:\n- " + "\n- ".join(bad))
    blocked = v["verdict"] == "block"
    dials = dict(fund.NEUTRAL) if blocked else {k: float(x) for k, x in f["dials"].items()}
    call, until = f["market"]["call"], now + 3 * DAY
    if blocked or call == pk["regime"]:
        call, until = None, None
    elif call == pk.get("running_call"):
        until = pk["running_until"]                          # still the same overrule: it keeps its end date
    rec = {"id": pk["id"], "t": now, "regime": pk["regime"], "call": call, "call_until": until, "dials": dials, "active": pk["active"],
           "share": round(share(dials, pk, call), 3), "news": f.get("news") or [],
           **{k: f[k] for k in ("confidence", "likelier_mistake", "reason", "evidence", "against", "wrong_if", "analysts", "yesterday")},
           "market_why": f["market"]["why"], "draft_dials": d["dials"], "verdict": v["verdict"], "scores": v["scores"], "judge": v["one_line"],
           "points": v.get("must_fix") or [], "notes": v.get("notes") or [], "answers": f.get("answers") or [], "needs_naveen": f.get("needs_naveen") or "",
           "idea": f.get("idea") or "", "practice": [] if blocked else f["practice"], "books": pk["books"]}
    DATA.mkdir(parents=True, exist_ok=True)
    with DECISIONS.open("a") as fh:
        fh.write(json.dumps(rec) + "\n")
    plans = read(PLANS, [])[-200:] + [{"t": now, "id": pk["id"], "dials": dials, "call": call, "call_until": until}]
    PLANS.write_text(json.dumps(plans, indent=1))
    practice.file(rec["practice"], pk, now)
    journal(rec, now)
    print(f"filed {rec['id']}: {dials_text(dials)}" + (f"; market called {MARKET[call]} until {ist(until)}" if call else "") + (" (blocked by the judge: the fund stays on autopilot)" if blocked else ""))
    return rec


def journal(rec, now):
    """The entry Naveen reads (docs/journal.html), and the timestamp the watchdog checks."""
    f = JOURNAL / f"{datetime.fromtimestamp(now / 1000, IST):%Y-%m-%d}.md"
    b = rec["books"]
    money = ", ".join(f"{lab} ${b[n]:,.2f}" for n, lab in (("fund_manager", "the fund"), ("fund_auto", "Snowball"), ("fund_equal", "equal halves")) if b.get(n))
    plays = ", ".join(PLAYS[p][0] for p in rec["active"])
    L = [f"## Fund manager, {ist(now, '%I:%M %p').lstrip('0')} India time",
         f"**Needs Naveen:** {rec['needs_naveen'] or 'nothing'}"]
    if money:
        L.append(f"**Money:** {money}.")
    L += [f"**Plan:** {dials_text(rec['dials'])}; confidence {rec['confidence']} of 5. {rec['reason']}",
          f"**Market:** {MARKET[rec['call'] or rec['regime']]}" + (f" (overruling the rule, which says {MARKET[rec['regime']]})" if rec["call"] else "") + f". {rec['market_why']}" + (f" Plays on: {plays}." if plays else ""),
          *[f"**News, {n['date']}:** {n['what']} ({', '.join(n['sources'])})" for n in rec["news"]],
          f"**Case against:** {rec['against']}", f"**Wrong if:** {rec['wrong_if']}",
          "**The bots:**", "\n".join(f"- {NAMES[k]}: {v}" for k, v in rec["analysts"].items() if k in NAMES),
          f"**The judge:** {rec['verdict']}, {sum(rec['scores'].values())} of 25. {rec['judge']}"]
    if rec["points"] or rec["notes"]:
        L.append("\n".join([f"- {x['point']} Fix: {x['fix']}" + (f" Manager: {a['response']}, {a['because']}" if a else "")
                            for x, a in zip(rec["points"], rec["answers"] + [None] * len(rec["points"]))] + [f"- Note: {n}" for n in rec["notes"]]))
    for c in rec.get("practice") or []:
        L.append(f"**Practice call, nothing is closed:** close {c['coin']}. {c['broken']} Wrong if: {c['wrong_if']}")
    L.append(f"**Looking back:** {rec['yesterday']}")
    if rec["idea"]:
        L.append(f"**Idea to test:** {rec['idea']}")
    L.append("**Naveen's notes:**")
    JOURNAL.mkdir(parents=True, exist_ok=True)
    head = f.read_text().rstrip() + "\n\n" if f.exists() else f"# {datetime.fromtimestamp(now / 1000, IST):%Y-%m-%d}\n\n"
    f.write_text(head + "\n\n".join(L) + "\n")
    days = sorted((p.stem for p in JOURNAL.glob("20*.md")), reverse=True)
    DESK_INDEX.write_text(json.dumps({"days": days, "updated": now}))


def verify():
    """'Succeeded' is not proof (Dec 5-16): read the decision, and the plan the fund follows, back from GitHub."""
    subprocess.run(["git", "fetch", "-q", "origin", "main"], cwd=ROOT, check=True)
    show = lambda f: subprocess.run(["git", "show", f"origin/main:manager/data/{f}"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    log, plans = show("decisions.jsonl"), json.loads(show("plans.json") or "[]")
    there, here = (json.loads(log.splitlines()[-1])["id"] if log else None), (decisions() or [{}])[-1].get("id")
    ok = there == here and there is not None and bool(plans) and plans[-1]["id"] == here
    print("on GitHub: " + (f"yes, {there}" if ok else f"NO. GitHub has {there}, this machine has {here}. Commit and push again."))
    return ok


# ------------------------------------------------------------------------------------------------ Sunday
def audit(s=None):
    now, s = now_ms(), s or summary()
    curve, decs = s["curve"], results(s["curve"], decisions(), now)
    e = {n: [p["eq"][n] for p in curve if p["eq"].get(n) is not None] for n in fund.BOOKS}
    if not e["fund_manager"]:
        return "The fund has not run yet."
    m, a, q = (e[n][-1] for n in fund.BOOKS)
    L = [f"# Self-audit, {ist(now)}", "",
         f"- Your fund {usd(m)}, autopilot {usd(a)}, equal halves {usd(q)}. You against the autopilot: {usd(round(m - a, 2))}; the autopilot against equal halves: {usd(round(a - q, 2))}.",
         f"- Reviews filed: {len(decs)}. Dials away from 1 in {sum(d['dials'] != fund.NEUTRAL for d in decs)}. Judge: " +
         ", ".join(f"{sum(d['verdict'] == x for d in decs)} {x}" for x in ("pass", "revise", "block")) + ".",
         f"- Your average size was {score(decs)['share']:.2f} times the autopilot's. That alone made {score(decs)['size']:+.2f}% against it; judgement made {score(decs)['judgement']:+.2f}%." if decs else "- No review has a result yet.",
         f"- Changed after the judge spoke: {sum(d['dials'] != {k: float(v) for k, v in d['draft_dials'].items()} for d in decs)}.", ""]
    groups = {}
    for d in decs:
        off = {k: v for k, v in d["dials"].items() if v != 1}
        tags = [f"{'whole fund' if k == 'size' else NAMES[k]} {'up' if v > 1 else 'down'}" for k, v in off.items()] or ["left it to the autopilot"]
        if off:
            tags += [f"confidence {d['confidence']}", f"feared being {d['likelier_mistake']}"] + [f"during {PLAYS[p][0]}" for p in d.get("active", [])]
        if d.get("call"):
            tags.append("overruled the market rule")
        for t in tags:
            groups.setdefault(t, []).append(d["vs_auto_pct"])
    L += ["| what you did | reviews | made against the autopilot | right |", "|---|---|---|---|"]
    L += [f"| {k} | {len(v)} | {sum(v):+.2f}% | {sum(x > 0 for x in v)} of {len(v)} |" for k, v in sorted(groups.items(), key=lambda x: sum(x[1]))]
    ideas = [f"- {ist(d['t'], '%b %d')}: {d['idea']}" for d in decs[-14:] if d.get("idea")]
    L += ["", "## Practice calls", practice.line(practice.load()), *practice_log(practice.load(), 30)]
    L += ["", "## Ideas waiting for a test", *(ideas or ["- none"]), "",
          "Fetch the prices once: `python -m backtest.fetch_bn --data manager/cache` (about 10 minutes). Then test an idea in about a minute:",
          "`python -m backtest.fund_bt --data manager/cache --set KEY=VALUE` (the keys are listed at the top of backtest/fund_bt.py).",
          "Fewer than 20 reviews behind a line above means it is still mostly luck: say so."]
    return "\n".join(L)


def report(s=None):
    """January 10: every bot and book since the trial began (Dec 22, 2026), per $500."""
    s = s or summary()
    curve, t0 = s["curve"], (s.get("started") or {}).get("rel_value_14")
    if not t0:
        return "The trial has not started: Strong vs Weak 14 has no start time."
    names = {**{b: NAMES[k] for k, b in WATCH.items()}, "fund_manager": "Sarathi's fund", "fund_auto": "Snowball", "fund_equal": "Equal halves"}
    L = [f"# The trial so far: {ist(t0, '%b %d')} to {ist(s['updated'], '%b %d')}", "", "| | $500 became | result | worst fall | trades closed |", "|---|---|---|---|---|"]
    for n, name in names.items():
        eq = [p["eq"][n] for p in curve if p["t"] >= t0 and p["eq"].get(n)]
        if len(eq) < 2:
            L.append(f"| {name} | no data yet | | | |")
            continue
        top, fall = eq[0], 0.0
        for x in eq:
            top = max(top, x)
            fall = min(fall, x / top - 1)
        n_tr = "" if n in fund.BOOKS else sum(t["strategy"] == n and t["closed"] >= t0 for t in s["trades"])
        L.append(f"| {name} | {usd(500 * eq[-1] / eq[0])} | {pct(eq[-1] / eq[0] - 1)} | {pct(fall)} | {n_tr} |")
    return "\n".join(L + ["", "Practice calls: " + practice.line(practice.load()), "", "Falls are measured on the points the page keeps, about one per bot run. Compare with the normal ranges in the evening packet and with",
                          "EVIDENCE.md: less than a month is mostly luck."])


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "packet":
        print(packet())
    elif cmd == "check" and len(sys.argv) > 2 and sys.argv[2] in ("draft", "verdict", "final"):
        bad = check(sys.argv[2])
        if bad:
            raise SystemExit("fix these:\n- " + "\n- ".join(bad))
        print("ok" + (f" (draft id for the judge: {digest(read(TODAY / 'draft.json'))})" if sys.argv[2] == "draft" else ""))
    elif cmd == "report":
        print(report())
    elif cmd == "submit":
        submit()
    elif cmd == "verify":
        sys.exit(0 if verify() else 1)
    elif cmd == "audit":
        print(audit())
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
