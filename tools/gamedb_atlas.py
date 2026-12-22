"""Game Search rows for the Atlas passive tree: data/atlasdata.json, from tools/build_atlasdata.py, into one category of
gamedb.json. tools/build_gamedb.py calls rows().

- Each notable and keystone is its own row, id atlas/<node id>.
- Small passives with the same tree, name and stats fold into one row that says how many are on the tree.
- The row's class names its tree: the Atlas tree or one of the six mechanic trees.

WORDS holds every word a card shows; the owner approves them."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import names  # noqa: E402 - after the path setup above
from gamedb_parts import make_row  # noqa: E402 - after the path setup above

GROUP = names.ATLAS_GROUP
KIND = {"keystone": "Keystone", "notable": "Notable", "passive": "Passive"}
RANK = {"keystone": 0, "notable": 1, "passive": 2}
WORDS = {"tree": "{tree} Tree", "kind": "Kind", "count": "On the tree", "flavor": "Flavor"}


def tags(rec):
    return ", ".join(dict.fromkeys(["atlas", "atlas passive", rec["tree"].lower(), KIND[rec["kind"]].lower()]))


def rows(ad):
    """atlasdata.json's data -> gamedb.json rows for the Atlas Passives category."""
    src, ver = ad.get("source") or "atlasdata.json", ad.get("game_version") or "?"
    trees = list(ad.get("trees") or ())
    folds, order = {}, []
    for rec in ad.get("nodes") or ():
        key = json.dumps([rec["tree"], rec["kind"], rec["name"], rec["stats"]], ensure_ascii=False)
        if key not in folds:
            folds[key] = {"rec": rec, "n": 0}
            order.append(key)
        folds[key]["n"] += 1
    out = []
    for key in order:
        rec, n = folds[key]["rec"], folds[key]["n"]
        parts = list(rec["stats"]) + [(WORDS["kind"], KIND[rec["kind"]]),
                                      (WORDS["count"], str(n) if n > 1 else ""),
                                      (WORDS["flavor"], rec.get("flavor") or "")]
        out.append(make_row(f"atlas/{rec['id']}", rec["name"], GROUP, WORDS["tree"].format(tree=rec["tree"]),
                            tags(rec), parts, src, ver))
        out[-1]["_sort"] = (trees.index(rec["tree"]) if rec["tree"] in trees else len(trees), RANK[rec["kind"]],
                            rec["name"].lower(), rec["id"])
    out.sort(key=lambda r: r["_sort"])
    for r in out:
        del r["_sort"]
    return out
