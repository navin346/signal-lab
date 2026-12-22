# Handover: signal-lab

*Names since December 22, 2026:* **Breakout** = Trend 2x (`trend_2x`). **Signal Vote** = chart reader (`confluence`). **Strong vs Weak 14** = new
relative value (`rel_value_14`). **Strong vs Weak 7** = old relative value (`rel_value`). **Sarathi's Fund** = the fund (`fund_manager`). Use the new names with Naveen.
*December 22, 10:30 PM:* **three strategies and a monitor.** 1. Strong vs Weak 14 (`rel_value_14`). 2. Breakout (`trend_2x`). 3. **Snowball** (`fund_auto`), the aggressive one: both bots, sized
by the tested rules. Sarathi (`fund_manager`) watches all three and copies Snowball with his own changes. Signal Vote and Strong vs Weak 7 are closed.
**January 10:** choose one or both of 1 and 2 for a first real $100 on Hyperliquid (separate private repository). **March 31:** cutoff for Snowball and Sarathi.
Naveen adds money month by month only once he is comfortable with how it trades; no fixed amount.
*December 22, evening:* the fund is a $500 account, replayed from November 22 (`backtest/replay_fund.py`, `lab/seed_fund.json`). The dashboard shows all five as
if each had started with $500 that day; every name links to its one-page explanation with an example.

Written Dec 21, 2026, corrected and extended Dec 22 (marked *Dec 22*). Live numbers are from the 9:08 PM IST bot run on Dec 21. Everything here is **paper money**; no
real order has ever been placed.

**In short:** four paper bots are running and all are in profit. On **January 10** one trend bot (Trend 2x or Trend
Pro) may go live with $100 on Hyperliquid. The real-money bot that needs is **not started**, and it is the main thing
standing between here and going live.

*Dec 22:* a **fund with an AI manager** now sits on top of the bots (`manager/`, `lab/fund.py`). It follows three of them in one paper account and
changes how much rides on each as the market changes. In six years of tests on unbiased coin lists its autopilot made +280% a year with a worst fall of 57%.
Neither trend bot alone comes close, so read section 8 before picking one of them for real money.

- The fund: https://navin346.github.io/signal-lab/#sarathi
- Dashboard: https://navin346.github.io/signal-lab/
- Desk Journal: https://navin346.github.io/signal-lab/#sarathi
- Every trade: https://navin346.github.io/signal-lab/data/trades.csv

Read next: `MENTOR.md` (how to work with Naveen), `desk/STRATEGIES.md` (bot rules), `BACKTEST.md` (full test log).

---

## 1. Goal
- Grow a small account fast: $100 to start, more once he is comfortable with how it trades (no fixed monthly amount). The dream is 1% a day, or $50k in 1-2 years.
- Limit: a 25-30% fall from the peak is acceptable. A wipe-out is not.
- Keep it free or very cheap.
- **What the evidence says:** nothing tested gets near 1% a day safely. The best backtests make tens of percent a
  year, with falls that can pass 30%. Naveen has been told this and still wants to aim high.

## 2. Strategy: the four live bots
*Dec 22, Naveen's decision:* Trend Pro is closed, the new relative value (`rel_value_14`) takes its place, and Sarathi watches all four until
January 10, 2027. The rules of the other three are unchanged.
Each started with a virtual $500. Fees, slippage and Hyperliquid funding are charged.

| Bot | Bet | Rules in one line |
|---|---|---|
| **Trend 2x** (`trend_2x`) | Big moves continue | On 4-hour closes, buy a break above the ~33-day high, short a break below the low; ADX 20+; stop 2 ATR away, trailing; 2% risk a trade; 12 coins + gold, oil, Nasdaq |
| **New relative value** (`rel_value_14`, since Dec 22) | Same as relative value, slower | Ranks the coins over 14 days instead of 7; everything else is identical. The fund follows this one |
| ~~Trend Pro~~ (`trend_pro`, closed Dec 22) | Same rule, bigger markets | 3% risk; BTC, ETH, SOL, gold, Nasdaq + the 2 large caps with the best 90-day change; 5x cap; stops opening trades for good at -50% from peak |
| **Relative value** (`rel_value`) | Strong coins keep beating weak ones | Daily, top 30 coins: long the 5 strongest over 7 days, short the 5 weakest; 2x gross; new longs only while BTC is above its 100-day average |
| **Chart reader** (`confluence`) | Trend readings that agree | Four EMA readings (4H, 12H, daily); trade when 3 of 4 agree; 1% risk; up to 5 markets |

They are compared with simply holding BTC, gold and the Nasdaq-100.

*Dec 22, two things the table hides:*
- **Right now the four are one bet: short crypto.** Since Nov 15, Trend 2x and Trend Pro move together (0.92), so do relative value and the chart
  reader (0.87), and all four move against BTC (-0.5 to -0.9). All closed profit came from shorts; longs lost $145.
- **Relative value isn't neutral at the moment.** With BTC below its 100-day average it takes no new longs, so its book is five shorts. Over six
  years its shorts alone lost money; the longs made it.

**The fund manager** (*Dec 22*, replaces the Desk): every evening at 9:05 PM IST, Claude Opus 5.6 sets the fund's dials, a separate Opus 5.6 judge attacks the
draft, the manager answers, and code checks and files the result. It never touches the bots. Three paper books on the same trades measure it: the
manager's fund, the autopilot alone, and equal thirds. Start at `manager/README.md`; the evidence is in `manager/EVIDENCE.md`.

## 3. Rules
**Money and safety**
- This lab is paper only. The repo is public and stays public.
- Real-money code goes in a separate **private** repo, built in its own session. Not here.
- Keys are trade-only (no withdrawals). They never appear in chat, code or commits.
- The real bot must run this lab's exact strategy code, not a rewrite.

**Evidence**
- Test over many years before anything goes live. Don't retune to recent weeks.
- No rule changes to the bots before January 10. Changing them resets the clock.
- Numbers come from data sources, not news headlines.
- Anything that can fail silently needs an alert, and "succeeded" is not proof: check the output.

**Working style**
- Decide and explain; don't hand decisions back. Simple words, IST times, bad news first.
- No pull requests unless asked.

## 4. What is built
| Piece | Where | State |
|---|---|---|
| Trading engine, shared by backtest and live | `lab/engine.py`, `lab/strategies.py` | Working |
| Bot run + settings | `lab/main.py`, `.github/workflows/tick.yml` | Working. Scheduled hourly, but GitHub often runs it hours late; missed hours are replayed |
| Bot data (state, trades, results) | `gh-pages` branch, `data/` | Working; daily backups kept |
| Dashboard and Desk Journal | `docs/index.html`, `docs/journal.html` | Working |
| *Dec 22:* the fund: three paper books on the bots' trades | `lab/fund.py`, `docs/fund.html` | Tested; bots unchanged to the cent |
| *Dec 22:* fund manager and judge | `manager/`, `.claude/agents/` | Rehearsed twice on live data; the agents' own criticism and an independent code review are built in |
| *Dec 22:* six-year test on unbiased coin lists, and the missing data fetcher | `backtest/fund_bt.py`, `backtest/fetch_bn.py` | Reproduces the older results |
| The Desk (ended Dec 21): its market data tools live on | `desk/desk.py`, `desk/quant.py` | Used by the manager's nightly packet |
| Missed-review alert (now for the manager) | `desk/watchdog.py` | Opens a GitHub issue (GitHub emails the owner) after 27 hours without a review |
| Tests | `tests/` | 32 passed on Dec 21; 21 more for the fund and the manager on Dec 22 |
| Session roles | `CLAUDE.md`, `MENTOR.md` | Desk sessions and chat sessions get different roles |
| **Real-money Hyperliquid bot** | separate private repo | **Not started** |

**How the evening review runs:** the scheduled task "Desk evening decision" posts into a persistent session named "Desk
(signal-lab daily reviews)". Its message can only be edited from that session, but it says to follow `desk/README.md`,
which now sends it to `manager/README.md`. Change behaviour there.

**Free data that works:** Hyperliquid, Gate.io, OKX, Deribit, Coinbase, Upbit, Yahoo, DefiLlama, Coin Metrics (MVRV
only), CoinGecko, alternative.me, DefiLlama and CoinMarketCap (US fund flows; *Dec 22:* bitbo.io, used before, left funds out and had whole weeks with the wrong sign).
**Doesn't work:** Farside and SoSoValue (blocked), Binance and Bybit APIs (block US servers), CoinGlass (paid key),
Coin Metrics exchange flows (bad values).

**Before signal-lab:** the project began as a funding-rate arbitrage bot in `navin346/FundingrateArbitrage`. See
section 6 for why it was dropped.

## 5. Results

### Live paper results
| Bot | Since | Equity | Return | Trades | Winners | Worst drop | Holding BTC / gold / Nasdaq over the same time |
|---|---|---|---|---|---|---|---|
| Trend 2x | Oct 30 | $699.71 | **+39.9%** | 41 | 44% | -15.8% | -41% / -7% / -1% |
| Relative value | Oct 12 | $632.03 | **+26.4%** | 124 | 48% | -16.8% | -46% / -13% / -10% |
| Chart reader | Nov 14 | $589.88 | **+18.0%** | 31 | 52% | -8.7% | -33% / -7% / 0% |
| Trend Pro | Nov 14 | $516.99 | **+3.4%** | 17 | 47% | -18.5% | -31% / -6% / +1% |

How to read this:
- **It is one market: a crypto crash.** Bots that can short were bound to look good against holding BTC. Expect less in
  a sideways market, which is where the trend rule loses.
- **Start dates differ,** so don't rank the bots by return. Trend Pro started after much of the fall.
- **Trend 2x peaked at $831 on Dec 5** and has slipped since. That is normal for a trailing-stop system.
- **Both trend bots hold nothing now.** Their latest trade, a Nasdaq long, was stopped out on Dec 21 (-$15 and -$17).
- Relative value is short NEAR, ZEC, BCH, XLM and GRAM. Chart reader is short BTC, gold, ZEC, XRP and BNB.

### The Desk so far
- **It has made no trades.** Its book is still exactly $500.
- **Its market calls are weak:** 2 of 7 scored calls right after 72 hours, -6.5% on average. Five of them were the
  Dec 16 "down" calls, made near the lows.

### Backtests
*Dec 22: read these with care.* They used today's coin lists, and the two trend bots were only tested from 2023 or 2024. The full six years look worse:

| Bot | Said below | Over six years |
|---|---|---|
| Trend 2x, as live | worst drop -38% (since Jul 2024) | **-77%** (Nov 2020 on, same 15 markets) |
| Trend Pro, as live | +474%, -38% (Apr 2023 on) | **falls 50% and its own off switch stops it for good on May 13, 2023** |
| Gold under the trend rule | in both trend bots | **loses 8% a year** and deepens the worst fall |
| Trend rule on the day's five biggest coins, no gold | not tested | +50% a year, -62% |
| **The fund's autopilot (three bots together)** | not tested | **+280% a year, -57%** (at half size +104%, -36%), with the new relative value |

| Test | Period | Result | Worst drop |
|---|---|---|---|
| Trend Pro, as live (3% risk) | Apr 2023 - Oct 2026 | +474% | -38% |
| Trend 2x, as live | Jul 2024 - Oct 2026 | +168% | -38% |
| Trend rule at 2% on BTC, ETH, SOL, XRP, BNB | six years | +739%, every year positive | -29% |
| Trend rule at 2% on 10 coins | six years | +21% a year | **-70%** |
| Relative value, 47 coins incl. dead ones | six years | +124% a year | -37% |
| Chart reader | six years | +38% a year | -56% |

- **The market list matters more than the rule.** Same rule at 2% risk, Jul 2024 - Oct 2026: five majors +141%,
  27 smaller alts -35%, 20 memecoins -33%. Tokenized stocks (2026 only) -50%.
- **Biases that flatter these numbers:** the coin lists were largely chosen with today's knowledge, settings were
  picked after seeing results, and costs are modelled. Expect less live.
- **What to expect from the trend rule:** about 60% losing trades, 17 losses in a row has happened, and about six
  months below an old high has happened. A few trades make all the profit.

## 6. What failed
| Idea | What happened |
|---|---|
| Funding arbitrage, chasing spikes | -$714 out of sample; the spikes vanish before fees are repaid |
| Funding carry | Small and steady (+2.3% live), but needs a second exchange; the edge is in thin coins |
| Market structure bot | +63% over one year, then **-78% over six years** |
| Turbo (copies other bots at up to 5x) | Its brakes kept it from recovering; less return than relative value alone |
| Watcher (self-learning) | Learning added nothing over an equal split |
| News bot | Never traded; needs a paid AI analyst |
| Fast lane (minutes-long trades) | 189 live trades, -0.37% each after real costs; $500 became $269 |
| On-chain memecoin scout | 35 live trades, 29% winners, -6% each; $500 became $445 |
| Chasing breakouts across 888 listed coins | No breakout version reached $50k; most lost most of the money |
| Kronos price-forecasting model | Edge smaller than the trading cost |
| EMA crossovers with ADX, RSI divergence, volume vs price | Lost money tested on their own |
| Pausing after losses, "learning" which markets to trade | Worse, or noise |
| Taking profit early | Little or no gain; RSI exits hurt |
| Desk booking the bots' profits (replay) | On "exhaustion" signs, profit fell from $482 to $363. After a confirmed 6% bounce, $505, but 4% gave $414: fragile |

**Operational failures, and the lessons**
- **Dec 5-16: Desk reviews "succeeded" every day but saved nothing,** because their sessions had no repo access. Fixed
  with a persistent session and the watchdog.
- **A wrong ETF figure from news** ("+$571M week") hid a clearly negative month. Hence the data-only rule.
- **Going live after a one-year test** let the market structure bot in. Hence the many-years rule.

## 7. Decisions made
| Date | Decision | Why |
|---|---|---|
| Nov 14 | Trend Pro uses 3% risk | Naveen's choice, knowing 2% was advised for his 25-30% limit |
| Nov 15 | One trading bot from January, compared with holding spot | A clean test |
| Dec 5 | Trimmed to four bots; fast lane and scout off | They failed or added nothing |
| Dec 5 | Repo stays public | Going private would take the free dashboard offline |
| Dec 16 | The Desk doesn't touch the bots, and runs once a day | Every tested way of managing the bots' trades hurt or barely helped; a review costs about $0.64 |
| Dec 16 | The Desk is judged on January 10 by its own book | Its judgment is unproven |
| Dec 20 | No paid data, prompt auditor or AI judge for now | Results, tests and alerts matter more; the real-money code does get a code review |
| Dec 22 | Naveen asked for a manager with an AI judge: reverses Dec 16 (hands off) and Dec 20 (no judge) | The market-based moves do pay in the six-year test. What still loses is reacting to the bots' own recent results, so the manager is barred from it |
| Dec 22 | The manager steers a fund of its own, not the bots | Keeps the January 10 clock running, and measures the manager in dollars against not having one |
| Dec 22 | The Desk's evening slot goes to the manager | The Desk never traded; one evening review costs the same as before plus the judge |
| Dec 22 | The judge runs on Opus 5.6, like the manager, but as a separate agent | Fable 5.2 is stronger but needs usage credits on Naveen's plan |
| Dec 22 | Tested moves go into the autopilot, judgement goes to the manager | Code never forgets a rule, and the manager's score then shows only what he adds |

## 8. Next steps

### Before January 10
1. **Build the real-money Hyperliquid bot** (separate session, private repo). Naveen needs to open that session. It needs:
   - this lab's strategy code, sized from the real account balance;
   - a stop order placed on the exchange with every entry, and moved up as the trade gains;
   - hard limits: 5x maximum leverage, maximum position size, maximum orders a day, an off switch;
   - a check against the real account on every start, fixing any position without a stop;
   - an always-on server (about $5 a month recommended; GitHub's schedule is too unreliable);
   - a check that $100 is enough: minimum order sizes, and how margin works for gold and Nasdaq (`xyz:` markets).
2. **Test it on Hyperliquid's practice network for about a week,** have the code reviewed, then place one tiny live trade.
   To leave room for that before January 10, the build should start this month. **If it isn't ready, the date moves;
   the testing doesn't get skipped.**
3. **Leave the bots alone** and keep the Desk running (*Dec 22:* its slot now belongs to the fund manager).

### Known and not fixed (*Dec 22*; the bots are frozen until January 10)
- When Bitcoin's price download fails, relative value skips its own brake (no new longs under the 100-day average) and may open longs. Rare, but it
  should wait instead. `lab/strategies.py`, `long_regime_d`.
- GitHub often runs the bots 4 hours late (once 18). The prices are still right, because every missed hour is replayed.

### On January 10 (*Dec 22: Sarathi writes `manager/data/decision.md`, Naveen decides; step 1 and 2 below are for all four bots and the fund*)
- **Don't pick one trend bot. Take the fund's autopilot live instead.** Same bots, three sources of profit instead of one, sized by the market. The
  steps below then apply to the fund.
- **"No fall beyond the backtest's -38%" is the wrong yardstick** for the trend bots (see section 5).
- **Size is the real decision.** Half size: +104% a year, worst fall -36%. Three quarters: +194%, -48%. Full: +280%, -57%. The old 25-30% limit would
  mean between a third and half of full size. Fund it with at least $200: below that the exchange's $10 minimum order gets in the way.
- **Profit on January 10 won't tell you anything about the manager.** The tested autopilot was down after 19 days 45% of the time. Check that trades match
  the rules; judge the manager after about 60 reviews.

1. **Go-live checks,** for whatever is chosen:
   - replay the period and confirm every live trade matches the rule;
   - the result is inside the backtest's normal range for that length of time;
   - no red flags: no fall beyond the backtest's -38%, and the kill switch not tripped.
2. **Pick one,** on those checks and not on who is ahead that day.
3. **Settle the risk per trade.** Both bots fell 38% in backtest, past the 25-30% limit. Recommendation: go live at 2% or
   less, on the big markets. If that differs from the paper bot, backtest that exact setup first.
4. **Start with $100,** next to the same amount held in spot BTC. Add money only while it tracks the backtest, and only when Naveen says so.
5. **Decide on the Desk.** It stays only if its own book beat doing nothing. If it still hasn't traded, it hasn't
   beaten anything: switch it off.

### Later
- Second Sunday of March: move the Desk to 8:05 PM IST (US clocks change).

### Undecided
- Telegram alerts for the real bot: proposed (trade opened or closed, stop hit, bot silent for 15 minutes), never
  confirmed.

### Small loose ends (none affect trading)
- `README.md` still lists the retired bots in its table, and says the scout and fast lane are live.
- `desk/README.md` says the Desk gets "real authority" if it wins; the later decision is only that it stays.
- Trend Pro's two rotating slots take the *best* 90-day change even when it is negative. Now they are TRX (-19%) and
  HYPE (-29%), so "strongest rise" really means "fell least". This is how the rule works; don't change it before January 10.
- A `$0.8M` in the Desk's Dec 21 BTC note was saved as `/bin/bash.8M`: the shell replaced `$0`. Use single quotes
  around notes that contain dollar amounts.
