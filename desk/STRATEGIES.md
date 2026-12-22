# Strategy cards

*Names since December 22, 2026:* **Breakout** = Trend 2x (`trend_2x`). **Signal Vote** = chart reader (`confluence`). **Strong vs Weak 14** = new
relative value (`rel_value_14`). **Strong vs Weak 7** = old relative value (`rel_value`). **Sarathi's Fund** = the fund (`fund_manager`). Use the new names with Naveen.
*December 22, 10:30 PM:* **three strategies and a monitor.** 1. Strong vs Weak 14 (`rel_value_14`). 2. Breakout (`trend_2x`). 3. **Snowball** (`fund_auto`), the aggressive one: both bots, sized
by the tested rules. Sarathi (`fund_manager`) watches all three and copies Snowball with his own changes. Signal Vote and Strong vs Weak 7 are closed.
**January 10:** choose one or both of 1 and 2 for a first real $100 on Hyperliquid (separate private repository). **March 31:** cutoff for Snowball and Sarathi.
Naveen adds money month by month only once he is comfortable with how it trades; no fixed amount.

One page per live paper bot: what it bets on, why it should work, its rules, its evidence, how it fails, and when we
shut it down. Code: https://github.com/navin346/signal-lab (`lab/`). Research log: `BACKTEST.md`. Every trade:
https://navin346.github.io/signal-lab/data/trades.csv.

---

## The fund (`fund_manager`, `fund_auto`, `fund_equal`): the candidate for real money since Dec 22
- **Bet:** three imperfect edges together beat any one of them, and size should follow the market.
- **Rules:** follows Trend 2x (on BTC, ETH, SOL, XRP, BNB only), the chart reader and the new relative value (14 days) in one account, a third
  each. Rising market (BTC above its 100-day average and up over 30 days): size 2, trend and chart longs only. Falling (below
  and down): size 1, shorts only. Otherwise sideways: size 1, no trend trades. Five plays: size x1.5 when 70%+ of the top 30
  rise with it, x2 in a fall while small traders are still trapped long, x0.5 when a fall is stretched, x1.5 when the fund is
  20% below its peak, and relative value x1.5 after it lost 10%. That is the autopilot. The manager turns dials on top (`manager/`).
- **Evidence:** Nov 2020 - Dec 2026 on unbiased coin lists: +280% a year, worst drop -57%, positive every year. Equal thirds:
  +99%, -49%. Tables: `manager/EVIDENCE.md`.
- **How it fails:** long waits (284 days for a new high), and days when all three lean the same way and the market snaps back
  (worst day -19%).
- **Shut down if:** it falls more than 70% from its peak, or its trades stop matching the bots'.
- **Live on paper since:** the first bot run after Dec 22, 2026.

## New relative value (`rel_value_14`)
- The same bot as relative value below, ranking the coins over 14 days instead of 7: slower, so fewer false turns.
- **Evidence:** six years, unbiased coin lists: +109% a year, worst drop -39% (7 days: +76%, -46%), better in both halves. But 12 days made less
  than 7, so part of the gain may be luck. That is why both run side by side. Live on paper since Dec 22, 2026.
- **How it fails:** as below. **Shut down if:** it falls more than 50% from its peak.

## Trend Pro (`trend_pro`), closed Dec 22, 2026
- **Bet:** big moves continue. Markets break out of a ~33-day range and keep going more often than not.
- **Why it can work:** information spreads slowly, crowds follow price, and leveraged positions get forced out in the
  direction of the move. Trend following has paid across asset classes for decades.
- **Rules:** on each 4-hour close, if the price closes above its highest close of the last 200 4H candles (~33 days)
  and ADX is 20 or more, go long; below the lowest, go short. Stop 2 ATR away, trailed; exit on the opposite breakout.
  Size: the stop costs 3% of the account. Markets: BTC, ETH, SOL, gold, Nasdaq + the two large caps (of the top 15 by
  market cap) with the strongest 90-day rise, re-picked daily. Kill switch: no new trades if it falls 50% from its peak.
- **Evidence:** Apr 2023 - Oct 2026: +474%, worst drop -38% (backtest). The same rule on the five big coins made money in
  every year of six. **But** started in Nov 2020, with gold from the start, it falls 50% and stops for good on May 13, 2023
  (Dec 22 re-test).
- **How it fails:** sideways markets. It loses small, often (about 60% losers; 17 in a row has happened) and can sit
  below a previous high for about six months. A few trades make all the profit.
- **Shut down if:** it falls more than 45% from its peak, or live trades stop matching the rule.
- **Live since:** Nov 15, 2026.

## Trend 2x (`trend_2x`)
- Same rule as Trend Pro, on 12 coins + gold, oil and the Nasdaq, at 2% risk, no rotating slots. Since Jul 2024:
  +168%, worst drop -38%; since Nov 2020 the worst drop is -77% (Dec 22 re-test). Its extra smaller markets and gold lost
  money in the backtest, so the fund only follows its trades in the five big coins. Live since Oct 30, 2026.

## Relative value (`rel_value`)
- **Bet:** this week's strongest coins keep beating this week's weakest.
- **Rules:** daily, among the top 30 coins by market cap: long the 5 strongest over 7 days, short the 5 weakest, equal
  dollars, 2x gross. Skip coins with extreme moves. New longs only while BTC is above its 100-day average. Shrinks
  when its own swings grow; halves if the book loses 5% in a day.
- **Evidence:** six years, 47 coins including dead ones: about +124% a year, worst drop -37%. Lumpy: long flat spells.
- **How it fails:** sharp reversals where last week's winners crash hardest. While BTC is below its 100-day average it only
  holds shorts, so it isn't neutral then. Live since Oct 12, 2026.
- **Dec 22 re-test on unbiased coin lists:** +76% a year, worst drop -46%.

## Chart reader (`confluence`)
- **Bet:** when four trend readings agree (price vs the 100/200 EMA on 4H; 9/21 EMA on 4H and 12H; 20/50 EMA daily),
  the move continues. Trades when 3 of 4 agree, up to 5 markets, the stop costs 1%. Six years: +38% a year, every year
  positive, worst drop -56%. Live since Nov 14, 2026. **Dec 22 re-test on unbiased coin lists:** +26% a year, -39%.

## Retired Dec 5: Turbo (`turbo`), Funding carry (`carry`), Rotation (`rotation`), TA trend (`ta_trend`)
- **Turbo:** copies relative value and TA trend at 5x with brakes; six years about +67% a year, -25%.
- **Carry:** short where funding is high and long where it is low across Hyperliquid and Aster: small, steady.
- **Rotation:** BTC while it is above its 100-day average, else gold above its own, else cash; about +45% a year,
  -47%.

## Retired, and why
- Market structure: -78% over six years. News + regime: never traded without a paid AI analyst. Watcher: learning
  added nothing. Fast lane (squeeze fade): -0.37% a trade after real costs over 189 live trades. On-chain scout: 29%
  winners, -6% a trade over 35 live trades. Kronos forecasts: no edge after costs.
