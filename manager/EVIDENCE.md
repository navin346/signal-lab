# What six years of tests say about managing these bots

**Test:** Nov 15, 2020 - Dec 20, 2026, hour by hour in the lab's own engine, with fees, slippage, funding and liquidation
checks. Every day the bots could only trade the coins that were really the biggest *that day* (Coin Metrics market caps, dead
coins included): trend the top 5, Signal Vote the top 12 + gold, oil and Nasdaq, relative value the top 30. The older tests in
BACKTEST.md used today's coin lists, which flatters them. Repeat it all with `backtest/fetch_bn.py`, then `backtest/fund_bt.py`.

**How far to trust it:** the bots' own rules and the plays were chosen by looking at this same history, so expect clearly less live.
The playbook's timing is solid (500 random timings never matched it), and so is Trapped crowd (0 of 1,000). The other four plays
together are likely but not proven: 6 random timings in 100 did as well.

**Since Dec 22 the fund follows Strong vs Weak 14 (14 days) instead of the old one (7 days).** Tables marked (new) are measured with it. The
others were run with the old one: read them for the direction, not for the exact number.

## Since December 22, evening: two bots (read this first)
Naveen closed Signal Vote and Strong vs Weak 7. The autopilot, now called **Snowball**, copies Breakout and Strong vs Weak 14, half each. Same six years, same costs:
| | a year | worst fall | 2020-23 | 2023-26 |
|---|---|---|---|---|
| Plain: half each, normal size | +90% | -40% | +77% | +104% |
| Equal halves, size 1.4 (`fund_equal`) | +132% | -53% | +110% | +155% |
| Playbook | +197% | -54% | +147% | +255% |
| **Snowball: the playbook plus five plays** | **+434%** | **-65%** | **+302%** | **+603%** |
| Snowball at three quarters / half / a third of the size | +296% / +153% / +86% | -57% / -41% / -29% | | |

| play | playbook + this play alone | Snowball without it |
|---|---|---|
| Broad rise | +237%, -62% | +377%, -59% |
| Trapped crowd | +241%, -59% | +342%, -65% |
| Stretched fall | +212%, -51% | +413%, -65% |
| Lean in | +257%, -62% | +340%, -59% |
| Rebound | +212%, -50% | +403%, -67% |

Usual day: rising +0.93%, sideways +0.37%, falling +0.51%, stretched fall -0.09%. By year: 2021 +1298%, 2022 +258%, 2023 +79%, 2024 +783%, 2025 +163%, 2026 +933%.
After 19 days it was down 40% of the time, after 60 days 26%. The facts table in the evening packet (`manager/run.py`) is measured on this version.

**Why two instead of four** ($500 over 5 years / 3 years / 2 years / 3 months): the autopilot on three bots $139,898 / $29,664 / $5,647 / $748; without Signal Vote
$723,781 / $133,359 / $13,833 / $778; without Breakout $33,158 / $9,240 / $1,672 / $576. At a plain equal size the order is the same. The price is a deeper worst fall (65% against 57%).

**Don't believe the big number.** The rules were chosen on these same years. Slightly worse prices (0.12% instead of 0.02% a trade) turned $723,546 into $134,527, and without its
ten best days it was $25,676. If the future keeps half of the growth, the chance of $130,000 from $500 in five years is 20%, with worse prices 12%; if it keeps a quarter, 4 to 5%.
A halving on the way is almost certain (93 to 99%). Several mixes were compared on the same data, so the choice of these two is itself a little flattered.

**Everything below was measured with three bots (Signal Vote included) unless it says otherwise.** Read it for the direction.

## The result (new, three bots)
| | a year | worst fall | 2020-23 | 2023-26 |
|---|---|---|---|---|
| Trend rule, top 5 coins, 3% risk | +50% | -62% | +14% | +95% |
| Signal Vote | +26% | -39% | +27% | +25% |
| Strong vs Weak 7, 7 days | +76% | -46% | +95% | +60% |
| **Strong vs Weak 14, 14 days** | **+109%** | **-39%** | **+140%** | **+83%** |
| Equal thirds, size 1.4 | +99% | -49% | +87% | +111% |
| Playbook: size and sides follow the market | +137% | -47% | +125% | +150% |
| **Autopilot: the playbook plus five plays** | **+280%** | **-57%** | **+252%** | **+309%** |
| The same with Strong vs Weak 7 | +230% | -62% | +201% | +262% |

The autopilot by year: 2021 +1034%, 2022 +147%, 2023 +122%, 2024 +335%, 2025 +89%, 2026 +431%. The average day made 0.47%. 49% of days
were up; 33% made 1% or more and 30% lost 1% or more. 61% of months were up (best +172%, worst -25%). Worst day -19%. Longest wait for a new high: 284 days.

## The playbook: the market decides
Rising = Bitcoin above its 100-day average and higher than 30 days ago. Falling = below it and lower. Otherwise sideways.
| market | days | size | trend | Signal Vote | relative value | the autopilot's average day |
|---|---|---|---|---|---|---|
| Rising | 42% | 2 | longs only | longs only | yes | +0.76% |
| Sideways | 24% | 1 | off | yes | yes | +0.21% |
| Falling | 34% | 1 | shorts only | shorts only | yes | +0.31% |

(Average days: new. The next two lines: Strong vs Weak 7.)
- Moving the market calls to random dates 500 times: +58% a year in the middle case, +84% in the best 5%, never +114%.
- 20 other definitions (50 to 200-day average, 20 to 60-day change) gave +113% to +124%. One day late +108%, two days late +93%.

## The plays (already inside the autopilot) (new)
| play | on when | does | playbook + this play alone | autopilot without it | days on |
|---|---|---|---|---|---|
| Broad rise | rising, 70%+ of the top 30 above their 50-day average | size x1.5 | +168%, -54% | +221%, -51% | 589 |
| Trapped crowd | falling but not stretched, and two of three: small traders 2+ to 1 long, fear & greed 20 or below, Americans paying 0.05%+ less for Bitcoin | size x2 | +165%, -53% | +237%, -57% | 197 |
| Stretched fall | falling, and BTC 25%+ below its 100-day average or its 3-day funding negative | size x0.5 | +148%, -44% | +263%, -57% | 225 |
| Lean in | the autopilot's own fund 20%+ below its peak | size x1.5 | +161%, -54% | +230%, -52% | 735 |
| Rebound | Strong vs Weak 14 lost 10%+ in 20 days | Strong vs Weak 14 x1.5 | +145%, -43% | +266%, -59% | 235 |

- Every trigger and size nudged both ways (25 versions, Strong vs Weak 7): +205% to +270% a year, worst fall -58% to -68%.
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
is 4.5. With Strong vs Weak 7 and no cap, 1.5 times the size fell 86% and 3 times the size lost everything.

## Can a watchful manager avoid the big falls? (new, Dec 22)
Naveen's question. The autopilot makes +280% a year with a worst fall of 57%. Each line changes one thing.
| change | a year | worst fall | verdict |
|---|---|---|---|
| Always three quarters of the size | +194% | -48% | the cheapest way that works |
| Always half the size | +104% | -36% | works, costs a lot |
| Strong vs Weak 14 at three quarters | +224% | -53% | small help |
| Half size when all three bots lean one way | +216% | -57% | no help |
| Halve Strong vs Weak 14 after it lost 10% in 20 days | +259% | -62% | **worse**: it usually comes back |
| Half size when two bots lost over 20 days | +217% | -54% | small help, costly |
| Half size after the fund fell 20% (no Lean in) | +118% | -42% | sells the bottom |
| Half size after the fund fell 30% (no Lean in) | +181% | -42% | sells the bottom |

- No rule that reacts to our own losses avoided the falls cheaply. Halving a **stretched fall** is the one brake that raised the profit too, and it is in.
- So a manager reduces falls by easing off **before** the damage, on facts the rules can't see. Whether Sarathi can do that is unknown until his
  reviews are counted: about 60 are needed.

## Habits that lose money (Strong vs Weak 7)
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
| Signal Vote's trailing stop at 4 daily ranges instead of 3 | playbook +128%, -52% | REJECT: made less in 2023-26 |
| Trend filter 300 instead of 200; trend stop 3 instead of 2 daily ranges | playbook +113%; +104% | REJECT |
| Strong vs Weak 7 with 4 coins a side; at 3 times size | playbook +106%; +123%, deeper fall | REJECT |

## Also checked
- **Small accounts:** seven separate years started with $100 made +170% on average, $200 +186%, $500 +181%, $5,000 +180%. Below $200 the exchange's
  $10 minimum order gets in the way. The seven years ranged from -40% (from July 2022) to +490% (from July 2025).
- **Gold in the trend rule** lost 8% a year and deepened the worst fall from 62% to 80%, so the trend sleeve is crypto only.
- **Trend Pro** (BACKTEST.md: +474%, worst drop -38%, from Apr 2023). Rebuilt on the same window: +399%, -43%, so that number is
  about right for that window. Started in Nov 2020, with gold from the start and its live way of picking coins, it falls 50% and
  its own off switch stops it for good on May 13, 2023. **Breakout** on its live 15 markets: worst drop -77% over six years, not
  the -38% measured since Jul 2024.
- **19 days prove nothing (new):** the autopilot was down after 19 days 45% of the time (nine times in ten between -17% and +78%), after 60 days
  30% of the time (-25% to +155%).

## Can Snowball get out faster when the reason for a trade is gone? (Dec 24, two bots)
Naveen's question. Six years, Nov 15, 2020 - Dec 23, 2026; `backtest/fast_exit_bt.py`. Snowball today: +438% a year, worst fall 65%.
| rule | a year | worst fall | verdict |
|---|---|---|---|
| Market read every hour, whole plan switches when BTC is 0 / 1 / 2 / 3 / 5% past the line | +402 / +437 / +450 / +450 / +431% | -64 to -67% | **REJECT**: all five made less in 2023-26 |
| The same, but only closing or shrinking | +425 / +428 / +437 / +447 / +444% | -63 to -65% | **REJECT**: 3 and 5% passed by 6 to 9 points, 0, 1 and 2% did not |
| Close a coin that moved 2 / 3 / 4 / 5 of its normal days against us in 24 hours, until the bot trades it anew | +331 / +439 / +435 / +433% | -64 to -75% | **REJECT** |
| The same, only until the next daily close | +354 / +448 / **+461** / +438% | -72 / -64 / -65 / -65% | 4 days: **WATCH**, not in Snowball |

Why the last one is only on watch, although it passed the usual test and so did 3 to 4.5 days:
- 131 exits in six years, 62 of them right by the next daily close. Without its five best days the whole gain is gone (-0.5%).
- It made more in 2021-24 and less in 2025 (-2.7%) and 2026 (-4.4%). The worst fall is the same.
- 2 of 100 runs with random exits did as well, but this was the best of 18 variants, so luck is a fair explanation.
- With fills 2% worse than the hour's price it lost money against today.

Being quick didn't matter: three hours late did as well (+466%) as at once. For the market switch the daily close is fast
enough: 101 of the 261 crossings during the day had turned back by the close (12 of 87 when BTC had to be 2% past the line). On the ZEC short of December 22-23 the rule would have closed at about $793; the bot got out at $731 and $783.

## Sunday audit of Dec 27 (done Dec 28): four ideas, none adopted
Six years, Nov 15, 2020 - Dec 23, 2026, two bots, same costs. The rules and their neighbours were written down before the first run. The first line comes from
`backtest/fund_bt.py`; the others from one-off scripts on the same engine, which are not in the repository. Snowball today: +438% a year, worst fall 65%, +310% in 2020-23, +598% in 2023-26.
| change | Snowball a year | worst fall | verdict |
|---|---|---|---|
| Stretched fall: a quarter of the size instead of half (`play.stretched_fall.size=0.25`) | +446% | -65% | **REJECT**: +597% against +598% in 2023-26 |
| Strong vs Weak 14 also closes a held coin that has moved more than 1.75 / 2 / 2.25 / 2.5 standard deviations from the pack (at 2 it opens no new trade) | +217 / +253 / +329 / +363% | -72 to -76% | **REJECT**: all four made less in both halves |
| Strong vs Weak 14 refills the positions its 5% brake halved: all at the next 5:30 AM / half / all a day later | +510 / +460 / +467% | -71 / -69 / -71% | **REJECT**: the first and third fell too much deeper, the second and third made less in 2023-26 |
| After a stretched fall, Trapped crowd waits for the 2nd / 3rd / 5th close that isn't stretched | +421 / +423 / +419% | -65% | **REJECT**: all three made less in both halves |

- **The size in a stretched fall hardly matters:** 0 / 0.25 / 0.375 / 0.5 / 0.75 / 1 made +454 / +446 / +438 / +438 / +424 / +417%, all with the same worst fall. 0.375 is what the manager's `size` 0.75 does on those days.
- **The refill is mostly more size.** With all sizes cut to 0.85 its worst fall equals today's (65%), and it makes +393% against +438%. Today's Snowball at 1.1 times the size makes the same +507%, with a fall of 69%.
- **On the bot alone the refill passed**, and so did its neighbours: +133% a year against +109%, worst fall 44% against 39%, and more than a plain bigger bot with the same average position (+105%, 47%).
  Not proven: it lost to today's bot in 2023, 2024 and 2026, and five days made most of the gain. With refills 0.5% worse it made +115% and no longer passed. **WATCH** for the bot, no change.
- The bot's description used to say the brake lasts "until the next daily rebalance". The code keeps the halved size until the coin is replaced. All tests ran with the code, so only the text was wrong, not the numbers. Corrected on December 28.
- **Leaving a stretched fall for Trapped crowd is no special danger:** 33 switches, only 9 of them 7+ days apart. The next day made +2.25% on average (+0.90% without the best one, +45.6%), +0.34% in the middle case, -2.0% at worst;
  21 of 33 were up. The next 7 days: +1.72% on average, -0.68% in the middle case, -10.4% at worst. Other Trapped crowd days: +1.41% the next day, -11.5% at worst.

## The two bots alone at smaller sizes (Dec 30)
Six years to Dec 23, 2026, same engine and costs, for the January 10 choice. Breakout's rule here trades the day's five biggest coins; live it trades 15 markets, where its worst fall was 77%.
| Strong vs Weak 14, `gross_lev` | a year | worst fall | 2020-23 | 2023-26 | down after 30 days |
|---|---|---|---|---|---|
| 2.0 (live) / 1.5 / 1.25 / 1.0 | +108 / +88 / +73 / +60% | -39 / -34 / -29 / -24% | +140 / +106 / +91 / +76% | +82 / +72 / +57 / +46% | 37 / 37 / 37 / 36% |

| Breakout's rule, `risk_pct` | a year | worst fall | 2020-23 | 2023-26 | down after 30 days |
|---|---|---|---|---|---|
| 3 (in the fund) / 2 (live) / 1.5 / 1 | +50 / +37 / +28 / +19% | -62 / -45 / -35 / -24% | +14 / +12 / +10 / +7% | +95 / +65 / +49 / +32% | 51 / 51 / 51 / 50% |
