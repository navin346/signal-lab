# Strategy cards

One page per live paper bot: what it bets on, why it should work, its rules, its evidence, how it fails, and when we
shut it down. Code: https://github.com/navin346/signal-lab (`lab/`). Research log: `BACKTEST.md`. Every trade:
https://navin346.github.io/signal-lab/data/trades.csv.

---

## Trend Pro (`trend_pro`): the main candidate for real money
- **Bet:** big moves continue. Markets break out of a ~33-day range and keep going more often than not.
- **Why it can work:** information spreads slowly, crowds follow price, and leveraged positions get forced out in the
  direction of the move. Trend following has paid across asset classes for decades.
- **Rules:** on each 4-hour close, if the price closes above its highest close of the last 200 4H candles (~33 days)
  and ADX is 20 or more, go long; below the lowest, go short. Stop 2 ATR away, trailed; exit on the opposite breakout.
  Size: the stop costs 3% of the account. Markets: BTC, ETH, SOL, gold, Nasdaq + the two large caps (of the top 15 by
  market cap) with the strongest 90-day rise, re-picked daily. Kill switch: no new trades if it falls 50% from its peak.
- **Evidence:** Apr 2023 - Oct 2026: +474%, worst drop -38% (backtest). The same rule on the big coins made money in
  every year of six.
- **How it fails:** sideways markets. It loses small, often (about 60% losers; 17 in a row has happened) and can sit
  below a previous high for about six months. A few trades make all the profit.
- **Shut down if:** it falls more than 45% from its peak, or live trades stop matching the rule.
- **Live since:** Nov 15, 2026.

## Trend 2x (`trend_2x`)
- Same rule as Trend Pro, on 12 coins + gold, oil and the Nasdaq, at 2% risk, no rotating slots. Since Jul 2024:
  +168%, worst drop -38%. Its extra smaller markets lost money in the backtest; kept running as a comparison.
  Live since Oct 30, 2026.

## Relative value (`rel_value`)
- **Bet:** this week's strongest coins keep beating this week's weakest.
- **Rules:** daily, among the top 30 coins by market cap: long the 5 strongest over 7 days, short the 5 weakest, equal
  dollars, 2x gross. Skip coins with extreme moves. New longs only while BTC is above its 100-day average. Shrinks
  when its own swings grow; halves if the book loses 5% in a day.
- **Evidence:** six years, 47 coins including dead ones: about +124% a year, worst drop -37%. Lumpy: long flat spells.
- **How it fails:** sharp reversals where last week's winners crash hardest. Live since Oct 12, 2026.

## Chart reader (`confluence`)
- **Bet:** when four trend readings agree (price vs the 100/200 EMA on 4H; 9/21 EMA on 4H and 12H; 20/50 EMA daily),
  the move continues. Trades when 3 of 4 agree, up to 5 markets, the stop costs 1%. Six years: +38% a year, every year
  positive, worst drop -56%. Live since Nov 14, 2026.

## Retired Dec 5: Turbo (`turbo`), Funding carry (`carry`), Rotation (`rotation`), TA trend (`ta_trend`)
- **Turbo:** copies relative value and TA trend at 5x with brakes; six years about +67% a year, -25%.
- **Carry:** short where funding is high and long where it is low across Hyperliquid and Aster: small, steady.
- **Rotation:** BTC while it is above its 100-day average, else gold above its own, else cash; about +45% a year,
  -47%.

## Retired, and why
- Market structure: -78% over six years. News + regime: never traded without a paid AI analyst. Watcher: learning
  added nothing. Fast lane (squeeze fade): -0.37% a trade after real costs over 189 live trades. On-chain scout: 29%
  winners, -6% a trade over 35 live trades. Kronos forecasts: no edge after costs.
