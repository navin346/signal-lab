# The Desk

A twice-daily discretionary review on top of the bots, by Claude, for Naveen's account. Paper / shadow mode until the
January 10 review: every call and action is recorded and scored, nothing touches the bots.

**Schedule (IST; from the second Sunday of March US clocks move and these should move one hour earlier):**
- **7:05 AM, morning read.** The daily candle has closed and yesterday's ETF flows are out. Update the picture; act only
  if something broke overnight.
- **9:05 PM, main decision.** About an hour after the US open, which carries the most volume and the most big moves of
  the day (2024-2026: 1.8-2.1x average volume, a quarter of the biggest hourly moves in two hours).

## Each review
1. `python desk/desk.py brief`: prices, trend, volatility, funding, open interest, liquidations, taker flow, fear &
   greed, the bots' positions, the Desk's own paper account, and the scores of earlier calls.
2. Web search, briefly: US spot Bitcoin ETF net flows (Farside, SoSoValue), liquidation clusters (CoinGlass heatmap
   commentary), the macro/crypto news that moved the market in the last 12-24 hours.
3. Read the last two journal entries so the reasoning carries over.
4. Decide, then record (see below), then write the session into `desk/journal/YYYY-MM-DD.md`, run
   `python desk/desk.py index`, commit and push.

## The calls
For BTC, ETH and SOL (gold and Nasdaq when relevant), one line each:
`python desk/desk.py call ASSET VIEW CONF INVALIDATION ACTION "why"`
- VIEW: up / down / unclear, for the next 1-3 days. CONF: 1-5.
- INVALIDATION: the price that would prove the view wrong.
- ACTION (shadow, applied to the bots' positions in that market):
  - `none`: the bots are on the right side, or the picture is unclear. **The default.**
  - `hold`: the view disagrees with the bots, but not strongly enough to act.
  - `book50`: halve the bots' positions there (they are in profit and the picture has turned against them).
  - `cut`: close the bots' positions there (a clear turn against them).
  - `flip`: open the Desk's own trade the other way: `python desk/desk.py open ASSET long|short STOP "why"`.
    It risks 2% of the Desk account at the stop (at most 3x). Close with `desk.py close`.

## Principles
- The bots already flip with the trend; the Desk adds value only by acting earlier or better, using what they cannot
  see: ETF flows, open interest, liquidations, taker flow, news.
- When the bots are winning and nothing has changed, do nothing. Every automatic "stop when it looks bad" rule we
  tested cut long-run results; the big wins come right after the scary stretches.
- Never add risk to the bots. The Desk's own trades always have a stop.
- Write the invalidation before the action. Judge each call by its outcome, not its story.
- Keep each session short: the point is the decision and its reason.

## Scoring
`desk/data/calls.csv` fills in the price 24h and 72h after each call: the view's score is the move in the called
direction; a `book50` / `cut` scores what it would have saved (+) or cost (-) on the bots' exposure. The Desk's own
paper account is in `desk/data/book.json`. On January 10 the Desk gets real authority only if its record beats doing
nothing.

## Journal format
```
## Morning read / Evening decision, HH:MM IST
**Picture:** 2-4 sentences: what moved, why, what the flows say.
**Calls:** BTC down 4 (invalid above 48,000) none; ETH ...; SOL ...
**Action:** none / what and why.
**Watching:** the levels or events that would change the view.
**Naveen's notes:** (left for Naveen's comments)
```
