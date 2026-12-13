"""Names that must never appear in the repo (owner, 2026-11-30). The list itself is kept outside git, on the
owner's PC (Desktop\\Builds\\private\\banned_names.txt: one name or phrase per line, # for comments), so this file
names none of them.

Run before every release (the release checklist does):
    python tools/check_banned.py --list <path to banned_names.txt>
Without a list (CI, another PC) it says so and passes. Every tracked text file is scanned, case ignored."""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = os.path.join(os.path.dirname(ROOT), "private", "banned_names.txt")
# Owner, 9 Dec 2026: the link allow lists may hold one forum's site address, in these two data files only.
DOMAIN_OK_IN = ("soe2/core/linkallow.py", "board/src/linkallow.js")
TEXT = (".py", ".md", ".txt", ".js", ".mjs", ".json", ".toml", ".yml", ".yaml", ".bat", ".sh", ".iss", ".html", ".csv")


def names(path):
    """utf-8-sig: a list saved on Windows with a BOM still reads its first name. strip() drops CRLF line ends."""
    with open(path, encoding="utf-8-sig") as f:
        return [ln.strip().lower() for ln in f if ln.strip() and not ln.strip().startswith("#")]


def _domain_only(low, w):
    """True when every hit of w on this line is part of a site address: w followed by a dot and a letter."""
    return w not in re.sub(re.escape(w) + r"\.[a-z]", "", low)


def files():
    r = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True)
    return [f for f in r.stdout.splitlines() if f.lower().endswith(TEXT)]


def main(argv):
    path = argv[argv.index("--list") + 1] if "--list" in argv else os.environ.get("SOE2_BANNED_NAMES") or DEFAULT
    if not os.path.exists(path):
        print("check_banned: no list on this PC - skipped (the release checklist runs it with the list)")
        return 0
    want = names(path)
    hits = []
    for rel in files():
        try:
            for i, line in enumerate(open(os.path.join(ROOT, rel), encoding="utf-8", errors="ignore"), 1):
                low = line.lower()
                for n_, w in enumerate(want, 1):
                    if w in low and not (rel in DOMAIN_OK_IN and _domain_only(low, w)):
                        hits.append(f"{rel}:{i}: banned name #{n_}")
        except OSError:
            continue
    for h in hits:
        print(h)
    print(f"check_banned: {len(hits)} hit(s)" if hits else f"check_banned: OK ({len(want)} names, {len(files())} files)")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
