"""The mechanic Atlas trees on a Farming Strategies canvas: one circle per node in two sizes, a line or curve per link,
laid out as in the game. Plain shapes in theme colors only: no game icons, frames or background art.

A taken node is filled and ringed in the accent, and its hover says Taken; one not taken is hollow. Hover a node for
its name and what it does, in the game's own words. Every tree is drawn once; a tab shows one and hides the others,
and a pick restyles only the nodes it took or dropped and their links, so nothing is redrawn."""
from .. import themes as TH
from ..core import atlastrees as AT
from ..core import treepath as TP

NOTABLE_R, SMALL_R, START_R = 9, 5, 7          # px on screen at any scale: the two node sizes and the start
MAX_H = 420                                    # px: the tree never grows taller than this
TITLE = "Atlas Tree"
TAKEN = "✓ Taken"


def fit(tree, x0, x1, max_h=MAX_H, pad=NOTABLE_R + 4):
    """(scale, offset x, offset y, height) so the whole tree fits x0..x1 and max_h, centered."""
    bx0, by0, bx1, by1 = tree.bounds()
    w, h = max(1.0, bx1 - bx0), max(1.0, by1 - by0)
    room_w = max(40.0, x1 - x0 - 2 * pad)
    room_h = max(40.0, max_h - 2 * pad)
    k = min(room_w / w, room_h / h)
    ox = x0 + (x1 - x0 - w * k) / 2 - bx0 * k
    return k, ox, pad - by0 * k, h * k + 2 * pad


def tip_text(n, on):
    tip = (n["name"] or "Start") + (f" · {TAKEN}" if on else "")
    return tip + ("\n" + "\n".join(n["stats"]) if n["stats"] else "")


def _lit(tree, a, b, used):
    """A link is lit when both ends are taken; the start counts as taken."""
    def on(i):
        return i in used or tree.nodes[i]["kind"] == "start"
    return on(a) and on(b)


def draw_tree(cv, tree, x0, x1, y, used=(), tag="at", group=None, hidden=False, max_h=MAX_H):
    """Draws the tree between x0 and x1 from y down, max_h tall at most. -> y under it. A node's items carry
    f"{tag}_{id}"; a link's carry f"{tag}_l_{a}" and f"{tag}_l_{b}"; all carry group when given. cv.at_nodes[tag] lists
    the drawn ids."""
    k, ox, oy, h = fit(tree, x0, x1, max_h)
    used = set(used)
    extra = (group,) if group else ()
    state = "hidden" if hidden else "normal"

    def at(px, py):
        return ox + px * k, y + oy + py * k

    for a, b, arc in tree.edges():
        na, nb = tree.nodes[a], tree.nodes[b]
        col, wid = _edge_look(cv, _lit(tree, a, b, used))
        tags = (f"{tag}_l_{a}", f"{tag}_l_{b}") + extra
        if arc:
            cx, cy = at(arc[0], arc[1])
            r = arc[2] * k
            start, sweep = AT.arc_angles(arc, (na["x"], na["y"]), (nb["x"], nb["y"]))
            cv.create_arc(cx - r, cy - r, cx + r, cy + r, start=start, extent=sweep, style="arc",
                          outline=col, width=wid, tags=tags, state=state)
        else:
            (ax, ay), (bx, by) = at(na["x"], na["y"]), at(nb["x"], nb["y"])
            cv.create_line(ax, ay, bx, by, fill=col, width=wid, tags=tags, state=state)
    drawn = []
    for nid, n in tree.nodes.items():
        drawn.append(_node(cv, n, at(n["x"], n["y"]), nid in used, f"{tag}_{nid}", extra, state))
    if not hasattr(cv, "at_nodes"):
        cv.at_nodes = {}
    cv.at_nodes[tag] = drawn
    return y + h


def _edge_look(cv, on):
    return (cv.c("accent"), 2) if on else (cv.c("border_light"), 1)


def _node_look(cv, on):
    acc = cv.c("accent")
    if on:
        return {"fill": acc, "outline": TH.mix(acc, cv.c("text_strong"), .35), "width": 2}
    return {"fill": cv.c("surface_sunken"), "outline": cv.c("text_muted"), "width": 1}


def _node(cv, n, xy, on, tg, extra, state):
    x, y = xy
    r = {"notable": NOTABLE_R, "start": START_R}.get(n["kind"], SMALL_R)
    acc = cv.c("accent")
    tags = (tg,) + extra
    if n["kind"] == "start":
        cv.create_oval(x - r, y - r, x + r, y + r, fill=cv.c("surface_sunken"), outline=acc, width=2, tags=tags,
                       state=state)
        cv.create_oval(x - 2, y - 2, x + 2, y + 2, fill=acc, outline=acc, tags=tags, state=state)
    else:
        cv.create_oval(x - r, y - r, x + r, y + r, tags=tags, state=state, **_node_look(cv, on))
    cv.tips[tg] = tip_text(n, on)
    return n["id"]


def restyle(cv, tree, nid, used, tag):
    """After a pick: only this node and its links change, in place."""
    used = set(used)
    n = tree.nodes[nid]
    tg = f"{tag}_{nid}"
    for i in cv.find_withtag(tg):
        cv.itemconfigure(i, **_node_look(cv, nid in used))
    cv.tips[tg] = tip_text(n, nid in used)
    mine = set(cv.find_withtag(f"{tag}_l_{nid}"))
    for b in TP.neighbors(tree)[nid]:
        col, wid = _edge_look(cv, _lit(tree, nid, b, used))
        for i in mine & set(cv.find_withtag(f"{tag}_l_{b}")):
            key = "outline" if cv.type(i) == "arc" else "fill"
            cv.itemconfigure(i, **{key: col, "width": wid})


def restyle_changed(cv, tree, before, after, tag):
    """After a pick that took or dropped a path: each node whose state changed, in place."""
    for nid in sorted(set(before) ^ set(after)):
        if nid in tree.nodes:
            restyle(cv, tree, nid, after, tag)


def count_text(tree, used):
    taken = sum(1 for n in used if n in tree.nodes and tree.nodes[n]["kind"] != "start")
    return f"{tree.name} · {taken} of {tree.points()}"


def tree_panel(cv, x0, x1, y, keys, saved, cur, on_tab, pick=None, tag="at", clear=None, changed=None):
    """Tabs, one count line and every tree in keys, drawn once; only cur's tree shows. saved: {key: ids}.
    on_tab(key) keeps the open tab. pick: None for read only, else fn(key, node id) -> the tree's new ids or None.
    clear: fn(key) -> the ids it dropped, drawn as Clear picks for the shown tree. changed: fn() after a pick or a
    clear. -> y under the panel."""
    trees = {k: AT.load(k) for k in keys}
    trees = {k: t for k, t in trees.items() if t is not None}
    if not trees:
        return y
    cur = cur if cur in trees else next(iter(trees))
    box = {"cur": cur, "ids": {k: set(saved.get(k) or ()) for k in trees}, "trees": trees, "changed": changed}
    if len(trees) > 1:
        y = _tabs(cv, list(trees), cur, x0, y, tag, lambda k: _show(cv, box, k, on_tab, tag)) + 10
    row = 36 if clear else 20
    for k, t in trees.items():
        cv.text(x0, y + row / 2, count_text(t, box["ids"][k]), ("Segoe UI", 9), fill=cv.c("text_muted"),
                anchor="w", tags=(f"{tag}_count_{k}", f"{tag}_g_{k}"))
        if k != cur:
            cv.itemconfigure(f"{tag}_count_{k}", state="hidden")
    if clear:
        box["clear"] = (clear, x1, y)
        _clear_button(cv, box, tag)
    y += row + 4
    bottom = y
    for k, t in trees.items():
        ttag = f"{tag}_{k}"
        bottom = max(bottom, draw_tree(cv, t, x0, x1, y, saved.get(k) or (), tag=ttag, group=f"{tag}_g_{k}",
                                       hidden=k != cur))
        if pick:
            bind_drag(cv)
            for nid, n in t.nodes.items():
                if n["kind"] != "start":
                    cv.acts[f"{ttag}_{nid}"] = lambda k=k, t=t, nid=nid: _pick(cv, box, t, k, nid, pick, tag)
    return bottom


def _pick(cv, box, tree, key, nid, pick, tag):
    ids = pick(key, nid)
    if ids is None:
        return
    before, box["ids"][key] = box["ids"][key], set(ids)
    restyle_changed(cv, tree, before, box["ids"][key], f"{tag}_{key}")
    _after(cv, box, key, tag)
    mark = {"before": set(box["ids"][key])}

    def apply(n):
        got = pick(key, n)
        if got is None:
            return False
        box["ids"][key] = set(got)
        return True

    def flush():
        restyle_changed(cv, tree, mark["before"], box["ids"][key], f"{tag}_{key}")
        mark["before"] = set(box["ids"][key])
        _after(cv, box, key, tag)
    nodes = {f"{tag}_{key}_{n}": n for n, v in tree.nodes.items() if v["kind"] != "start"}
    drag_begin(cv, nodes, nid, nid in box["ids"][key], lambda n: n in box["ids"][key], apply, flush)


# ---- r191 owner: press and drag over nodes to take or drop them along the way
def bind_drag(cv):
    """Once per canvas: a drag after a node press goes on with that press's action."""
    if getattr(cv, "_tree_drag_bound", False):
        return
    cv._tree_drag_bound = True
    cv._tree_drag = None
    cv.bind("<B1-Motion>", lambda e: _drag_move(cv, e), add="+")
    cv.bind("<ButtonRelease-1>", lambda e: _drag_end(cv), add="+")


def drag_begin(cv, nodes, nid, take, is_on, apply, flush):
    """The press on nid took it, take True, or dropped it. nodes: {item tag: node id} the drag may reach; is_on(id):
    taken now?; apply(id): take or drop it with its path -> changed?; flush(): restyle what changed, once."""
    cv._tree_drag = {"nodes": nodes, "done": {nid}, "take": take, "is_on": is_on, "apply": apply, "flush": flush,
                     "job": None}


def _drag_move(cv, e):
    st = getattr(cv, "_tree_drag", None)
    if not st:
        return
    x, y = cv.canvasx(e.x), cv.canvasy(e.y)
    for i in reversed(cv.find_overlapping(x - 2, y - 2, x + 2, y + 2)):
        if cv.itemcget(i, "state") == "hidden":
            continue
        nid = next((st["nodes"][t] for t in cv.gettags(i) if t in st["nodes"]), None)
        if nid is None:
            continue
        if nid in st["done"]:
            return
        st["done"].add(nid)
        if st["is_on"](nid) != st["take"] and st["apply"](nid) and st["job"] is None:
            st["job"] = cv.after_idle(lambda: _drag_flush(cv, st))      # one restyle for a burst of nodes
        return


def _drag_flush(cv, st):
    st["job"] = None
    st["flush"]()


def _drag_end(cv):
    st = getattr(cv, "_tree_drag", None)
    cv._tree_drag = None
    if st and st["job"] is not None:
        try:
            cv.after_cancel(st["job"])
        except Exception:
            from .. import buglog
            buglog.caught()
        _drag_flush(cv, st)


def _after(cv, box, key, tag):
    cv.itemconfigure(f"{tag}_count_{key}", text=count_text(box["trees"][key], box["ids"][key]))
    if "clear" in box:
        _clear_button(cv, box, tag)
    if box["changed"]:
        box["changed"]()


def _clear(cv, box, tag):
    """Clear picks: drops every taken node of the shown tree, each restyled in place."""
    key = box["cur"]
    dropped = box["clear"][0](key) or ()
    box["ids"][key] = set()
    for nid in dropped:
        if nid in box["trees"][key].nodes:
            restyle(cv, box["trees"][key], nid, (), f"{tag}_{key}")
    _after(cv, box, key, tag)


def _clear_button(cv, box, tag):
    """The shown tree's Clear picks, grayed while it has none. Only its own items are drawn again."""
    btag = f"{tag}_clear"
    cv.delete(btag)
    for table in (cv.acts, cv.lifts, cv.tips):
        table.pop(btag, None)
    _fn, x1, y = box["clear"]
    on = bool(box["ids"][box["cur"]])
    cv.button(x1, y, "Clear picks", btag, lambda: _clear(cv, box, tag), h=32, anchor="e", enabled=on,
              tip="Untick the picks" if on else "Nothing picked yet")


def _show(cv, box, key, on_tab, tag):
    if key == box["cur"]:
        return
    old, box["cur"] = box["cur"], key
    if "clear" in box:
        _clear_button(cv, box, tag)
    cv.itemconfigure(f"{tag}_g_{old}", state="hidden")
    cv.itemconfigure(f"{tag}_g_{key}", state="normal")
    _tab_look(cv, old, False, tag)
    _tab_look(cv, key, True, tag)
    if on_tab:
        on_tab(key)


def _tab_look(cv, k, on, tag):
    for i in cv.find_withtag(f"{tag}_tab_{k}"):
        if cv.type(i) == "text":
            cv.itemconfigure(i, font=("Segoe UI", 9, "bold") if on else ("Segoe UI", 9),
                             fill=cv.c("text_strong") if on else cv.c("text"))
        else:
            cv.itemconfigure(i, fill=cv.c("surface_high") if on else cv.c("surface"),
                             outline=cv.c("text_muted") if on else cv.c("border"))


def _tabs(cv, keys, cur, x, y, tag, show):
    """One small box per tree; the open one filled and bold. -> y under the row."""
    h = 26
    for k in keys:
        name = AT.TREES[k]
        w = cv.tw(name, ("Segoe UI", 9, "bold")) + 20
        tg = f"{tag}_tab_{k}"
        cv.create_rectangle(x, y, x + w, y + h, tags=(tg,))          # square: restyled in place on a tab switch
        cv.text(x + w / 2, y + h / 2, name, ("Segoe UI", 9), anchor="center", tags=(tg,))
        _tab_look(cv, k, k == cur, tag)
        cv.acts[tg] = lambda k=k: show(k)
        x += w + 6
    return y + h


def tree_card(view, cv, s, x0, x1, y):
    """An opened strat's Atlas Tree box, read only: only the trees it saved nodes for. Hidden when it saved none or
    the tree files are missing. -> y under it."""
    saved = {k: AT.used_nodes(s, k) & set(t.nodes) for k, t in ((k, AT.load(k)) for k in AT.saved_keys(s)) if t}
    keys = [k for k, ids in saved.items() if ids]
    gen = genesis_for(s)
    if not keys and not gen:
        return y
    card, yy = view._mm_box(cv, x0, x1, y, TITLE)
    if gen:                                          # r191 owner: a proper button, first in the box
        _genesis_button(view, cv, s, x0 + 20, yy - 6)
        yy += 44

    def keep(k):
        view._mm_tree_tab = k
    if keys:
        yy = tree_panel(cv, x0 + 20, x1 - 20, yy - 6, keys, saved, getattr(view, "_mm_tree_tab", None), keep) + 16
    else:
        yy = cv.bottom(cv.text(x0 + 20, yy, count_text(gen[0], gen[1]), ("Segoe UI", 9), fill=cv.c("text_muted")),
                       yy + 14) + 16
    from ..stratview import R, _rr_points
    cv.coords(card, *_rr_points(x0, y, x1, yy, R))
    return yy


def genesis_for(s):
    """(Genesis tree, the strat's node ids in it) for a strat that farms Breach or saved picks, else None."""
    from ..core import genesistree as GT
    ids = GT.used_nodes(s)
    if not ids and not GT.farms_it([s.get("type")] + list(s.get("tags") or [])):
        return None
    tree = GT.load()
    return (tree, ids & set(tree.nodes)) if tree is not None else None


def _genesis_button(view, cv, s, x, y):
    """Genesis Tree, the tree icon and its name, at the top left of the box: opens the tree read only."""
    from . import genesis_window as GW

    def go():
        got = genesis_for(s)
        view.mm_genesis_win = GW.open_window(view, cv, sorted(got[1]) if got else ())
    cv.button(x, y, GW.TITLE, "mm_genesis", go, h=36, tip=GW.BUTTON_TIP, icon="tree")
