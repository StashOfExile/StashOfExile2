"""n20261130zi, d63 owner 9 Dec: Settings › Privacy & community › Unmatched mods review, for admins only.

A list of the mod lines 3 or more installs could not match, as the board grouped them today. n20261130zj, d66 A:
the right-click menu's Mark resolved takes a line off the list on the board, and Undo resolved puts the last ones
back. Nothing is matched here. The data side is soe2/online/unmatched_review.py."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from ..online import unmatched_review as UR
from ..style import C, over_app
from ..ui.sortable import heading_tip, sortable

TITLE = "Unmatched mods review"
COLS = (("mod", "Mod", 460), ("installs", "Installs", 80), ("variants", "Wordings", 90), ("last", "Last seen", 100),
        ("bases", "Bases", 240))
BASES_TIP = "Base types this line was sent on, most installs first."


def open_list(app, fetch=None, resolve=None):
    """The window, or None for a player who is not an admin. A second open raises the window already open."""
    if not app.ur_admin():
        return None
    old = getattr(app, "ur_win", None)
    try:
        if old is not None and old.winfo_exists():
            old.deiconify()
            old.lift()
            return old
    except tk.TclError:
        pass
    fetch = fetch or UR.fetch
    resolve = resolve or UR.resolve
    P1 = C["panel"]
    w = tk.Toplevel(app.root, bg=P1, padx=16, pady=12)
    w.title(TITLE)
    w.transient(app.root)
    w.bind("<Escape>", lambda e: w.destroy())
    f = tk.Frame(w, bg=P1)
    f.pack(fill="both", expand=True)
    tv = ttk.Treeview(f, columns=[c for c, _t, _w in COLS], show="headings", selectmode="extended", height=16)
    for c, t, wd in COLS:
        tv.heading(c, text=t)
        tv.column(c, width=wd, anchor="w", stretch=c == "mod")
    sortable(tv, {"mod": "word", "installs": "number", "variants": "number", "last": "date", "bases": "word"})
    heading_tip(tv, "bases", BASES_TIP)
    sb = ttk.Scrollbar(f, orient="vertical", command=tv.yview)
    tv.configure(yscrollcommand=sb.set)
    tv.pack(side="left", fill="both", expand=True)
    sb.pack(side="left", fill="y")
    msg = tk.Label(w, text="Loading…", bg=P1, fg=C["muted"], anchor="w", justify="left")
    msg.pack(fill="x", pady=(8, 8))
    bar = tk.Frame(w, bg=P1)
    bar.pack(fill="x")
    rv = _Rows(app, w, tv, msg, resolve)
    shown = rv.shown

    def fill(res):
        if w.winfo_exists():
            rv.fill(res)

    tv.menu_actions = rv.actions

    def reload():
        msg.config(text="Loading…", fg=C["muted"])
        app.run_bg(fetch, fill)

    def copy():
        try:
            app.root.clipboard_clear()
            app.root.clipboard_append("\n".join(f"{r[1]}\t{r[2]}" for r in shown))
        except tk.TclError:
            buglog.caught()
    ttk.Button(bar, text="Close", style="Quiet.TButton", command=w.destroy).pack(side="right")
    cp = ttk.Button(bar, text="Copy all", command=copy)
    cp.pack(side="right", padx=(0, 8))
    cp.state(["disabled"])
    rv.cp = cp
    app.ur_win = w
    w.ur_parts = {"tv": tv, "msg": msg, "copy": cp, "reload": reload, "mark": rv.mark, "undo": rv.undo}
    over_app(w, app.dlg_parent())
    reload()
    return w


class _Rows:
    """The list's rows and the right-click menu's Mark resolved and Undo resolved. A change updates only the rows it
    touches. data: the board's last answer; gone: lines resolved since; last: the rows Undo resolved puts back;
    order: row ids as the board listed them, so an undone row goes back in its place."""

    def __init__(self, app, w, tv, msg, resolve):
        self.app, self.w, self.tv, self.msg, self.resolve = app, w, tv, msg, resolve
        self.cp = None
        self.shown, self.data, self.gone, self.last, self.order = [], {}, set(), [], []

    def actions(self, sel):
        return [("Mark resolved", self.mark, bool(sel)), ("Undo resolved", self.undo, bool(self.last))]

    def say(self):
        d = self.data if isinstance(self.data, dict) else {}
        groups = [g for g in d.get("groups") or [] if not isinstance(g, dict)
                  or str(g.get("text") or "").strip() not in self.gone]
        self.msg.config(text=UR.status(dict(d, groups=groups)), fg=C["muted"])
        self._copy_state()

    def _copy_state(self):
        if self.cp is not None:
            self.cp.state(["!disabled"] if self.shown else ["disabled"])

    def fill(self, res):
        ok, got = res if isinstance(res, tuple) and len(res) == 2 else (False, "The board did not answer.")
        self.tv.delete(*self.tv.get_children())
        self.shown.clear()
        self.data, self.gone, self.last, self.order = {}, set(), [], []
        if not ok:
            self.msg.config(text=str(got), fg=C["red"])
            self._copy_state()
            return
        self.shown.extend(UR.rows(got))
        self.data, self.order = got, [r[0] for r in self.shown]
        for r in self.shown:
            self.tv.insert("", "end", iid=r[0], values=r[1:])
        self.say()

    def _answered(self, res):
        """True when the board took it; else its words show under the list."""
        ok, why = res if isinstance(res, tuple) and len(res) == 2 else (False, "The board did not answer.")
        if not self.w.winfo_exists():
            return False
        if not ok:
            self.msg.config(text=str(why), fg=C["red"])
        return ok

    def mark(self):
        sel = set(self.tv.selection())
        rows = [r for r in self.shown if r[0] in sel]
        if not rows:
            return

        def done(res):
            if not self._answered(res):
                return
            for r in rows:
                if self.tv.exists(r[0]):
                    self.tv.delete(r[0])
                self.shown.remove(r)
                self.gone.add(r[1])
            self.last = rows
            self.say()
        self.app.run_bg(lambda: self.resolve([r[1] for r in rows]), done)

    def undo(self):
        rows = list(self.last)
        if not rows:
            return

        def done(res):
            if not self._answered(res):
                return
            for r in rows:
                at = sum(1 for c in self.tv.get_children()
                         if c in self.order and self.order.index(c) < self.order.index(r[0]))
                self.tv.insert("", at, iid=r[0], values=r[1:])
                self.shown.append(r)
                self.gone.discard(r[1])
            self.last = []
            self.say()
        self.app.run_bg(lambda: self.resolve([r[1] for r in rows], undo=True), done)
