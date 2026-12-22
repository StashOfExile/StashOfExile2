"""A133, Worm, 22 Dec 2026: the daily game data job tells Worm in Discord when an item went missing from the game files
or took a new name. It says nothing on a day when neither happened.

It reads the GONE and RENAMED lines tools/update_game_data.py writes in _update_report.md, only what is new in this
run, and posts with the DISCORD_WEBHOOK secret, as tools/league_watch.py does. It never fails the job.

    python tools/gone_watch.py [report file]"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import league_watch  # noqa: E402 - after the path setup above

SHOWN = 15


def found(report):
    """-> (gone, renamed), each the report's words after its mark, once per item."""
    out = {"GONE": [], "RENAMED": []}
    for line in report.splitlines():
        for mark, got in out.items():
            if line.startswith(f"  - {mark} "):
                what = line.split(": ", 1)[-1].strip()
                if what not in got:
                    got.append(what)
    return out["GONE"], out["RENAMED"]


def _part(head, names):
    if not names:
        return []
    more = [f"and {len(names) - SHOWN} more"] if len(names) > SHOWN else []
    return [f"{head}: {len(names)}"] + [f"- {n}" for n in names[:SHOWN]] + more


def alert(report):
    """-> the message, or "" when nothing went missing and nothing was renamed."""
    gone, ren = found(report)
    if not gone and not ren:
        return ""
    return "\n".join(["SoE2 game data job: the new data waits for your look."] + _part("No longer in the game files", gone) +
                     _part("Renamed", ren) + ["The pull request is Game data update: "
                                              "https://github.com/StashOfExile/StashOfExile2/pulls"])


def main(argv):
    path = argv[0] if argv else os.path.join(ROOT, "_update_report.md")
    try:
        with open(path, encoding="utf-8") as f:
            text = alert(f.read())
    except OSError:
        print("No report to read.")
        return 0
    if text:
        league_watch.post(text)
    else:
        print("Nothing went missing, nothing was renamed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
