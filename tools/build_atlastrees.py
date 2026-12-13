"""Build data/atlas_trees/<key>.json - the six mechanic Atlas trees that Farming Strategies draws - from the RePoE
export of Path of Exile 2's game files: the data folder's passive_skill_trees/Atlas.json, version.txt beside or above it.

    py tools/build_atlastrees.py path\\to\\repoe2\\data [out folder]

One file per tree. Each node keeps only what the view needs: its game id, name, stat text, size, position, the
nodes it links to and, for a curved link, the circle it runs on. Positions are in the game's own tree units with the tree's start node at 0, 0. Icons, frames and
backgrounds are left out: the app draws plain shapes. Nothing comes from a website. When the trees change, rerun this
and commit the new files; the app reads nothing else about the trees."""
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(ROOT), "repoe2", "data")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "data", "atlas_trees")
FORMAT = 1
# key: the game's sub-tree id, the start node's id. The game calls the Temple's tree Incursion.
TREES = {"ritual": ("Ritual", "AtlasRitualStart"),
         "delirium": ("Delirium", "AtlasDeliriumStart"),
         "breach": ("Breach", "AtlasBreachStart"),
         "abyss": ("Abyss", "AtlasAbyssStart"),
         "expedition": ("Expedition", "AtlasExpeditionStart"),
         "temple": ("Incursion", "AtlasIncursionStart_")}
NAMES = {"ritual": "Ritual", "delirium": "Delirium", "breach": "Breach", "abyss": "Abyss",
         "expedition": "Expedition", "temple": "Temple"}


def clean(s):
    """Game markup to plain text: [Key|Shown words] -> Shown words, [Word] -> Word."""
    s = re.sub(r"\[([^\]|]*)\|([^\]]*)\]", r"\2", s or "")
    s = re.sub(r"\[([^\]]*)\]", r"\1", s)
    return re.sub(r"<[^>]*>|[{}]", "", s).replace("\r", "").strip()


def version(src):
    for d in (src, os.path.dirname(src.rstrip("/\\"))):
        p = os.path.join(d, "version.txt")
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                return f.read().strip()
    return ""


def placed(tree):
    """hash -> (x, y, group center x, group center y, orbit radius) for every node in the graph."""
    per, radii = tree["skills_per_orbit"], tree["orbit_radii"]
    out = {}
    for g in tree["groups"]:
        for n in g["passives"]:
            orbit = n["radius"]
            r = radii[orbit]
            a = 2 * math.pi * n["position_clockwise"] / max(1, per[orbit])
            out[n["hash"]] = (g["x"] + r * math.sin(a), g["y"] - r * math.cos(a), g["x"], g["y"], r)
    return out


def links(tree):
    """Undirected links: hash -> set of hashes; and curves: (from, to) -> the game's spline value for that link."""
    out, curves = {}, {}
    for g in tree["groups"]:
        for n in g["passives"]:
            for i, o in enumerate(n["connections"]):
                out.setdefault(n["hash"], set()).add(o)
                out.setdefault(o, set()).add(n["hash"])
                sp = n["splines"][i] if i < len(n["splines"]) else 0
                if sp and abs(sp) < len(tree["orbit_radii"]):
                    curves[(n["hash"], o)] = sp
    return out, curves


def arc(pos, a, b, spline, radii):
    """The circle a curved link runs on, as [center x, center y, radius] in game units, or None for a straight one.
    A spline value picks an orbit radius, its sign the side of the center: positive puts the center on the left of
    the line from a to b with screen y down, so the curve bows to the right, as the game draws it. Two nodes on one
    orbit of one group with no spline curve around the group's center."""
    ax, ay, gax, gay, ra = pos[a]
    bx, by, gbx, gby, rb = pos[b]
    if not spline:
        if ra > 0 and ra == rb and (gax, gay) == (gbx, gby):
            return [gax, gay, ra]
        return None
    r = radii[abs(spline)]
    dx, dy = bx - ax, by - ay
    d = math.hypot(dx, dy)
    if d == 0 or r < d / 2:
        return None
    h = math.sqrt(r * r - (d / 2) ** 2)
    nx, ny = dy / d, -dx / d
    side = 1 if spline > 0 else -1
    return [(ax + bx) / 2 + side * h * nx, (ay + by) / 2 + side * h * ny, r]


def kind(p):
    if p.get("is_atlas_root"):
        return "start"
    return "notable" if p.get("is_notable") or p.get("is_keystone") else "small"


def build_one(tree, sub, root_id, pos, lk, curves):
    passives = tree["passives"]
    mine = {int(h): p for h, p in passives.items()
            if (p.get("atlas_subtree") or {}).get("id") == sub}
    root = next(h for h, p in mine.items() if p["id"] == root_id)
    rx, ry = pos[root][0], pos[root][1]
    nodes = []
    for h in sorted(mine):
        p = mine[h]
        x, y, gx, gy, r = pos[h]
        arcs = {}
        for o in sorted(lk.get(h, ())):
            c = arc(pos, h, o, curves.get((h, o), 0), tree["orbit_radii"]) if o in mine and (o, h) not in curves \
                else None
            if c:
                arcs[str(o)] = [round(c[0] - rx, 1), round(c[1] - ry, 1), round(c[2], 1)]
        node = {"id": str(h), "game_id": p["id"], "name": clean(p.get("name")) or "",
                "stats": [clean(t) for t in p.get("stat_text") or [] if clean(t)],
                "kind": kind(p), "x": round(x - rx, 1), "y": round(y - ry, 1),
                "connections": sorted(str(o) for o in lk.get(h, ()) if o in mine)}
        if arcs:
            node["arcs"] = arcs
        nodes.append(node)
    return str(root), nodes


def main():
    with open(os.path.join(SRC, "passive_skill_trees", "Atlas.json"), encoding="utf-8") as f:
        tree = json.load(f)
    pos, (lk, curves) = placed(tree), links(tree)
    os.makedirs(OUT, exist_ok=True)
    ver = version(SRC)
    for key, (sub, root_id) in TREES.items():
        root, nodes = build_one(tree, sub, root_id, pos, lk, curves)
        doc = {"format": FORMAT, "key": key, "name": NAMES[key], "game_tree": sub, "root": root,
               "game_version": ver, "source": "RePoE export of Path of Exile 2, passive_skill_trees/Atlas.json",
               "nodes": nodes}
        with open(os.path.join(OUT, f"{key}.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print(f"{key}: {len(nodes)} nodes")


if __name__ == "__main__":
    main()
