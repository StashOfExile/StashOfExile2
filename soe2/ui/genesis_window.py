"""The Genesis Tree in a window of its own, opened from a Breach strat's Atlas Tree box: read only from an opened
strat, picking in New strat and Edit. The Atlas Tree's view draws it: the same node shapes, links and curves, laid out
as in the game. Built hidden and shown once, sized to the tree and kept on the app's monitor. A pick restyles only
the nodes it took or dropped and their links, so nothing is redrawn."""
import tkinter as tk

from .. import buglog
from ..core import genesistree as GT
from . import atlastree as AV

TITLE = "Genesis Tree"
BUTTON_TIP = "Open the Genesis Tree"
PAD, HEAD = 20, 48                       # px: the edge and the count line's band
SEC_H = 22                               # px: room over the tree for the top section's name
FULL_TEXT = "No points left in {name}: {cap} of {cap}."     # owner, 9 Dec: a pick past a section's limit
WIDE = 1200                              # px: the window is never wider than this, nor the monitor's 85 %


def size_for(tree, room_w, room_h):
    """(window width, window height) that fit the tree into room_w x room_h at the tree's own shape."""
    w = min(WIDE, int(room_w * .85))
    k, _ox, _oy, h = AV.fit(tree, PAD, w - PAD, max_h=room_h * .85 - HEAD - SEC_H - PAD)
    bx0, _by0, bx1, _by1 = tree.bounds()
    tree_w = (bx1 - bx0) * k + 2 * (AV.NOTABLE_R + 4)
    return int(max(480, tree_w + 2 * PAD)), int(HEAD + SEC_H + h + PAD)


def open_window(app, parent, ids, pick=None, changed=None):
    """-> the window, or None when the tree file is missing. ids: the strat's node ids. pick: None for read only,
    else fn(node id) -> the new ids or None. changed: fn(ids) after a pick or Clear picks."""
    tree = GT.spread(GT.load())                  # r191 owner: the five sections spaced apart
    if tree is None:
        return None
    from ..stratview import StratCanvas
    from ..style import center_over, dialog_anchor, monitor_rect
    win = tk.Toplevel(parent)
    win.withdraw()
    win.title(TITLE)
    try:
        win.transient(parent.winfo_toplevel())
    except tk.TclError:
        buglog.caught()
    box = {"ids": set(ids or ()), "tree": tree, "pick": pick, "changed": changed}
    cv = StratCanvas(win, app, lambda c: _draw(c, box))
    cv.pack(fill="both", expand=True)
    win.gs_canvas = cv
    win.bind("<Escape>", lambda _e: win.destroy())
    cx, cy = dialog_anchor(win, parent)
    l, t, r, b = monitor_rect(win, cx, cy)
    center_over(win, parent, size=size_for(tree, r - l, b - t))
    win.update_idletasks()
    cv.redraw()
    win.deiconify()
    win.lift()
    win.focus_set()
    return win


def _draw(cv, box):
    tree, w = box["tree"], max(cv.winfo_width(), 200)
    cv.text(PAD, HEAD / 2, GT.count_text(tree, box["ids"]), ("Segoe UI", 10), fill=cv.c("text_muted"), anchor="w",
            tags=("gt_count",))
    cv.text(w / 2, HEAD / 2, box.get("msg", ""), ("Segoe UI", 10, "bold"), fill=cv.c("bad", "text"),
            anchor="center", tags=("gt_msg",))
    if box["pick"]:
        _clear_button(cv, box, w)
    h = max(cv.winfo_height(), 200)
    bottom = AV.draw_tree(cv, tree, PAD, w - PAD, HEAD + SEC_H, box["ids"], tag="gt", max_h=h - HEAD - SEC_H - PAD)
    _section_labels(cv, box, w, h)
    if box["pick"]:
        AV.bind_drag(cv)
        for nid, n in tree.nodes.items():
            if n["kind"] != "start":
                cv.acts[f"gt_{nid}"] = lambda nid=nid: _pick(cv, box, nid)
    return bottom + PAD


def _section_labels(cv, box, w, h):
    """Each section's name and points over its top node: Rings · 3 of 10."""
    tree = box["tree"]
    k, ox, oy, _h = AV.fit(tree, PAD, w - PAD, h - HEAD - SEC_H - PAD)
    for i, (sec, taken, cap) in enumerate(GT.section_counts(tree, box["ids"])):
        ids = sec["ids"] | {sec["start"]}
        top = min(tree.nodes[n]["y"] for n in ids)
        cx = sum(tree.nodes[n]["x"] for n in ids) / len(ids)
        cv.text(ox + cx * k, HEAD + SEC_H + oy + top * k - AV.NOTABLE_R - 6, GT.section_text(sec, taken, cap),
                ("Segoe UI", 9, "bold"), fill=cv.c("text_muted"), anchor="s", tags=(f"gt_sec_{i}",))


def _say_full(cv, box, nid):
    """A refused pick: one line in the window naming the full section. Any pick that works clears it."""
    sec = GT.full_section(box["tree"], box["ids"], nid) if nid is not None else None
    box["msg"] = FULL_TEXT.format(name=sec["name"], cap=GT.cap_of(sec)) if sec else ""
    cv.itemconfigure("gt_msg", text=box["msg"])


def _pick(cv, box, nid):
    ids = box["pick"](nid)
    if ids is None:
        return _say_full(cv, box, nid)
    _say_full(cv, box, None)
    before, box["ids"] = box["ids"], set(ids)
    AV.restyle_changed(cv, box["tree"], before, box["ids"], "gt")
    _after(cv, box)
    mark = {"before": set(box["ids"])}

    def apply(n):
        got = box["pick"](n)
        if got is None:
            _say_full(cv, box, n)
            return False
        box["ids"] = set(got)
        return True

    def flush():
        AV.restyle_changed(cv, box["tree"], mark["before"], box["ids"], "gt")
        mark["before"] = set(box["ids"])
        _after(cv, box)
    nodes = {f"gt_{n}": n for n, v in box["tree"].nodes.items() if v["kind"] != "start"}
    AV.drag_begin(cv, nodes, nid, nid in box["ids"], lambda n: n in box["ids"], apply, flush)


def _after(cv, box):
    cv.itemconfigure("gt_count", text=GT.count_text(box["tree"], box["ids"]))
    for i, (sec, taken, cap) in enumerate(GT.section_counts(box["tree"], box["ids"])):
        cv.itemconfigure(f"gt_sec_{i}", text=GT.section_text(sec, taken, cap))
    _clear_button(cv, box, max(cv.winfo_width(), 200))
    if box["changed"]:
        box["changed"](sorted(box["ids"]))


def _clear(cv, box):
    dropped, box["ids"] = list(box["ids"]), set()
    for nid in dropped:
        if nid in box["tree"].nodes:
            AV.restyle(cv, box["tree"], nid, (), "gt")
    _after(cv, box)


def _clear_button(cv, box, w):
    """Clear picks, grayed while nothing is picked. Only its own items are drawn again."""
    cv.delete("gt_clear")
    for table in (cv.acts, cv.lifts, cv.tips):
        table.pop("gt_clear", None)
    on = bool(box["ids"])
    cv.button(w - PAD, (HEAD - 32) / 2, "Clear picks", "gt_clear", lambda: _clear(cv, box), h=32, anchor="e",
              enabled=on, tip="Untick the picks" if on else "Nothing picked yet")
