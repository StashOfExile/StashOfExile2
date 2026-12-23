"""Build data/atlasdata.json: every Atlas passive tree node that has stats, from the RePoE export of Path of Exile 2's
game files, passive_skill_trees/Atlas.json. The Atlas tree and the six mechanic trees, each node once.

    py tools/build_atlasdata.py <RePoE poe2 data folder> [out file]

The file is a build input: tools/build_gamedb.py turns it into Game Search rows, through tools/gamedb_atlas.py. It
stays in the project and is never packed. Generated: never edit it by hand. RePoE is credited in CREDITS.md; the data
belongs to Grinding Gear Games. Left out: the seven start nodes, which have no stats. data/atlas_trees, which Farming
Strategies draws, keeps its own files and is not changed here."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above
from build_atlastrees import NAMES, TREES, clean, version  # noqa: E402 - after the path setup above

SCHEMA = 1
SOURCE = "RePoE export of Path of Exile 2, passive_skill_trees/Atlas.json"
MAIN_TREE = "Atlas"                                   # the nodes with no sub-tree: the Atlas tree itself
TREE_NAME = {sub: NAMES[key] for key, (sub, _start) in TREES.items()}
KINDS = ("passive", "notable", "keystone")


def kind_of(p):
    """The node's kind, or None for a start node."""
    if p.get("is_atlas_root"):
        return None
    if p.get("is_keystone"):
        return "keystone"
    return "notable" if p.get("is_notable") else "passive"


def stat_lines(p):
    """The node's stat text, one line per stat. A line break inside a stat is the game's wrap, so it becomes a space."""
    return [" ".join(clean(t).split()) for t in p.get("stat_text") or () if clean(t)]


def record(h, p):
    k = kind_of(p)
    name, stats = clean(p.get("name")), stat_lines(p)
    if not k or not name or not stats or name.startswith("[DNT"):
        return None
    sub = (p.get("atlas_subtree") or {}).get("id")
    rec = {"id": int(h), "game_id": p.get("id") or "", "name": name, "kind": k,
           "tree": TREE_NAME.get(sub, sub) if sub else MAIN_TREE, "stats": stats}
    flavor = clean(p.get("flavour_text"))
    if flavor:
        rec["flavor"] = flavor
    return rec


def build(tree, ver="", source=SOURCE):
    """tree: Atlas.json as read. -> atlasdata.json's data."""
    passives = {str(k): v for k, v in (tree.get("passives") or {}).items() if isinstance(v, dict)}
    nodes = [r for r in (record(h, p) for h, p in sorted(passives.items(), key=lambda kv: int(kv[0]))) if r]
    trees = [MAIN_TREE] + [TREE_NAME[sub] for sub, _start in TREES.values()]
    return {"version": SCHEMA, "game_version": ver or "?", "source": source, "trees": trees,
            "counts": {"source_nodes": len(passives), "starts": sum(1 for p in passives.values() if p.get("is_atlas_root")),
                       "kinds": {k: sum(1 for n in nodes if n["kind"] == k) for k in KINDS},
                       "trees": {t: sum(1 for n in nodes if n["tree"] == t) for t in trees}},
            "nodes": nodes}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__)
        return 2
    path = os.path.join(argv[0], "passive_skill_trees", "Atlas.json")
    if not os.path.isfile(path):
        print(f"no passive_skill_trees/Atlas.json under {argv[0]}")
        return 1
    out = argv[1] if len(argv) > 1 else repo_file(ROOT, "atlasdata.json")
    with open(path, encoding="utf-8") as f:
        data = build(json.load(f), version(argv[0]))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"atlasdata.json: {len(data['nodes'])} nodes, game version {data['game_version']}, {data['counts']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
