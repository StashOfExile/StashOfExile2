"""Passive history, owner 22 Dec 2026: each passive tree node's lines at every game version Path of Building keeps a
tree for, so Game Search Compare shows a notable, keystone or ascendancy node as it was in an older league. No tkinter.

  tree_patch("0_5")                          -> "0.5.0", the patch a TreeData folder is for
  build(trees, folds)                        -> {"trees": {folder: patch}, "nodes": {key: entry}}
  lines_at(hist, key, current, patch, newest) -> the node's lines at that patch, [] before it was added, or None
  changes(hist, old, new, newest)            -> the nodes changed or new between two patches
  gone(hist, old, new, newest)               -> the nodes the newer patch removed, with their old lines

An entry is kept only for a node whose lines changed, that came after the first tree, or that is gone; it holds
"versions" the way a unique's history does: {"Pre 1.0.0": lines before 1.0.0, "Current": lines now}. A node is the
same node in the next tree when its id and name match, else when one node of its kind has its name there.
A small passive row stands for every node it folds: its lines are the ones most of those nodes had."""
import hashlib
import re
from collections import Counter

from . import patchdiff

SMALL = ("passive", "asc_passive")                  # Game Search folds these into one row per name and stats
_TRACKED = re.compile(r"^(passive/\d+|passive/small/.+|gone/.+)$")


def _vkey(v):
    return patchdiff._vkey(v)


def tree_patch(folder):
    """"0_5" -> "0.5.0"."""
    parts = [p for p in re.split(r"[_.]", str(folder)) if p]
    return ".".join((parts + ["0", "0"])[:3])


def _lineages(trees):
    """[(folders in order, [{tree index: record}])]: one lineage per node, followed from tree to tree."""
    order = sorted(trees, key=lambda t: _vkey(tree_patch(t[0])))
    lines, alive = [], {}
    for i, (_f, recs) in enumerate(order):
        recs = sorted(recs, key=lambda r: int(r["id"]))
        now, left = {}, []
        for r in recs:
            at = alive.pop((r["id"], r["name"]), None)
            if at is None:
                left.append(r)
            else:
                now[(r["id"], r["name"])] = at
                lines[at][i] = r
        by_name = {}
        for (_id, name), at in sorted(alive.items(), key=lambda kv: kv[0][0]):
            by_name.setdefault((lines[at][i - 1]["kind"], name), []).append(at)
        for r in left:
            free = by_name.get((r["kind"], r["name"]))
            at = free.pop(0) if free else None
            if at is None:
                lines.append({})
                at = len(lines) - 1
            lines[at][i] = r
            now[(r["id"], r["name"])] = at
        alive = now
    return [f for f, _r in order], lines


def _entry(folders, seq, name, kind, group_of, class_of):
    """seq: the lines at each tree, None where the node is not on it -> an entry, or None when nothing changed."""
    vers = {}
    for j in range(1, len(seq)):
        if seq[j] != seq[j - 1]:
            vers[f"Pre {tree_patch(folders[j])}"] = list(seq[j - 1] or [])
    if not vers:
        return None
    vers["Current"] = list(seq[-1] or [])
    e = {"name": name, "kind": kind, "versions": vers}
    if group_of:
        e["group"] = group_of(kind)
    if class_of:
        e["class"] = class_of(kind)
    first = next(j for j, s in enumerate(seq) if s is not None)
    if first:
        e["new"] = tree_patch(folders[first])
    last = max(j for j, s in enumerate(seq) if s is not None)
    if last < len(seq) - 1:
        e["gone"] = tree_patch(folders[last + 1])
    return e


def _seq(lin, n):
    return [tuple(lin[i]["stats"]) if i in lin else None for i in range(n)]


def _fold_seq(members, n):
    """A small passive row's lines at each tree: what most of its nodes had there."""
    out = []
    for i in range(n):
        votes = Counter(tuple(m[i]["stats"]) if i in m else None for m in members)
        out.append(max(votes.items(), key=lambda kv: kv[1])[0])
    return out


def _short(text):
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:8]


def build(trees, folds=None, group_of=None, class_of=None):
    """trees: [(TreeData folder, [passivedata records])]. folds: {small passive row id: [node ids it folds]}, for the
    newest tree. group_of, class_of: a node kind's Game Search category and its word."""
    folders, lineages = _lineages(trees)
    n, top = len(folders), len(folders) - 1
    folded = {int(i): k for k, ids in (folds or {}).items() for i in ids}
    rows, members = {}, {}
    names_now = {(lin[top]["kind"], lin[top]["name"]) for lin in lineages if top in lin}
    for lin in lineages:
        last = lin[max(lin)]
        if top in lin and int(lin[top]["id"]) in folded:
            members.setdefault(folded[int(lin[top]["id"])], []).append(lin)
            continue
        if top in lin:
            key = f"passive/{lin[top]['id']}"
        elif last["kind"] in SMALL:
            if (last["kind"], last["name"]) not in names_now:    # gone small nodes of one name: one row
                members.setdefault(f"gone/small/{_short(last['kind'] + '|' + last['name'])}", []).append(lin)
            continue
        else:
            key = f"gone/{last['id']}/{_short(last['name'])}"
        e = _entry(folders, _seq(lin, n), last["name"], last["kind"], group_of, class_of)
        if e:
            rows[key] = e
    for key, ms in members.items():
        now = ms[0][max(ms[0])]
        e = _entry(folders, _fold_seq(ms, n), now["name"], now["kind"], group_of, class_of)
        if e:
            rows[key] = e
    nodes = {k: rows[k] for k in sorted(rows, key=lambda k: (rows[k]["name"].lower(), k))}
    return {"trees": {f: tree_patch(f) for f in folders}, "nodes": nodes}


def lines_at(hist, key, current, patch, newest):
    """A node's lines at that patch. current: its row's lines now, for a node with no entry, which never changed.
    None when there is nothing to tell: a row this history does not follow, or a patch before the first tree."""
    nodes = (hist or {}).get("nodes")
    if not nodes or not _TRACKED.match(str(key or "")):
        return None
    trees = sorted((hist.get("trees") or {}).values(), key=_vkey)
    if not trees or _vkey(patch) < _vkey(trees[0]):
        return None
    e = nodes.get(key)
    if e is None:
        return None if str(key).startswith("gone/") or current is None else list(current)
    return patchdiff.unique_lines_at({"versions": e["versions"]}, patch, newest)


def _between(hist, old, new, newest):
    for key, e in ((hist or {}).get("nodes") or {}).items():
        lo, ln = lines_at(hist, key, None, old, newest), lines_at(hist, key, None, new, newest)
        if lo is None or ln is None or lo == ln:
            continue
        status = "New" if not lo else "Removed" if not ln else "Changed"
        yield dict(e, key=key, status=status, old=lo, lines=ln if ln else lo)


def changes(hist, old, new, newest):
    """The nodes changed or added after patch old, up to patch new: entry fields with key, status, old, lines."""
    return [c for c in _between(hist, old, new, newest) if c["status"] != "Removed"]


def gone(hist, old, new, newest):
    """The nodes removed after patch old, up to patch new; "lines" holds what they had."""
    return [c for c in _between(hist, old, new, newest) if c["status"] == "Removed"]
