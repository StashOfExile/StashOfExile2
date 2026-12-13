"""README.md matches the app (n20261209f, n20261209g owner):
  * its Keyboard shortcuts table is the one tools/build_readme_keys.py makes from the app's own key list;
  * its Contents line links every ## section, in order, and nothing else.
Run: python tools/check_readme_keys.py   (exit 1 says what differs and how to fix it)."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_readme_keys as B   # noqa: E402

CONTENTS = "**Contents:**"


def slug(heading):
    """GitHub's anchor for a heading: lower case, spaces to hyphens, punctuation and symbols dropped."""
    s = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return s.strip().replace(" ", "-")


def anchors(text):
    """The anchor of each ## section, in order. An <a id="x"></a> on the heading's line above wins."""
    out, prev = [], ""
    for line in text.splitlines():
        if line.startswith("## "):
            m = re.fullmatch(r'<a id="([\w-]+)"></a>', prev.strip())
            out.append(m.group(1) if m else slug(line[3:]))
        prev = line
    return out


def contents(text):
    """The anchors the Contents line links, in order, or None without one."""
    line = next((ln for ln in text.splitlines() if ln.startswith(CONTENTS)), None)
    return None if line is None else re.findall(r"\]\(#([\w-]+)\)", line)


def problems(text):
    out = []
    have = B.current(text)
    if have is None:
        out.append(f"README.md has no {B.START} ... {B.END} markers around its Keyboard shortcuts table")
    elif have != B.block():
        out.append("README.md's Keyboard shortcuts differ from the app's key list: run python tools/build_readme_keys.py")
    links = contents(text)
    if links is None:
        out.append(f"README.md has no {CONTENTS} line")
    elif links != anchors(text):
        out.append(f"README.md's Contents line links {links}, its sections are {anchors(text)}")
    return out


def main():
    with open(B.README, encoding="utf-8") as f:
        text = f.read()
    bad = problems(text)
    for p in bad:
        print("FAIL", p)
    if not bad:
        print("check_readme_keys: README Contents and Keyboard shortcuts match")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
