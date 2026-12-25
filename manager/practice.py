"""Practice calls: Sarathi says "close this position", nothing is closed, and the call is scored against leaving it alone.

Naveen's idea of December 23, 2026: get out when the reason for a trade is gone. Rules written before the first call:
- A call names a position that Sarathi's Fund holds, the fact that broke its reason, and what would prove the call wrong.
- It counts from the price at the next full hour, like any plan. It is finished when the bot itself is out of that trade, or after
  7 days. Its result: what closing would have saved (+) or cost (-), in % of the position, funding included. Fees are the same
  either way, only earlier. What the bot closes in parts counts in parts.
- `edge` is that result minus the average of closing every position the fund held that evening. When the whole market
  rises, closing any short looks clever; edge is what is left of it.
- One call per trade, at most two an evening. Not calling costs nothing.
- BAR: what it takes before Sarathi may ask Naveen for the real power."""
import json
from pathlib import Path

HOUR = 3_600_000
DAY = 24 * HOUR
FILE = Path(__file__).resolve().parent / "data" / "practice.json"
LIMIT = 7 * DAY
MOST = 2                    # calls in one evening
BAR = 30                    # finished calls
BEST = 3                    # it must still have made money without this many of its best calls


def load(path=None):
    """The calls so far. A broken file is an error, never an empty record: the count must not restart in silence."""
    f = path or FILE
    return json.loads(f.read_text()) if f.exists() else []


def save(calls, path=None):
    f = path or FILE
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(calls, indent=1) + "\n")


def holdings(s):
    """What Sarathi's Fund holds, with the bot's trade behind it: [{coin, side, bot, opened, qty, value, entry}]."""
    marks, out = s.get("marks") or {}, []
    for h in (((s.get("fund") or {}).get("books") or {}).get("fund_manager") or {}).get("held") or []:
        p = ((s.get("positions") or {}).get(h["bot"]) or {}).get(h["coin"])
        if p and p["side"] == h["side"] and p["qty"] > 0:
            out.append({"coin": h["coin"], "side": h["side"], "bot": h["bot"], "opened": p["opened"], "qty": p["qty"], "entry": p["entry"],
                        "value": round(h["qty"] * marks.get(h["coin"], h["entry"]), 2)})
    return out


def result(x, t, s, now, candles, funding):
    """(made in % of the position, finished?) of closing holding x at the first full hour after t. None: not known yet."""
    start = t // HOUR * HOUR + HOUR
    seen = min(now, s.get("engine_T") or s["updated"]) // HOUR * HOUR          # what the bots did after this isn't known yet
    end = min(start + LIMIT, seen)
    if end <= start:
        return None
    n = int((now - start) / HOUR) + 3
    px = {b["t"] + HOUR: b["c"] for b in candles(x["coin"], n, "1h")}
    p0, rates = px.get(start), funding(x["coin"], n)
    if not p0:
        return None
    gain = lambda price, until: -x["side"] * (price / p0 - 1) + x["side"] * sum(r for u, r in rates if start < u // HOUR * HOUR <= until)
    outs = sorted((k for k in s["trades"] if k["strategy"] == x["bot"] and k["asset"] == x["coin"] and k["opened"] == x["opened"]
                   and k["closed"] > t), key=lambda k: k["closed"])
    left = 1.0 - sum(k["qty"] for k in outs if k["closed"] <= start) / x["qty"]
    if left <= 1e-6:
        return 0.0, True                                     # the bot was out before the call could count
    whole, made = left, 0.0
    for k in (k for k in outs if start < k["closed"] <= end):
        f = min(left, k["qty"] / x["qty"])
        made += f * gain(k["exit"], k["closed"])
        left -= f
    if left > 1e-6:
        p = ((s.get("positions") or {}).get(x["bot"]) or {}).get(x["coin"])
        still = p and p["opened"] == x["opened"] or any(k["closed"] > end for k in outs)
        if not still or end not in px:
            return None                                      # its exit is missing from the data: never guess
        made += left * gain(px[end], end)
    return made / whole * 100, left <= 1e-6 or end == start + LIMIT


def update(calls, s, now, candles, funding):
    """Fill in the results. Finished ones are never touched again. Returns the calls (changed in place)."""
    cache = {}

    def res(x, t):
        k = (x["bot"], x["coin"], x["opened"], t)
        if k not in cache:
            try:
                cache[k] = result(x, t, s, now, candles, funding)
            except Exception:                                # a dead source tonight: try again tomorrow
                cache[k] = None
        return cache[k]
    for c in calls:
        if c.get("done"):
            continue
        mine, all_ = res(c, c["t"]), [res(x, c["t"]) for x in c["held"]]
        if mine is None:
            continue
        c["made_pct"] = round(mine[0], 2)
        c["made_usd"] = round(mine[0] / 100 * c["value"], 2)
        if all_ and None not in all_:
            c["edge_pct"] = round(mine[0] - sum(r[0] for r in all_) / len(all_), 2)
            c["done"] = mine[1] and all(r[1] for r in all_)
    return calls


def tally(calls):
    d = [c for c in calls if c.get("done")]
    made = sorted(c["made_pct"] for c in d)
    out = {"finished": len(d), "open": len(calls) - len(d), "right": sum(x > 0 for x in made), "avg": sum(made) / len(d) if d else 0.0,
           "edge": sum(c["edge_pct"] for c in d) / len(d) if d else 0.0, "usd": sum(c["made_usd"] for c in d),
           "without_best": sum(made[:-BEST]) if len(made) > BEST else 0.0}
    out["earned"] = len(d) >= BAR and out["avg"] > 0 and out["edge"] > 0 and out["without_best"] > 0
    return out


def line(calls):
    """The record in one sentence."""
    if not calls:
        return f"No practice calls yet. {BAR} finished ones are needed before the numbers mean anything."
    k = tally(calls)
    head = f"{k['finished']} of {BAR} calls finished, {k['open']} still running."
    if not k["finished"]:
        return head
    more = (" **The bar is passed: ask Naveen in needs_naveen whether you may close positions for real.**" if k["earned"] else
            " The bar isn't passed: closing stays practice." if k["finished"] >= BAR else "")
    return (f"{head} {k['right']} were right. Closing made {k['avg']:+.2f}% of the position on average (${k['usd']:+,.2f} in all), "
            f"{k['edge']:+.2f}% against closing any position held that evening.{more}")


def check(p, pk, draft=None):
    """Problems with the plan's practice calls. draft: for the final plan, which may drop a call but not add or change one."""
    calls = p.get("practice")
    if not isinstance(calls, list):
        return ["practice is missing: a list of practice calls, or [] when no position has lost its reason"]
    if len(calls) > MOST:
        return [f"at most {MOST} practice calls in one evening"]
    bad, held, seen = [], pk.get("held") or {}, set()
    for c in calls:
        if not isinstance(c, dict) or any(not isinstance(c.get(k), str) or not c[k].strip() for k in ("coin", "broken", "wrong_if")):
            bad.append("each practice call needs coin, broken (the fact that ended the trade's reason) and wrong_if")
            continue
        name = c["coin"]
        if name not in held:
            bad.append(f"practice: the fund doesn't hold {name} (it holds {', '.join(held) or 'nothing'})")
        elif held[name].get("called"):
            bad.append(f"practice: {name} already has a call for this same trade")
        if name in seen:
            bad.append(f"practice: {name} is called twice")
        seen.add(name)
        bad += [f"practice {name}: {k} has {len(c[k].split())} words: say it in 50" for k in ("broken", "wrong_if") if len(c[k].split()) > 50]
    if draft is not None and any(c not in (draft.get("practice") or []) for c in calls):
        bad.append("practice: the final plan may drop a call, never add or change one: the judge hasn't seen it")
    return bad


def file(plan_calls, pk, now, path=None):
    """Write tonight's calls into the record."""
    if not plan_calls:
        return
    calls, held = load(path), pk["held"]
    everything = [{k: h[k] for k in ("coin", "side", "bot", "opened", "qty")} for h in held.values()]
    for c in plan_calls:
        h = {k: v for k, v in held[c["coin"]].items() if k != "called"}
        calls.append({"id": f"{pk['id']} {c['coin']}", "t": now, "name": c["coin"], "broken": c["broken"], "wrong_if": c["wrong_if"], **h, "held": everything})
    save(calls, path)
