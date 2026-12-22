"""Alarm for silent failures, run by every tick. If the fund manager has not filed a review for more than 27 hours (it
files one every evening), open a GitHub issue, which GitHub emails to the repository owner, and close it once reviews
resume. Meanwhile the fund follows the last plan until it is 50 hours old, then flies on the autopilot."""
import json
import subprocess
import time
from pathlib import Path

D = Path(__file__).resolve().parent
NOW = time.time() * 1000
TITLE = "ALERT: the fund manager missed its review"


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
           f"body=The fund manager's last filed review was {hours:.0f} hours ago (it should be at most about 24). The fund follows "
           "the last plan until it is 50 hours old, then flies on the autopilot. Check the 'Desk (signal-lab daily reviews)' session and its 9:05 PM IST "
           "schedule. This issue closes itself once a review is filed again.")
        print(f"alert opened: last review {hours:.0f}h ago")
    elif hours <= 27:
        for i in mine:
            gh(f"repos/{{owner}}/{{repo}}/issues/{i['number']}", "-X", "PATCH", "-f", "state=closed")
            print("alert closed")
    print(f"last review {hours:.1f}h ago")


if __name__ == "__main__":
    main()
