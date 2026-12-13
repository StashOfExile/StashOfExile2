"""The Genesis Tree, Breach's crafting tree at the Monastery, read from data/atlas_trees/genesis.json, which
tools/build_genesistree.py builds from the RePoE export. No UI code here; soe2/ui/genesis_window.py draws it with the
Atlas Tree's view.

A strat saves the nodes it uses as {"genesis_tree": [node id, ...]}, ids the game's node hashes as text, checked as
atlas_trees are. A missing or broken file reads as no tree: the caller hides the button."""
import json
import os

from . import atlastrees as AT

KEY = "genesis"
FILE = os.path.join("data", "atlas_trees", "genesis.json")      # the folder the build lists carry
MECHANIC = "Breach"                  # the Farming Strategies mechanic whose strats show the Genesis Tree
MAX_IDS = 243                        # every node but the five starts
_CACHE = {}


def load(dirs=None):
    """The Tree, or None when its file is missing or broken. Read once per file change."""
    if dirs is None:
        from ..config import APP_DIR, RESOURCE_DIR
        dirs = (RESOURCE_DIR, APP_DIR)
    path = next((p for p in (os.path.join(d, FILE) for d in dirs) if os.path.isfile(p)), None)
    if not path:
        if "missed" not in _CACHE:
            _CACHE["missed"] = True
            from .. import buglog
            buglog.record("caught", "genesistree.py:load", detail="no genesis tree file")
        return None
    try:
        stamp = (path, os.path.getmtime(path))
        if _CACHE.get("tree", (None,))[0] == stamp:
            return _CACHE["tree"][1]
        with open(path, encoding="utf-8-sig") as f:
            doc = json.load(f)
        tree = AT.Tree(doc) if doc.get("format") == AT.FORMAT and doc.get("key") == KEY else None
    except (OSError, ValueError, KeyError, TypeError, IndexError) as e:
        AT._log_miss(path, e)
        return None
    _CACHE["tree"] = (stamp, tree)
    return tree


def used_nodes(strat):
    """The node ids a strat saved, as a set of text ids."""
    ids = (strat or {}).get("genesis_tree")
    return {str(i) for i in ids} if isinstance(ids, (list, tuple)) else set()


def saved_ok(ids):
    """[node id as digits, ...], MAX_IDS at most, no repeats: the same shape atlas_trees keeps per tree."""
    return isinstance(ids, list) and len(ids) <= MAX_IDS and len(set(map(str, ids))) == len(ids) and all(
        isinstance(i, str) and i.isascii() and i.isdigit() and len(i) <= 6 for i in ids)


def farms_it(mechanics):
    """Does a strat with these mechanics farm Breach?"""
    return MECHANIC in (mechanics or ())


def toggle(ids, nid, tree):
    """Take or drop one node. -> (new ids, taken?), or (ids, None) for a start node, an id not in the tree, or a take
    that would pass its section's point limit."""
    saved, taken = AT.toggle({KEY: list(ids or ())}, KEY, nid, tree)
    new = list(saved.get(KEY) or [])
    if taken and over_cap(tree, new) is not None:
        return list(ids or ()), None
    return new, taken


def full_section(tree, ids, nid):
    """The section whose point limit refuses taking nid, with the path to it, or None when the take fits."""
    saved, taken = AT.toggle({KEY: list(ids or ())}, KEY, nid, tree)
    if not taken:
        return None
    return over_cap(tree, list(saved.get(KEY) or []))


# ---- r191 owner: the five sections, each with its own point limit, drawn apart from each other
SECTION_ORDER = ("Currency", "Amulets", "Belts", "Rings", "Breachstones")
# The game's point limit for each section, at its highest. The RePoE export carries no such field, checked 9 Dec 2026
# on passive_skill_trees/BrequelTree.json. Source: the owner's in-game tree at max points with his Breach Atlas nodes,
# 9 Dec 2026, one screenshot. Guides name the Atlas nodes that raise them from 8: Growing Wealth +5 Currency,
# Exquisite Design +5 Amulets, Diverse Control +2 Rings and +2 Belts. Breachstones has one node: no number here.
CAPS = {"Currency": 15, "Amulets": 15, "Rings": 10, "Belts": 10}
SPREAD = 0.12                        # how far apart the sections are pushed, as a share of the tree's size


def _section_word(game_id):
    import re
    m = re.match(r"BrequelTree([A-Z][a-z]+)", game_id or "")
    return m.group(1) if m else ""


def sections(tree):
    """[{"name", "start", "ids", "cx", "cy"}]: each start with every node linked to it, in SECTION_ORDER. ids holds
    the nodes a player can take; cx, cy is the middle of the section's nodes in tree units."""
    got = getattr(tree, "_sections", None)
    if got is not None:
        return got
    from . import treepath as TP
    adj = TP.neighbors(tree)
    out = []
    for i, st in enumerate(TP.starts(tree)):
        seen, todo = {st}, [st]
        while todo:
            for nb in adj[todo.pop()]:
                if nb not in seen:
                    seen.add(nb)
                    todo.append(nb)
        name = _section_word(tree.nodes[st].get("game_id")) or f"Section {i + 1}"
        xs = [tree.nodes[n]["x"] for n in seen]
        ys = [tree.nodes[n]["y"] for n in seen]
        out.append({"name": name, "start": st, "ids": {n for n in seen if tree.nodes[n]["kind"] != "start"},
                    "cx": sum(xs) / len(xs), "cy": sum(ys) / len(ys)})
    rank = {n: i for i, n in enumerate(SECTION_ORDER)}
    out.sort(key=lambda s: rank.get(s["name"], len(rank)))
    tree._sections = out
    return out


def cap_of(sec):
    """A section's point limit: the game's number when known, else how many nodes it has."""
    return CAPS.get(sec["name"]) or len(sec["ids"])


def section_counts(tree, ids):
    """[(section, taken, cap)] in section order."""
    used = {str(i) for i in ids or ()}
    return [(s, len(s["ids"] & used), cap_of(s)) for s in sections(tree)]


def section_text(sec, taken, cap):
    return f"{sec['name']} · {taken} of {cap}"


def count_text(tree, ids):
    """The window's top line: points taken over the points the section limits allow, all sections together."""
    rows = section_counts(tree, ids)
    return f"{tree.name} · {sum(n for _s, n, _c in rows)} of {sum(c for _s, _n, c in rows)}"


def over_cap(tree, ids):
    """The first section whose taken nodes pass its limit, or None."""
    return next((s for s, n, cap in section_counts(tree, ids) if n > cap), None)


def spread(tree, k=SPREAD):
    """A copy of the tree with each section pushed away from the middle of all five, so they read as five trees.
    Node ids and links stay the same; only positions and curve centers move."""
    import copy
    if tree is None:
        return None
    bx0, by0, bx1, by1 = tree.bounds()
    size = max(bx1 - bx0, by1 - by0)
    secs = sections(tree)
    mx = sum(s["cx"] for s in secs) / len(secs)
    my = sum(s["cy"] for s in secs) / len(secs)
    shift = {}
    for s in secs:
        dx, dy = s["cx"] - mx, s["cy"] - my
        ln = max(1e-6, (dx * dx + dy * dy) ** .5)
        for nid in s["ids"] | {s["start"]}:
            shift[nid] = (dx / ln * size * k, dy / ln * size * k)
    out = copy.copy(tree)
    out.nodes = {}
    for nid, n in tree.nodes.items():
        ox, oy = shift.get(nid, (0.0, 0.0))
        m = dict(n, x=n["x"] + ox, y=n["y"] + oy)
        m["arcs"] = {b: (a[0] + ox, a[1] + oy, a[2]) for b, a in n["arcs"].items()}
        out.nodes[nid] = m
    for attr in ("_neighbors",):
        if hasattr(tree, attr):
            setattr(out, attr, getattr(tree, attr))
    out.__dict__.pop("_sections", None)
    return out
