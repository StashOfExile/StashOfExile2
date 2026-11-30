"""Board usage: today's and the last 7 days' Worker requests and D1 rows read and written, against the Free plan.

    set CF_ACCOUNT_ID=...                 (Cloudflare dashboard, right column)
    set CF_ANALYTICS_TOKEN=...            (a token with only "Account Analytics: Read")
    py board_usage.py

The token is read from the environment only and never written anywhere. Exit code 0 under 70% of every limit,
1 at 70% or more, 2 when Cloudflare didn't answer. The daily GitHub job (board-usage.yml) runs it: at 70% or more its
run fails, and GitHub emails the repository's owner about a failed scheduled run (on by default), with the line
"Board usage at N% ..." (90% says so too). That is the alert: it works on the Free plan with nothing to set up.
"""
import datetime as dt
import json
import os
import sys
import urllib.request

WORKER = "soe2-board"
DATABASE_ID = "2aaaef50-654b-443a-bb29-d781a1e53172"
LIMITS = {"requests": 100_000, "rows read": 5_000_000, "rows written": 100_000}   # Workers Free, per day (UTC)
WARN, ALARM = 0.70, 0.90

QUERY = """query ($acc: String!, $since: Date!, $worker: String!, $db: String!) {
  viewer { accounts(filter: {accountTag: $acc}) {
    workers: workersInvocationsAdaptive(limit: 100, filter: {date_geq: $since, scriptName: $worker}) {
      sum { requests errors } dimensions { date } }
    d1: d1AnalyticsAdaptiveGroups(limit: 100, filter: {date_geq: $since, databaseId: $db}) {
      sum { rowsRead rowsWritten } dimensions { date } }
  } } }"""


def fetch(acc, token, since):
    body = json.dumps({"query": QUERY, "variables": {"acc": acc, "since": since, "worker": WORKER, "db": DATABASE_ID}})
    req = urllib.request.Request("https://api.cloudflare.com/client/v4/graphql", data=body.encode(),
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors"):
        raise RuntimeError("; ".join(e.get("message", "?") for e in out["errors"]))
    return out["data"]["viewer"]["accounts"][0]


def days(acc):
    """{date: {"requests", "rows read", "rows written"}}"""
    out = {}
    for r in acc.get("workers") or []:
        out.setdefault(r["dimensions"]["date"], {})["requests"] = out.get(r["dimensions"]["date"], {}).get("requests", 0) + r["sum"]["requests"]
    for r in acc.get("d1") or []:
        d = out.setdefault(r["dimensions"]["date"], {})
        d["rows read"] = d.get("rows read", 0) + r["sum"]["rowsRead"]
        d["rows written"] = d.get("rows written", 0) + r["sum"]["rowsWritten"]
    return out


def table(by_day):
    lines = ["| Day (UTC) | Requests | Rows read | Rows written | Highest |", "|---|---|---|---|---|"]
    worst = 0.0
    for day in sorted(by_day, reverse=True):
        d = by_day[day]
        share = max(d.get(k, 0) / v for k, v in LIMITS.items())
        worst = max(worst, share) if day == max(by_day) else worst
        mark = " ⚠ over 70%" if share >= WARN else ""
        lines.append(f"| {day} | {d.get('requests', 0):,} | {d.get('rows read', 0):,} | {d.get('rows written', 0):,} "
                     f"| {share:.0%}{mark} |")
    lines.append(f"\nFree plan per day: {LIMITS['requests']:,} requests, {LIMITS['rows read']:,} rows read, "
                 f"{LIMITS['rows written']:,} rows written. Today counts until 00:00 UTC.")
    return "\n".join(lines), worst


def main():
    acc, token = os.environ.get("CF_ACCOUNT_ID", ""), os.environ.get("CF_ANALYTICS_TOKEN", "")
    if not acc or not token:                    # (not set up yet: no red run, no email every day)
        print("::notice title=Board usage::Not set up yet: add the CF_ACCOUNT_ID and CF_ANALYTICS_TOKEN secrets.")
        return 0
    since = (dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=7)).isoformat()
    try:
        text, worst = table(days(fetch(acc, token, since)))
    except Exception as e:                      # noqa: BLE001 - any failure is reported, never hidden
        print(f"Cloudflare didn't answer: {e}")
        return 2
    print(text)
    if worst >= WARN:                           # the line the failed run's email and page show
        level = "over 90%" if worst >= ALARM else "over 70%"
        print(f"::error title=Board usage {level}::Board usage at {worst:.0%} of a Free plan limit today "
              f"(stays on Free until 100%; at 90% move a fix forward or plan Workers Paid).")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("## Board usage\n\n" + text + "\n")
    return 1 if worst >= WARN else 0


if __name__ == "__main__":
    sys.exit(main())
