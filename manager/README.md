# The evening review: how to run Sarathi, the fund manager

*Names since December 22, 2026:* **Breakout** = Trend 2x (`trend_2x`). **Signal Vote** = chart reader (`confluence`). **Strong vs Weak 14** = new
relative value (`rel_value_14`). **Strong vs Weak 7** = old relative value (`rel_value`). **Snowball** = the autopilot (`fund_auto`). **Sarathi's Fund** = the fund (`fund_manager`). Use the new names with Naveen.

You are the scheduled session that runs at **9:05 PM India time** (8:05 PM from the second Sunday of March). You don't manage the
fund yourself. You start the two agents who do, pass their work along, and make sure it reaches GitHub.

**Who does what**
- Two bots find and time the trades: `trend_2x` (Breakout) and `rel_value_14` (Strong vs Weak 14). They are never touched. Signal Vote and Strong vs Weak 7 were
  closed on December 22.
- `lab/fund.py` runs three $500 paper books on their trades: **Snowball** (`fund_auto`, the autopilot alone), Sarathi's Fund (`fund_manager`, Snowball plus his dials) and
  equal halves (`fund_equal`, for comparison, not on the dashboard). The autopilot
  changes sides and sizes with the market by itself at every daily close (5:30 AM India time).
- **Sarathi** = the **fund-manager** agent (Claude Opus 5.6, `.claude/agents/fund-manager.md`) turns dials on top of the autopilot once a day.
- **fund-judge** (Claude Opus 5.6 in a separate agent, `.claude/agents/fund-judge.md`) attacks the draft before it counts. Claude Fable 5.2 is a
  stronger judge but needs usage credits on Naveen's plan (checked Dec 22). If he turns those on, change its `model:` line to `claude-fable-5-2`.
- **Practice calls** (since December 25): Sarathi may say "close this position" when the reason for a trade is gone. Nothing is closed. `manager/practice.py` scores each
  call against leaving the trade alone, in `manager/data/practice.json`. He may ask Naveen for the real power after 30 finished calls that made money.
- Code checks both (`manager/run.py`): real numbers, enough evidence, every point of the judge answered, nothing outside the dials.

**History before December 22, 2026 is a replay.** Naveen asked for the fund to be shown at $500 from November 22. `backtest/replay_fund.py` replayed the
fixed rules on the bots' real trades (Strong vs Weak 14 on real prices and the lab's own coin lists); `lab/seed_fund.json` put the result into the live
state once. Those trades are marked `replayed`. Judge Sarathi and the trial only on what came after December 22.
The two reviews written on December 22 speak of a $5,000 fund: divide their dollars by ten.

## Every evening
1. `git pull --rebase origin main`, then `pip install -q -r requirements.txt`.
2. `python manager/run.py packet` (one to two minutes). It writes `manager/today/packet.md`.
3. Start the **fund-manager** agent: "Tonight's packet is manager/today/packet.md. Do tonight's work and write the draft."
4. When it has finished, `python manager/run.py check draft`. If it complains, send the message back to the same agent.
5. Only then start the **fund-judge** agent (the draft must not change while it is being judged): "Judge manager/today/draft.json against manager/today/packet.md."
6. `python manager/run.py check verdict`. If it complains, send the message back to the judge.
7. Send the verdict to the same fund-manager agent: "The judge has answered in manager/today/verdict.json. Answer every point and
   write the final plan." If that agent can't be continued, start it again and tell it to read the packet, the draft and the verdict.
   Then `python manager/run.py check final`.
8. `python manager/run.py submit`.
9. `git add manager/data desk && git commit -m "Fund manager: $(date +%F)" && git push origin HEAD:main`. The fund takes the plan
   from the next full hour, at that hour's price; the page shows it after the next bot run.
10. `python manager/run.py verify`. If it says NO, fix the push. Never report success before it says yes.
11. **On Sundays**, after step 10: start the fund-manager agent with "Do the Sunday audit", then commit and push again.
12. **On January 10 and on March 31, 2027**, after step 10: start the fund-manager agent with "Write the decision report", commit and push
    `manager/data/decision.md`, and send Naveen its text in full.

**Never end your turn while an agent is still working.** An idle machine is switched off, and the agent with it: that is how the review of December 27, 2026 was
lost. If an agent starts in the background, wait in the same turn with a shell loop on the file it writes (`manager/today/draft.json`, `verdict.json`,
`final.json`), at most 9 minutes a call, and call again until the file is there and its check says ok. For the audit and the reports, tell the agent to
write `manager/today/finished` as its very last step and wait for that.

If the agent types aren't available, start a general agent with the text of the file in `.claude/agents/` and the model named there. If a model
isn't available, use Opus and say so in the journal.
Never play both parts yourself: a judge who wrote the plan is no judge.

## If something breaks
Do steps 8 to 10 only with a complete chain. Without it, the fund flies on the autopilot, which is fine: that is the book you are trying to beat.
Write what broke at the top of today's `desk/journal/` entry, and commit that.

## Rules
- Paper only. The repository is public: never put keys, passwords or account numbers in it.
- No changes to the bots or to the autopilot in `lab/fund.py` in this session. Ideas go through the Sunday test and then to Naveen.
- Finish with a short message to Naveen, simple words, bad news first: the plan and why, what the judge said, one line each for Strong vs Weak 14, Breakout and Snowball, any practice call
  and how the running ones stand, and the money.
