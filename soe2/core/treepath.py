"""Picks on the Atlas trees and the Genesis Tree stay joined to a start, as in the game. No UI code here.

A pick of a node not yet taken takes the shortest path of nodes up to it, from what is already joined to a start or
from a start. An unpick drops the node and every pick that no longer reaches a start through picks. Ids the tree no
longer has stay as they are: game updates never remove a strat's picks."""
from collections import deque


def neighbors(tree):
    """{node id: set of linked ids}, both ways round, read once per tree."""
    got = getattr(tree, "_neighbors", None)
    if got is None:
        got = {nid: set() for nid in tree.nodes}
        for a, b, _arc in tree.edges():
            got[a].add(b)
            got[b].add(a)
        tree._neighbors = got
    return got


def starts(tree):
    """Every start node's id, in tree order."""
    return [nid for nid, n in tree.nodes.items() if n["kind"] == "start"]


def _reach(tree, picked):
    """The picked ids a start reaches through picks only."""
    adj = neighbors(tree)
    seen = set(starts(tree))
    todo = deque(seen)
    while todo:
        for nb in sorted(adj[todo.popleft()]):
            if nb in picked and nb not in seen:
                seen.add(nb)
                todo.append(nb)
    return seen & picked


def joined(tree, ids):
    """True when every id of this tree in ids reaches a start through picks."""
    mine = {i for i in ids if i in tree.nodes}
    return _reach(tree, mine) == mine


def _path(tree, sources, goal):
    """The shortest path from any source to goal, sources first in order, as ids after the source. None when none."""
    adj = neighbors(tree)
    back = {s: None for s in sources}
    todo = deque(sources)
    while todo:
        cur = todo.popleft()
        if cur == goal:
            out = []
            while back[cur] is not None:
                out.append(cur)
                cur = back[cur]
            return out[::-1]
        for nb in sorted(adj[cur]):
            if nb not in back:
                back[nb] = cur
                todo.append(nb)
    return None


def pick(tree, ids, nid):
    """Take or drop one node. -> (new ids, taken?), or (ids, None) for a start, an id not in the tree, or a node no
    start reaches."""
    ids = [str(i) for i in ids or ()]
    nid = str(nid)
    n = tree.nodes.get(nid)
    if n is None or n["kind"] == "start":
        return ids, None
    if nid in ids:
        rest = [i for i in ids if i != nid]
        keep = _reach(tree, {i for i in rest if i in tree.nodes})
        return [i for i in rest if i not in tree.nodes or i in keep], False
    have = set(ids)
    joined_now = _reach(tree, {i for i in ids if i in tree.nodes})
    sources = starts(tree) + [i for i in ids if i in joined_now]
    path = _path(tree, sources, nid)
    if path is None:
        return ids, None
    return ids + [i for i in path if i not in have and tree.nodes[i]["kind"] != "start"], True
