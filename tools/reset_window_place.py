"""Forget where the app window was, so the next start is a first start's place (test builds: r112).

    py tools\\reset_window_place.py testdata      (the test build's data folder; close the app first)

Removes "main_window" from that folder's settings.json and keeps a copy as settings.json.bak. Nothing else changes."""
import json
import os
import shutil
import sys


def main(folder):
    p = os.path.join(folder, "settings.json")
    if not os.path.exists(p):
        print("No settings.json in", folder)
        return 1
    with open(p, encoding="utf-8") as f:
        s = json.load(f)
    if "main_window" not in s:
        print("Nothing to forget: no saved window place.")
        return 0
    shutil.copy(p, p + ".bak")
    s.pop("main_window")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=1)
    print("Done. The next start opens the window in the middle of the game's monitor.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "testdata"))
