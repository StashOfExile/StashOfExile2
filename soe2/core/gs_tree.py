"""Game Search's category tree, r223: the categories down the left as a tree like the app's sidebar. No tkinter.

Top level: All, then every category and parent A to Z. A parent holds related categories: Items, Gems, and
Passives with Small Passives, Notable Passives, Keystones and Campaign Passives. Ascendancy Passives holds each
class, each class its ascendancies, and an ascendancy whose hidden nodes The Unseen Path reveals has a Hidden child.
A passive category with hidden nodes has a Hidden child too. The page part is soe2/pages/gs_tree_view.py.

A category's node id is the category's own name, so a saved tab's category still opens it; every other id is the
path from its category, joined by " › ", and a parent's id starts with PARENT.

    tree = build(order, rows)           -> Tree: .nodes in display order, .top, .node(id), .path(id), .heading(id)
    counts(rows)                        -> {node id: rows in it}
    in_node(row, node_id)               -> True when the row is listed under that node
    groups_under(tree, node_id)         -> the categories a node covers"""
from . import gs_merge
from . import gs_passives as GP

PARENT = "@"
SEP = " › "
HIDDEN = "Hidden"                      # the owner's word, A125
ASC = "Ascendancy Passives"
# a parent's name and its categories, in the order shown
PARENTS = (("Items", ("Armour", "Flasks & Charms", "Jewellery & Belts", "Jewels", "Off-hand", "Other Items",   # game text
                      "Unique Items", "Weapons")),
           ("Gems", ("Skill Gems", "Spirit Gems", "Support Gems")),
           ("Passives", ("Passives", "Notable Passives", "Keystones", "Campaign Passives")))
LABELS = {"Passives": "Small Passives"}          # under the Passives parent, the category of small passives
HIDDEN_IN = ("Passives", "Notable Passives")     # passive categories that hold hidden nodes
_OF = {g: PARENT + p for p, gs in PARENTS for g in gs}


class Node:
    __slots__ = ("id", "label", "depth", "parent", "kids", "group")

    def __init__(self, nid, label, depth, parent, group):
        self.id, self.label, self.depth, self.parent, self.group, self.kids = nid, label, depth, parent, group, []


class Tree:
    def __init__(self):
        self.nodes, self.top, self._by = [], [], {}

    def node(self, nid):
        return self._by.get(nid)

    def add(self, nid, label, parent=None, group=None):
        p = self._by.get(parent)
        n = Node(nid, label, p.depth + 1 if p else 0, parent, group)
        self._by[nid] = n
        (p.kids if p else self.top).append(nid)
        return n

    def walk(self):
        """Every node, parents before their children, in display order."""
        out = []

        def go(ids):
            for i in ids:
                out.append(self._by[i])
                go(self._by[i].kids)
        go(self.top)
        return out

    def chain(self, nid):
        """The node's ancestors, top first."""
        out, n = [], self._by.get(nid)
        while n is not None and n.parent:
            out.insert(0, n.parent)
            n = self._by.get(n.parent)
        return out

    def path(self, nid):
        """The labels from below its category down to the node: ["Huntress", "Ritualist"]."""
        n = self._by.get(nid)
        if n is None:
            return []
        out = []
        while n is not None and n.group is None:
            out.insert(0, n.label)
            n = self._by.get(n.parent)
        return out or [self._by[nid].label]

    def heading(self, nid):
        """(the results heading, the category under it): ("Huntress › Ritualist", "Ascendancy Passives")."""
        n = self._by.get(nid)
        if n is None:
            return "", ""
        if n.group is not None or n.id.startswith(PARENT):
            p = self._by.get(n.parent)
            return n.label, p.label if p else ""
        cat = self._by.get(n.id.split(SEP)[0])
        return SEP.join(self.path(nid)), cat.label if cat else ""


def node_ids(row):
    """The ids of every node the row is listed under, worked out once per row."""
    have = row.get("_tn")
    if have is not None:
        return have
    out = set()
    for g in gs_merge.groups_of(row):
        if row.get("gone") and not str(g).startswith(gs_merge.CHANGE_GROUPS):
            continue                                       # A133: a removed thing is under Removed in, not with the current
        out.add(g)
        if g in _OF:
            out.add(_OF[g])
        if GP.is_passive_group(g):
            cls, ascs, hidden = GP.who(row)
            if g == ASC and cls:
                out.add(ASC + SEP + cls)
                out.update(ASC + SEP + cls + SEP + a for a in ascs)
            if hidden:
                if g in HIDDEN_IN:
                    out.add(g + SEP + HIDDEN)
                out.update(ASC + SEP + cls + SEP + a + SEP + HIDDEN for a in ascs)
    row["_tn"] = frozenset(out)
    return row["_tn"]


def in_node(row, nid):
    return nid in node_ids(row)


def counts(rows):
    out = {}
    for r in rows:
        for i in node_ids(r):
            out[i] = out.get(i, 0) + 1
    return out


def _classes(rows):
    """{class: {ascendancy: has hidden nodes}} from the passive rows."""
    out = {}
    for r in rows:
        if not GP.is_passive_group(r.get("g")):
            continue
        cls, ascs, hidden = GP.who(r)
        if not cls or (r.get("g") != ASC and not hidden):
            continue
        asc = out.setdefault(cls, {})
        for a in ascs:
            asc[a] = asc.get(a, False) or hidden
    return out


def build(order, rows):
    """The tree for these categories: order is every category the data has, rows every row."""
    t = Tree()
    groups = list(dict.fromkeys(order))
    have = set(groups)
    tops = [(g, g) for g in groups if g not in _OF] + [(PARENT + p, p) for p, gs in PARENTS if have & set(gs)]
    for nid, label in sorted(tops, key=lambda x: x[1].lower()):
        if not nid.startswith(PARENT):
            t.add(nid, label, group=nid)
            continue
        t.add(nid, label)
        for g in dict(PARENTS)[label]:
            if g in have:
                t.add(g, LABELS.get(g, g), nid, group=g)
    hidden_in = {r.get("g") for r in rows if r.get("g") in HIDDEN_IN and GP.who(r)[2]}
    for g in HIDDEN_IN:
        if g in hidden_in and t.node(g):
            t.add(g + SEP + HIDDEN, HIDDEN, g)
    if t.node(ASC):
        for cls, ascs in sorted(_classes(rows).items()):
            cid = ASC + SEP + cls
            t.add(cid, cls, ASC)
            for a, hidden in sorted(ascs.items()):
                t.add(cid + SEP + a, a, cid)
                if hidden:
                    t.add(cid + SEP + a + SEP + HIDDEN, HIDDEN, cid + SEP + a)
    t.nodes = t.walk()
    return t


def groups_under(tree, nid):
    """The categories a node covers: a parent's, or the one its path starts from."""
    n = tree.node(nid)
    if n is None:
        return set()
    if nid.startswith(PARENT):
        return {k for k in n.kids if tree.node(k).group}
    return {nid.split(SEP)[0]}
