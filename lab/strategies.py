"""The four research bots. Each one is a set of explicit, testable rules; nothing here peeks at
the future (indicator values at a candle use only that candle and earlier ones).

  ms_struct    EmperorBTC market structure: daily + 4H swing structure (BOS / protected HL-LH)
               for bias, 1H CHoCH pullback entries, stops at structure + ATR buffer, R:R filter.
               (Swing-failure entries and a trailed runner are implemented but switched off: they
               lost in the backtest.) News can veto entries.
  rel_value    Market-neutral cross-sectional momentum across the top-30 Hyperliquid coins by mcap
               (residual/reversal, carry modes implemented and tested; they lost).
  news_regime  AI news analyst decides whether/which way; ADX regime decides stop/target/hold.
  ta_trend     Trend following on 4H: Donchian breakout (or EMA crossover), ADX filter, ATR trail.
  snapback     1H mean reversion on the 10 most liquid coins, only outside strong trends.
  crowd_fade   Bets against an extremely crowded side (funding far from its own 30-day norm).

Live parameters are set in lab/main.py; BACKTEST.md explains how each was chosen."""
import bisect
import math

from lab import ind
from lab.engine import HOUR, Strategy

DAY = 24 * HOUR


class TF:
    """Candles of one timeframe plus a lookup from 'time now' to the last closed candle."""

    def __init__(self, bars, hours):
        self.b, self.ms = bars, hours * HOUR
        self.close_t = [x["t"] + self.ms for x in bars]

    def at(self, T):
        """Index of the last candle closed at or before T (-1 if none)."""
        return bisect.bisect_right(self.close_t, T) - 1

    def closes_at(self, T):
        """Index of the candle that closes exactly at T, else None."""
        i = self.at(T)
        return i if i >= 0 and self.close_t[i] == T else None


def _bars_h(bars):
    if len(bars) < 2:
        return 1
    return max(1, round((bars[1]["t"] - bars[0]["t"]) / HOUR))


def frame(bars, hours):
    """Resample whatever candle size came in to `hours`."""
    h = _bars_h(bars)
    if h == hours:
        return TF(bars, hours)
    if h == 1:
        return TF(ind.resample(bars, hours), hours)
    span, out, cur = hours * HOUR, [], None              # e.g. 4h -> 24h
    need = hours // h
    for b in bars:
        k = b["t"] // span * span
        if cur is None or cur["t"] != k:
            if cur and cur["n"] == need:
                out.append(cur)
            cur = {"t": k, "o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"], "n": 0}
        cur["h"], cur["l"], cur["c"] = max(cur["h"], b["h"]), min(cur["l"], b["l"]), b["c"]
        cur["n"] += 1
    if cur and cur["n"] == need:
        out.append(cur)
    return TF([{k: v for k, v in x.items() if k != "n"} for x in out], hours)


def _news(ctx, coin, T):
    """Net news view for a coin at time T from the analyst: (score -1..1, confidence 0..1)."""
    fn = ctx.get("news")
    return fn(coin, T) if fn else (0.0, 0.0)


# =========================================================================== market structure
class MarketStructure(Strategy):
    name, every_h = "ms_struct", 1
    description = ("Market structure (EmperorBTC method): trade only with the daily and 4H structure; after a 4H "
                   "break of structure wait for the pullback, enter on the 1H change of character back in trend "
                   "direction; stop beyond the pullback extreme + 1 ATR, target the previous swing (min 2R), "
                   "1% risk; strong opposite news vetoes the entry")

    def __init__(self, coins, risk_pct=1.5, min_rr=1.5, atr_buf=0.5, sfp_buf=0.25, use_choch=True,
                 use_sfp=True, sfp_bias="daily", runner=True, max_open=5, invalidate_h=72,
                 news_veto=0.5, choch_bias="none"):
        self.coins = coins
        self.p = dict(risk_pct=risk_pct, min_rr=min_rr, atr_buf=atr_buf, sfp_buf=sfp_buf, use_choch=use_choch,
                      use_sfp=use_sfp, sfp_bias=sfp_bias, runner=runner, max_open=max_open,
                      invalidate_h=invalidate_h, news_veto=news_veto, choch_bias=choch_bias)
        self.d = {}

    def prepare(self, data):
        for c in self.coins:
            if c not in data or len(data[c]) < 300:
                continue
            h1, h4, d1 = frame(data[c], 1), frame(data[c], 4), frame(data[c], 24)
            ph1, pl1 = ind.pivots(h1.b, 2)
            last_ph1, last_pl1, a, z = [], [], None, None
            for x, y in zip(ph1, pl1):
                a = x[1] if x else a
                z = y[1] if y else z
                last_ph1.append(a)
                last_pl1.append(z)
            ins = ind.internal_structure(h1.b, 2)
            last_bear, last_bull, lb, lu = [], [], None, None
            for i, s in enumerate(ins):
                last_bear.append(lb)
                last_bull.append(lu)
                if s["flip"] == -1:
                    lb = i
                if s["flip"] == 1:
                    lu = i
            ph4, pl4 = ind.pivots(h4.b, 3)
            self.d[c] = {"h1": h1, "h4": h4, "d1": d1, "s4": ind.swing_structure(h4.b, 3),
                         "sd": ind.swing_structure(d1.b, 2), "in1": ins, "atr1": ind.atr(h1.b, 24),
                         "atr4": ind.atr(h4.b, 14), "ph4": ph4, "pl4": pl4, "last_ph1": last_ph1,
                         "last_pl1": last_pl1, "last_bear": last_bear, "last_bull": last_bull}

    # ---------------------------------------------------------------- management
    def _manage(self, c, T, br, d, i1):
        p = br.position(c)
        if not p:
            return
        if p["tp1"] is not None and T - p["opened"] >= self.p["invalidate_h"] * HOUR:
            br.close(c, T, "idea invalidated (no follow-through in time)")
            return
        if p["tp1"] is None and self.p["runner"]:            # runner: trail under flipped 1H swings
            lvl = d["last_pl1"][i1] if p["side"] > 0 else d["last_ph1"][i1]
            if lvl is not None and d["atr1"][i1]:
                br.tighten(c, lvl - p["side"] * 0.25 * d["atr1"][i1])

    def _open(self, c, side, entry, stop, target, T, br, setup, note, ctx):
        risk = (entry - stop) * side
        if risk <= 0 or target is None or (target - entry) * side <= 0:
            return
        if (target - entry) * side / risk < self.p["min_rr"]:
            return
        score, conf = _news(ctx, c, T)
        if score * side * conf <= -self.p["news_veto"]:
            return                                              # strong news against the trade
        if sum(1 for _ in br.acct["positions"]) >= self.p["max_open"]:
            return
        qty = br.size_for_risk(c, entry, stop, self.p["risk_pct"])
        kw = dict(tp1=target, tp1_frac=0.5, time_stop=T + 10 * DAY) if self.p["runner"] else dict(target=target)
        br.market(c, side, qty, T, stop, setup=setup, note=note, signal_t=T, **kw)

    def step(self, T, br, ctx):
        for c, d in self.d.items():
            if c not in br.px:
                continue
            i1 = d["h1"].closes_at(T)
            if i1 is None or i1 < 50:
                continue
            self._manage(c, T, br, d, i1)
            if br.position(c) or c in br.acct["orders"]:
                continue
            i4 = d["h4"].at(T)
            if i4 < 30:
                continue
            s4 = d["s4"][i4]
            id_ = d["d1"].at(T)
            sd = d["sd"][id_] if id_ >= 0 else {"trend": 0}
            b1 = d["h1"].b[i1]
            # --- setup A: pullback in a 4H trend, entered on the 1H CHoCH back in trend direction
            daily_ok = self.p["choch_bias"] != "daily" or sd["trend"] == s4["trend"]
            if self.p["use_choch"] and s4["trend"] != 0 and s4["bos_t"] and daily_ok:
                side = s4["trend"]
                flip = d["in1"][i1]["flip"]
                start = d["last_bear"][i1] if side > 0 else d["last_bull"][i1]
                if flip == side and start is not None and d["h1"].b[start]["t"] >= s4["bos_t"]:
                    seg = d["h1"].b[start:i1 + 1]
                    ext = min(x["l"] for x in seg) if side > 0 else max(x["h"] for x in seg)
                    if (ext - s4["protect"]) * side > 0 and d["atr1"][i1]:
                        stop = ext - side * self.p["atr_buf"] * d["atr1"][i1]
                        self._open(c, side, b1["c"], stop, s4["leg"], T, br, "CHoCH pullback",
                                   f"4H {'up' if side > 0 else 'down'}trend since BOS, 1H CHoCH at "
                                   f"{d['in1'][i1]['lvl']:.6g}, pullback extreme {ext:.6g}", ctx)
                        if br.position(c):
                            continue
            # --- setup B: swing failure at a key 4H high/low, only on 4H closes
            if not self.p["use_sfp"] or d["h4"].closes_at(T) is None:
                continue
            k = d["h4"].b[i4]
            rng = k["h"] - k["l"]
            if rng <= 0 or abs(k["c"] - k["o"]) < 0.1 * rng or not d["atr4"][i4]:
                continue                                        # skip dojis (the notes)
            for side in (-1, 1):
                if self.p["sfp_bias"] == "daily" and sd["trend"] == -side:
                    continue                                    # never fade the daily structure
                lvl = self._key_level(d, i4, side)
                if lvl is None:
                    continue
                stop = (k["h"] if side < 0 else k["l"]) - side * self.p["sfp_buf"] * d["atr4"][i4]
                tgt = self._swing_target(d, i4, side, k["c"])
                self._open(c, side, k["c"], stop, tgt, T, br, "SFP",
                           f"4H swept {'high' if side < 0 else 'low'} {lvl:.6g} and closed back inside", ctx)
                if br.position(c):
                    break

    def _key_level(self, d, i4, side, lookback=60):
        """A key swing high (side=-1, short) or low (side=+1, long) that this candle swept but
        closed back inside, and that no candle had closed beyond since it formed."""
        b, k = d["h4"].b, d["h4"].b[i4]
        piv = d["ph4"] if side < 0 else d["pl4"]
        best = None
        for j in range(max(0, i4 - lookback), i4):
            if not piv[j]:
                continue
            pi, lvl = piv[j]
            swept = (k["h"] > lvl and k["c"] < lvl) if side < 0 else (k["l"] < lvl and k["c"] > lvl)
            if not swept:
                continue
            clean = all((b[m]["c"] <= lvl) if side < 0 else (b[m]["c"] >= lvl) for m in range(pi + 1, i4))
            if clean and (best is None or (lvl > best if side < 0 else lvl < best)):
                best = lvl
        return best

    def _swing_target(self, d, i4, side, entry, lookback=60):
        """Last opposite swing (the notes: target the last swing low/high)."""
        piv = d["pl4"] if side < 0 else d["ph4"]
        for j in range(i4 - 1, max(0, i4 - lookback), -1):
            if piv[j] and (piv[j][1] - entry) * side > 0:
                return piv[j][1]
        return None


# =========================================================================== TA trend
class TATrend(Strategy):
    name, every_h = "ta_trend", 4
    description = ("TA trend: 4H Donchian breakout (close beyond the 200-candle / ~33-day high or low) when ADX "
                   "confirms a trend; 2 ATR trailing stop, exit on the opposite breakout, 1% risk. Picked over "
                   "4H EMA crossovers by the backtest")

    allowed = None        # if set: new trades only in these markets (open trades elsewhere are still managed)

    def __init__(self, coins, fast=21, slow=55, adx_min=20.0, atr_mult=3.0, risk_pct=1.0, mode="ema",
                 exit_on_cross=True, max_open=8):
        self.coins = coins
        self.p = dict(fast=fast, slow=slow, adx_min=adx_min, atr_mult=atr_mult, risk_pct=risk_pct, mode=mode,
                      exit_on_cross=exit_on_cross, max_open=max_open)
        self.d = {}

    def prepare(self, data):
        for c in self.coins:
            if c not in data or len(data[c]) < 300:
                continue
            h4 = frame(data[c], 4)
            cl = [x["c"] for x in h4.b]
            ad, pdi, mdi = ind.adx(h4.b, 14)
            dc_hi = [max(x["h"] for x in h4.b[max(0, i - self.p["slow"]):i]) if i else None for i in range(len(cl))]
            dc_lo = [min(x["l"] for x in h4.b[max(0, i - self.p["slow"]):i]) if i else None for i in range(len(cl))]
            self.d[c] = {"h4": h4, "f": ind.ema(cl, self.p["fast"]), "s": ind.ema(cl, self.p["slow"]),
                         "atr": ind.atr(h4.b, 14), "adx": ad, "hi": dc_hi, "lo": dc_lo}

    def _signal(self, d, i):
        f, s = d["f"], d["s"]
        if self.p["mode"] == "donchian":
            c = d["h4"].b[i]["c"]
            return 1 if c > d["hi"][i] else (-1 if c < d["lo"][i] else 0)
        if f[i] > s[i] and f[i - 1] <= s[i - 1]:
            return 1
        if f[i] < s[i] and f[i - 1] >= s[i - 1]:
            return -1
        return 0

    def step(self, T, br, ctx):
        for c, d in self.d.items():
            i = d["h4"].closes_at(T)
            if i is None or i < self.p["slow"] + 5 or not d["atr"][i] or c not in br.px:
                continue
            b, a = d["h4"].b[i], d["atr"][i]
            sig = self._signal(d, i)
            p = br.position(c)
            if p:
                br.tighten(c, b["c"] - p["side"] * self.p["atr_mult"] * a)        # chandelier trail
                if self.p["exit_on_cross"] and sig == -p["side"]:
                    br.close(c, T, "opposite crossover")
                    p = None
            if p or sig == 0 or (self.allowed is not None and c not in self.allowed):
                continue
            if self.p["adx_min"] and (d["adx"][i] or 0) < self.p["adx_min"]:
                continue
            if len(br.acct["positions"]) >= self.p["max_open"]:
                continue
            stop = b["c"] - sig * self.p["atr_mult"] * a
            qty = br.size_for_risk(c, b["c"], stop, self.p["risk_pct"])
            br.market(c, sig, qty, T, stop, setup=f"{self.p['mode']} {self.p['fast']}/{self.p['slow']} cross",
                      note=f"ADX {d['adx'][i]:.0f}", signal_t=T)


class TrendBig(TATrend):
    """The same TA-trend rules at a bigger size (Oct 30): six years of top-5 crypto + gold made money in
    every year at every size tested; 2% risk per trade made +37% a year with a -43% worst drop."""
    name = "trend_2x"
    description = ("Trend 2x: exactly the TA trend bot's rules (4H breakout of the ~33-day high/low with ADX, 2 ATR "
                   "trailing stop) at 2% risk per trade instead of 1%. Six-year backtest: +37% a year, every year "
                   "positive, worst drop -43%")


class TrendPro(TATrend):
    """Trend Pro (Nov 15): the TA-trend rule on a short list of big markets (BTC, ETH, SOL, gold, Nasdaq) plus
    two rotating slots for the large caps with the strongest 90-day rise, at 3% risk a trade. Backtest
    Apr 2023 - Oct 2026: $500 -> $2,870, worst drop -38%. See BACKTEST.md."""
    name = "trend_pro"
    description = ("Trend Pro: the TA trend rule (4H breakout of the ~33-day high/low with ADX, 2 ATR trailing stop) on "
                   "BTC, ETH, SOL, gold and the Nasdaq, plus the two large caps with the strongest 90-day rise "
                   "(re-picked daily). 3% of the account risked per trade; positions use leverage up to 5x in total. "
                   "Stops opening trades if it ever falls 50% from its peak. Backtest since Apr 2023: +474%, worst "
                   "drop -38%")


def trending_large_caps(daily, exclude, slots=2, look=90):
    """daily: {coin: [daily candles]} for the large caps. Returns the `slots` coins with the biggest rise over
    `look` days, and the full table [(coin, % move)] for the dashboard."""
    mv = [(c, b[-1]["c"] / b[-1 - look]["c"] - 1) for c, b in daily.items() if c not in exclude and len(b) > look]
    mv.sort(key=lambda x: -x[1])
    return [c for c, _ in mv[:slots]], [[c, round(r * 100, 1)] for c, r in mv]


class Rotation(Strategy):
    """Which asset when (Oct 30, BACKTEST.md): once a day, hold BTC while it is above its 100-day average;
    otherwise gold while gold is above its own 100-day average; otherwise cash. No leverage.
    2020-2026: +61% a year in both halves, worst drop -44% (BTC held: +34% a year, -77%)."""
    name, every_h = "rotation", 24
    description = ("Rotation (calm core): once a day, holds BTC while BTC is above its 100-day average, else gold "
                   "while gold is above its 100-day average, else cash. No leverage. Six-year backtest: +61% a year, "
                   "worst drop -44% (holding BTC: +34% a year, -77%)")

    def __init__(self, btc="BTC", gold="xyz:GOLD", days=100):
        self.order, self.days = [btc, gold], days
        self.coins = [btc, gold]
        self.d = {}

    def prepare(self, data):
        self.d = {c: frame(data[c], 24) for c in self.coins if c in data and len(data[c]) > 30}

    def _above(self, c, T):
        tf = self.d.get(c)
        i = tf.at(T) if tf else -1
        if i < self.days - 1:
            return None
        avg = sum(b["c"] for b in tf.b[i - self.days + 1:i + 1]) / self.days
        return tf.b[i]["c"] > avg

    def step(self, T, br, ctx):
        want = None
        for c in self.order:
            up = self._above(c, T)
            if up is None:
                return                                    # not enough history: change nothing
            if up:
                want = c
                break
        for c in list(br.acct["positions"]):
            if c != want:
                br.close(c, T, "rotation: " + (f"switching to {want}" if want else "both below their 100-day average, to cash"))
        if want and not br.position(want) and want in br.px:
            px = br.px[want]
            br.market(want, 1, br.equity() * 0.98 / px, T, stop=px * 0.01, setup="rotation",
                      note=f"{want} above its {self.days}-day average", signal_t=T, track_r=False)


class Confluence(Strategy):
    """Chart-reading bot (Nov 14): several independent readings of the same chart each cast a vote, and it
    trades only when most of them agree, at leverage; otherwise it waits.

    Votes, each +1 (up) / -1 (down) / 0, taken at every 4-hour close:
      structure   4H swings: lower lows and lower highs (down) or higher highs and higher lows (up)
      trend       price below both the 100 and 200 EMA (4H), or above both
      fast        9 EMA below the 21 EMA and falling (4H), or above and rising
      daily       20 EMA vs 50 EMA on the daily chart
      half-day    9 EMA vs 21 EMA on the 12-hour chart
      hourly      9 EMA vs 21 EMA on the 1-hour chart (timing)
      volume      the last day's move came on above-median volume (follow it) or on thin volume (a
                  fake-out: vote against it)
      RSI         divergence: price makes a higher high while RSI makes a lower one (down), or a lower
                  low while RSI makes a higher one (up); counts for two days

    Enter when at least `need` votes net agree. Stop `stop_atr` ATRs away, trailed by `trail_atr` ATRs;
    also out when the score turns against the trade. Size: `gross` x equity, split over `max_open` trades."""
    name, every_h = "confluence", 4
    description = ("Chart reader: eight readings of each chart vote (4H structure, 100/200 EMA, 9/21 EMA on 1H, 4H, "
                   "12H and daily, volume vs price, RSI divergence). It trades only when most agree, at leverage, "
                   "with an ATR stop that trails; otherwise it waits")

    def __init__(self, coins, need=5, gross=2.5, max_open=2, stop_atr=2.5, trail_atr=3.0, exit_score=-2, votes=None,
                 risk_pct=None):
        """risk_pct: size each trade so that its stop loses this % of equity (capped at gross / max_open),
        instead of a fixed position size."""
        self.coins = coins
        self.p = dict(need=need, gross=gross, max_open=max_open, stop_atr=stop_atr, trail_atr=trail_atr,
                      exit_score=exit_score, votes=votes, risk_pct=risk_pct)
        self.d = {}

    @staticmethod
    def _state(fast, slow, i, slope=False):
        if i < 1 or fast[i] is None or slow[i] is None:
            return 0
        s = 1 if fast[i] > slow[i] else -1
        if slope and fast[i - 1] is not None and (fast[i] - fast[i - 1]) * s <= 0:
            return 0
        return s

    def prepare(self, data):
        for c in self.coins:
            if c not in data or len(data[c]) < 24 * 60:
                continue
            h1, h4, h12, d1 = (frame(data[c], h) for h in (1, 4, 12, 24))
            cl = [x["c"] for x in h4.b]
            e = {n: ind.ema(cl, n) for n in (9, 21, 100, 200)}
            rs = ind.rsi(cl, 14)
            ph, pl = ind.pivots(h4.b, 3)
            struct, div = [0] * len(cl), [0] * len(cl)
            hs, ls, bear_until, bull_until = [], [], -1, -1
            for i in range(len(cl)):
                if ph[i]:
                    j, px = ph[i]
                    if hs and px > hs[-1][1] and rs[j] is not None and rs[hs[-1][0]] is not None and rs[j] < rs[hs[-1][0]]:
                        bear_until = i + 12
                    hs.append((j, px))
                if pl[i]:
                    j, px = pl[i]
                    if ls and px < ls[-1][1] and rs[j] is not None and rs[ls[-1][0]] is not None and rs[j] > rs[ls[-1][0]]:
                        bull_until = i + 12
                    ls.append((j, px))
                if len(hs) >= 2 and len(ls) >= 2:
                    up = hs[-1][1] > hs[-2][1] and ls[-1][1] > ls[-2][1]
                    dn = hs[-1][1] < hs[-2][1] and ls[-1][1] < ls[-2][1]
                    struct[i] = 1 if up else -1 if dn else 0
                div[i] = (1 if i <= bull_until else 0) - (1 if i <= bear_until else 0)
            vol = [0] * len(cl)
            v = [x.get("v", 0.0) for x in h4.b]
            for i in range(60, len(cl)):
                med = sorted(v[i - 59:i + 1])[30]
                if med > 0:
                    ratio, mv = sum(v[i - 5:i + 1]) / 6 / med, (1 if cl[i] > cl[i - 6] else -1)
                    vol[i] = mv if ratio >= 1.0 else -mv if ratio < 0.8 else 0
            c1, c12, cd = ([x["c"] for x in tf.b] for tf in (h1, h12, d1))
            self.d[c] = {"h1": h1, "h4": h4, "h12": h12, "d1": d1, "e": e, "atr": ind.atr(h4.b, 14), "struct": struct,
                         "div": div, "vol": vol, "e1": (ind.ema(c1, 9), ind.ema(c1, 21)),
                         "e12": (ind.ema(c12, 9), ind.ema(c12, 21)), "ed": (ind.ema(cd, 20), ind.ema(cd, 50))}

    def votes(self, c, T):
        """{reading: vote} at the 4H close T, or None if this coin has no candle closing at T."""
        d = self.d[c]
        i = d["h4"].closes_at(T)
        if i is None or i < 210 or not d["atr"][i]:
            return None
        e, px = d["e"], d["h4"].b[i]["c"]
        out = {"structure": d["struct"][i],
               "trend": 1 if px > max(e[100][i], e[200][i]) else -1 if px < min(e[100][i], e[200][i]) else 0,
               "fast": self._state(e[9], e[21], i, slope=True),
               "daily": self._state(*d["ed"], d["d1"].at(T)), "half-day": self._state(*d["e12"], d["h12"].at(T)),
               "hourly": self._state(*d["e1"], d["h1"].at(T)), "volume": d["vol"][i], "RSI": d["div"][i]}
        return {k: v for k, v in out.items() if not self.p["votes"] or k in self.p["votes"]}

    def step(self, T, br, ctx):
        cands = []
        for c in self.d:
            v = self.votes(c, T)
            if v is None or c not in br.px:
                continue
            score = sum(v.values())
            d = self.d[c]
            i = d["h4"].closes_at(T)
            a, px = d["atr"][i], d["h4"].b[i]["c"]
            p = br.position(c)
            if p:
                br.tighten(c, px - p["side"] * self.p["trail_atr"] * a)
                if score * p["side"] <= self.p["exit_score"]:
                    br.close(c, T, f"the chart turned: score {score:+d}")
                continue
            if abs(score) >= self.p["need"]:
                cands.append((-abs(score), c, score, a, px, v))
        for _, c, score, a, px, v in sorted(cands):
            if len(br.acct["positions"]) >= self.p["max_open"]:
                break
            side = 1 if score > 0 else -1
            qty = br.equity() * self.p["gross"] / self.p["max_open"] / px
            if self.p["risk_pct"]:
                qty = min(qty, br.equity() * self.p["risk_pct"] / 100 / (self.p["stop_atr"] * a))
            br.market(c, side, qty, T, stop=px - side * self.p["stop_atr"] * a, setup=f"confluence {score:+d}",
                      note=", ".join(f"{k} {'up' if x > 0 else 'down'}" for k, x in v.items() if x), signal_t=T)


# =========================================================================== regime + news
class NewsRegime(Strategy):
    """News decides IF and which way; the market regime decides HOW.

    The 12-month backtest showed the regime rules on their own (buy pullbacks in ADX trends,
    fade Bollinger extremes in ranges) lost money in both halves, so this bot never trades
    on them alone: every entry needs the AI news analyst's time-decayed view to point the
    same way. The regime then sets the trade's shape:
      trend (ADX >= 25), news WITH the trend   -> 2 ATR stop, 3 ATR trailing stop, up to 5 days
      trend, news AGAINST the trend            -> only if the news is very strong; 1.5 ATR stop,
                                                  2 ATR target, 24h time stop
      range (ADX < 20)                         -> 1.5 ATR stop, target the far Bollinger band, 48h
      in between                               -> 2 ATR stop, 3 ATR target, 24h
    Size: 1% of equity at risk (ATR-scaled), 1.5% when the news is strong. One entry per
    market per 24h so a single story cannot be traded over and over."""
    name, every_h = "news_regime", 1
    description = ("News trading with regime switching: the AI news analyst decides whether and which way "
                   "to trade; ADX trend/range regime sets the stop, target and holding time (ATR-scaled); "
                   "never trades on technicals alone")

    def __init__(self, coins, adx_trend=25.0, adx_range=20.0, risk_pct=1.0, strong_risk_pct=1.5, news_min=0.2,
                 news_strong=0.5, counter_min=0.7, cooldown_h=24, max_open=6):
        self.coins = coins
        self.p = dict(adx_trend=adx_trend, adx_range=adx_range, risk_pct=risk_pct, strong_risk_pct=strong_risk_pct,
                      news_min=news_min, news_strong=news_strong, counter_min=counter_min, cooldown_h=cooldown_h,
                      max_open=max_open)
        self.d = {}

    def prepare(self, data):
        for c in self.coins:
            if c not in data or len(data[c]) < 300:
                continue
            h4 = frame(data[c], 4)
            cl = [x["c"] for x in h4.b]
            ad, pdi, mdi = ind.adx(h4.b, 14)
            self.d[c] = {"h4": h4, "mid": ind.sma(cl, 20), "sd": ind.stdev(cl, 20), "atr": ind.atr(h4.b, 14),
                         "adx": ad, "pdi": pdi, "mdi": mdi}

    def regime(self, d, i):
        a = d["adx"][i] or 0
        if a >= self.p["adx_trend"]:
            return "trend", (1 if d["pdi"][i] > d["mdi"][i] else -1)
        if a < self.p["adx_range"]:
            return "range", 0
        return "transition", 0

    def step(self, T, br, ctx):
        last = br.acct["mem"].setdefault("last_entry", {})
        for c, d in self.d.items():
            i = d["h4"].at(T)
            if i < 40 or not d["atr"][i] or d["sd"][i] is None or c not in br.px:
                continue
            p = br.position(c)
            a, px = d["atr"][i], br.px[c]
            if p:
                if p.get("setup") == "news + trend":
                    br.tighten(c, px - p["side"] * 3.0 * a)
                continue
            score, conf = _news(ctx, c, T)
            nv = score * conf
            if abs(nv) < self.p["news_min"] or T - last.get(c, 0) < self.p["cooldown_h"] * HOUR:
                continue
            if len(br.acct["positions"]) >= self.p["max_open"]:
                continue
            side = 1 if nv > 0 else -1
            reg, tdir = self.regime(d, i)
            if reg == "trend" and side == tdir:
                setup, stop, kw = "news + trend", px - side * 2.0 * a, dict(time_stop=T + 5 * DAY)
            elif reg == "trend":
                if abs(nv) < self.p["counter_min"]:
                    continue
                setup, stop = "news vs trend", px - side * 1.5 * a
                kw = dict(target=px + side * 2.0 * a, time_stop=T + DAY)
            elif reg == "range":
                band = d["mid"][i] + side * 2.0 * d["sd"][i]
                if (band - px) * side <= a:                     # already at the far side of the range
                    continue
                setup, stop, kw = "news in range", px - side * 1.5 * a, dict(target=band, time_stop=T + 2 * DAY)
            else:
                setup, stop = "news, no clear regime", px - side * 2.0 * a
                kw = dict(target=px + side * 3.0 * a, time_stop=T + DAY)
            risk = self.p["strong_risk_pct"] if abs(nv) >= self.p["news_strong"] else self.p["risk_pct"]
            qty = br.size_for_risk(c, px, stop, risk)
            if br.market(c, side, qty, T, stop, setup=setup, signal_t=T,
                         note=f"news view {nv:+.2f} (score {score:+.2f}, conf {conf:.2f}); regime {reg}, "
                              f"ADX {d['adx'][i]:.0f}", **kw):
                last[c] = T


# =========================================================================== relative value
class RelativeValue(Strategy):
    name, every_h = "rel_value", 24
    description = ("Relative value, market-neutral: top-30 Hyperliquid coins by market cap; once a day go long "
                   "the 5 strongest and short the 5 weakest over the last 7 days (equal dollars each side, keep a "
                   "coin while it stays in the top/bottom 8). Skips coins whose move is extreme (more than 2 "
                   "standard deviations from the pack): crashed coins tend to bounce violently. Trades smaller (down to "
                   "1/3 size) when its own daily swings are bigger than usual. New longs only while BTC is above its "
                   "100-day average (shorts always). Watched every hour: if the book loses "
                   "5% in a day every position is cut in half, once a day at most, and each stays at half size "
                   "until the bot replaces that coin")

    def __init__(self, coins, mode="residual", lookback_d=3, beta_d=30, n_side=5, gross_lev=2.0, hold_band=3,
                 funding=None, sizing="equal", max_z=None, leg_stop_k=None, vol_scale=False, breaker_pct=None,
                 breaker_action="half", long_frac=1.0, long_regime_d=None, long_confirm=False):
        """Long-side options (Nov 3 tests): long_frac scales long legs; long_regime_d: new longs only while
        BTC is above its N-day average; long_confirm: new longs only if yesterday was an up day too."""
        self.coins = coins
        self.p = dict(mode=mode, lookback_d=lookback_d, beta_d=beta_d, n_side=n_side, gross_lev=gross_lev,
                      hold_band=hold_band, sizing=sizing, max_z=max_z, leg_stop_k=leg_stop_k, vol_scale=vol_scale,
                      breaker_pct=breaker_pct, breaker_action=breaker_action, long_frac=long_frac,
                      long_regime_d=long_regime_d, long_confirm=long_confirm)
        if breaker_pct:
            self.every_h = 1                                   # watch the book every hour
        self.funding = funding
        self.d, self.btc = {}, None

    def prepare(self, data):
        for c in self.coins:
            if c in data and len(data[c]) > 10:
                self.d[c] = frame(data[c], 24)
        self.btc = self.d.get("BTC")

    def _ret(self, tf, T, days):
        i = tf.at(T)
        if i - days < 0 or tf.close_t[i] != T:
            return None
        return math.log(tf.b[i]["c"] / tf.b[i - days]["c"])

    def _beta(self, tf, T):
        i, j = tf.at(T), self.btc.at(T)
        n = self.p["beta_d"]
        if i < n or j < n:
            return None
        x = [math.log(self.btc.b[j - k]["c"] / self.btc.b[j - k - 1]["c"]) for k in range(n)]
        y = [math.log(tf.b[i - k]["c"] / tf.b[i - k - 1]["c"]) for k in range(n)]
        mx, my = sum(x) / n, sum(y) / n
        vx = sum((v - mx) ** 2 for v in x)
        return sum((a - mx) * (b - my) for a, b in zip(x, y)) / vx if vx else None

    def _vol(self, tf, T, n=30):
        i = tf.at(T)
        if i < n:
            return None
        r = [math.log(tf.b[i - k]["c"] / tf.b[i - k - 1]["c"]) for k in range(n)]
        m = sum(r) / n
        return math.sqrt(sum((x - m) ** 2 for x in r) / n) or None

    def _book_scale(self, br, eq):
        """Volatility targeting (Barroso & Santa-Clara): when the book's own daily swings over the
        last 20 days are bigger than its usual (median of the last 120 days), shrink new legs in
        proportion. Never scales above 1x."""
        hist = br.acct["mem"].setdefault("eq_hist", [])
        hist.append(eq)
        del hist[:-140]
        if not self.p["vol_scale"] or len(hist) < 40:
            return 1.0
        r = [hist[i] / hist[i - 1] - 1 for i in range(1, len(hist)) if hist[i - 1] > 0]
        sd = lambda x: math.sqrt(sum((v - sum(x) / len(x)) ** 2 for v in x) / len(x))
        recent = sd(r[-20:])
        rolling = sorted(sd(r[i - 20:i]) for i in range(20, len(r) + 1))
        usual = rolling[len(rolling) // 2]
        return max(0.33, min(1.0, usual / recent)) if recent else 1.0

    def _size(self, c, T, vols):
        """Leg size multiplier. inv_vol: wild coins get smaller legs; beta: each leg carries
        about the same BTC-beta, so a long book of calm coins vs a short book of wild ones is
        not secretly net short the market (what hurt in the Oct 15 bounce)."""
        if self.p["sizing"] == "inv_vol" and vols.get(c):
            med = sorted(v for v in vols.values() if v)[len([v for v in vols.values() if v]) // 2]
            return max(0.33, min(2.0, med / vols[c]))
        if self.p["sizing"] == "beta":
            b = 1.0 if c == "BTC" else self._beta(self.d[c], T)
            return max(0.33, min(2.0, 1 / b)) if b and b > 0 else 1.0
        return 1.0

    def scores(self, T):
        """Higher score = more 'expensive' (short candidate)."""
        out = {}
        rb = self._ret(self.btc, T, self.p["lookback_d"]) if self.btc else None
        for c, tf in self.d.items():
            if self.p["mode"] == "carry":
                f = self.funding(c, T) if self.funding else None
                if f is not None:
                    out[c] = f
                continue
            r = self._ret(tf, T, self.p["lookback_d"])
            if r is None:
                continue
            if self.p["mode"] == "residual":
                if c == "BTC" or rb is None:
                    continue
                beta = self._beta(tf, T)
                if beta is None:
                    continue
                out[c] = r - beta * rb
            elif self.p["mode"] == "momentum":
                out[c] = -r                                    # winners get low score -> long
            else:
                out[c] = r
        return out

    def _breaker(self, T, br):
        """Intraday circuit breaker: if the book has lost more than breaker_pct of its value since
        the last daily rebalance, cut it (half or all), at most once before the next rebalance.
        A halved position is not refilled: it stays at half size until its coin is replaced."""
        mem = br.acct["mem"]
        if mem.get("halted") or not br.acct["positions"] or not mem.get("day_eq"):
            return
        eq = br.equity()
        if eq < mem["day_eq"] * (1 - self.p["breaker_pct"] / 100):
            for c, p in list(br.acct["positions"].items()):
                if self.p["breaker_action"] == "all":
                    br.close(c, T, f"circuit breaker: book -{self.p['breaker_pct']}% today")
                else:
                    br._exit(c, p["qty"] / 2, br.px[c] * (1 - p["side"] * 2e-4), T,
                             f"circuit breaker: book -{self.p['breaker_pct']}% today, halved")
            mem["halted"] = T

    def step(self, T, br, ctx):
        if self.p["breaker_pct"] and T % DAY:
            self._breaker(T, br)
            return
        br.acct["mem"]["halted"] = None
        self._rebalance(T, br)
        br.acct["mem"]["day_eq"] = br.equity()

    def _rebalance(self, T, br):
        sc = self.scores(T)
        n = self.p["n_side"]
        if len(sc) < 2 * n + 2:
            return
        ranked = sorted(sc, key=sc.get)
        blocked = set()
        if self.p["max_z"]:                                  # skip the most extreme movers for NEW entries:
            vals = list(sc.values())                          # crashed coins bounce hardest (squeezes)
            mu = sum(vals) / len(vals)
            sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / len(vals)) or 1.0
            blocked = {c for c, v in sc.items() if abs(v - mu) / sd > self.p["max_z"]}
        keep_l = set(ranked[:n + self.p["hold_band"]])       # hysteresis: fewer, cheaper trades
        keep_s = set(ranked[-(n + self.p["hold_band"]):])
        for c, p in list(br.acct["positions"].items()):
            if (p["side"] > 0 and c not in keep_l) or (p["side"] < 0 and c not in keep_s) or c not in sc:
                br.close(c, T, "rebalance")
        eq = br.equity()
        leg = eq * self.p["gross_lev"] / (2 * n) * self._book_scale(br, eq)
        vols = {c: self._vol(self.d[c], T) for c in sc} if self.p["sizing"] == "inv_vol" or self.p["leg_stop_k"] else {}
        held_l = sum(1 for p in br.acct["positions"].values() if p["side"] > 0)
        held_s = sum(1 for p in br.acct["positions"].values() if p["side"] < 0)
        k = n + (self.p["hold_band"] if blocked else 0)     # skipped extremes -> take the next in line
        longs_ok = True
        if self.p["long_regime_d"] and self.btc:
            i, m = self.btc.at(T), self.p["long_regime_d"]
            longs_ok = i >= m and self.btc.b[i]["c"] > sum(b["c"] for b in self.btc.b[i - m + 1:i + 1]) / m
        for side, names in ((1, ranked[:k] if longs_ok else []), (-1, ranked[::-1][:k])):
            for c in names:
                if (held_l if side > 0 else held_s) >= n:
                    break
                if br.position(c) or c not in br.px or c in blocked:
                    continue
                if side > 0 and self.p["long_confirm"] and (self._ret(self.d[c], T, 1) or 0) <= 0:
                    continue
                k = self.p["leg_stop_k"]
                stop_dist = min(0.5, k * vols[c]) if k and vols.get(c) else 0.5     # default: disaster stop only
                if br.market(c, side, leg * self._size(c, T, vols) * (self.p["long_frac"] if side > 0 else 1.0) / br.px[c], T, stop=br.px[c] * (1 - side * stop_dist),
                             setup=f"RV {self.p['mode']}",
                             note=f"score {sc[c]:+.4f}", signal_t=T, track_r=False):
                    if side > 0:
                        held_l += 1
                    else:
                        held_s += 1


# =========================================================================== snap-back (Oct 24)
class SnapBack(Strategy):
    name, every_h = "snapback", 1
    description = ("Snap-back: on the 10 most liquid coins, when the 1-hour chart is stretched (RSI below 15 or above "
                   "85 and price beyond a 2.5-sigma band) and the 4-hour trend is not strong (ADX under 30), bet on a "
                   "partial snap back to the 20-hour average; 1.5 ATR stop, out within 12 hours, 1.5% risk")

    def __init__(self, coins, rsi_lo=15, rsi_hi=85, k=2.5, adx_max=30, risk_pct=1.5, stop_atr=1.5, hold_h=12):
        self.coins = coins
        self.p = dict(rsi_lo=rsi_lo, rsi_hi=rsi_hi, k=k, adx_max=adx_max, risk_pct=risk_pct, stop_atr=stop_atr,
                      hold_h=hold_h)
        self.d = {}

    def prepare(self, data):
        for c in self.coins:
            if c not in data or len(data[c]) < 500 or _bars_h(data[c]) != 1:
                continue
            h1, h4 = frame(data[c], 1), frame(data[c], 4)
            cl = [b["c"] for b in h1.b]
            self.d[c] = {"h1": h1, "h4": h4, "rsi": ind.rsi(cl), "mid": ind.sma(cl, 20), "sd": ind.stdev(cl, 20),
                         "atr": ind.atr(h1.b, 14), "adx": ind.adx(h4.b, 14)[0]}

    def step(self, T, br, ctx):
        for c, d in self.d.items():
            i = d["h1"].closes_at(T)
            if i is None or i < 50 or br.position(c) or c not in br.px or d["sd"][i] is None or not d["atr"][i]:
                continue
            j = d["h4"].at(T)
            if j < 20 or (d["adx"][j] or 99) > self.p["adx_max"]:
                continue
            b, r = d["h1"].b[i], d["rsi"][i]
            band = self.p["k"] * d["sd"][i]
            side = 1 if r is not None and r < self.p["rsi_lo"] and b["c"] < d["mid"][i] - band else \
                -1 if r is not None and r > self.p["rsi_hi"] and b["c"] > d["mid"][i] + band else 0
            if not side:
                continue
            stop = b["c"] - side * self.p["stop_atr"] * d["atr"][i]
            qty = br.size_for_risk(c, b["c"], stop, self.p["risk_pct"])
            br.market(c, side, qty, T, stop, target=d["mid"][i], time_stop=T + self.p["hold_h"] * HOUR,
                      setup="snap-back", signal_t=T,
                      note=f"1H RSI {r:.0f}, {abs(b['c'] - d['mid'][i]) / d['sd'][i]:.1f} sigma from the 20h average, 4H ADX {d['adx'][j]:.0f}")


# =========================================================================== crowd fade (Oct 24)
class CrowdFade(Strategy):
    name, every_h = "crowd_fade", 4
    description = ("Crowd fade: on the top-30 coins, when the last 24h of funding is more than 2.5 standard deviations "
                   "away from the coin's own 30-day norm (one side very crowded) and price has already run 5%+ their "
                   "way over 3 days, take the other side; 2 ATR stop, 3 ATR target, out within 3 days. Tends to win "
                   "when the other bots lose")

    def __init__(self, coins, funding=None, z=2.5, run_pct=5.0, risk_pct=0.75, stop_atr=2.0, tgt_atr=3.0, hold_d=3):
        self.coins, self.funding = coins, funding or (lambda c, t: None)
        self.p = dict(z=z, run_pct=run_pct, risk_pct=risk_pct, stop_atr=stop_atr, tgt_atr=tgt_atr, hold_d=hold_d)
        self.d = {}

    def prepare(self, data):
        for c in self.coins:
            if c in data and len(data[c]) > 40:
                h4 = frame(data[c], 4)
                self.d[c] = {"h4": h4, "atr": ind.atr(h4.b, 14)}

    def zscore(self, c, T):
        f24 = [self.funding(c, T - k * HOUR) for k in range(1, 25)]
        days = [[self.funding(c, T - (k + m) * HOUR) for m in range(24)] for k in range(24, 24 * 30, 24)]
        if any(x is None for x in f24):
            return None
        means = [sum(x for x in dd if x is not None) / max(1, sum(x is not None for x in dd)) for dd in days
                 if sum(x is not None for x in dd) >= 12]
        if len(means) < 10:
            return None
        mu = sum(means) / len(means)
        sd = math.sqrt(sum((x - mu) ** 2 for x in means) / len(means))
        return (sum(f24) / 24 - mu) / sd if sd > 0 else None

    def step(self, T, br, ctx):
        for c, d in self.d.items():
            i = d["h4"].closes_at(T)
            if i is None or i < 30 or br.position(c) or c not in br.px or not d["atr"][i]:
                continue
            z = self.zscore(c, T)
            if z is None:
                continue
            run = (d["h4"].b[i]["c"] / d["h4"].b[i - 18]["c"] - 1) * 100
            side = -1 if z > self.p["z"] and run > self.p["run_pct"] else 1 if z < -self.p["z"] and run < -self.p["run_pct"] else 0
            if not side:
                continue
            px, a = d["h4"].b[i]["c"], d["atr"][i]
            stop = px - side * self.p["stop_atr"] * a
            qty = br.size_for_risk(c, px, stop, self.p["risk_pct"])
            br.market(c, side, qty, T, stop, target=px + side * self.p["tgt_atr"] * a,
                      time_stop=T + self.p["hold_d"] * DAY, setup="crowd fade", signal_t=T,
                      note=f"funding z-score {z:+.1f} ({'longs' if z > 0 else 'shorts'} crowded), price {run:+.1f}% over 3 days")
