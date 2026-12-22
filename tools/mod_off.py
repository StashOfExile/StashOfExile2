"""Item modifiers the game no longer rolls, for Game Search. Worm, 22 Dec 2026: check what is marked against the patch
notes. 1.0 gave casters new spell damage and gem level modifiers; the old ones still showed as current.

Why they showed: a modifier the game retires stays in its files, with a spawn weight of 0 on every item. A modifier
with no weight is not always retired, since essences give some that never roll. So only one that had a weight in an
earlier version, and has none now, is called removed.

    carry(rows, old, start, version) -> {"name|text": patch it stopped rolling in}, for searchdata.json's "mods_off"

data/modoff.json is the start of the record, from RePoE's history. Each daily run carries it on in searchdata.json.

    py tools/mod_off.py --history <full clone of RePoE poe2>     rebuild data/modoff.json"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above
from soe2.core.removed import MODIFIERS, ROLLS, mod_key  # noqa: E402 - after the path setup above
from gem_off import patch_of  # noqa: E402 - after the path setup above

SEED = "modoff.json"


def rolling(rows):
    """(keys that roll on something, keys that roll on nothing). A key on both lists rolls."""
    live, dead = set(), set()
    for r in rows:
        if r[1] == MODIFIERS:
            (live if ROLLS in (r[4] or "") else dead).add(mod_key(r[0], r[4]))
    return live, dead - live


def seed(root=ROOT):
    try:
        with open(repo_file(root, SEED), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"off": {}}


def carry(rows, old, start, version):
    """old: the searchdata.json before this build. One that rolled in it and rolls on nothing now stopped rolling in
    this version. One that rolls again leaves the record."""
    was = {**(start.get("off") or {}), **((old or {}).get("mods_off") or {})}
    before, _none = rolling((old or {}).get("rows") or [])
    _live, dead = rolling(rows)
    return {k: was.get(k) or version for k in sorted(dead) if k in was or k in before}


def from_history(clone):
    """Every version RePoE has of mods.json -> the seed file's data."""
    import searchdata_repoe as SR

    def git(*a):
        return subprocess.run(["git", "-C", clone, *a], capture_output=True, check=False).stdout.decode("utf-8")
    seen, last, mods = [], {}, {}
    for c in git("log", "--reverse", "--format=%H", "--", "version.txt").split():
        ver, raw = git("show", f"{c}:version.txt").strip(), git("show", f"{c}:data/mods.json")
        if not ver or not raw:
            continue
        mods = json.loads(raw)
        seen.append(patch_of(ver))
        for mid, m in mods.items():
            if SR.rolls_on(m):
                last[mid] = len(seen) - 1
    rows = SR.mod_rows_of(mods)
    _live, dead = rolling([r for r, _mid in rows])
    off = {}
    for r, mid in rows:
        k = mod_key(r[0], r[4])
        if k in dead and mid in last:
            off[k] = max(off.get(k, -1), last[mid])
    return {"source": "RePoE's history of mods.json, " + git("rev-parse", "--short", "HEAD").strip(),
            "off": {k: seen[min(i + 1, len(seen) - 1)] for k, i in sorted(off.items())}}


def main(argv):
    if "--history" in argv:
        out = from_history(argv[argv.index("--history") + 1])
        with open(os.path.join(ROOT, "data", SEED), "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print(f"{SEED}: {len(out['off'])} modifiers that no longer roll")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
