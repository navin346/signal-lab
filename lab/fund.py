"""The fund: one account that follows the bots' trades at the sizes the manager sets.

The bots are the analysts: they find and time the trades, and they are never touched. The fund copies their open
positions into one $500 paper account the way a real exchange account would hold them (one net position per coin,
stops filled at the bot's own stop price, the same fees, slippage and funding, a liquidation check every hour).

A *plan* says how much of each analyst to follow and on which side:

    {"regime": "down", "size": 1.5,
     "sleeves": {"trend": {"weight": 0.33, "side": "short"},      # side: both | long | short | off
                 "chart": {"weight": 0.33, "side": "short"},
                 "strong_weak": {"weight": 0.33, "side": "both"}}}

exposure to a bot's trade = that trade's share of the bot's own account x sleeve scale x weight x size.

Plans come from the *autopilot*: a PLAYBOOK for each kind of market (rising, sideways, falling) plus five PLAYS that press
or ease off in special conditions. Every rule in it was tested over six years (backtest/fund_bt.py, manager/EVIDENCE.md), and
it reacts by itself at every daily close. The manager turns *dials* on top of it once a day (manager/), never the bots.

Three books run side by side on the same trades, so judgement is measured in dollars:
    fund_manager  the autopilot with the manager's dials  (does the manager's judgement add anything?)
    fund_auto     the autopilot alone, no AI              (do the tested rules help?)
    fund_equal    equal thirds, never touched             (does managing help at all?)"""
import bisect
import io
import json
import zipfile
from datetime import datetime, timezone

from lab.engine import HOUR, SLIPPAGE_BPS, Strategy, equity, fee_bps

DAY = 24 * HOUR
MAJORS = ["BTC", "ETH", "SOL", "XRP", "BNB"]
# sleeve -> which bot it follows, on which coins (None = all of them) and how much bigger than the bot's own size
SLEEVES = {
    "trend": {"bot": "trend_2x", "coins": MAJORS, "scale": 1.5},        # Trend 2x risks 2% a trade; x1.5 = 3%
    "chart": {"bot": "confluence", "coins": None, "scale": 1.0},
    "strong_weak": {"bot": "rel_value_14", "coins": None, "scale": 1.0},
}
SIDES = {"both": (1, -1), "long": (1,), "short": (-1,), "off": ()}
THIRD = 1 / 3
EQUAL = {"regime": None, "by": "equal", "size": 1.4, "sleeves": {k: {"weight": THIRD, "side": "both"} for k in SLEEVES}}
# The playbook: what to follow in each kind of market. Double size only pays in a rising one; elsewhere it mostly adds
# drawdown. Trend trades lose money when the market goes sideways.
PLAYBOOK = {
    "up": {"size": 2.0, "sleeves": {"trend": {"weight": THIRD, "side": "long"}, "chart": {"weight": THIRD, "side": "long"},
                                    "strong_weak": {"weight": THIRD, "side": "both"}}},
    "sideways": {"size": 1.0, "sleeves": {"trend": {"weight": 0.0, "side": "off"}, "chart": {"weight": 0.5, "side": "both"},
                                          "strong_weak": {"weight": 0.5, "side": "both"}}},
    "down": {"size": 1.0, "sleeves": {"trend": {"weight": THIRD, "side": "short"}, "chart": {"weight": THIRD, "side": "short"},
                                      "strong_weak": {"weight": THIRD, "side": "both"}}},
}
# The plays: what multiplies a dial, and when. All are read once a day, at the daily close (5:30 AM India time).
PLAYS = {
    "broad_rise": {"breadth": 0.70, "size": 1.5},               # rising, and 70%+ of the top 30 coins above their 50-day average
    "trapped_crowd": {"retail": 2.0, "fear": 20, "us_price": -0.0005, "need": 2, "size": 2.0},     # falling, not stretched, and two
    #                 of: small traders 2+ to 1 long, fear & greed at 20 or below, Americans pay 0.05%+ less for Bitcoin
    "stretched_fall": {"below": 0.75, "funding": 0.0, "size": 0.5},    # falling, and BTC 25%+ below its 100-day average or
    #                                                             its funding negative over three days
    "lean_in": {"fall": 0.20, "size": 1.5},                     # the autopilot's own book is 20%+ below its peak
    "rebound": {"loss": 0.10, "strong_weak": 1.5},              # the followed relative-value bot lost 10%+ in 20 days
}
START = 500.0              # paper money in each book, the same as each bot
MAX_SIZE = 3.0             # playbook x plays: the autopilot never goes above this. The manager may take up to 1.5 times it
MAX_GROSS = 12.0           # total position size, x the account
MIN_ORDER = 1.0            # $. The exchange's real minimum is $10; at $500 of paper money that would swallow most of the manager's
#                            quarter turns, so the books trade as a $5,000 account would, shown at a tenth. The bots have no minimum


def iso(T):
    return datetime.fromtimestamp(T / 1000, timezone.utc).strftime("%Y-%m-%d")


def flows_at(T, series):
    """Who is buying and who is trapped, at the daily close T, from daily series {name: {day: value}}. Only what was already
    published at that moment: stablecoins and small traders' positions come a day late."""
    v = lambda name, back: (series.get(name) or {}).get(iso(T - back * DAY))
    a, b, fear = v("stable", 2), v("stable", 9), v("fear", 0)
    return {"stable": a / b - 1 if a and b else None, "fear": v("fear", 1) if fear is None else fear, "us_price": v("us_price", 1), "retail": v("retail", 2)}


def read_series(T):
    """The few days of flows_at's series that a live run needs. Free sources, no keys. A dead one is left out."""
    import requests
    ua, out, bad = {"User-Agent": "Mozilla/5.0"}, {}, {}

    def get(url, **params):
        r = requests.get(url, params=params or None, timeout=40, headers=ua)
        r.raise_for_status()
        return r

    def stable():                                           # dollars in all stablecoins (DefiLlama)
        j = get("https://stablecoins.llama.fi/stablecoincharts/all").json()[-15:]
        return {iso(int(p["date"]) * 1000): p["totalCirculatingUSD"]["peggedUSD"] for p in j}

    def fear():                                             # fear & greed, 0-100 (alternative.me)
        return {iso(int(p["timestamp"]) * 1000): int(p["value"]) for p in get("https://api.alternative.me/fng/", limit=4).json()["data"]}

    def us_price():                                         # Coinbase against the rest of the world, average of the day's hours
        us = {int(x[0]) * 1000: float(x[4]) for x in get("https://api.exchange.coinbase.com/products/BTC-USD/candles", granularity=3600).json()}
        try:
            j = get("https://www.okx.com/api/v5/market/history-candles", instId="BTC-USDT", bar="1H", limit=100).json()["data"]
            world = {int(x[0]): float(x[4]) for x in j}
        except Exception:
            j = get("https://api.gateio.ws/api/v4/spot/candlesticks", currency_pair="BTC_USDT", interval="1h", limit=100).json()
            world = {int(x[0]) * 1000: float(x[2]) for x in j}
        days = {}
        for t in us:
            if t in world:
                days.setdefault(iso(t), []).append(us[t] / world[t] - 1)
        return {d: sum(x) / len(x) for d, x in days.items() if len(x) >= 18}

    def retail():                                           # accounts long / accounts short on BTC (Binance's public archive)
        for back in (2, 3, 4):
            r = requests.get(f"https://data.binance.vision/data/futures/um/daily/metrics/BTCUSDT/BTCUSDT-metrics-{iso(T - back * DAY)}.zip", timeout=40)
            if r.ok:
                return {iso(T - 2 * DAY): last_ratio(r.content)}
        raise ValueError("no archive file for three days")
    for name, fn in (("stable", stable), ("fear", fear), ("us_price", us_price), ("retail", retail)):
        try:
            out[name] = fn()
        except Exception as e:
            bad[f"fund:{name}"] = str(e)[:80]
    return out, bad


def last_ratio(blob):
    """The day's last count of long accounts per short account in one of Binance's daily metrics files."""
    z = zipfile.ZipFile(io.BytesIO(blob))
    rows = [x.replace('"', "").split(",") for x in z.read(z.namelist()[0]).decode().splitlines()]
    k = rows[0].index("count_long_short_ratio")
    return next(float(r[k]) for r in reversed(rows[1:]) if r[k])


def read_signals(coins, errors=None, T=None):
    """The readings for the plays at the last daily close: breadth (share of the given coins above their 50-day average),
    BTC's funding over three days (a year), and who is buying (flows_at). A dead source gives None: its play stays off."""
    import time

    from lab import market
    T = T or int(time.time() * 1000) // DAY * DAY
    out, up, n, bad = {"breadth": None, "funding": None}, 0, 0, {}
    for c in coins:
        try:
            x = [b["c"] for b in market.candles(c, 50, "1d", pause=0.2)]
            if len(x) >= 40:
                n += 1
                up += x[-1] > sum(x) / len(x)
        except Exception:
            continue
    if n >= 15:
        out["breadth"] = round(up / n, 3)
    else:
        bad["fund:breadth"] = f"only {n} coins readable"
    try:
        f = [r for _, r in market.funding_history("BTC", 72)]
        out["funding"] = round(sum(f) / len(f) * 24 * 365, 4)
    except Exception as e:
        bad["fund:funding"] = str(e)[:80]
    series, more = read_series(T)
    out.update({k: None if v is None else round(v, 6) for k, v in flows_at(T, series).items()})
    bad.update(more, **{f"fund:{k}": "nothing for the last close" for k in ("stable", "fear", "us_price", "retail") if out[k] is None and f"fund:{k}" not in more})
    if errors is not None:
        errors.update(bad)
    return out


class Regime:
    """up: BTC above its 100-day average and higher than 30 days ago. down: below it and lower. Otherwise sideways."""

    def __init__(self, btc_bars, avg_d=100, look_d=30):
        closes = {}
        dur = btc_bars[1]["t"] - btc_bars[0]["t"] if len(btc_bars) > 1 else HOUR
        for b in btc_bars:
            end = b["t"] + dur
            if end % DAY == 0:
                closes[end] = b["c"]
        self.t = sorted(closes)
        self.c = [closes[t] for t in self.t]
        self.avg_d, self.look_d = avg_d, look_d

    def at(self, T):
        i = bisect.bisect_right(self.t, T) - 1
        if i < max(self.avg_d, self.look_d):
            return None
        px, avg = self.c[i], sum(self.c[i - self.avg_d + 1:i + 1]) / self.avg_d
        chg = px / self.c[i - self.look_d] - 1
        name = "up" if px > avg and chg > 0 else "down" if px < avg and chg < 0 else "sideways"
        return {"regime": name, "price": px, "avg100": avg, "vs_avg_pct": (px / avg - 1) * 100, "chg30_pct": chg * 100,
                "t": self.t[i]}


DIALS = {"size": (0.5, 1.5), "trend": (0.0, 1.5), "chart": (0.0, 1.5), "strong_weak": (0.0, 1.5)}   # x the autopilot
NEUTRAL = {k: 1.0 for k in DIALS}
STALE_H = 50               # a manager's plan older than this is dropped: the fund goes back to the plain autopilot
BOOKS = ["fund_manager", "fund_auto", "fund_equal"]


def stretched_line(plays=None):
    """BTC at or below this share of its 100-day average: the fall is stretched."""
    return ((PLAYS if plays is None else plays).get("stretched_fall") or {"below": 0.75})["below"]


def active_plays(r, day, plays=None):
    """Names of the plays that are on. r: the market (Regime.at). day: {breadth, funding, stable, us_price, retail, fear,
    below_peak, rv20}; a missing reading keeps its play off."""
    P, ratio = PLAYS if plays is None else plays, r["price"] / r["avg100"]
    up, down = r["regime"] == "up", r["regime"] == "down"
    over = lambda k, x: day.get(k) is not None and day[k] >= x
    under = lambda k, x: day.get(k) is not None and day[k] <= x
    stretched = stretched_line(P)
    test = {
        "broad_rise": lambda p: up and over("breadth", p["breadth"]),
        "trapped_crowd": lambda p: down and ratio > stretched and over("retail", p["retail"]) + under("fear", p["fear"]) + under("us_price", p["us_price"]) >= p["need"],
        "stretched_fall": lambda p: down and (ratio <= p["below"] or (day.get("funding") is not None and day["funding"] < p["funding"])),
        "lean_in": lambda p: under("below_peak", -p["fall"]),
        "rebound": lambda p: under("rv20", -p["loss"]),
    }
    return [k for k in test if k in P and test[k](P[k])]


def play_dials(names, plays=None):
    out = dict(NEUTRAL)
    for n in names:
        for k, v in (PLAYS if plays is None else plays)[n].items():
            if k in out:
                out[k] *= v
    return out


def compose(regime, dials=None, plays_on=(), by="autopilot", playbook=None, plays=None):
    """The playbook for this kind of market x the plays that are on (capped), x the manager's dials."""
    d, q, base = dict(NEUTRAL, **(dials or {})), play_dials(plays_on, plays), (playbook or PLAYBOOK)[regime]
    return {"regime": regime, "by": by, "plays": list(plays_on), "size": min(MAX_SIZE, base["size"] * q["size"]) * d["size"],
            "sleeves": {k: {"weight": v["weight"] * q[k] * d[k], "side": v["side"]} for k, v in base["sleeves"].items()}}


def risk(plan):
    """How much of the bots' trades a plan takes in total, before anything nets out."""
    return plan["size"] * sum(v["weight"] for v in plan["sleeves"].values() if v["side"] != "off")


def autopilot(regime, playbook=None, plays=None):
    """The tested rules, no judgement. A plan function: (time, the day's readings) -> plan. None: BTC can't be read, so the
    fund stays on the plan it has."""
    def plan(T, day):
        r = regime.at(T)
        if not r:
            return None
        return compose(r["regime"], None, active_plays(r, day, plays), playbook=playbook, plays=plays)
    return plan


def valid_plan(p):
    """Is this entry of the manager's plans file complete and inside the dials? A bad one is left out, never guessed."""
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) < 1e15
    if not isinstance(p, dict) or not num(p.get("t")) or not isinstance(p.get("dials"), dict):
        return False
    ok = all(k in DIALS and num(v) and DIALS[k][0] <= v <= DIALS[k][1] for k, v in p["dials"].items())
    return ok and p.get("call") in (None, "up", "sideways", "down") and (p.get("call_until") is None or num(p["call_until"]))


def managed(plans, regime):
    """The manager's plans [{t, dials, call, call_until}], oldest first, on top of the autopilot. `call` replaces the
    rule's reading of the market until `call_until`. No plan, or a stale one (missed reviews): the plain autopilot."""
    ts, auto = [p["t"] for p in plans], autopilot(regime)

    def plan(T, day):
        i = bisect.bisect_right(ts, T) - 1
        r = regime.at(T)
        if i < 0 or T - ts[i] > STALE_H * HOUR or not r:
            return auto(T, day)
        p = plans[i]
        if p.get("call") in PLAYBOOK and T <= (p.get("call_until") or 0):
            r = dict(r, regime=p["call"])
        return compose(r["regime"], p.get("dials"), active_plays(r, day), by="manager")
    return plan


def key_of(plan):
    """A plan's fingerprint: positions are only resized when it changes."""
    return json.dumps([round(plan["size"], 4)] + sorted([k, round(v["weight"], 4), v["side"]] for k, v in plan["sleeves"].items()))


def books(accounts, coins, btc_bars, log, plans, signals):
    """The three fund books, ready to be appended after the bots in engine.run. signals(T) -> {breadth, funding}."""
    rg = Regime(btc_bars)
    auto = Fund("fund_auto", coins, accounts, log, autopilot(rg), signals)
    return [auto, Fund("fund_manager", coins, accounts, log, managed(plans, rg), signals, day_from=auto),
            Fund("fund_equal", coins, accounts, log, lambda T, day: EQUAL)]


class Fund(Strategy):
    every_h = 1

    def __init__(self, name, coins, sources, log, plan_fn, signals=None, sleeves=None, max_gross=MAX_GROSS, day_from=None):
        """sources: {bot: its account}. log: the shared list of closed trades (the bots' exits are read from it).
        plan_fn(T, day) -> plan. day_from: take the day's readings from another book, so that the manager's fund and the
        autopilot see the same plays on the same day."""
        self.name, self.coins, self.src, self.log, self.plan_fn = name, coins, sources, log, plan_fn
        self.signals, self.day_from, self.day, self.error = signals or (lambda T: {}), day_from, {}, None
        self.sleeves, self.max_gross = sleeves or SLEEVES, max_gross
        self.i = len(log)                                  # only exits recorded from now on
        self.bot_sleeve = {}
        for s, d in self.sleeves.items():
            self.bot_sleeve.setdefault(d["bot"], []).append(s)

    # ---------------------------------------------------------------- the account: one net position per coin
    def _trade(self, br, coin, dq, px, T, maker=False):
        """Buy (dq > 0) or sell dq units at px. Keeps one net position with an average entry; charges the fee."""
        if not dq:
            return 0.0
        a = br.acct
        fee = abs(dq) * px * fee_bps(coin, maker) / 1e4
        a["cash"] -= fee
        p = a["positions"].get(coin)
        q0 = p["side"] * p["qty"] if p else 0.0
        q1 = q0 + dq
        realized = 0.0
        if q0 and q0 * dq < 0:                              # reducing or flipping: book the closed part
            closed = min(abs(dq), abs(q0))
            realized = (1 if q0 > 0 else -1) * closed * (px - p["entry"])
            a["cash"] += realized
        if abs(q1) * px < 1e-6:
            a["positions"].pop(coin, None)
            return realized - fee
        if p and q0 * q1 > 0:
            if abs(q1) > abs(q0):                           # adding: average the entry
                p["entry"] = (abs(q0) * p["entry"] + abs(dq) * px) / abs(q1)
            p["qty"] = p["qty0"] = abs(q1)
            return realized - fee
        side = 1 if q1 > 0 else -1
        a["positions"][coin] = {
            "side": side, "qty": abs(q1), "qty0": abs(q1), "entry": px, "stop": 0.0 if side > 0 else 1e18,
            "stop0": None, "target": None, "target0": None, "tp1": None, "tp1_frac": 0.5, "be": False,
            "time_stop": None, "opened": T, "signal_t": T, "fee_in": 0.0, "funding": 0.0, "risk_px": None,
            "setup": "fund", "note": ""}
        return realized - fee

    def _gross(self, br):
        return sum(p["qty"] * br.px.get(c, p["entry"]) for c, p in br.acct["positions"].items())

    def _want_k(self, br, sleeve, bot, coin, side, plan):
        """Units of the coin the fund should hold per unit the bot holds."""
        d, w = self.sleeves[sleeve], plan["sleeves"].get(sleeve, {"weight": 0, "side": "off"})
        if side not in SIDES[w["side"]] or not w["weight"] or (d["coins"] and coin not in d["coins"]):
            return 0.0
        src_eq = equity(self.src[bot], br.px)
        return d["scale"] * w["weight"] * plan["size"] * br.equity() / src_eq if src_eq > 0 else 0.0

    def _close_part(self, br, key, units, px, T, reason):
        """Close `units` of a sleeve's holding at px and write a trade record for it."""
        h = br.acct["mem"]["held"][key]
        units = min(units, h["qty"])
        self._trade(br, h["coin"], -h["side"] * units, px, T)
        fee = units * px * fee_bps(h["coin"]) / 1e4
        share = units / h["qty"]
        pnl = h["side"] * units * (px - h["entry"]) - fee - h["fee_in"] * share
        self.log.append({
            "strategy": self.name, "asset": h["coin"], "side": "long" if h["side"] > 0 else "short",
            "setup": f"follows {h['bot']}", "signal_t": h["opened"], "opened": h["opened"], "closed": T,
            "entry": h["entry"], "exit": px, "qty": units, "stop0": None, "target0": None,
            "move_pct": round(h["side"] * (px / h["entry"] - 1) * 100, 3), "r": None, "pnl": round(pnl, 4),
            "funding": 0.0, "reason": reason, "booked": br.booked or T, "note": "", "ctx": None})
        made = br.acct["mem"].setdefault("made", {})        # what each bot has made for this book, before funding
        made[h["bot"]] = made.get(h["bot"], 0.0) + pnl
        h["fee_in"] *= 1 - share
        h["qty"] -= units
        if h["qty"] * px < 1e-6:
            del br.acct["mem"]["held"][key]

    def _add(self, br, key, sleeve, bot, coin, side, units, px, T):
        room = self.max_gross * br.equity() - self._gross(br)
        cur = br.acct["positions"].get(coin)
        if not cur or cur["side"] == side:                  # opposite sleeves net out and need no room
            units = min(units, max(0.0, room) / px)
        if units * px < MIN_ORDER:
            return
        self._trade(br, coin, side * units, px, T)
        fee = units * px * fee_bps(coin) / 1e4
        held = br.acct["mem"]["held"]
        h = held.get(key)
        if h:
            h["entry"] = (h["entry"] * h["qty"] + px * units) / (h["qty"] + units)
            h["qty"] += units
            h["fee_in"] += fee
        else:
            held[key] = {"sleeve": sleeve, "bot": bot, "coin": coin, "side": side, "qty": units, "entry": px,
                         "opened": T, "fee_in": fee}

    def _readings(self, T, mem, eq, priced=True):
        """The day's readings for the plays, taken once at each daily close and kept until the next one."""
        if priced:                                          # a coin without a price counts at its entry: not a real high
            mem["peak"] = max(mem.get("peak", eq), eq)
        if self.day_from is not None:
            self.day = self.day_from.day
        elif T % DAY == 0 or "day" not in mem:
            h = (self.src.get(self.sleeves["strong_weak"]["bot"], {}).get("mem") or {}).get("eq_hist") or []
            mem["day"] = dict(self.signals(T), below_peak=eq / mem.get("peak", eq) - 1, rv20=h[-1] / h[-21] - 1 if len(h) > 20 else None)
            self.day = mem["day"]
        else:
            self.day = mem["day"]
        return self.day

    # ---------------------------------------------------------------- every hour, after the bots have acted
    @staticmethod
    def maint_rate(coin):
        return {"BTC": 0.0125, "ETH": 0.02, "SOL": 0.025, "XRP": 0.025}.get(coin, 0.05)

    def step(self, T, br, ctx):
        """A mistake in here must never stop the bots: the hour is skipped and reported (lab/main.py)."""
        try:
            self._step(T, br)
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"[:160]

    def _step(self, T, br):
        mem = br.acct["mem"]
        held = mem.setdefault("held", {})
        # 1. the bots' exits since the last hour, at the bots' own exit prices (their stops sit on the exchange)
        while self.i < len(self.log):
            t = self.log[self.i]
            self.i += 1
            for s in self.bot_sleeve.get(t["strategy"], ()):
                k = f"{s}|{t['asset']}"
                h = held.get(k)
                if h and (h["side"] > 0) == (t["side"] == "long"):
                    self._close_part(br, k, t["qty"] * h["k"], t["exit"], T, f"{t['strategy']}: {t['reason']}")
        # 2. cross margin: below the maintenance margin the exchange closes everything
        maint = sum(p["qty"] * br.px.get(c, p["entry"]) * self.maint_rate(c) for c, p in br.acct["positions"].items())
        if br.acct["positions"] and br.equity() < maint:
            for k in list(held):
                h = held[k]
                self._close_part(br, k, h["qty"], br.px.get(h["coin"], h["entry"]) * (1 - h["side"] * 5e-3), T, "LIQUIDATED")
            mem["liquidations"] = mem.get("liquidations", 0) + 1
            br.acct["cash"] = max(br.acct["cash"], 0.0)
        # 3. follow the plan: resize what is open when the plan changes, copy what is new. After a gap (a missed hour, a coin
        #    without a price) everything is compared again, so that nothing the bots did in between is lost
        priced = all(c in br.px for c in br.acct["positions"])
        plan = self.plan_fn(T, self._readings(T, mem, br.equity(), priced)) or mem.get("plan") or compose("sideways")
        pk = key_of(plan)
        changed = mem.get("plan_key") != pk or mem.get("last_T", T - HOUR) != T - HOUR
        mem["plan_key"], mem["plan"], mem["last_T"] = pk, plan, T
        for bot, names in self.bot_sleeve.items():
            acct = self.src.get(bot)
            if not acct:
                continue
            for s in names:
                for k in [k for k, h in held.items() if h["sleeve"] == s and h["coin"] not in acct["positions"]]:
                    if held[k]["coin"] not in br.px:        # no price this hour: close it as soon as there is one
                        continue
                    self._close_part(br, k, held[k]["qty"], br.px[held[k]["coin"]] * (1 - held[k]["side"] * SLIPPAGE_BPS / 1e4),
                                     T, f"{bot} is out")
                for c, p in acct["positions"].items():
                    if c not in br.px:
                        mem["plan_key"] = None              # look again next hour
                        continue
                    k, h = f"{s}|{c}", held.get(f"{s}|{c}")
                    if h and h["side"] != p["side"]:
                        self._close_part(br, k, h["qty"], br.px[c] * (1 - h["side"] * SLIPPAGE_BPS / 1e4), T, f"{bot} turned")
                        h = None
                    fresh = p["opened"] == T
                    if h is None and not fresh and not changed:
                        continue
                    if h is not None and not changed:
                        continue
                    kw = self._want_k(br, s, bot, c, p["side"], plan)
                    want, have = kw * p["qty"], h["qty"] if h else 0.0
                    if want > have:
                        px = p["entry"] if fresh else br.px[c] * (1 + p["side"] * SLIPPAGE_BPS / 1e4)
                        if h is None or (want - have) * px > max(MIN_ORDER, 0.1 * have * px):
                            self._add(br, k, s, bot, c, p["side"], want - have, px, T)
                    elif h and (want == 0 or ((have - want) > 0.1 * have and (have - want) * br.px[c] >= MIN_ORDER)):
                        self._close_part(br, k, have - want, br.px[c] * (1 - p["side"] * SLIPPAGE_BPS / 1e4), T,
                                         "the plan changed")
                    if k in held:
                        held[k]["k"] = held[k]["qty"] / p["qty"] if p["qty"] else 0.0
