"""Passive history, owner 22 Dec 2026: every passive tree node's lines at each game version, into the newest snapshot,
so Game Search Compare shows Passives, Notable Passives, Keystones and Ascendancy Passives as they were in an older
league, the way it shows uniques.

    py tools/build_passhist.py <snapshot .json.gz> <Path of Building PoE2 checkout> [passivedata.json]

Reads each src/TreeData/<n_n>/tree.json up to the tree data/passivedata.json was built from, which stands for the
newest one, so the history matches Game Search's passive rows. Only nodes that changed, came later or are gone are
kept: soe2/core/passhist.py. The snapshot is written only when the history differs. PoB PoE2 is MIT; credit in
CREDITS.md. tools/update_game_data.py runs it on every data run, with the checkout it already has."""
import glob
import gzip
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2.core import passhist as PH  # noqa: E402 - after the path setup above
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above
import build_passivedata as BP  # noqa: E402 - after the path setup above
import gamedb_passives as GP  # noqa: E402 - after the path setup above

REPORT = (("notable", "notables"), ("keystone", "keystones"), ("asc_notable", "ascendancy notables"),
          ("asc_passive", "ascendancy passives"), ("passive", "small passives"))


def _read(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def trees(pob, pd):
    """[(folder, records)]: each older tree from the checkout, then passivedata's own as the newest."""
    top = PH._vkey(PH.tree_patch(pd["tree"]))
    out = []
    for p in sorted(glob.glob(os.path.join(pob, "src", "TreeData", "*", "tree.json"))):
        f = os.path.basename(os.path.dirname(p))
        if PH._vkey(PH.tree_patch(f)) < top:
            out.append((f, BP.build(_read(p), f)["nodes"]))
    return out + [(pd["tree"], pd["nodes"])]


def history(pob, pd):
    return PH.build(trees(pob, pd), GP.fold_ids(pd), group_of=GP.GROUP.get, class_of=GP.KIND.get)


def summary(hist):
    """"from 0.5.0 to 1.0.0: notables 243 changed, 156 new, 74 gone; ..." for the two newest trees."""
    ts = sorted(hist["trees"].values(), key=PH._vkey)
    if len(ts) < 2:
        return "one tree, nothing to compare"
    rows = PH.changes(hist, ts[-2], ts[-1], ts[-1]) + PH.gone(hist, ts[-2], ts[-1], ts[-1])
    parts = []
    for kind, word in REPORT:
        n = {s: sum(1 for r in rows if r["kind"] == kind and r["status"] == s) for s in ("Changed", "New", "Removed")}
        parts.append(f"{word} {n['Changed']} changed, {n['New']} new, {n['Removed']} gone")
    return f"from {ts[-2]} to {ts[-1]}: " + "; ".join(parts)


def refresh(snap_path, pob, pd_path=None):
    """The snapshot's passive history from the checkout. -> one line saying what was done."""
    pd = _read(pd_path or repo_file(ROOT, "passivedata.json"))
    hist = history(pob, pd)
    with gzip.open(snap_path, "rt", encoding="utf-8") as f:
        snap = json.load(f)
    said = f"{len(hist['nodes'])} nodes over trees {', '.join(hist['trees'])}, {summary(hist)}"
    if snap.get("passives") == hist:
        return f"{snap_path}: no change. {said}"
    snap["passives"] = hist
    with gzip.open(snap_path, "wt", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return f"Wrote {snap_path}: {said}"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2:
        print(__doc__)
        return 2
    print(refresh(argv[0], argv[1], argv[2] if len(argv) > 2 else None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
