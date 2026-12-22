# Backtest: how the four bots were chosen

**Period:** 2025-11-06 → 2026-10-12, about 11 months after indicator warm-up.
- **TRAIN** = first half (to 2026-04-25).
- **TEST** = second half.

**Engine:** the same `lab/engine.py` the live bot runs. It replays hourly candles with:
- stops checked on every candle's high and low, and a stop wins when a candle touches both stop and target;
- gaps filled at the open;
- taker fee 4.5 bps (9 bps on trade.xyz markets) plus 2 bps slippage per side;
- maker fee on targets;
- real Hyperliquid hourly funding.

Every bot starts with $500.

**Data:**
- **Directional bots:** Binance spot 1h candles for crypto. HYPE, gold, oil and the Nasdaq-100 use Hyperliquid 1h data, which only covers the last ~208 days.
- **Relative value:** Hyperliquid 4h candles for the top 30.

Reproduce with:
```
python -m backtest.run --data CACHE --bot ta_trend --grid
python -m backtest.report --data CACHE
```

## Results of the live configurations

| bot | half | return | max drawdown | Sharpe | trades | win % | profit factor |
|---|---|---|---|---|---|---|---|
| ms_struct | train | +45.6% | -16.6% | 1.99 | 29 | 20.7% | 1.94 |
| ms_struct | test | +11.7% | -18.1% | 0.83 | 55 | 25.5% | 1.34 |
| ms_struct | full | +63.5% | -20.0% | 1.48 | 84 | 23.8% | 1.52 |
| ta_trend | train | +12.0% | -16.3% | 0.77 | 56 | 39.3% | 1.43 |
| ta_trend | test | +28.0% | -19.3% | 1.30 | 122 | 32.8% | 1.40 |
| ta_trend | full | +43.3% | -21.4% | 1.05 | 178 | 34.8% | 1.41 |
| rel_value (since Oct 17) | train | +73.2% | -19.7% | 2.66 | 330 | 44.8% | 1.24 |
| rel_value (since Oct 17) | test | +67.6% | -23.4% | 2.08 | 352 | 41.8% | 1.20 |
| rel_value (since Oct 17) | full | +192.2% | -23.4% | 2.33 | 682 | 43.3% | 1.21 |
| rel_value (Oct 12-17: 3-day, no filter) | full | +77.0% | -36.5% | 1.29 | 1170 | 45.6% | 1.07 |
| BTC buy & hold | full | -17.3% | | | | | |

**Error bars.** A 95% block-bootstrap range on the full-period return shows how much luck is in these numbers:

| bot | 95% range | chance the result is really a loss |
|---|---|---|
| ms_struct | -17% to +270% | 7% |
| ta_trend | -37% to +303% | 22% |
| rel_value (Oct 12-17 version) | -45% to +560% | 16% |

So these numbers are encouraging, not proof. **news_regime cannot be backtested**: there is no archive of timestamped headlines. It is judged live only.

## What was tested, what lost, and what was picked

| variant | TRAIN | TEST |
|---|---|---|
| TA: 4H EMA 21/55 cross + ADX 20 (your original ask) | -33.7% (Sharpe -2.89) | +9.3% (0.65) |
| TA: 4H EMA 9/21 cross, no filter | -10.1% (0.09) | +19.3% (0.84) |
| Market structure: CHoCH + SFP entries with trailed runner (first design) | +119.5% (1.98) | -33.9% (-0.57) |
| Market structure: SFP entries only | +2.1% (0.43) | -58.0% (-2.70) |
| RV: BTC-beta residual reversal, 3d (first design) | -61.5% (-2.96) | -55.7% (-2.18) |
| RV: funding carry, 7d | +30.6% (1.69) | -6.7% (-0.06) |
| RV: cross-sectional momentum, 7d | +41.0% (1.62) | +60.1% (1.94) |
| Regime rules alone (ADX trend pullbacks + Bollinger range fades) | -34.2% (-1.39) | -45.4% (-1.99) |

### ta_trend
The grid tested 54 combinations: EMA 9/21, 21/55 and 50/200, or Donchian 21/55/200 breakouts; ADX filter off, 20 or 25; ATR trail 2, 3 or 4.

- 4H EMA crossovers lost in TRAIN for every setting.
- The slow Donchian breakout (200 four-hour candles, about 33 days) was the only family positive in TRAIN.
- The train-best setting was Donchian 200, ADX ≥ 20, 2 ATR trail. It held up in TEST.

So the "TA play" is a breakout system, not an EMA cross. The EMA code is still there (`mode="ema"`).

### ms_struct
This bot implements the rules from the five PDFs:
- deep swings, BOS on candle closes, the protected HL/LH, and the trend changing only when that level closes beyond;
- HTF bias with LTF entries: wait for the pullback after a BOS, then enter on the 1H CHoCH back in trend direction;
- stop beyond the pullback extreme plus an ATR buffer (Trader Dante's ATR trick);
- target the previous swing high/low, with a minimum R:R;
- 1% risk per trade, never above 5x;
- SFPs at key highs/lows, skipping doji candles.

Round 1 (108 combinations) showed SFP entries alone lose in TRAIN and TEST, so they are off. Round 2 (16 combinations) was CHoCH entries only. The train-best was:
- minimum R:R 2;
- stop 1 ATR beyond the pullback;
- no runner (the trailed runner is in the code but off);
- 1% risk;
- at most 4 open positions.

The daily-bias filter tied with no filter in TRAIN. I kept it because the PDFs say so ("HTF bias + LTF confirmation"). It was also better in TEST, but that was not the reason.

### rel_value
Each day the bot ranks the top-30 coins and goes long the 5 cheapest and short the 5 most expensive by the score, with equal dollars per side and 2x gross. The grid tested 120 combinations of residual-vs-BTC reversal, plain reversal, momentum and funding carry, over 1, 3, 7, 14 and 28-day lookbacks.

- Short-horizon reversal and residual reversal lost in both halves, including my first design.
- Momentum (3-7 days) was positive in both halves.
- **Live: momentum over 3 days**, keeping a coin while it stays in the top/bottom 8 to cut turnover.

The single train-best setting (28d residual reversal) was positive in only one of the two TRAIN quarters and lost in TEST. 3-day momentum was positive in both TRAIN quarters and in TEST. This choice was made after seeing TEST, so the TEST number for rel_value is optimistic.

#### Oct 17 change: skip extreme movers, 7-day lookback
**What happened live.** On Oct 15 the market bounced. The bot was short the coins that had crashed the most over 3 days:
- NEAR -19%, then bounced +18% in five hours;
- ENA -19.5%, then +10%;
- PUMP, WLD and HBAR, then +5 to +8%.

Its longs were the calm coins (BTC, BNB, XMR), which rose only about 2%. Equal dollars on each side, but very unequal "bounciness". The book lost about $43 in an afternoon.

This is the textbook way momentum strategies get hurt: the biggest losers snap back hardest.

**Fixes tested on the same year (TRAIN / TEST return, Sharpe):**

| variant | TRAIN | TEST |
|---|---|---|
| 3-day, as it was | +29.7% (1.26) | +36.1% (1.31) |
| 3-day + skip extreme movers (|z| > 2) | +31.4% (1.31) | +64.5% (1.88) |
| 7-day, no filter | +41.0% (1.62) | +60.1% (1.94) |
| **7-day + skip extreme movers (live)** | **+73.2% (2.66)** | **+67.6% (2.08)** |
| beta-weighted legs (smaller shorts in wild coins) | worse in TEST for every lookback | |
| inverse-volatility legs | worse in TRAIN | |

**Skip extreme movers:** don't open a new leg in a coin whose move is more than 2 standard deviations from the other 29. It improved both halves at both lookbacks, and gave positive or flat results in all four quarters.

Using real Hyperliquid prices, it would have blocked exactly the two worst Oct 15 shorts: ENA (z = -2.25) and NEAR (z = -2.14).

The move to a 7-day lookback was picked with the whole year in view, so the TEST number is optimistic. The Oct 12 version's last quarter was -11.7%, so recent conditions were already hard for it.

#### Oct 18: protections tested on top (7-day + skip-extremes)
| variant | TRAIN | TEST (max drawdown) | worst quarter | worst day |
|---|---|---|---|---|
| 7-day + skip extremes (Oct 17) | +73.2% | +67.6% (-23.4%) | -0.3% | -9.3% |
| + **volatility targeting (live from Oct 18)** | +71.0% | +56.3% (-18.6%) | 0.0% | -7.5% |
| + stop-loss on each leg at 3x its daily volatility | +64.9% | +62.0% (-23.7%) | -1.3% | -9.4% |
| + stop-loss at 2x daily volatility | +51.0% | +35.8% (-25.2%) | -4.2% | -9.3% |
| for reference: 7-day without skip-extremes | +41.0% | +60.1% (-22.2%) | -7.9% | -13.9% |

- **Per-leg stops:** they cut returns and did not reduce the worst day. A squeeze moves fast, and a stopped leg misses the reversal.
- **Volatility targeting:** when the book's last-20-day swings exceed its usual level, new legs shrink, down to one third. It never sizes up. It costs some return but lowers the drawdown and the worst day.

Live, it needs about 40 days of the bot's own history before it can act. Until then the skip-extremes rule is the main protection.

#### Oct 19: hourly circuit breaker
**Rule:** the book is checked every hour. If it has lost more than X% since the day's rebalance, it is cut (in half, or closed) until the next rebalance.

This test used hourly prices: Binance spot for 26 of the 30 coins, Hyperliquid 4h for HYPE, XMR, CC and SHIB. Compare rows only within this table.

| breaker | TRAIN (Sharpe) | TEST (Sharpe) | full-year max drawdown | worst day | times it fired |
|---|---|---|---|---|---|
| none | +50.0% (2.69) | +25.8% (1.70) | -21.9% | -7.4% | 0 |
| 3%, cut half | +37.4% (2.43) | +34.6% (2.46) | -23.9% | -4.6% | ~23 |
| 4%, cut half | +38.8% (2.38) | +42.1% (2.56) | -23.5% | -5.8% | ~10 |
| **5%, cut half (live)** | **+55.9% (3.04)** | **+38.8% (2.38)** | -21.5% | -6.4% | ~4 |
| 5%, close everything | +57.0% (3.05) | +35.0% (2.18) | -21.5% | -5.8% | ~5 |

- **5%, cut half** was the only setting better than no breaker in both halves.
- **It stops sudden one-day crashes but not slow bleeds.** The max drawdown barely changed.
- **Tighter breakers** fire more often and give up returns in the TRAIN half.

#### Oct 24: which coins? (universe scenario test, live rules, 4h data)
| universe | full year | Sharpe | max drawdown | worst day | TRAIN / TEST |
|---|---|---|---|---|---|
| top 10 (ranks 1-10), 3 per side | -23.8% | -0.34 | -45.2% | -12.0% | -39.9% / +27.6% |
| middle 10 (ranks 11-20), 3 per side | +123.0% | 1.79 | -31.1% | -10.9% | +30.6% / +70.0% |
| bottom 10 of the top 30 (ranks 21-30), 3 per side | +1.1% | 0.32 | -28.6% | -12.0% | -3.0% / +3.6% |
| **top 30 (live), 5 per side** | **+169.0%** | **2.36** | **-19.3%** | **-7.5%** | +71.0% / +56.3% |
| next 30 (ranks 31-59), 5 per side | -57.8% | -1.40 | -72.1% | -11.0% | +41.8% / -70.2% |
| top 60, 5 per side | -23.6% | -0.11 | -50.0% | -12.0% | +9.6% / -29.8% |
| top 60, 8 per side | +5.5% | 0.37 | -48.4% | -8.6% | +64.2% / -35.8% |

**Smaller coins as a source of asymmetry (ranks 21-30 or 31-59):**
- Every rule tried flipped between the two halves: momentum and reversal, 3-day and 7-day.
- Drawdowns reached 65-74%. Their big moves are pumps and dumps that reverse unpredictably.

**Top 10:** the majors move too much alike for "strong vs weak" to pay.

**Top 30** has enough breadth that only the true extremes get traded, and it is the only universe that stayed solid in both halves. It stays.

### news_regime
The regime rules alone lost in both halves (table above). So the bot never trades on them:
- every entry needs the AI news analyst's view to agree;
- the ADX regime only decides the stop, target and holding time.

Whether the news adds an edge is exactly what the live paper run will show.

### watcher (self-learning)
The watcher copies the other bots into its own $500 account, a 25% share each. It learns which bot does well in which conditions:
- trend or range;
- with or against the daily structure;
- volatility;
- news;
- funding;
- time of day.

It sizes each copy up or down from there. This backtest uses the three backtestable bots together. Results:

| watcher variant | TRAIN | TEST | full year | max drawdown |
|---|---|---|---|---|
| plain equal split (no learning) | +14.2% (Sharpe 1.53) | +20.4% (1.91) | **+37.6%** | -9.5% |
| bold learning (0x–2x, trusts 5-trade patterns) | +9.1% (1.14) | +20.5% (1.57) | +31.6% | -11.3% |
| **live setting: cautious learning** (0.5x–1.5x, trusts 30-trade patterns) | +12.0% (1.38) | +20.8% (1.75) | +35.4% | -10.3% |

These numbers are with the Oct 12 relative-value settings. With the Oct 17 settings:
- equal split: +68.3% (max drawdown -7.7%);
- cautious learning: +73.4% (max drawdown -9.8%).

Learning was slightly ahead in TEST and behind in TRAIN: still no clear evidence it adds anything.

**Learning did not beat a simple equal split this year.** The patterns it found were mostly noise, e.g. "the TA bot works best during Asian hours".

What did help is combining the bots: an equal split had about half the drawdown of any single bot (-9.5% vs -20% to -36%).

The live watcher therefore stays close to the equal split, and only tilts when a pattern has 30+ trades behind it. It records the conditions from day one, so in a few months there will be enough live data to judge whether learning adds anything. Reproduce with `python -m backtest.watcher_bt --data CACHE`.

### turbo (Oct 22): can leverage get to 1% a day?
**First principles.** For an edge with average daily return m and daily variance v, long-run growth is fastest at leverage ≈ m / v (the Kelly fraction). Above that, growth falls and ruin risk rises.

The three backtestable bots side by side had:
- Sharpe about 2.6;
- daily mean +0.22% and daily volatility 1.63%;
- Kelly leverage about 8x.

**Engine backtest** (real fees, funding, every trade, a liquidation check on hourly closes). Turbo copies the three bots, each at a third, times the leverage:

| leverage | $500 became (339 days) | per day | max drawdown | liquidations |
|---|---|---|---|---|
| 1x | $966 | +0.19% | -8.6% | 0 |
| 2x | $1,714 | +0.36% | -16.6% | 0 |
| **3x + brake (live from Oct 22)** | **$2,843** | **+0.51%** | **-23.9%** | 0 |
| 4x (half Kelly) | $4,416 | +0.65% | -30.7% | 0 |
| 6x | $6,182 | +0.74% | -41.9% | 0 |
| 8x + brake (live Oct 22 for a few hours) | $10,814 | +0.91% | -49.2% | 0 |
| 8x, no brake | $17,048 | +1.05% | -53.8% | 0 |

The brake halves new copies while the account is 30%+ below its peak.

**The catch: everything depends on the edge being real.** Backtest edges usually shrink live. In a Monte Carlo where the true edge is half the backtest's:
- **at 8x:** the median year turned $500 into $649, there was a 14% chance of losing 90%+, and every path saw a 50%+ drawdown;
- **at 4x:** the median year turned $500 into about $1,090.

Live leverage is 3x, the owner's choice: about a third of the backtest Kelly. That leaves room for the real edge to come in smaller.

What 3x looked like day by day over 339 days:
- 95 days of +2% or more;
- 69 days of +0.5% to +2%;
- 50 roughly flat days;
- 125 losing days, 67 of them -2% or worse.

The best day was +22%, the worst -9%. Growth comes from good days outnumbering and outsizing bad ones, not from steady gains every day.

#### Oct 23: keeping drawdowns under 15%
Turbo at 3x, with each way of limiting the worst drawdown:

| setting | $500 became | per day | max drawdown | worst day |
|---|---|---|---|---|
| 3x, no control | $2,843 | +0.51% | -23.9% | -9.0% |
| plain 1.8x leverage | $1,537 | +0.33% | -15.0% | -5.4% |
| plain 1.5x leverage | $1,299 | +0.28% | -12.7% | -4.6% |
| 3x, drawdown-scaled from the first loss (15% budget) | $1,131 | +0.24% | -12.0% | -5.6% |
| 3x + volatility target 2%/day | $2,389 | +0.46% | -15.7% | -6.2% |
| **3x + volatility target 1.5%/day + backstop (live)** | **$1,907** | **+0.40%** | **-13.9%** | **-6.1%** |

Notes:
- **Drawdown-scaling from the first loss** keeps drawdowns low but sells near every bottom and misses the rebound. It does worse than simply using less leverage.
- **Volatility targeting** shrinks all positions, open ones included, when the account's last-20-day daily swings exceed the target. It beat plain lower leverage on both return and drawdown, and stayed under 15% in both halves (TRAIN -13.9%, TEST -12.5%).
- **The backstop** does nothing until the account is 12% below its peak, then shrinks size toward 20% by a 25% drawdown. It never fired in the backtest. It is insurance for the case where the edge stops working, which fixed leverage cannot handle.

So the live paper turbo is a test of whether the edge survives. With real money, start at 4x or less, and move up only after months of live results.

### Oct 24: can we raise return AND cut drawdown? (tested, nothing beat the live setup)
Baseline: Turbo at 3x with volatility control, $500 → $1,907 over the full year, worst drawdown -13.9%, Sharpe 3.35 (engine).

**1. Timing ("sit a bot out after a bad stretch").** Rule: trade a bot only if its last N days were positive, N from 5 to 60.
- Every version made less money, and most had deeper drawdowns.
- For example, the 20-day gate: -17.7% drawdown vs -15.3%, $1,490 vs $1,754, on a daily-return version of the same test.
- Inverse-volatility weights (give calmer bots more money) also did not help.
- Losing stretches are not predictable from a bot's recent results.

**2. More coins for the trend bot** (all top 30 instead of 15 markets): +25% vs +43%.

**3. New, unrelated edges.** The bots are already nearly independent: daily correlations -0.02 to 0.22. Two candidates were built and tested:
- **Snap-back:** 1-hour mean reversion on the 10 most liquid coins, outside strong trends. +21% at 1.5% risk, Sharpe 1.1, 56 trades, correlation with the bots about 0.
- **Crowd fade:** bet against funding-rate extremes. About 0% over the full year, but correlation about -0.5 (a hedge).

Added to Turbo, they gave $1,746 / $1,813 / $1,615 (snap-back, crowd fade, both), with drawdowns -12.9% / -12.8% / -14.1%. No real improvement, so neither went live. The code stays in `lab/strategies.py` (`SnapBack`, `CrowdFade`) for later.

*Correction:* a first blend test showed +0.60%/day with both added. It was wrong: one coin's data ended early, which cut that test to Nov-Jun. Always check the window.

**What a 1%-a-day target with a drawdown under 15% needs.** Roughly a Sharpe of 6-8; Turbo is about 3.3. The way there is more independent edges, each passing the full-year engine test. Today's two candidates did not.

### Oct 24: funding carry as a second source of profit (passes)
**Strategy:** cross-venue carry, Hyperliquid x Aster, the 60 most liquid shared symbols. Hold the 5 pairs with the largest
7-day-average funding gap, short where funding is higher and long where it is lower. Rebalance every 3 days, enter at a
20% APR gap, keep a pair while the gap is above 10%, 3x margin, 0.26% round trip.

The settings are the earlier study's defaults, not tuned on this window. Data: hourly funding on both venues; Aster hourly
prices; Hyperliquid prices from March onward, filled from 4h candles before that.

| carry setting | yearly, on margin | max drawdown | worst day | Sharpe | halves |
|---|---|---|---|---|---|
| default | +14.9% | -2.3% | -1.5% | 1.52 | +7.7% / +5.4% |
| default at 0.18% cost | +18.0% | -2.3% | -1.5% | 1.82 | +9.1% / +6.7% |
| 14-day window, 30% min | +10.7% | -1.9% | -1.5% | 1.61 | +6.6% / +2.9% |
| 8 pairs, 15% min | +11.0% | -1.7% | -1.4% | 1.53 | +6.2% / +3.6% |
| 3 pairs, 40% min | +9.1% | -2.4% | -1.1% | 1.43 | +3.8% / +4.3% |

Correlation with Turbo's daily returns: 0.08 (0.06 / 0.09 by half).

**Blended with Turbo, 335 overlapping days:**

| setup | $500 became | per day | max drawdown | worst day | Sharpe |
|---|---|---|---|---|---|
| Turbo alone | $1,992 | +0.41% | -13.9% | -6.1% | 3.48 |
| 80% Turbo / 20% carry | $1,575 | +0.34% | -10.7% | -4.8% | 3.54 |
| Turbo + carry on 50% of equity | $2,122 | +0.43% | -12.7% | -5.8% | 3.59 |
| Turbo + carry on 100% of equity | $2,255 | +0.45% | -12.0% | -5.6% | 3.66 |
| same, Turbo sized 1.1x | $2,561 | +0.49% | -13.3% | -6.2% | 3.65 |

"Turbo + carry" means the same money backs both. This works because Turbo uses only about 15-20% of equity as margin.

Caveats:
- Carry needs funds on a second exchange (Aster).
- Its profit is concentrated in thinner coins, and the universe was picked by today's volume.
- Fills are at hourly closes.
- At 3x, a ~30% move against one leg would liquidate it; a paired stop is needed.

### Oct 24: carry in the engine, and Turbo turned up (live from Oct 24)
The blend above added daily returns. This re-runs carry as a real bot in `lab/engine.py`: both legs as positions, fees,
slippage, funding paid hour by hour on Hyperliquid and at each settlement on Aster. Turbo then copies it.
Reproduce with `python -m backtest.carry_bt --carry PATH/backtest365 --data CACHE [--turbo]`.

**Carry alone, its paired stop** (close both legs if either moves X against itself, or the two prices drift Y apart):

| stop X / drift Y | return | max drawdown | note |
|---|---|---|---|
| 15% / 3% (first try) | +13.7% | -9.9% | normal noise between hourly closes kept firing the drift guard (528 trades) |
| 25% / none | negative year (-7.9% drawdown) | | one broken pair dragged the year down |
| **25% / 15% (live)** | **+20.4%** | **-4.5%** | halves +16.8% / +3.0% |

**Inside Turbo.** Turbo copies carry at a fixed 50% of its money: no leverage, and never trimmed by its risk controls, since
the two legs hedge each other. Turbo's own copies of the directional bots then get more room:

| setup | $500 became | per day | max drawdown | worst day | TRAIN | TEST |
|---|---|---|---|---|---|---|
| Turbo before (3x, volatility target 1.5%/day), no carry | $1,907 | +0.40% | -13.9% | -6.1% | +77% / -13.9% | +115% / -12.5% |
| **A: 5x, volatility target 1.25%/day + carry (live)** | **$2,343** | **+0.46%** | **-14.3%** | **-8.3%** | +96% / -14.3% | +137% / -13.9% |
| B: 4x, volatility target 1.25%/day + carry (live Oct 24, first hours) | $2,217 | +0.44% | -12.8% | -7.8% | +94% / -12.4% | +127% / -12.8% |
| C: 4x, volatility target 1.0%/day + carry | $1,992 | +0.41% | -11.7% | -7.8% | +85% / -11.3% | +114% / -11.7% |

All four keep the drawdown backstop (full size until 12% below the peak, shrinking to 20% size by 25%). None was liquidated.
Inside Turbo's window the carry bot made +20.1% with a -4.5% drawdown.

B was picked first. Against the old Turbo it makes 16% more money with a drawdown about 8% smaller (-12.8% vs -13.9%). It
improves in both halves, so it is not one lucky stretch. The cost is a harsher worst single day (-7.8% vs -6.1%): more
leverage on the directional copies means a sharp one-day move hits harder before the daily volatility control reacts.
C is the safer choice if that matters more than return; A gives more return for slightly more drawdown. Switching is
one line in `lab/main.py` (`TURBO_LEV`, `TURBO_RISK`).

**Same day: switched to A (5x).** The owner chose more return over the smaller drawdown. Against the old Turbo: 23% more
money ($2,343 vs $1,907) for a drawdown 0.4 points deeper (-14.3% vs -13.9%), still under the 15% limit, and a worst
day of -8.3% (vs -6.1%).

**Oct 28: funding timing fix.** Every carry entry is at 00:00 UTC, which is also an Aster settlement. The engine charged
the settlement at the instant a pair opened (a real account opening just after it would not pay it) and skipped the
one at the instant it closed (a real account still holding would get it). Payments now go to the candle that closes at
the payment time (`carry.charge_map`). All numbers in this section are re-run with the fix; they moved by under 1%
(option A was $2,348). Live, one ANIME settlement on Oct 25 was booked under the old rule (about -$1.60 for carry,
-$0.80 for Turbo); past bookings were left as they are.

Live, the carry bot also runs on its own $500 account, so its record can be checked separately.

### Oct 28: lower timeframes and order flow (one candidate, nothing adopted yet)
**Data:** Binance USDT-M futures 5m candles (with taker-buy volume) and 5m open interest / long-short ratios from
data.binance.vision, Oct 2025 - Oct 2026, the 12 crypto coins the directional bots trade. Train = before 2026-04-21.

**1. Costs at each timeframe.** Median candle move vs the 13 bps round trip (taker fee + slippage, both sides):

| candle | median move | cost as % of a typical move | with maker orders (3 bps) |
|---|---|---|---|
| 5m | 9 bps | 139% | 32% |
| 15m | 17 bps | 79% | 18% |
| 30m | 23 bps | 56% | 13% |
| 1h | 33 bps | 40% | 9% |
| 4h | 65 bps | 20% | 5% |
| 1d | 177 bps | 7% | 2% |

Below 1h, market orders cost about as much as a normal candle moves. Trading there needs maker (limit) orders and an
always-on machine, not the hourly GitHub run.

**2. Lower-timeframe entries for the existing bots.** Their backtest trades replayed on the 5m candles (same exits):

| entry | ms_struct train / test | ta_trend train / test |
|---|---|---|
| at the signal (baseline) | +32.7% / +8.5% | +15.4% / +41.4% |
| wait for a 15m close beyond the last four 15m bars | +31.1% / +1.2% | +11.8% / +34.4% |
| same, stop tucked behind those 15m bars | +7.0% / -8.4% | -17.7% / +40.4% |
| limit order 30% back toward the stop, 4h | +17.9% / +3.9% | +20.0% / +59.1% |

Confirmation on 15m enters later and higher, and tight 15m stops get hit by noise. The pullback limit order helped
ta_trend, so it was run in the engine: alone, ta_trend went from +43% to +77% a year (Sharpe 1.05 -> 1.39), and the
whole 20-40% / 4-8h neighbourhood helped. But inside Turbo (5x + carry), even with Turbo mirroring the limit orders,
the year fell from $2,343 to $2,179 and the drawdown deepened to -15.5%. Not adopted.

**3. Order-flow signals** (15m bars; thresholds fitted on train, signed move after the signal, before costs):
most of 15 ideas flipped sign between halves (aggressive buying/selling, absorption, crowd long/short ratio,
long-liquidation bounces, momentum). One held in both halves: a **short-covering fade**. A sharp 1h rise while open
interest falls means shorts are being forced out rather than new buyers arriving, and the move tends to give back.
On the hourly clock, one trade per event, sell at the next open, hold 4h, net of 13 bps:

| rule | train | test |
|---|---|---|
| 1h rise in top 10%, OI change in bottom 10% | 54 trades, +45 bps avg, 57% win | 48 trades, +57 bps, 60% win |
| top 20% / bottom 20% (wider) | 278 trades, +25 bps, 52% win | 241 trades, +27 bps, 54% win |

10 of 11 coins positive (strict version). The mirror image (buy after a long liquidation) loses. Live, open-interest
history is free from OKX (5m, no key; Binance and Bybit block US servers). Next step: an engine bot, alone and inside
Turbo, before any live use.

### Oct 30: six years (Nov 2020 - Oct 2026), top-5 crypto + gold, and "which asset when"
**Data:** Binance futures 1h (BTC, ETH, BNB, XRP, SOL), PAXG 1h for gold, Binance funding as a stand-in for
Hyperliquid's; Yahoo daily Nasdaq-100 and gold futures. Covers the 2021 boom, Luna, FTX, the 2022 bear and 2024-25.

**The bots, live settings:**

| bot | 6 years | max drawdown | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| ms_struct | -77.9% | -79.3% | -16.7% | +26.6% | -11.6% | -39.9% | -40.6% | -26.7% |
| ta_trend | +191.3% | -24.0% | +24.8% | +4.9% | +22.1% | +7.4% | +12.6% | +56.3% |
| Turbo (5x, copies both) | -5.7% | -40.4% | +22.8% | +7.7% | +0.6% | -13.4% | -11.7% | +6.6% |
| Turbo copying ta_trend only | +131% | -24.7% | +37% | -3% | +14% | +2% | +15% | +35% |
| BTC buy & hold | +482.5% | | +59.6% | -64.2% | +155.9% | +121.1% | -6.4% | -8.6% |

ms_struct lost on every coin (BTC, ETH, BNB, XRP, SOL); its one-year result came from the coins in that year's list.
ta_trend won on every coin and lost slightly on gold. Inside the live Turbo (last year, with relative value and
carry), removing ms_struct cuts the backtest from $2,343 to $1,484: that year flattered it.

**Which asset when** (daily, no leverage, 0.1% per switch; first half 2020-22, second 2023-26):
- Gold is not the opposite of BTC: daily correlation +0.04 / +0.13. After BTC and the Nasdaq both fell for 20 days,
  gold's next 20 days were -0.1% (2020-22) and +3.0% (2023-26, baseline +1.8%). It does not rise when crypto falls;
  it just does not fall with it.
- After both fell, crypto kept falling in 2020-22 and bounced in 2023-26: no reliable pattern.

| rule | 2020-22 | 2023-26 | all | max drawdown |
|---|---|---|---|---|
| buy & hold BTC | +9.5%/yr | +50.6%/yr | +34.2%/yr | -76.6% |
| **BTC while above its 100-day average, else gold while above its own, else cash** | **+61.3%/yr** | **+60.7%/yr** | **+60.9%/yr** | **-44.2%** |
| each of the 7 held only while above its 100-day average (1/7 each) | +114.3%/yr | +32.7%/yr | +57.9%/yr | -34.0% |
| BTC when BTC and Nasdaq above their 100-day averages, else gold | +64.2%/yr | +43.5%/yr | +50.7%/yr | -41.1% |
| hold the top-1 asset by 60-day momentum, weekly | +38.6%/yr | +87.6%/yr | +68.1%/yr | -80.0% |

**Live from Oct 30:** Turbo stops copying ms_struct (ms_struct keeps running alone); "trend_2x" runs the ta_trend
rules at 2% risk (six years: +37% a year, every year positive, -43% worst drop); "rotation" runs the BTC / gold /
cash rule. In the engine, with fees and perp funding, rotation made +44% / +46% a year by half (+45% overall, -47%
worst drop), below the +61% of the cost-light daily study above.

Picked from 16 rules, so some selection luck; the 100-day versions were the ones that held in both halves (50 and
200 days were each weaker in one half).

### Nov 1: Kronos (open-source candlestick forecasting model) - not useful at our costs
Kronos-small, every day at 00:00 UTC, next 24 hourly closes for BTC, ETH, SOL, XRP, BNB from the 400 hours before,
Nov 2025 - Oct 2026 (after the model's Aug 2025 release, so it never saw these prices). 1,805 forecasts:

| horizon | direction right | rank correlation | trade every forecast, after 13 bps | only the 30% most confident |
|---|---|---|---|---|
| 4h | 53.6% (53.3 / 53.8 by half) | +0.07 | -10.4 bps | -3.7 bps |
| 24h | 49.3% | -0.01 | -23.4 bps | -33.2 bps |

A faint, consistent edge at 4 hours that is smaller than the trading cost; nothing at 24 hours. Not adopted.

Same day, 10,000 one-year paths rebuilt from 10-day blocks of the six-year daily returns:

| bot | bad year (1 in 20) | median year | great year (1 in 20) | losing year | typical worst drop | 1 in 10 years worse than |
|---|---|---|---|---|---|---|
| trend_2x | -26% | +32% | +186% | 23% | -25% | -37% |
| rotation | -31% | +41% | +202% | 21% | -29% | -45% |

### Nov 3: relative value and today's Turbo over six years (Nov 2020 - Sep 2026)
Binance futures 1h + funding for 47 coins: today's top 30 plus the big coins of 2021-22, dead ones included
(LUNA, FTT, MATIC, EOS, ...). Live settings.

| | total | per year | max drawdown | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 (to Sep) |
|---|---|---|---|---|---|---|---|---|---|
| rel_value, today's top 30 only | +8,741% | +113% | -46% | +227% | +6% | -2% | +215% | +140% | +113% |
| **rel_value, 47 coins incl. dead ones** | **+7,090%** | **+106%** | **-56%** | +615% | +37% | -5% | +184% | +36% | +43% |
| Turbo as configured now (RV + TA trend, 5x) | +1,437% | +59% | -34% | +301% | +22% | -3% | +63% | +16% | +36% |

Relative value holds up over six years and is the strongest bot tested; including dead coins barely changes it.
Not included: news (untestable) and carry (one year of data only).

### Nov 3: cutting relative value's long-side losses (adopted: BTC 100-day filter on new longs)
Same 47 coins, six years. Over the whole period the long side made the money (+$44k of trade P&L) and the short side
lost (-$8.6k), so shrinking longs hurts. Only a market filter improved both halves:

| variant | 2020-22 | 2023-26 | all | max drawdown |
|---|---|---|---|---|
| live before | +235%/yr | +56%/yr | +106%/yr | -56% |
| longs half size | +108% | +29% | +53% | -45% |
| per-leg stop at 3x daily vol | +160% | +43% | +78% | -64% |
| longs only if yesterday was up | +334% | +49% | +120% | -56% |
| legs sized by volatility | +285% | +44% | +106% | -50% |
| new longs only while BTC > 50-day average | +270% | +81% | +135% | -52% |
| **new longs only while BTC > 100-day average (live from Nov 3)** | **+283%** | **+65%** | **+124%** | **-37%** |

Turbo as configured (RV + TA trend, 5x) with the filter: +67%/yr, max drawdown -25% (before: +59%, -34%). BTC stayed
above its 100-day average throughout Oct 12 - Nov 3, so the filter would not have changed the live losses so far.

### Nov 14: the squeeze fade is a one-minute trade (fast lane started, paper)
Re-test of the Oct 28 candidate on 85 Binance perps, Nov 2024 - Nov 2026 (hourly candles, hourly open interest, funding;
5m and 1m candles for execution). Rule: at an hourly close, the hour's rise is in the top 20% of hours (in units of the
coin's 72h volatility) and the open-interest change is in the bottom 20%. Short. Thresholds fitted on year 1
(z > 0.70, open interest < -0.905%). Costs 13 bps on majors, 20 bps elsewhere, plus funding.

**The Oct 28 version does not hold.** Held 4 hours it lost in the fresh year (Nov 2024 - Nov 2025: -2 bps a trade at
80/20, -94 bps at 90/10), and its apparent profit came from selling at the exact hourly close:

| sell N minutes after the hour, buy back at the next hour | year 1 (990 signals, 30 coins) | year 2 (702) |
|---|---|---|
| 0 (the close itself, not achievable) | +24.9 bps | +26.9 bps |
| 1 | +15.6 | +17.7 |
| 2 | +6.9 | +10.9 |
| 3 | -0.5 | +3.7 |
| 5 | -10.3 | -8.7 |

The price falls about 35 bps in the five minutes after such an hour, steadily (about 7-9 bps a minute), in both years.
Sold one minute after the hour, any buy-back between 5 and 60 minutes later was positive in both years (t-stats
2.3-4.0); 60 minutes was best. About 5-8 signals a day across 85 coins. The mirror trade (buy) loses 37-67 bps.

What this is: a real but thin and fast effect. It earns ~35 bps before costs against an assumed 20 bps of costs, so the
answer depends on the real spread in those minutes, which candles cannot show. `lab/fast.py` tests exactly that: an
always-on paper bot on Hyperliquid (chained GitHub Actions runs, state on the `fast-data` branch) that sells at the
impact bid within seconds of the hour, buys back at the impact ask an hour later, pays 4.5 bps a side and funding, and
logs for every signal what selling 1, 2 and 5 minutes later, or buying back after 5, 15 and 30 minutes, would have made.
Hyperliquid's own open interest replaces Binance's in the signal. Verdict after ~200 signals (roughly a month).

### Nov 14: the chart reader (confluence of chart readings; live on paper)
Owner's brief: read the higher and lower timeframes, combine several readings (structure, EMAs and crossovers on
several timeframes, volume vs price, RSI divergence), trade hard when they agree, wait otherwise.
Binance futures 1h with volume, 10 coins (BTC ETH SOL XRP BNB DOGE ADA AVAX LINK LTC), Nov 2020 - Nov 2026, halves
split at Nov 2023. Eight readings vote +1 / -1 / 0 at each 4H close; 2.5 ATR stop, 3 ATR trail, exit when the score
turns against the trade.

**1. Fixed position size (2.5x equity = 50% margin at 5x) wipes the account out** in every variant (need 4-7 of 8;
1, 2 or 3 trades): about 35% winners, and a 2.5 ATR stop at that size costs 5-19% of the account each time.

**2. Each reading alone** (1% of equity risked per trade, up to 5 trades):

| reading | 2020-23 | 2023-26 | all | max drawdown | winners | avg win / avg loss |
|---|---|---|---|---|---|---|
| price vs 100/200 EMA (4H) | +75%/yr | +35%/yr | +54%/yr | -43% | 36% | 2.1 |
| 9/21 EMA with slope (4H) | +69% | +27% | +46% | -53% | 32% | 2.3 |
| 9/21 EMA (12H) | +44% | +30% | +37% | -44% | 37% | 1.9 |
| 20/50 EMA (daily) | +19% | +25% | +22% | -67% | 37% | 1.8 |
| 4H swings (lower lows / higher highs) | +21% | -29% | -8% | -80% | 40% | 1.5 |
| 9/21 EMA (1H) | +7% | -19% | -7% | -75% | 31% | 2.2 |
| volume vs price (follow strong-volume moves, fade thin ones) | -31% | -16% | -24% | -90% | 43% | 1.3 |
| RSI divergence | -19% | -1% | -11% | -75% | 37% | 1.6 |

**3. Combined.** All eight voting (need 3-5): +37-39%/yr, -44% drawdown: no better than the best reading alone.
The four that worked in both halves, 1% risk, up to 5 trades:

| rule | 2020-23 | 2023-26 | all | max drawdown | by year 2021-26 |
|---|---|---|---|---|---|
| 2 of 4 agree | +68% | +21% | +43% | -48% | +155 +32 +56 +15 +57 -20 |
| **3 of 4 agree (live)** | **+49%** | **+27%** | **+38%** | **-56%** | **+209 +8 +17 +13 +25 +10** |
| 4 of 4 agree | +43% | +24% | +33% | -54% | +199 -2 +1 +42 +5 +14 |
| 3 of 4, 2% risk | +88% | +33% | +58% | -82% | +645 +4 +14 +2 +37 +1 |
| 3 of 4, 3% risk | +105% | +19% | +56% | -94% | |

More risk per trade did not add money beyond 2% and nearly emptied the account on the way. $100 plus $100 a month
over the six years ($7,400 paid in) ended at about $14,300 with the live rule. The four readings were chosen after
seeing all six years, so expect less live. ETF flows: no free history to test; not included.

### Nov 14: "moonshot" tests on every listed perp, and the on-chain scout (paper)
Owner's goal: $100 (plus $100 a month) to $50k in one to two years, any means: memecoins, narratives, on-chain.

**Listed coins (baseline).** All 888 Binance USDT perps that ever traded (19 delisted), 1h candles and funding, Jan 2023 -
Oct 2026. Daily: enter coins closing at a 30-day high (or low) on 2x their usual volume, most extreme surge first, up
to 3 positions, sized to lose X% of the account at a 2 ATR stop, 3 ATR trail, 0.15% a side, funding paid. $100 at the
start and every 30 days; one run per starting month (32 twelve-month runs, 20 twenty-four-month runs; they overlap).

| rule | 12 months ($1,200 in): median end | 24 months ($2,400 in): median end | reached $50k |
|---|---|---|---|
| buy breakouts, 10% risk | $501 | $459 | never |
| buy breakouts, 20% risk | $140 | $146 | never |
| buy breakouts, 20% risk, pyramiding | $6 | $6 | never |
| buy breakouts and short breakdowns, 20% risk | $170 | $143 | never |
| short the pumps, 10% risk | $827 | $1,649 | never |
| buy the panics (30-day low on a surge), 10% risk | $730 | $1,073 | never |
| short pumps and buy panics together, 10% risk | $1,284 | $7,401 | 2 of 20 runs (not robust: each half alone loses) |

Breakout buys won 22% of the time. Chasing or fading volume breakouts on coins that are already listed does not do it.

**On-chain (`lab/scout.py`).** No honest backtest is possible: dead and scam pools vanish from free data. The scout
collects the evidence forward instead. Every 15 minutes (inside the always-on `fast` workflow) it reads trending and
top-volume pools on Solana, Robinhood Chain, Base and BSC from GeckoTerminal, keeps pools with $150k+ liquidity, $500k+
daily volume, volume under 40x liquidity (wash-trading filter), 24h+ age, 300+ buyers and 150+ sellers in a day, $1M-$1B
valuation, and (a) logs each one and its price 1, 6, 24, 72 and 168 hours later, (b) paper-buys those up 20-300% on the
day and still rising: 5% of the account each, 30% stop, 35% trail after +50%, 7 days, 1% a side.

### Nov 15: Trend 2x reviewed; Trend Pro (live on paper)
Binance futures 1h, every USDT perp (888, dead ones included), fees, slippage, funding. Rule = live `ta_trend`
(4H Donchian 200, ADX 20, 2 ATR trail).

**Trend 2x as live (12 crypto + gold, oil, Nasdaq proxies), Jul 2024 - Oct 2026, 2% risk:** $500 -> $1,340 (+168%), max
drawdown -38%, Sharpe 0.94; 453 positions, 38% winners, average win 2.0x average loss; the 10 best trades made more
than the whole profit; longest losing streak 17; 194 days under water; longs +$769, shorts +$55.

**By market group, same rule, same period:** majors (BTC ETH SOL XRP BNB) +141% / -29%; 27 smaller alts -35% / -77%;
20 memecoins -33% / -55%; 18 tokenized stocks (2026 only) -50% / -61%; 5 commodities (2026 only) -2% / -23%.
Six years (Nov 2020 - Oct 2026), the five majors at 2%: +739%, -29%, every year positive (+54 +30 +66 +15 +22 +84).

**"When to stop" and "learning" (tested on three universes and on six years):**

| idea | result |
|---|---|
| pause while the rule's own equity is below its 30/60-day average | worse everywhere (six years: +33% vs +739%) |
| no new trades when BTC is choppy (30-day efficiency ratio) or near its 100-day average | worse |
| trade only markets (or asset classes) where the rule made money over the last 180/365 days | worse in every test |
| trade only the N most-traded markets (N = 3..20) | worse than a fixed list of majors |
| at most 3-4 crypto trades in one direction | lower drawdown, lower return: neutral |
| pause after 5-6 losers in a row | slightly better on majors, much worse on another list (+176% vs +355%): noise, dropped |

**Market list at 3% risk, Apr 2023 - Oct 2026** (gold = PAXG from Mar 2025, Nasdaq = QQQ from Apr 2026):

| list | Apr23-Jun24 | Jul24-Oct26 | all | max drawdown |
|---|---|---|---|---|
| BTC ETH SOL XRP BNB + gold | +126% | +308% | +824% | -36% |
| BTC ETH SOL HYPE ZEC + gold + Nasdaq (owner's list) | +74% | +161% | +355% | -30% (ZEC -$149, HYPE -$178) |
| BTC ETH SOL + gold + Nasdaq | +63% | +195% | +380% | -29% |
| core + the 2 large caps with the biggest 90-day move, up or down | +58% | +127% | +258% | -46% |
| **core + the 2 large caps with the strongest 90-day rise (live)** | **+59%** | **+261%** | **+474%** | **-38%** |
| core + 4 such | +76% | +229% | +478% | -42% |

"Large cap" in the backtest = the 15 most-traded crypto perps over the last 30 days; live it is the 15 biggest by
market cap. The XRP/BNB list is today's top five, so it carries hindsight; the rotating rule does not.

**Live (`trend_pro`):** core BTC, ETH, SOL, gold, Nasdaq + two rotating large caps, 3% risk a trade, positions capped at
5x each and 5x in total, no pause rule; stops opening trades for good if equity falls 50% below its peak.

### Dec 16: can the trend rule book profits nearer the top?
Six years (Nov 2020 - Nov 2026), 10 coins (BTC ETH SOL XRP BNB DOGE ADA AVAX LINK LTC), the live trend rule at 2% risk.

| variant | 2020-23 | 2023-26 | six years | max drawdown |
|---|---|---|---|---|
| live rule (2 ATR trail) | +16%/yr | +27%/yr | +21%/yr | -70% |
| trail 1 ATR once +3 ATR in profit | +17% | +22% | +19% | -64% |
| trail 1 ATR once +5 ATR | +19% | +26% | +22% | -69% |
| book 50% at +2R | +18% | +20% | +19% | -60% |
| book 50% at +4R | +23% | +26% | +24% | -65% |
| exit on 4H RSI > 80 / < 20 | +19% | +8% | +14% | -60% |

Mechanical profit-taking adds little: only booking half at +4R helped a bit, and not in the second half. Exhaustion
exits hurt. (The 10-coin list also shows again that the smaller coins drag the rule down: -70% drawdown here vs -29%
on the five majors.) Not adopted; profit-booking is left to the Desk's judgment, scored in shadow.

### Dec 16: would the Desk's playbook have helped the bots? (replay, Oct 12 - Dec 16)
`backtest/desk_replay.py`: at each Desk review time (7:05 AM and 9:05 PM IST) since the lab started, the playbook's
setups were computed from data known then (Gate.io BTC price, open interest, liquidations, funding; BTC daily ATR
and 20-day average). When a setup fired against a bot position, half of it was booked at that hour's price; the
rest kept its real outcome. Trend 2x, relative value and the chart reader, every real position.

| booking rule | profit of the three bots |
|---|---|
| none (actual) | +$482 |
| exhaustion signals (capitulation, squeeze fuel / euphoria, short squeeze) | +$363 |
| the same + BTC 3+ ATR below its 20-day average | +$308 |
| after a confirmed 4% counter-move off the 72-hour extreme | +$414 |
| after a confirmed 6% counter-move | +$505 |
| after a confirmed 8% counter-move | +$498 |

Signals fired at 20 of 130 reviews, mostly mid-crash (Nov 13-21, Dec 3-6) while the trend still had far to run.
Booking on exhaustion signs costs money; booking on a confirmed counter-move is roughly neutral to slightly
positive and sensitive to the threshold. The playbook was changed accordingly. One window, one regime (a crash):
judgement calls (news, macro) are not in this replay.

### Dec 22: managing the bots as one fund, on unbiased coin lists
Everything above picks its coins with today's knowledge. Here every day only offers the coins that were really the biggest that day (Coin Metrics
market caps, dead coins included), Nov 2020 - Dec 2026, in the live engine. Full tables: `manager/EVIDENCE.md`. Repeat: `backtest/fetch_bn.py`, then
`backtest/fund_bt.py`.

| | a year | worst fall | 2020-23 | 2023-26 |
|---|---|---|---|---|
| Trend rule, top 5 coins, 3% risk | +50% | -62% | +14% | +95% |
| Chart reader | +26% | -39% | +27% | +25% |
| Relative value | +76% | -46% | +95% | +60% |
| Equal thirds at size 1.4 | +83% | -51% | +70% | +96% |
| Playbook: size 2 in a rising market, 1 otherwise; longs only when rising, shorts only when falling, no trend trades sideways | +114% | -50% | +99% | +131% |
| **Autopilot: the playbook plus five plays (press a broad rise and a trapped crowd, ease off a stretched fall, lean in after losses)** | **+230%** | **-62%** | **+201%** | **+262%** |
| *With the new relative value (14 days), live since Dec 22:* new relative value alone | +109% | -39% | +140% | +83% |
| Equal thirds | +99% | -49% | +87% | +111% |
| Playbook | +137% | -47% | +125% | +150% |
| **Autopilot, as it runs now** | **+280%** | **-57%** | **+252%** | **+309%** |

- What pays is reacting to the **market**. Reacting to the **bots' recent results** loses: backing last month's best bot +30% a year, switching off
  recent losers +17% to +27%, against +59% for equal thirds.
- Trend Pro's +474% (Nov 15) was right for its window: rebuilt, +399% and -43%. From Nov 2020, with gold from the start, it trips its own 50% off
  switch on May 13, 2023.

## Known biases (read before trusting any number)
1. **Universe chosen with today's information.** The directional list and the top-30 are today's biggest coins. That includes some of last year's big winners (ZEC, HYPE). This flatters trend and momentum strategies.
2. **Spot prices for perps.** The directional backtest uses Binance spot candles; live trades Hyperliquid perps. Funding is real Hyperliquid funding.
3. **Small samples.** ms_struct made 84 trades in 11 months. A few big winners carry it (24% win rate, about 2R average winner).
4. **One year, one market regime.** BTC fell 17% over the period; trend and momentum systems like that.
5. **Costs are modelled, not measured.** The live paper run uses the same costs, so live vs backtest is comparable. Real fills on thin books would be worse.
