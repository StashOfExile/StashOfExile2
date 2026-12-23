"""Game Search's category tree on the page, r223: one row per node of soe2/core/gs_tree.py, drawn like the app's
sidebar, with its fold marks and nav colors from soe2/sidebar.py.

The rows are built once for a tree and kept. A pick, a fold, a search or new counts change only the rows' words,
colors and grid places; rows are built again only when the list of categories itself changes, as after a new patch.
The picked row is lit, bold and marked ✓. Keyboard: Tab to the tree, Up and Down move, Right opens, Left folds or
goes up, Enter or Space picks; the row under the keyboard has a ring. A click on a branch's name picks it and opens
or folds it, the same as its arrow, r227; a folded picked branch stays folded until it is opened again.

    tv = CategoryTree(frame, scroll, on_pick)
    tv.set(tree, counts, total, active)"""
import tkinter as tk

from ..core import gs_tree as GT
from ..inplace import set_cfg
from ..sidebar import FOLD_OPEN, FOLD_SHUT, nav_roles
from ..style import C
from ..themes import raw, subscribe

ALL = "All"
INDENT = 16
KEYS = ("Up", "Down", "Left", "Right", "Return", "space", "KP_Enter")


class CategoryTree:
    def __init__(self, frame, scroll, on_pick):
        self.frame, self.scroll, self.on_pick = frame, scroll, on_pick
        self.tree, self.ids, self.rows = None, [], {}
        self.open, self.counts, self.total, self.active = set(), {}, 0, None
        self.auto = set()                                # branches a pick opened; the next pick elsewhere folds them
        self.shut = None                                 # the picked branch, folded by hand: a pick leaves it folded
        self.cursor, self.hover, self.focused = None, None, False
        frame.configure(takefocus=1)
        frame.grid_columnconfigure(0, weight=1)
        for k in KEYS:
            frame.bind(f"<{k}>", lambda e, k=k: self.key(k) or "break")
        frame.bind("<FocusIn>", lambda e: self._focus(True))
        frame.bind("<FocusOut>", lambda e: self._focus(False))
        subscribe(lambda t: self._paint(), owner=frame)

    # ---- what is shown
    def set(self, tree, counts, total, active):
        ids = [None] + [n.id for n in tree.nodes]
        if ids != self.ids or not all(r[1].winfo_exists() for r in self.rows.values()):
            self._build(tree, ids)
        self.tree, self.counts, self.total, self.active = tree, counts, total, active
        want = set()
        if active is not None and tree.node(active):
            want = set(tree.chain(active)) | ({active} if tree.node(active).kids and active != self.shut else set())
        self.open -= self.auto - want
        self.auto = want - self.open | (self.auto & want)
        self.open |= want
        if self.cursor not in self.rows:
            self.cursor = active
        self._place()
        self._paint()

    def _build(self, tree, ids):
        for w in self.frame.winfo_children():
            w.destroy()
        self.tree, self.ids, self.rows = tree, ids, {}
        for i, nid in enumerate(ids):
            n = tree.node(nid) if nid is not None else None
            depth = n.depth if n else 0
            row = tk.Frame(self.frame, bg=C["panel"], cursor="hand2", highlightthickness=1,
                           highlightbackground=C["panel"], highlightcolor=C["panel"])
            fold = tk.Label(row, width=2, anchor="w", font=("Segoe UI Symbol", 9), padx=0)
            fold.pack(side="left", padx=(4 + INDENT * depth, 0))
            name = tk.Label(row, anchor="w", padx=2, pady=4)
            cnt = tk.Label(row, padx=8, font=("Segoe UI", 9))
            cnt.pack(side="right")                       # the count claims its room first, then the name
            name.pack(side="left", fill="x", expand=True)
            for w in (row, name, cnt):
                w.bind("<Button-1>", lambda e, k=nid: self.head(k))
            fold.bind("<Button-1>", lambda e, k=nid: self.toggle(k) if self._kids(k) else self.pick(k))
            for w in (row, fold, name, cnt):
                w.bind("<Enter>", lambda e, k=nid: self._hover(k), add="+")
                w.bind("<Leave>", lambda e, k=nid: self._hover(None), add="+")
            self.rows[nid] = (nid, row, fold, name, cnt)
            row.grid(row=i, column=0, sticky="ew", pady=1)

    def _kids(self, nid):
        n = self.tree.node(nid) if self.tree is not None and nid is not None else None
        return n.kids if n else []

    def visible(self):
        return [i for i in self.ids if i is None or all(a in self.open for a in self.tree.chain(i))]

    def shown(self, nid):
        r = self.rows.get(nid)
        return bool(r and r[1].grid_info())

    def row(self, nid):
        return self.rows.get(nid)

    def _place(self):
        vis = set(self.visible())
        for nid, (_k, row, *_r) in self.rows.items():
            if nid in vis and not row.grid_info():
                row.grid()
            elif nid not in vis and row.grid_info():
                row.grid_remove()

    def _paint(self, only=None):
        with raw():                                      # A134: the theme's own colors, not toned a second time
            self._paint_rows(nav_roles(), only)

    def _paint_rows(self, roles, only):
        for nid in (only or self.rows):
            if nid not in self.rows:
                continue
            _k, row, fold, name, cnt = self.rows[nid]
            n = self.tree.node(nid) if nid is not None else None
            num = self.total if nid is None else self.counts.get(nid, 0)
            on = self.active == nid
            bg = roles["sel_bg"] if on else roles["hov_bg"] if self.hover == nid else C["panel"]
            ring = C["accent"] if self.focused and self.cursor == nid else bg
            set_cfg(row, bg=bg, highlightbackground=ring, highlightcolor=ring)
            kids = n.kids if n else []
            set_cfg(fold, text=(FOLD_OPEN if nid in self.open else FOLD_SHUT) if kids else "", bg=bg, fg=roles["grp"])
            fg = roles["sel_txt"] if on else roles["txt"] if num else C["muted"]
            set_cfg(name, text=("✓ " if on else "") + (n.label if n else ALL), bg=bg, fg=fg,
                    font=("Segoe UI", 10, "bold" if on or (n and n.depth == 0 and kids) else "normal"))
            set_cfg(cnt, text=f"{num:,}", bg=bg, fg=C["muted"])

    # ---- doing
    def head(self, nid):
        """A click on a row's name: a branch opens or folds, the same as its arrow, and is picked."""
        if self._kids(nid) and nid in self.open:
            self.open.discard(nid)
            self.auto.discard(nid)
            self.shut = nid
            self._place()
        elif self._kids(nid):
            self.shut = None
            self.open.add(nid)
            self.auto.discard(nid)
            self._place()
        self.pick(nid)

    def pick(self, nid):
        if nid != self.shut:
            self.shut = None
        self.cursor = nid
        self.frame.focus_set()
        self.on_pick(nid)

    def toggle(self, nid):
        if nid in self.open:
            self.fold(nid)
        else:
            if nid == self.shut:
                self.shut = None
            self.open.add(nid)
            self.auto.discard(nid)
            self._place()
            self._paint([nid])

    def fold(self, nid):
        self.open.discard(nid)
        self.auto.discard(nid)
        if nid == self.active:
            self.shut = nid
        if self.cursor is not None and self.tree is not None and nid in self.tree.chain(self.cursor):
            self.cursor = nid
        self._place()
        self._paint()

    def _hover(self, nid):
        old, self.hover = self.hover, nid
        self._paint([old, nid])

    def _focus(self, on):
        self.focused = on
        self._paint([self.cursor])

    def focus_node(self, nid):
        old, self.cursor = self.cursor, nid
        self._paint([old, nid])

    def key(self, k):
        """One key on the tree: move, open, fold or pick."""
        vis = self.visible()
        cur = self.cursor if self.cursor in vis else None
        at = vis.index(cur)
        kids = self._kids(cur)
        if k in ("Up", "Down"):
            self.focus_node(vis[max(0, min(len(vis) - 1, at + (1 if k == "Down" else -1)))])
        elif k == "Right" and kids:
            self.toggle(cur) if cur not in self.open else self.focus_node(kids[0])
        elif k == "Left":
            if cur in self.open:
                self.fold(cur)
            elif cur is not None and self.tree.node(cur).parent:
                self.focus_node(self.tree.node(cur).parent)
        elif k in ("Return", "space", "KP_Enter"):
            self.pick(cur)
        self._see(self.cursor)

    def _see(self, nid):
        r = self.rows.get(nid)
        cv = getattr(self.scroll, "canvas", None)
        if not r or cv is None:
            return
        h = max(self.frame.winfo_height(), 1)
        top, bottom = cv.yview()
        y0, y1 = r[1].winfo_y() / h, (r[1].winfo_y() + r[1].winfo_height()) / h
        if y0 < top:
            cv.yview_moveto(y0)
        elif y1 > bottom:
            cv.yview_moveto(max(0.0, y1 - (bottom - top)))
