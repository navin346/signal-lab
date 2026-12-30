# Handover: signal-lab

Written December 30, 2026. Everything here is **paper money**. No real order has been placed from this repository.

- Dashboard: https://navin346.github.io/signal-lab/
- Every trade: https://navin346.github.io/signal-lab/data/trades.csv

## 1. In short
- Two bots trade on paper: **Strong vs Weak 14** and **Breakout**. **Snowball** copies both and sizes them by tested rules. **Sarathi**, an AI manager, watches all
  of them every evening at 9:05 PM India time.
- **January 10, 2027:** choose Strong vs Weak 14, Breakout, both or neither for a first real $100 on Hyperliquid.
- **March 31, 2027:** decide whether Snowball deserves real money, and whether Sarathi is worth keeping.
- Until then: change no trading rules. Every change restarts the test.

## 2. The bots and what they do

### Trading now
| Name | Name in the code | What it does | When it trades |
|---|---|---|---|
| **Strong vs Weak 14** | `rel_value_14` | Ranks the 30 biggest coins by their last 14 days. Buys the 5 strongest, bets against the 5 weakest. While Bitcoin is below its 100-day average it makes no new buys, so today it holds five shorts. | Once a day, 5:30 AM |
| **Breakout** | `trend_2x` | Follows big moves. Buys when a price breaks its highest level of about 33 days, bets against it when it breaks the lowest. Each trade has a stop that moves along; a stop costs about 2% of the account. 12 coins, gold, oil, Nasdaq. | Every 4 hours |
| **Snowball** | `fund_auto` | The aggressive one. Copies both bots, half each, and bets bigger or smaller by fixed rules: double in a rise, half when a fall is stretched. It follows Breakout only on BTC, ETH, SOL, XRP and BNB. | With the bots; size is set at 5:30 AM |

Times are India time.

### Watching and comparing
| Name | Name in the code | What it does |
|---|---|---|
| **Sarathi** | `fund_manager` | An AI manager. Reads the market every evening and may make his own copy of Snowball bigger or smaller. A second AI, the judge, attacks his plan before it counts. He never touches the bots. |
| **Equal halves** | `fund_equal` | The two bots, half each, at a fixed size with no steering. Shows whether steering helps at all. Not on the dashboard. |
| **Holding** | `hold_btc`, `hold_gold`, `hold_ndx` | What simply holding Bitcoin, gold or the Nasdaq-100 would have made. |

**Practice calls:** since December 25 Sarathi may say "close this position". Nothing is closed; the call is only scored. He may ask for the real power after 30
finished calls that made money. So far: none.

### Closed
| Name | Name in the code | Why |
|---|---|---|
| Strong vs Weak 7 | `rel_value` | Same idea as the 14-day version, which did better |
| Signal Vote | `confluence` | The weakest of the four in the long tests |
| Trend Pro | `trend_pro` | Made nearly the same trades as Breakout |
| Turbo, Carry, TA trend, Rotation | `turbo`, `carry`, `ta_trend`, `rotation` | Added nothing, or too complex |
| Market structure | `ms_struct` | Lost 78% over six years |
| News, Watcher | `news_regime`, `watcher` | Never traded; learning added nothing |
| Fast lane, On-chain scout | `lab/fast.py`, `lab/scout.py` | Lost money after real costs |

## 3. How they are doing

### Live since December 22 (to December 30, 11:44 AM), for each $500
| | $500 became | Worst fall |
|---|---|---|
| Strong vs Weak 14 | $476.52 | -9.1% |
| Breakout | $481.31 | -3.7% |
| Snowball | $495.07 | -2.4% |
| Sarathi's Fund | $495.07 | -2.4% |
| Equal halves | $483.61 | -6.5% |

- All are down, while Bitcoin rose about 7%. The bots are betting on a fall, and the market bounced.
- Eight days prove nothing. In the tests Strong vs Weak 14 was down after 30 days 37% of the time, Breakout's rule 51%.
- Sarathi equals Snowball because he has changed nothing so far. His judgement has added $0.
- History before December 22 on the dashboard is a **replay** of the rules, not live results.

### Six years of tests (November 2020 - December 2026)
| | A year | Worst fall |
|---|---|---|
| Strong vs Weak 14 | +108% | -39% |
| Breakout's rule at its live 2% risk, five biggest coins only | +37% | -45% |
| Breakout as it runs live, all 15 markets | - | **-77%** |
| Equal halves | +131% | -53% |
| Snowball | +438% | -65% |

**Expect much less in real life.** The rules were chosen by looking at these same years. With slightly worse prices on each trade, Snowball's five-year result
falls from about $724,000 to $134,500; without its ten best days it is about $25,700. All tests: `manager/EVIDENCE.md` and `BACKTEST.md`.

## 4. How to move forward

### Step 1: until January 10
1. **Leave the bots alone.** No rule changes.
2. **Get the real-money bot ready.** It lives in a separate private repository, `navin346/hyperliquid-bot`, last updated December 29, and is built in its own session.
   Its state was not checked for this file: ask that session. Before any real money it needs all of these:
   - [ ] this lab's exact strategy code, not a rewrite
   - [ ] keys that can trade but not withdraw, kept in secret storage, never in chat or code
   - [ ] a hard limit on leverage and position size, and an off switch
   - [ ] a check against the real account at every start
   - [ ] a server that is always on (about $5 a month). GitHub is not reliable enough: it runs the bots hours late
   - [ ] an alarm that reaches Naveen when something fails or the bot goes silent
   - [ ] every real trade compared with its paper twin
   - [ ] about a week on Hyperliquid's practice network, a code review, then one tiny real trade
3. **Sarathi keeps reviewing** every evening, and tests one or more ideas every Sunday.

### Step 2: January 10, the first choice
Sarathi writes the report that evening (`manager/data/decision.md`). Naveen decides.

**Recommendation today: Strong vs Weak 14 alone, at about 60-75% of its paper size.** At a similar worst fall it made more than
Breakout's rule in both halves of the six years, and it can be sized to fit Naveen's limit of a 25-30% fall:

| Size of Strong vs Weak 14 | `gross_lev` | A year | Worst fall |
|---|---|---|---|
| Full, as on paper | 2.0 | +108% | -39% |
| Three quarters | 1.5 | +88% | -34% |
| About 60% | 1.25 | +73% | -29% |
| Half | 1.0 | +60% | -24% |

- **What speaks against it:** 14 days was picked by looking at the past, and 12 days did worse than 7, so part of the result may be luck. It also has no stop on each
  trade; it halves everything after a 5% loss in a day.
- **$100 is tight.** The exchange's smallest order is $10. At 60% size each trade is about $12.50, and the bot shrinks them further in wild markets, so some
  orders would be refused. With $200 each is about $25. Naveen decides: $200 at 60% size, or $100 and accept that some trades are missed.
- **The bot must be ready.** If the checklist isn't finished on January 10, the date moves. The testing doesn't get skipped.
- **Not a reason:** which bot is ahead that day.

### Step 3: after January 10
- Hold the same amount in Bitcoin on paper next to it, as the honest comparison.
- Add money only when Naveen is comfortable with how it trades. No fixed amount, no schedule.
- **Stop and look** if a real trade doesn't match its paper twin, or if the fall goes past the worst one tested for the size chosen.
- **Second Sunday of March (March 14):** move the evening review to 8:05 PM India time, because US clocks change.

### Step 4: March 31, the second choice
- **Snowball:** a small real amount only if it beat equal halves and fell no further than in its test. Start well below full size: at a third of the size the test
  shows +86% a year with a worst fall of 29%.
- **Sarathi:** keep him steering only if his choices beat Snowball. Otherwise he stays as an alarm.

### Waiting for Naveen
- $100 or $200 for the first real account.
- Telegram messages for every trade of the real bot: wanted or not?
- A yes to correct one label in Sarathi's evening packet: it calls a Bitcoin price "now" that is from the bots' last run.

## 5. How it runs
| What | Where | Notes |
|---|---|---|
| The bots, every hour | `.github/workflows/tick.yml`, `lab/main.py` | GitHub often starts it 4 to 8 hours late. No trade is lost: missed hours are replayed. By hand: GitHub, Actions, "tick", "Run workflow" |
| Rules of the bots | `lab/strategies.py` | Settings in `lab/main.py` |
| Snowball and the fund accounts | `lab/fund.py` | |
| Sarathi's evening review | `manager/README.md` | The scheduled task "Sarathi evening review", 9:05 PM India time, posts into one fixed Claude session |
| His brief, the judge's brief | `.claude/agents/` | |
| His plans, lessons, practice calls | `manager/data/` | The journal is in `desk/journal/` |
| Data and dashboard | `gh-pages` branch, `docs/` | Daily backups in `data/backups` |
| Alarm | `desk/watchdog.py` | Opens a GitHub issue, which emails Naveen, after 27 hours without a review |
| Six-year test | `backtest/fund_bt.py` | Fetch prices first with `backtest/fetch_bn.py` |

**If a review is missed,** nothing breaks: the fund keeps the last plan for 50 hours, then follows Snowball.

**If the Claude session of the evening review is ever lost,** open a new one on this repository and create a daily task for 9:05 PM India time with this message:
"Pull main, read `manager/README.md` and follow it from start to end as Sarathi's evening review."

**To start any new Claude session on this project:** "Read `HANDOVER.md` and `MENTOR.md`, then tell me where we stand."

## 6. Rules that must stay
- This repository is public and paper only. No keys, passwords or account numbers in it.
- Real-money code lives only in the private repository.
- Many years of testing before anything goes live. No retuning to the last few weeks.
- Never cut size because of a loss. In the tests that cost more than it saved.
- Numbers come from data, not from headlines.
- "It ran" is not proof. Check that the result was really saved.
- Naveen's limits: a 25-30% fall is acceptable, a wipe-out is not. Keep it free or very cheap.
- The dream is 1% a day. Nothing tested gets there safely, and Naveen knows that.

## 7. What was tried and failed
| Idea | What happened |
|---|---|
| Funding arbitrage (the project's start) | Lost $714 on new data; the chances vanish before the fees are repaid |
| Minutes-long trades (fast lane) | 189 live trades, -0.37% each; $500 became $269 |
| New coins on-chain (scout) | 35 live trades, 29% winners; $500 became $445 |
| Market structure | +63% over one year, then -78% over six |
| Chasing breakouts on 888 coins | Most versions lost most of the money |
| Price-forecasting AI (Kronos) | Edge smaller than the trading cost |
| Learning bots, pausing after losses, taking profit early | Worse, or noise |
| Discretionary market calls (the Desk, December 16-21) | 8 of 22 scored calls right, -3.2% on average |
| Getting out within the hour (December 24) | No version good enough; one is on watch |
| Sunday tests of December 27: quarter size in a stretched fall, closing extreme coins, refilling after the 5% brake, waiting before doubling | None adopted |

## 8. Known problems
- **Everything is one bet right now.** With Bitcoin below its 100-day average, Strong vs Weak 14 holds only shorts. A sharp rebound hurts all accounts together.
- **Snowball can double while short.** When a stretched fall ends, its size can go from half to double.
- If Bitcoin's price download fails, Strong vs Weak 14 may open buys it shouldn't. Rare; `long_regime_d` in `lab/strategies.py`. Fix it in the real-money bot.
- The evening session keeps old copies of the two agent briefs, so each evening it tells the agents to read the current files in `.claude/agents/`.
- An evening review is lost if the session ends its turn while an agent is still working. It happened on December 27; `manager/README.md` now forbids it.
- `README.md`, `desk/README.md` and `desk/STRATEGIES.md` still describe closed bots. This file and `MENTOR.md` are the current ones.
- The tests of the practice calls (`tests/test_practice.py`) run only by hand, not on GitHub.

## 9. Main decisions
| Date | Decision | Why |
|---|---|---|
| Dec 5 | The repository stays public | Going private would switch off the free dashboard |
| Dec 22 | An AI manager with a judge, on his own account | Measures his judgement without disturbing the bots |
| Dec 22 | Three strategies and a monitor; three bots closed | Fewer, better ones. These two together beat the three-bot mix in every period tested |
| Dec 22 | Real money is chosen on January 10, Snowball and Sarathi on March 31 | Snowball is too aggressive to be first |
| Dec 24 | No fast exits | They failed the six-year test |
| Dec 25 | Practice calls before any power to close trades | His judgement has to be proven first |
