# This slot belongs to the fund manager

**If you are the scheduled evening review, follow [`manager/README.md`](../manager/README.md) from step 1.** Nothing else here applies.

The Desk ended on December 22, 2026. It commented on the market but never traded (book still $500, 5 of 10 scored calls right),
and part of what it read was wrong (24-hour moves measured over up to 47 hours; fund flows with funds missing). Its evening slot
went to a manager who has to decide, on a book of its own, every day.

What stays in this folder:
- `desk.py brief` and `quant.py`: the live market data (Hyperliquid, Gate.io, OKX, Deribit, Coinbase, Upbit, DefiLlama, Coin
  Metrics, Yahoo, CoinGecko, CoinMarketCap). `manager/run.py packet` calls them.
- `journal/`: one entry a day, now written by `manager/run.py submit`. Read it at
  https://navin346.github.io/signal-lab/journal.html.
- `watchdog.py`: opens a GitHub issue, which emails Naveen, if no review is saved for 27 hours.
- `STRATEGIES.md`: one card per bot.
- `data/`: the Desk's old calls and book, kept as a record.
