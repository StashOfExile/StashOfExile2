"""Mod lines mapped by hand to a trade-site stat id: tools/learnedmods_src.json in, learnedmods.json out. A60, owner's A
12 Dec 2026.

    python3.12 tools/build_learnedmods.py [--src tools/learnedmods_src.json] [--out FILE]

Each line must look like a mod: short, plain characters, no links, no banned words. The app uses one only while its id
is in its trade list. Owner, 25 Dec 2026: the lines no longer come from players; tools/mod_watch.py finds them."""
import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above
from soe2.core.learnedmods import ID  # noqa: E402

MAX_MAP = 1000
SHAPE = re.compile(r"^[A-Za-z0-9 #%+\-.,'():/]{3,100}$")
LINK = re.compile(r"(?i)https?:|www\.|\.(com|net|org|gg|io|tv|ru|xyz)\b|discord")
WORD = re.compile(r"[A-Za-z]{3,}")


def banned(text):
    try:
        from soe2 import cleantext
        return bool(cleantext.problem(text))
    except Exception:                       # no word list here: hold the line back rather than ship it unchecked
        return True


def why_not(text):
    """None when a line can ship, else the reason it can't."""
    if not isinstance(text, str) or not SHAPE.match(text):
        return "not a mod's shape"
    if LINK.search(text):
        return "a link"
    if "#" not in text and not WORD.search(text):
        return "no number and no word"
    if banned(text):
        return "a banned word"
    return None


def learned(src):
    """{line: id} from MAIN's mappings: each must pass the same checks and have a stat id's shape."""
    out = {}
    for text, v in (src.get("map") or {}).items() if isinstance(src, dict) else []:
        sid = v.get("id") if isinstance(v, dict) else None
        if why_not(text) is None and isinstance(sid, str) and ID.match(sid) and len(out) < MAX_MAP:
            out[text] = sid
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(ROOT, "tools", "learnedmods_src.json"))
    ap.add_argument("--out", default=repo_file(ROOT, "learnedmods.json"))
    a = ap.parse_args(argv[1:])
    with open(a.src, encoding="utf-8") as f:
        src = json.load(f)
    from soe2.mods import norm
    mapped = {norm(t): sid for t, sid in learned(src).items()}
    out = {"version": 1, "map": dict(sorted(mapped.items()))}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=0, sort_keys=True)
        f.write("\n")
    print(f"learnedmods.json: {len(mapped)} mapped lines.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
