"""Build data/atlas_trees/genesis.json - the Genesis Tree, Breach's crafting tree at the Monastery - from the RePoE export of
Path of Exile 2's game files: passive_skill_trees/BrequelTree.json, its words from stat_translations/
stat_descriptions.json, version.txt beside or above the data folder.

    py tools/build_genesistree.py path\\to\\repoe2\\data [out file]

The same node format as tools/build_atlastrees.py, so soe2/ui/atlastree.py draws it: game id, name, stat text, size,
position, links and, for a curved link, the circle it runs on. The tree has five start nodes, one per Womb; all five
are "start", the first is the root. Positions are in the game's own tree units around the five starts' middle. Icons,
frames and backgrounds are left out. Nothing comes from a website."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_atlastrees as BA  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(ROOT), "repoe2", "data")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "data", "atlas_trees", "genesis.json")
FORMAT = 1
KEY, NAME = "genesis", "Genesis Tree"
HANDLERS = {"negate": lambda v: -v, "divide_by_one_hundred": lambda v: v / 100,
            "divide_by_ten_0dp": lambda v: v / 10, "milliseconds_to_seconds": lambda v: v / 1000,
            "per_minute_to_per_second": lambda v: v / 60, "times_one_point_five": lambda v: v * 1.5,
            "double": lambda v: v * 2}


def _num(v):
    return str(int(v)) if float(v).is_integer() else f"{v:.2f}".rstrip("0").rstrip(".")


def _fits(cond, v):
    lo, hi, neg = cond.get("min"), cond.get("max"), cond.get("negated")
    ok = (lo is None or v >= lo) and (hi is None or v <= hi)
    return not ok if neg else ok


def translate(stats, table):
    """{stat id: value} -> the game's lines. table: stat id -> its stat_descriptions entry. A stat with no words is
    left out; each entry is written once, with every one of its ids' values."""
    out, done = [], set()
    for sid in stats:
        e = table.get(sid)
        if e is None or id(e) in done:
            continue
        done.add(id(e))
        vals = [stats.get(i, 0) for i in e["ids"]]
        for v in e.get("English") or []:
            if not all(_fits(c, x) for c, x in zip(v.get("condition") or [], vals)):
                continue
            text = v["string"]
            for i, (fmt, x) in enumerate(zip(v.get("format") or [], vals)):
                for h in (v.get("index_handlers") or [[]] * len(vals))[i] or []:
                    x = HANDLERS.get(h, lambda y: y)(x)
                shown = "" if fmt == "ignore" else fmt.replace("#", _num(x))
                text = text.replace("{%d}" % i, shown)
            out.append(BA.clean(text))
            break
    return [t for t in out if t]


def stat_table(src):
    with open(os.path.join(src, "stat_translations", "stat_descriptions.json"), encoding="utf-8") as f:
        rows = json.load(f)
    return {i: e for e in rows for i in e.get("ids") or []}


def build(tree, table):
    pos, (lk, curves) = BA.placed(tree), BA.links(tree)
    roots = [int(r) for r in tree.get("roots") or []]
    cx = sum(pos[r][0] for r in roots) / len(roots)
    cy = sum(pos[r][1] for r in roots) / len(roots)
    mine = {int(h): p for h, p in tree["passives"].items()}
    nodes = []
    for h in sorted(mine):
        p = mine[h]
        x, y, _gx, _gy, _r = pos[h]
        arcs = {}
        for o in sorted(lk.get(h, ())):
            c = BA.arc(pos, h, o, curves.get((h, o), 0), tree["orbit_radii"]) if o in mine and (o, h) not in curves \
                else None
            if c:
                arcs[str(o)] = [round(c[0] - cx, 1), round(c[1] - cy, 1), round(c[2], 1)]
        node = {"id": str(h), "game_id": p["id"], "name": BA.clean(p.get("name")) or "",
                "stats": translate(p.get("stats") or {}, table),
                "kind": "start" if h in roots else "notable" if p.get("is_notable") or p.get("is_keystone")
                else "small", "x": round(x - cx, 1), "y": round(y - cy, 1),
                "connections": sorted(str(o) for o in lk.get(h, ()) if o in mine)}
        if arcs:
            node["arcs"] = arcs
        nodes.append(node)
    return str(roots[0]), nodes


def main():
    with open(os.path.join(SRC, "passive_skill_trees", "BrequelTree.json"), encoding="utf-8") as f:
        tree = json.load(f)
    root, nodes = build(tree, stat_table(SRC))
    doc = {"format": FORMAT, "key": KEY, "name": NAME, "game_tree": tree.get("title") or NAME, "root": root,
           "game_version": BA.version(SRC),
           "source": "RePoE export of Path of Exile 2, passive_skill_trees/BrequelTree.json", "nodes": nodes}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    starts = sum(1 for n in nodes if n["kind"] == "start")
    print(f"{KEY}: {len(nodes)} nodes, {starts} starts, {len(nodes) - starts} points")


if __name__ == "__main__":
    main()
