"""Sortable list headings: the one shared part every table uses (sorting plan, steps 1 and 2).

    from .ui.sortable import sortable
    sortable(tree, {"name": "word", "worth": "number", "time": "time", "when": "date", "tier": "rank"})

A click on a heading sorts by that column; a second click turns it around. The heading shows ▲ or ▼. Words read A to
Z first, numbers, times and dates high to low first, ranks best first (soe2/core/sortkeys.py). A column left out of
kinds doesn't sort. When the page fills its list again, the order is kept: listkit's restripe calls reapply() once
the rows settle. A tree with groups sorts inside each group. A heading's text stays the page's own: set it with
tree.heading(col, text=...) as before; the mark is added after it."""
import tkinter as tk

from .. import buglog
from ..core import sortkeys as SK

UP, DOWN = " ▲", " ▼"


class Sorter:
    def __init__(self, tree, kinds, first=None, desc=None, on_sort=None, top=True, values=None):
        for col, kind in kinds.items():
            if kind not in SK.KINDS:
                raise ValueError(f"{col}: unknown column kind {kind!r}")
        self.tree, self.kinds, self.on_sort = tree, dict(kinds), on_sort
        self.top = bool(top)                     # False: the groups at the top keep the page's order; rows sort inside
        self.values = dict(values or {})         # col -> fn(iid): what that column sorts by, when the cell text isn't it
        self.col, self.desc = None, False
        self.titles = {}
        for col in self.kinds:
            self.titles[col] = self._bare(tree.heading(col, "text"))
            tree.heading(col, command=lambda c=col: self.click(c))
        if first:
            self.col = first
            self.desc = SK.FIRST_DESC[self.kinds[first]] if desc is None else bool(desc)
        self.marks()

    @staticmethod
    def _bare(text):
        t = str(text or "")
        for m in (UP, DOWN):
            if t.endswith(m):
                return t[:-len(m)]
        return t

    def click(self, col):
        """A heading was clicked: that column, or the same column turned around."""
        if col == self.col:
            self.desc = not self.desc
        else:
            self.col, self.desc = col, SK.FIRST_DESC[self.kinds[col]]
        self.apply()
        if self.on_sort is not None:
            try:
                self.on_sort(self.col, self.desc)
            except Exception:
                buglog.caught()

    def marks(self):
        """▲ or ▼ after the sorted heading's own text; the others show their text alone."""
        for col in self.kinds:
            try:
                cur = self._bare(self.tree.heading(col, "text"))
                if cur:
                    self.titles[col] = cur
                mark = (DOWN if self.desc else UP) if col == self.col else ""
                self.tree.heading(col, text=self.titles[col] + mark)
            except tk.TclError:
                pass

    def _cell(self, iid):
        if self.col in self.values:
            return self.values[self.col](iid)
        if self.col == "#0":
            return self.tree.item(iid, "text")
        return self.tree.set(iid, self.col)

    def apply(self):
        """Sort the rows now, inside each group, and mark the heading."""
        if self.col is None:
            return
        tree, kind = self.tree, self.kinds[self.col]

        def walk(parent):
            kids = tree.get_children(parent)
            if not kids:
                return
            if parent == "" and not self.top:
                for iid in kids:
                    walk(iid)
                return
            want = SK.order([(i, self._cell(i)) for i in kids], kind, self.desc)
            if list(kids) != want:
                for n, iid in enumerate(want):
                    tree.move(iid, parent, n)
            for iid in want:
                walk(iid)
        try:
            walk("")
        except tk.TclError:
            pass
        self.marks()


def sortable(tree, kinds, first=None, desc=None, on_sort=None, top=True, values=None):
    """Make tree's headings sort by the kinds given (column id -> word, number, time, date or rank). first: the
    column sorted when the list opens. on_sort(col, desc): to save the choice. top=False: a tree of groups keeps its
    groups in the page's order and sorts the rows inside each. values: {col: fn(row id)} for a column whose shown
    text isn't what it sorts by, such as prices in mixed currencies. -> the Sorter (also tree.sorter)."""
    s = Sorter(tree, kinds, first, desc, on_sort, top, values)
    tree.sorter = s
    if first:
        s.apply()
    return s


def reapply(tree):
    """The list's rows changed: put them back in the chosen order (listkit calls this before restriping)."""
    s = getattr(tree, "sorter", None)
    if s is None or s.col is None:
        return
    try:
        s.apply()
    except Exception:
        buglog.caught()


def in_sort_order(tree, rows):
    """rows for a fill, [(iid, {text=, values=, ...})], put in the order the picked heading sorts them, so a page
    that updates its rows in place (inplace.tv_sync) finds them already in order and changes only the cells. A
    column sorted by its own values= function can't be read before the rows exist: those rows come back as given."""
    s = getattr(tree, "sorter", None)
    if s is None or s.col is None or s.col in s.values:
        return rows
    if s.col == "#0":
        cell = lambda kw: kw.get("text", "")                                  # noqa: E731
    else:
        cols = list(tree["columns"] or ())
        if s.col not in cols:
            return rows
        at = cols.index(s.col)
        cell = lambda kw: (list(kw.get("values") or ()) + [""] * (at + 1))[at]  # noqa: E731
    by_id = dict(rows)
    return [(i, by_id[i]) for i in SK.order([(i, cell(kw)) for i, kw in rows], s.kinds[s.col], s.desc)]


def fit_heading(tree, title, width):
    """i0502: a column's width, at least wide enough for its heading and the sort mark, at this screen's font size."""
    import tkinter.font as tkfont
    from tkinter import ttk
    try:
        font = ttk.Style(tree).lookup("Treeview.Heading", "font") or "TkHeadingFont"
        need = tkfont.Font(root=tree, font=font).measure(f"{title}{DOWN}") + 24
    except tk.TclError:
        buglog.caught()
        need = 0
    return max(int(width), need)


def heading_tip(tree, col, text):
    """A tip on one column's heading: a Treeview heading has no widget of its own, so one Tooltip follows the mouse
    and shows text only over that heading. Several columns share the tree's one Tooltip. tree.ur_tips maps column
    id to its tip, for tests."""
    from ..style import Tooltip
    tips = getattr(tree, "ur_tips", None)
    if tips is None:
        tips = tree.ur_tips = {}
        tip = Tooltip(tree, "")

        def hover(e):
            cols = list(tree["columns"] or ())
            at = tree.identify_column(e.x)
            want = ""
            if tree.identify_region(e.x, e.y) == "heading" and at.startswith("#") and at[1:].isdigit():
                n = int(at[1:]) - 1
                want = tips.get(cols[n], "") if 0 <= n < len(cols) else ""
            if want != tip.text:
                tip.hide()
                tip.text = want
                if want:
                    tip._enter()
            tip.at = (tree.winfo_rootx() + e.x, tree.winfo_rooty() + e.y + 22)
        tree.bind("<Motion>", hover, add="+")
    tips[col] = text
