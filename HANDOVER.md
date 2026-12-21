# Handover: signal-lab

Written Dec 21, 2026. Live numbers are from the 9:08 PM IST bot run that day. Everything here is **paper money**; no
real order has ever been placed.

**In short:** four paper bots are running and all are in profit. On **January 10** one trend bot (Trend 2x or Trend
Pro) may go live with $100 on Hyperliquid. The real-money bot that needs is **not started**, and it is the main thing
standing between here and going live.

- Dashboard: https://navin346.github.io/signal-lab/
- Desk Journal: https://navin346.github.io/signal-lab/journal.html
- Every trade: https://navin346.github.io/signal-lab/data/trades.csv

Read next: `MENTOR.md` (how to work with Naveen), `desk/STRATEGIES.md` (bot rules), `BACKTEST.md` (full test log).

---

## 1. Goal
- Grow a small account fast: $100 to start, plus $100 a month. The dream is 1% a day, or $50k in 1-2 years.
- Limit: a 25-30% fall from the peak is acceptable. A wipe-out is not.
- Keep it free or very cheap.
- **What the evidence says:** nothing tested gets near 1% a day safely. The best backtests make tens of percent a
  year, with falls that can pass 30%. Naveen has been told this and still wants to aim high.

## 2. Strategy: the four live bots
Each started with a virtual $500. Fees, slippage and Hyperliquid funding are charged.

| Bot | Bet | Rules in one line |
|---|---|---|
| **Trend 2x** (`trend_2x`) | Big moves continue | On 4-hour closes, buy a break above the ~33-day high, short a break below the low; ADX 20+; stop 2 ATR away, trailing; 2% risk a trade; 12 coins + gold, oil, Nasdaq |
| **Trend Pro** (`trend_pro`) | Same rule, bigger markets | 3% risk; BTC, ETH, SOL, gold, Nasdaq + the 2 large caps with the best 90-day change; 5x cap; stops opening trades for good at -50% from peak |
| **Relative value** (`rel_value`) | Strong coins keep beating weak ones | Daily, top 30 coins: long the 5 strongest over 7 days, short the 5 weakest; 2x gross; new longs only while BTC is above its 100-day average |
| **Chart reader** (`confluence`) | Trend readings that agree | Four EMA readings (4H, 12H, daily); trade when 3 of 4 agree; 1% risk; up to 5 markets |

They are compared with simply holding BTC, gold and the Nasdaq-100.

**The Desk** is a separate experiment: Claude reviews the market once a day at 9:05 PM IST, writes a journal entry,
and can trade its own $500 paper book. It does not touch the bots.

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
| The Desk: tools, data panel, playbook | `desk/desk.py`, `desk/quant.py`, `desk/README.md` | Has saved a review every day, Dec 16-21 |
| Missed-review alert | `desk/watchdog.py` | Opens a GitHub issue (GitHub emails the owner) after 27 hours without a review |
| Tests | `tests/` | 32 passed on Dec 21 |
| Session roles | `CLAUDE.md`, `MENTOR.md` | Desk sessions and chat sessions get different roles |
| **Real-money Hyperliquid bot** | separate private repo | **Not started** |

**How the Desk runs:** the scheduled task "Desk evening decision" posts into a persistent session named "Desk
(signal-lab daily reviews)". Its message can only be edited from that session, but it tells the Desk to follow
`desk/README.md`, so change behaviour there.

**Free data that works:** Hyperliquid, Gate.io, OKX, Deribit, Coinbase, Upbit, Yahoo, DefiLlama, Coin Metrics (MVRV
only), CoinGecko, alternative.me, bitbo.io (ETF flows, arrives days late and gets revised).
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
3. **Leave the bots alone** and keep the Desk running.

### On January 10
1. **Go-live checks,** for Trend 2x and Trend Pro:
   - replay the period and confirm every live trade matches the rule;
   - the result is inside the backtest's normal range for that length of time;
   - no red flags: no fall beyond the backtest's -38%, and the kill switch not tripped.
2. **Pick one,** on those checks and not on who is ahead that day.
3. **Settle the risk per trade.** Both bots fell 38% in backtest, past the 25-30% limit. Recommendation: go live at 2% or
   less, on the big markets. If that differs from the paper bot, backtest that exact setup first.
4. **Start with $100,** next to the same amount held in spot BTC. Add $100 a month only while it tracks the backtest.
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
