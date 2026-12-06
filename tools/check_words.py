"""Words the owner never wants anywhere: app text, code comments, docs, tests and data the repo writes.

3.4.1 owner: never "at once" - write "immediately", or "at the same time" for many things together.
Owner, 6 Dec: never "like <a site>" - the app never compares itself to another tool.

    python tools/check_words.py      (exit 1 and a list when one turns up)

Game data copied from outside sources (searchdata.json and the other bundled exports) is left alone: it isn't ours."""
import os
import re
import subprocess
import sys

BANNED = [(re.compile(r"\bat once\b", re.I), 'write "immediately", or "at the same time" for many things together'),
          (re.compile(r"\blike [\w-]+\.(?:re|com|net|io|gg|tw|org|ninja|app|dev)\b", re.I),
           'say what it does; never compare the app to another tool or site')]
SKIP = {"searchdata.json", "gamedata.json", "gamedb.json", "uniquedata.json", "regexdata.json", "anointdata.json",
        "bossdata.json", "weightdata.json", "atlasmasters.json", "gamedb_hide.json", "modlists.json",
        "tools/check_words.py", "tools/check_ui_text.py"}
TEXT = (".py", ".md", ".txt", ".js", ".mjs", ".json", ".toml", ".yml", ".yaml", ".bat", ".sh", ".iss", ".spec", ".html")


def tracked(root):
    out = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True, text=True).stdout.split("\n")
    return [f for f in out if f and f.endswith(TEXT) and os.path.basename(f) not in SKIP and f not in SKIP]


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    bad = []
    for f in tracked(root):
        try:
            with open(os.path.join(root, f), encoding="utf-8") as fh:
                for n, line in enumerate(fh, 1):
                    for rx, fix in BANNED:
                        if rx.search(line):
                            bad.append(f"{f}:{n}: {fix}")
        except (OSError, UnicodeDecodeError):
            continue
    for b in bad:
        print(b)
    print(f"check_words: {len(bad)} banned word{'s' if len(bad) != 1 else ''}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
