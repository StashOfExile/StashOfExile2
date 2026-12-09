"""A mechanic Atlas tree drawn on a Farming Strategies canvas: one circle per node in two sizes, a line or curve per
link, laid out as in the game. Plain shapes in theme colors only: no game icons, frames or background art.

Read only. A node the strat uses is filled and ringed in the accent; one it doesn't use is hollow. Hover a node for its
name and what it does, in the game's own words."""
from .. import themes as TH
from ..core import atlastrees as AT

NOTABLE_R, SMALL_R, START_R = 9, 5, 7          # px on screen at any scale: the two node sizes and the start
MAX_H = 420                                    # px: the tree never grows taller than this
TITLE = "Atlas Tree"


def fit(tree, x0, x1, max_h=MAX_H, pad=NOTABLE_R + 4):
    """(scale, offset x, offset y, height) so the whole tree fits x0..x1 and max_h, centerd."""
    bx0, by0, bx1, by1 = tree.bounds()
    w, h = max(1.0, bx1 - bx0), max(1.0, by1 - by0)
    room_w = max(40.0, x1 - x0 - 2 * pad)
    room_h = max(40.0, max_h - 2 * pad)
    k = min(room_w / w, room_h / h)
    ox = x0 + (x1 - x0 - w * k) / 2 - bx0 * k
    return k, ox, pad - by0 * k, h * k + 2 * pad


def draw_tree(cv, tree, x0, x1, y, used=(), tag="at"):
    """Draws the tree between x0 and x1 from y down. -> y under it. Every node gets the tag f"{tag}_{id}" and a
    tip; every drawn node is listed on cv as cv.at_nodes[tag] for tests."""
    k, ox, oy, h = fit(tree, x0, x1)
    used = set(used)

    def at(px, py):
        return ox + px * k, y + oy + py * k

    line, lit = cv.c("border_light"), cv.c("accent")
    for a, b, arc in tree.edges():
        na, nb = tree.nodes[a], tree.nodes[b]
        on = a in used and b in used
        col, wid = (lit, 2) if on else (line, 1)
        (ax, ay), (bx, by) = at(na["x"], na["y"]), at(nb["x"], nb["y"])
        if arc:
            cx, cy = at(arc[0], arc[1])
            r = arc[2] * k
            start, sweep = AT.arc_angles(arc, (na["x"], na["y"]), (nb["x"], nb["y"]))
            cv.create_arc(cx - r, cy - r, cx + r, cy + r, start=start, extent=sweep, style="arc",
                          outline=col, width=wid)
        else:
            cv.create_line(ax, ay, bx, by, fill=col, width=wid)
    drawn = []
    for nid, n in tree.nodes.items():
        drawn.append(_node(cv, n, at(n["x"], n["y"]), nid in used, f"{tag}_{nid}"))
    if not hasattr(cv, "at_nodes"):
        cv.at_nodes = {}
    cv.at_nodes[tag] = drawn
    return y + h


def _node(cv, n, xy, on, tg):
    x, y = xy
    r = {"notable": NOTABLE_R, "start": START_R}.get(n["kind"], SMALL_R)
    acc, edge = cv.c("accent"), cv.c("text_muted")
    if n["kind"] == "start":
        cv.create_oval(x - r, y - r, x + r, y + r, fill=cv.c("surface_sunken"), outline=acc, width=2, tags=(tg,))
        cv.create_oval(x - 2, y - 2, x + 2, y + 2, fill=acc, outline=acc, tags=(tg,))
    elif on:
        cv.create_oval(x - r, y - r, x + r, y + r, fill=acc, outline=TH.mix(acc, cv.c("text_strong"), .35),
                       width=2, tags=(tg,))
    else:
        cv.create_oval(x - r, y - r, x + r, y + r, fill=cv.c("surface_sunken"), outline=edge, width=1, tags=(tg,))
    tip = n["name"] or "Start"
    if n["stats"]:
        tip += "\n" + "\n".join(n["stats"])
    cv.tips[tg] = tip
    return n["id"]


def tree_card(view, cv, s, x0, x1, y, mechanics):
    """The strat's Atlas Tree box: a tab per tree when there are several, then the open tree with its used nodes.
    Hidden when the strat has no tree or the tree files are missing. -> y under it."""
    keys = [k for k in AT.tree_keys(s, mechanics) if AT.load(k) is not None]
    if not keys:
        return y
    want = getattr(view, "_mm_tree_tab", None)
    key = want if want in keys else keys[0]
    tree = AT.load(key)
    used = AT.used_nodes(s, key) & set(tree.nodes)
    taken = sum(1 for n in used if tree.nodes[n]["kind"] != "start")
    note = f"{tree.name} · {taken} of {tree.points()}"
    card, yy = view._mm_box(cv, x0, x1, y, TITLE, note=note)
    if len(keys) > 1:
        yy = _tabs(view, cv, keys, key, x0 + 20, yy - 6) + 10
    yy = draw_tree(cv, tree, x0 + 20, x1 - 20, yy, used, tag=f"at_{key}") + 16
    from ..stratview import R, _rr_points
    cv.coords(card, *_rr_points(x0, y, x1, yy, R))
    return yy


def _tabs(view, cv, keys, cur, x, y):
    """One small box per tree; the open one filled and bold. -> y under the row."""
    h = 26
    for k in keys:
        name = AT.TREES[k]
        on = k == cur
        f = ("Segoe UI", 9, "bold") if on else ("Segoe UI", 9)
        w = cv.tw(name, f) + 20
        tg = f"at_tab_{k}"
        fill = cv.c("surface_high") if on else cv.c("surface")
        TH.round_rect(cv, x, y, x + w, y + h, 4, fill=fill,
                      outline=cv.c("text_muted") if on else cv.c("border"), tags=(tg,))
        cv.text(x + w / 2, y + h / 2, name, f, fill=cv.c("text_strong") if on else cv.c("text"), anchor="center",
                tags=(tg,))
        if not on:
            cv.acts[tg] = lambda k=k: _open(view, cv, k)
        x += w + 6
    return y + h


def _open(view, cv, key):
    view._mm_tree_tab = key
    cv.later()
