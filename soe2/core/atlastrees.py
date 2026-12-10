"""The six mechanic Atlas trees, read from data/atlas_trees/<key>.json, which tools/build_atlastrees.py builds from the
RePoE export. No UI code here. When the trees change, only those files change.

A strat saves the nodes it uses as {"atlas_trees": {tree key: [node id, ...]}}; ids are the game's node hashes as text.
A missing or broken file reads as no tree: the caller hides the tree, and the bug log gets the code place only."""
import json
import math
import os

# Tree key -> the mechanic name Farming Strategies uses. The game's own id for the Temple's tree is Incursion.
TREES = {"ritual": "Ritual", "delirium": "Delirium", "breach": "Breach", "abyss": "Abyss",
         "expedition": "Expedition", "temple": "Temple"}
FOLDER = os.path.join("data", "atlas_trees")
FORMAT = 1
_CACHE = {}
_MISSED = set()


class Tree:
    """One tree: key, name, root id, nodes by id, game version."""

    def __init__(self, doc):
        self.key = doc["key"]
        self.name = doc.get("name") or TREES.get(self.key, self.key)
        self.root = str(doc["root"])
        self.game_version = doc.get("game_version") or ""
        self.nodes = {}
        for n in doc["nodes"]:
            self.nodes[str(n["id"])] = {
                "id": str(n["id"]), "name": str(n.get("name") or ""),
                "stats": [str(s) for s in n.get("stats") or []],
                "kind": n.get("kind") if n.get("kind") in ("start", "small", "notable") else "small",
                "x": float(n["x"]), "y": float(n["y"]),
                "arcs": {str(k): (float(v[0]), float(v[1]), float(v[2])) for k, v in (n.get("arcs") or {}).items()},
                "connections": [str(c) for c in n.get("connections") or []]}
        if self.root not in self.nodes:
            raise ValueError("root not in nodes")

    def edges(self):
        """Every link once, as (a, b, arc). arc is (center x, center y, radius) for a link the game draws as a
        curve, else None for a straight line."""
        out, seen = [], set()
        for a, n in self.nodes.items():
            for b in n["connections"]:
                k = (a, b) if a < b else (b, a)
                if b not in self.nodes or k in seen:
                    continue
                seen.add(k)
                out.append((k[0], k[1], n["arcs"].get(b) or self.nodes[b]["arcs"].get(a)))
        return out

    def bounds(self):
        """(min x, min y, max x, max y) of every node."""
        xs = [n["x"] for n in self.nodes.values()]
        ys = [n["y"] for n in self.nodes.values()]
        return min(xs), min(ys), max(xs), max(ys)

    def points(self):
        """How many nodes a player can take: every node but the start."""
        return sum(1 for n in self.nodes.values() if n["kind"] != "start")


def arc_angles(arc, a, b):
    """A curve's start and sweep in degrees, Tk style: counter-clockwise from 3 o'clock, screen y down. a and b are
    (x, y) of the two ends in tree units. The sweep takes the short way round."""
    cx, cy, _ = arc
    t0 = math.degrees(math.atan2(-(a[1] - cy), a[0] - cx))
    t1 = math.degrees(math.atan2(-(b[1] - cy), b[0] - cx))
    sweep = (t1 - t0 + 180) % 360 - 180
    return t0, sweep


def _paths(key, dirs):
    return [os.path.join(d, FOLDER, f"{key}.json") for d in dirs]


def load(key, dirs=None):
    """The Tree for a key, or None when its file is missing or broken. Read once per file change."""
    if key not in TREES:
        return None
    if dirs is None:
        from ..config import APP_DIR, RESOURCE_DIR
        dirs = (RESOURCE_DIR, APP_DIR)
    path = next((p for p in _paths(key, dirs) if os.path.isfile(p)), None)
    if not path:
        if key not in _MISSED:                         # a build without the tree files says so once in the log
            _MISSED.add(key)
            from .. import buglog                      # record never raises
            buglog.record("caught", "atlastrees.py:load", detail=f"no tree file for {key}")
        return None
    try:
        stamp = (path, os.path.getmtime(path))
        if _CACHE.get(key, (None,))[0] == stamp:
            return _CACHE[key][1]
        with open(path, encoding="utf-8-sig") as f:
            doc = json.load(f)
        tree = Tree(doc) if doc.get("format") == FORMAT and doc.get("key") == key else None
    except (OSError, ValueError, KeyError, TypeError, IndexError) as e:
        _log_miss(path, e)
        return None
    _CACHE[key] = (stamp, tree)
    return tree


def _log_miss(path, err):
    """Write a broken tree file to the bug log once per file: the code place it failed at and the error's type."""
    if path in _MISSED:
        return
    _MISSED.add(path)
    import traceback
    frames = traceback.extract_tb(err.__traceback__)
    last = frames[-1] if frames else None
    where = f"{os.path.basename(last.filename)}:{last.name}:{last.lineno}" if last else "atlastrees.py:load"
    try:
        from .. import buglog
        buglog.record("caught", where, detail=f"{type(err).__name__} in {os.path.basename(path)}")
    except ImportError:
        return


def key_for(mechanic):
    """The tree key for a Farming Strategies mechanic name, or None."""
    return next((k for k, v in TREES.items() if v == mechanic), None)


def used_nodes(strat, key):
    """The node ids a strat saved for one tree, as a set of text ids."""
    saved = (strat or {}).get("atlas_trees") or {}
    ids = saved.get(key) if isinstance(saved, dict) else None
    return {str(i) for i in ids} if isinstance(ids, (list, tuple)) else set()


def saved_ok(saved):
    """A strat's saved nodes are well formed: {tree key: [node id as digits, ...]}, 60 ids a tree at most, no repeats; the board checks the same."""
    return isinstance(saved, dict) and all(
        k in TREES and isinstance(v, list) and len(v) <= 60 and len(set(map(str, v))) == len(v)
        and all(isinstance(i, str) and i.isascii() and i.isdigit() and len(i) <= 6 for i in v)
        for k, v in saved.items())


def saved_keys(strat):
    """The trees a strat saved nodes for, in TREES order. A tree with no nodes saved isn't one."""
    return [k for k in TREES if used_nodes(strat, k)]


def editor_keys(mechanics):
    """Every tree for the editor: the strat's mechanics' trees first, then the rest."""
    first = [k for k in (key_for(m) for m in mechanics) if k]
    return list(dict.fromkeys(first + list(TREES)))


def toggle(saved, key, nid, tree):
    """Take or drop one node. saved: {tree key: [ids]}. -> (new saved, taken?), or (saved, None) for the start
    node or an id not in the tree."""
    n = tree.nodes.get(str(nid))
    if n is None or n["kind"] == "start":
        return saved, None
    ids = list((saved or {}).get(key) or [])         # ids the tree no longer has stay: updates never remove
    taken = str(nid) not in ids
    ids = ids + [str(nid)] if taken else [i for i in ids if i != str(nid)]
    out = {k: list(v) for k, v in (saved or {}).items() if k != key}
    if ids:
        out[key] = ids
    return out, taken
