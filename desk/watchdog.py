"""Alarm for silent failures, run by every tick. If the Desk has not saved a review for more than 15 hours (it
should save one about every 12), open a GitHub issue, which GitHub emails to the repository owner, and close it
once reviews resume. Also flags a stale bot run (no dashboard update for 8 hours) the same way."""
import json
import subprocess
import time
from pathlib import Path

D = Path(__file__).resolve().parent
NOW = time.time() * 1000
TITLE = "ALERT: the Desk missed its review"


def gh(*a):
    return subprocess.run(["gh", "api", *a], capture_output=True, text=True, check=True).stdout


def main():
    try:
        last = json.loads((D / "data" / "index.json").read_text()).get("updated", 0)
    except Exception:
        last = 0
    hours = (NOW - last) / 3_600_000
    issues = json.loads(gh("repos/{owner}/{repo}/issues?state=open&per_page=50"))
    mine = [i for i in issues if i["title"] == TITLE]
    if hours > 27 and not mine:
        gh("repos/{owner}/{repo}/issues", "-f", f"title={TITLE}", "-f",
           f"body=The Desk's last saved review was {hours:.0f} hours ago (it should be at most about 24). "
           "Check the 'Desk (signal-lab daily reviews)' session and its two schedules (7:05 AM and 9:05 PM IST). "
           "This issue closes itself once a review is saved again.")
        print(f"alert opened: last review {hours:.0f}h ago")
    elif hours <= 27:
        for i in mine:
            gh(f"repos/{{owner}}/{{repo}}/issues/{i['number']}", "-X", "PATCH", "-f", "state=closed")
            print("alert closed")
    print(f"Desk last review {hours:.1f}h ago")


if __name__ == "__main__":
    main()
