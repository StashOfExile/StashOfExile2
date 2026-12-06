"""Forget where the app window was, so the next start is a first start's place (test builds: r112).

    py tools\\reset_window_place.py testdata               (the test build's data folder; close the app first)
    py tools\\reset_window_place.py testdata --whats-new   (also shows What's new again on the next start)

Removes "main_window" (and with --whats-new, "seen_version") from that folder's settings.json and keeps a copy
as settings.json.bak. Nothing else changes."""
import json
import os
import shutil
import sys


def main(folder, whats_new=False):
    p = os.path.join(folder, "settings.json")
    if not os.path.exists(p):
        print("No settings.json in", folder)
        return 1
    with open(p, encoding="utf-8") as f:
        s = json.load(f)
    keys = ["main_window"] + (["seen_version"] if whats_new else [])
    if not any(k in s for k in keys):
        print("Nothing to forget.")
        return 0
    shutil.copy(p, p + ".bak")
    for k in keys:
        s.pop(k, None)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=1)
    print("Done. The next start opens the window in the middle of the game's monitor.")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sys.exit(main(args[0] if args else "testdata", "--whats-new" in sys.argv))
