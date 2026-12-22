# What six years of tests say about managing these bots

**Test:** Nov 15, 2020 - Dec 20, 2026, hour by hour in the lab's own engine, with fees, slippage, funding and liquidation
checks. Every day the bots could only trade the coins that were really the biggest *that day* (Coin Metrics market caps, dead
coins included): trend the top 5, chart reader the top 12 + gold, oil and Nasdaq, relative value the top 30. The older tests in
BACKTEST.md used today's coin lists, which flatters them. Repeat it all with `backtest/fetch_bn.py`, then `backtest/fund_bt.py`.

**How far to trust it:** the bots' own rules and the plays were chosen by looking at this same history, so expect clearly less live.
The playbook's timing is solid (500 random timings never matched it), and so is Trapped crowd (0 of 1,000). The other four plays
together are likely but not proven: 6 random timings in 100 did as well.

**Since Dec 22 the fund follows the new relative value (14 days) instead of the old one (7 days).** Tables marked (new) are measured with it. The
others were run with the old one: read them for the direction, not for the exact number.

## The result (new)
| | a year | worst fall | 2020-23 | 2023-26 |
|---|---|---|---|---|
| Trend rule, top 5 coins, 3% risk | +50% | -62% | +14% | +95% |
| Chart reader | +26% | -39% | +27% | +25% |
| Old relative value, 7 days | +76% | -46% | +95% | +60% |
| **New relative value, 14 days** | **+109%** | **-39%** | **+140%** | **+83%** |
| Equal thirds, size 1.4 | +99% | -49% | +87% | +111% |
| Playbook: size and sides follow the market | +137% | -47% | +125% | +150% |
| **Autopilot: the playbook plus five plays** | **+280%** | **-57%** | **+252%** | **+309%** |
| The same with the old relative value | +230% | -62% | +201% | +262% |

The autopilot by year: 2021 +1034%, 2022 +147%, 2023 +122%, 2024 +335%, 2025 +89%, 2026 +431%. The average day made 0.47%. 49% of days
were up; 33% made 1% or more and 30% lost 1% or more. 61% of months were up (best +172%, worst -25%). Worst day -19%. Longest wait for a new high: 284 days.

## The playbook: the market decides
Rising = Bitcoin above its 100-day average and higher than 30 days ago. Falling = below it and lower. Otherwise sideways.
| market | days | size | trend | chart reader | relative value | the autopilot's average day |
|---|---|---|---|---|---|---|
| Rising | 42% | 2 | longs only | longs only | yes | +0.76% |
| Sideways | 24% | 1 | off | yes | yes | +0.21% |
| Falling | 34% | 1 | shorts only | shorts only | yes | +0.31% |

(Average days: new. The next two lines: old relative value.)
- Moving the market calls to random dates 500 times: +58% a year in the middle case, +84% in the best 5%, never +114%.
- 20 other definitions (50 to 200-day average, 20 to 60-day change) gave +113% to +124%. One day late +108%, two days late +93%.

## The plays (already inside the autopilot) (new)
| play | on when | does | playbook + this play alone | autopilot without it | days on |
|---|---|---|---|---|---|
| Broad rise | rising, 70%+ of the top 30 above their 50-day average | size x1.5 | +168%, -54% | +221%, -51% | 589 |
| Trapped crowd | falling but not stretched, and two of three: small traders 2+ to 1 long, fear & greed 20 or below, Americans paying 0.05%+ less for Bitcoin | size x2 | +165%, -53% | +237%, -57% | 197 |
| Stretched fall | falling, and BTC 25%+ below its 100-day average or its 3-day funding negative | size x0.5 | +148%, -44% | +263%, -57% | 225 |
| Lean in | the autopilot's own fund 20%+ below its peak | size x1.5 | +161%, -54% | +230%, -52% | 735 |
| Rebound | new relative value lost 10%+ in 20 days | new relative value x1.5 | +145%, -43% | +266%, -59% | 235 |

- Every trigger and size nudged both ways (25 versions, old relative value): +205% to +270% a year, worst fall -58% to -68%.
- **All the money of falling markets came from Trapped crowd days:** +1.18% on the average one (67 separate stretches), +0.04% on other
  falling days, -0.11% in stretched falls. Small traders and fear were picked on 2020-23 alone and then worked on 2023-26 too.
- Stretched fall only works when the fall is extreme: at 15% or 20% below the average it made less than doing nothing.

## What outside facts have been worth (new)
The autopilot's next day when the fact was true, against its usual day in that market. **Likely** = the same sign in both halves, and random dates
did as well less than 15% of the time. **Weak** = anything less sure. Nothing here is proven.
| fact | rising (usual day +0.76%) | sideways (+0.21%) | falling, not stretched (+0.39%) | stretched fall (-0.11%) |
|---|---|---|---|---|
| Fewer stablecoins than a week ago | **-0.79%, likely** (204 days) | nothing (240) | +0.23%, weak (298) | nothing (48) |
| Stablecoins grew 1%+ in a week | **+0.50%, likely** (394) | +0.12%, weak (125) | nothing (109) | -0.12%, weak (41) |
| Americans pay 0.05%+ more for Bitcoin | **+0.52%, likely** (235) | nothing (84) | nothing (47) | -0.14%, weak (26) |
| Americans pay 0.05%+ less for Bitcoin | +0.90%, weak (70) | +0.12%, weak (122) | in Trapped crowd | nothing (56) |
| US Bitcoin funds took in $500M+ in 5 days (since 2024) | nothing (300) | +0.18%, weak (78) | -0.84%, weak (40) | - |
| US Bitcoin funds lost $500M+ in 5 days (since 2024) | nothing (35) | +0.35%, weak (44) | +0.50%, weak (151) | - |
| Small traders 2+ to 1 long | -0.87%, weak (31) | nothing (93) | in Trapped crowd | nothing (27) |
| More small traders short than long | +0.19%, weak (345) | nothing (57) | - | - |
| Fear & greed 20 or below | - | -0.50%, weak (34) | in Trapped crowd | -0.12%, weak (92) |
| Fear & greed 75 or above | nothing (253) | - | - | - |
| Average holder under water (MVRV below 1) | - | nothing (48) | -0.60%, weak (95) | nothing (46) |

US rate decision days: +0.23% on 48 days, up as often as down, and random days did as well 76% of the time. An event alone is no reason to move.

## How much size: the honest price of a smaller fall (new)
| all sizes times | autopilot |
|---|---|
| 0.33 | +62%, -20% |
| 0.5 | +104%, -36% |
| 0.75 | +194%, -48% |
| **1 (running)** | **+280%, -57%** |
| 1.25 | +331%, -58% |

The autopilot's size is capped at 3, and on most rising days it is there. The manager's dials multiply what is left after the cap, so his most
is 4.5. With the old relative value and no cap, 1.5 times the size fell 86% and 3 times the size lost everything.

## Can a watchful manager avoid the big falls? (new, Dec 22)
Naveen's question. The autopilot makes +280% a year with a worst fall of 57%. Each line changes one thing.
| change | a year | worst fall | verdict |
|---|---|---|---|
| Always three quarters of the size | +194% | -48% | the cheapest way that works |
| Always half the size | +104% | -36% | works, costs a lot |
| New relative value at three quarters | +224% | -53% | small help |
| Half size when all three bots lean one way | +216% | -57% | no help |
| Halve new relative value after it lost 10% in 20 days | +259% | -62% | **worse**: it usually comes back |
| Half size when two bots lost over 20 days | +217% | -54% | small help, costly |
| Half size after the fund fell 20% (no Lean in) | +118% | -42% | sells the bottom |
| Half size after the fund fell 30% (no Lean in) | +181% | -42% | sells the bottom |

- No rule that reacts to our own losses avoided the falls cheaply. Halving a **stretched fall** is the one brake that raised the profit too, and it is in.
- So a manager reduces falls by easing off **before** the damage, on facts the rules can't see. Whether Sarathi can do that is unknown until his
  reviews are counted: about 60 are needed.

## Habits that lose money (old relative value)
| habit | a year | against |
|---|---|---|
| Back the best bot of the last 10 / 20 / 30 / 60 days | +22 / +31 / +30 / +46% | +59% for equal thirds |
| Switch off any bot that lost over 20 / 30 / 60 / 90 days | +23 / +27 / +23 / +17% | +59% |
| Half size 10% below the peak, quarter size 20% below | +34% | +59% |
| Half size when the fund is 20% below its peak | +90% | +116% for the playbook |
| Half size because BTC is 20%+ above its average | +84% | +116% |
| Half size because funding is hot (30%+ a year) in a rise | +99% | +116% |
| 1.5 times the size at a new high | +106% | +116% |
| 1.5 times the size in a fall that is already stretched | +110% | +116% |

(This table, the facts above and the random-date tests come from a quicker daily version of the test, where the playbook makes +116%.)

## Tested on Dec 22 and not adopted
| change | result | verdict |
|---|---|---|
| Rising and fewer stablecoins than a week ago: half size | +3 points a year, less money in 2023-26 | REJECT as a rule, use it as a fact |
| Rising, stablecoins growing and Americans paying more: size x1.25 | +3 points a year | too small for a rule, use it as a fact |
| In a stretched fall, halve only the crypto trades (the manager's own first idea) | +1 point a year | no difference |
| Relative value looks back 14 days instead of 7 | autopilot +280%, -57% against +230%, -62%; better in both halves | **ON TRIAL** since Dec 22 as `rel_value_14`, next to the old one. 12 days made less than 7 and 16 days more, so part of it may be luck |
| Chart reader's trailing stop at 4 daily ranges instead of 3 | playbook +128%, -52% | REJECT: made less in 2023-26 |
| Trend filter 300 instead of 200; trend stop 3 instead of 2 daily ranges | playbook +113%; +104% | REJECT |
| Old relative value with 4 coins a side; at 3 times size | playbook +106%; +123%, deeper fall | REJECT |

## Also checked
- **Small accounts:** seven separate years started with $100 made +170% on average, $200 +186%, $500 +181%, $5,000 +180%. Below $200 the exchange's
  $10 minimum order gets in the way. The seven years ranged from -40% (from July 2022) to +490% (from July 2025).
- **Gold in the trend rule** lost 8% a year and deepened the worst fall from 62% to 80%, so the trend sleeve is crypto only.
- **Trend Pro** (BACKTEST.md: +474%, worst drop -38%, from Apr 2023). Rebuilt on the same window: +399%, -43%, so that number is
  about right for that window. Started in Nov 2020, with gold from the start and its live way of picking coins, it falls 50% and
  its own off switch stops it for good on May 13, 2023. **Trend 2x** on its live 15 markets: worst drop -77% over six years, not
  the -38% measured since Jul 2024.
- **19 days prove nothing (new):** the autopilot was down after 19 days 45% of the time (nine times in ten between -17% and +78%), after 60 days
  30% of the time (-25% to +155%).
