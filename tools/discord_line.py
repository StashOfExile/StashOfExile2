"""A144, Worm, 23 Dec 2026: a GitHub job says one line in Discord: what happened and its link. Used by game-data.yml and
alerts.yml, so a red run or an update that waits for Worm is never seen only on GitHub.

    python tools/discord_line.py "Game data update waits for your look" <link>

The link must be on the project's GitHub page. Anything else in the words, such as a run's name, is cut to one line."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import league_watch  # noqa: E402 - after the path setup above

LINK = re.compile(r"https://github\.com/StashOfExile/StashOfExile2(?:/[\w./#-]*)?")


def line(words, link):
    """-> the message, or "" when there are no words or the link leads elsewhere."""
    words = re.sub(r"[^\w .,:;'()&+#/-]", "", " ".join(str(words or "").split()))[:200].strip()
    return f"SoE2: {words}. {link}" if words and LINK.fullmatch(link or "") else ""


def main(argv):
    text = line(argv[0], argv[1]) if len(argv) == 2 else ""
    if not text:
        print("Needs the words and a link to the project on GitHub.")
        return 1
    league_watch.post(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
