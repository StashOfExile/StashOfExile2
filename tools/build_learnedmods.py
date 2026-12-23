"""Mods players' apps couldn't match: the board's list in, learnedmods.json out. A60, owner's A 12 Dec 2026.

    python3.12 tools/build_learnedmods.py [--board FILE | --fetch] [--src tools/learnedmods_src.json] [--out FILE]

The board's GET /mods/unmatched lists a line once 2 or more installs sent it. That text comes from players, so it is
untrusted: only lines shaped like a mod get through, short, plain characters, no links, no banned words, at most
MAX_NEW a run, parsed as JSON data only. No install ids are on the route or in any output.

learnedmods.json holds only the lines MAIN mapped by hand in tools/learnedmods_src.json, each to a trade-site stat id;
the app uses one only while that id is in its trade list. Board lines with no mapping yet are printed as NEW lines,
which the data PR's report lists for MAIN to map."""
import argparse
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above
from soe2.core.learnedmods import ID  # noqa: E402

BOARD = "https://soe2-board.stashofexile2.workers.dev/mods/unmatched"
MAX_BYTES = 1024 * 1024
MAX_NEW = 200
MAX_MAP = 1000
SHAPE = re.compile(r"^[A-Za-z0-9 #%+\-.,'():/]{3,100}$")
LINK = re.compile(r"(?i)https?:|www\.|\.(com|net|org|gg|io|tv|ru|xyz)\b|discord")
WORD = re.compile(r"[A-Za-z]{3,}")


def fetch(url=BOARD, timeout=10):
    if not url.startswith("https://soe2-board.stashofexile2.workers.dev/"):
        raise ValueError("only our own board is read")
    req = urllib.request.Request(url, headers={"User-Agent": "StashOfExile2 data job (stashofexile@gmail.com)"})
    # bandit B310 asks which schemes urlopen may open: the check above allows our board's https address only
    with urllib.request.urlopen(req, timeout=timeout) as r:  # nosec B310
        body = r.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("the board's answer is over 1 MB")
    return json.loads(body.decode("utf-8"))


def banned(text):
    try:
        from soe2 import cleantext
        return bool(cleantext.problem(text))
    except Exception:                       # no word list here: hold the line back rather than ship it unchecked
        return True


def why_not(text):
    """None when a board line can be listed, else the reason it's dropped."""
    if not isinstance(text, str) or not SHAPE.match(text):
        return "not a mod's shape"
    if LINK.search(text):
        return "a link"
    if "#" not in text and not WORD.search(text):
        return "no number and no word"
    if banned(text):
        return "a banned word"
    return None


def board_lines(data):
    """(lines that pass, {reason: count}) from the board's answer, at most MAX_NEW."""
    rows = data.get("unmatched") if isinstance(data, dict) else None
    out, drops = [], {}
    for r in rows if isinstance(rows, list) else []:
        text = r.get("text") if isinstance(r, dict) else None
        n = r.get("n") if isinstance(r, dict) else None
        reason = why_not(text) or (None if isinstance(n, int) and n >= 2 else "fewer than 2 installs")
        if reason:
            drops[reason] = drops.get(reason, 0) + 1
        elif len(out) < MAX_NEW:
            out.append(text.strip())
        else:
            drops["over the cap"] = drops.get("over the cap", 0) + 1
    return out, drops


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
    ap.add_argument("--board")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--src", default=os.path.join(ROOT, "tools", "learnedmods_src.json"))
    ap.add_argument("--out", default=repo_file(ROOT, "learnedmods.json"))
    a = ap.parse_args(argv[1:])
    with open(a.src, encoding="utf-8") as f:
        src = json.load(f)
    from soe2.mods import norm
    mapped = {norm(t): sid for t, sid in learned(src).items()}
    data = {}
    if a.board:
        with open(a.board, encoding="utf-8") as f:
            data = json.load(f)
    elif a.fetch:
        try:
            data = fetch()
        except (OSError, ValueError) as e:
            print(f"the board's list couldn't be read: {type(e).__name__}")
    lines, drops = board_lines(data)
    out = {"version": 1, "map": dict(sorted(mapped.items()))}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=0, sort_keys=True)
        f.write("\n")
    print(f"learnedmods.json: {len(mapped)} mapped lines. Board: {len(lines)} lines listed, dropped {drops or 'none'}.")
    for t in lines:
        if norm(t) not in mapped:
            print(f"NEW unknown mod from players, not mapped yet: {t}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
