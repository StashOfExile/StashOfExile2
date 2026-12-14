"""Usage Statistics, owner 14 Dec 2026: Settings › Privacy & community › Usage Statistics, for admins only.

The board's weekly totals of pages opened and tools used, newest week first and least used first in each week, so
what to prune or improve is at the top. Read-only. The data side is soe2/online/usage_review.py."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from ..online import usage_review as UR
from ..style import C, over_app
from ..ui.sortable import sortable

TITLE = "Usage Statistics"
COLS = (("week", "Week", 90), ("kind", "Kind", 70), ("name", "Name", 260), ("uses", "Uses", 80),
        ("installs", "Installs", 80))


def open_list(app, fetch=None):
    """The window, or None for a player who is not an admin. A second open raises the window already open."""
    if not app.ur_admin():
        return None
    old = getattr(app, "us_win", None)
    try:
        if old is not None and old.winfo_exists():
            old.deiconify()
            old.lift()
            return old
    except tk.TclError:
        pass
    fetch = fetch or UR.fetch
    P1 = C["panel"]
    w = tk.Toplevel(app.root, bg=P1, padx=16, pady=12)
    w.title(TITLE)
    w.transient(app.root)
    w.bind("<Escape>", lambda e: w.destroy())
    f = tk.Frame(w, bg=P1)
    f.pack(fill="both", expand=True)
    tv = ttk.Treeview(f, columns=[c for c, _t, _w in COLS], show="headings", selectmode="extended", height=18)
    for c, t, wd in COLS:
        tv.heading(c, text=t)
        tv.column(c, width=wd, anchor="w", stretch=c == "name")
    sortable(tv, {"week": "word", "kind": "word", "name": "word", "uses": "number", "installs": "number"})
    sb = ttk.Scrollbar(f, orient="vertical", command=tv.yview)
    tv.configure(yscrollcommand=sb.set)
    tv.pack(side="left", fill="both", expand=True)
    sb.pack(side="left", fill="y")
    msg = tk.Label(w, text="Loading…", bg=P1, fg=C["muted"], anchor="w", justify="left")
    msg.pack(fill="x", pady=(8, 8))
    bar = tk.Frame(w, bg=P1)
    bar.pack(fill="x")
    shown = []

    def fill(res):
        try:
            if not w.winfo_exists():
                return
        except tk.TclError:
            return
        ok, got = res if isinstance(res, tuple) and len(res) == 2 else (False, "The board did not answer.")
        tv.delete(*tv.get_children())
        shown.clear()
        if not ok:
            msg.config(text=str(got), fg=C["red"])
        else:
            shown.extend(UR.rows(got))
            for r in shown:
                tv.insert("", "end", iid=r[0], values=r[1:])
            msg.config(text=UR.status(got), fg=C["muted"])
        cp.state(["!disabled"] if shown else ["disabled"])

    def reload():
        msg.config(text="Loading…", fg=C["muted"])
        app.run_bg(fetch, fill)

    def copy():
        try:
            app.root.clipboard_clear()
            app.root.clipboard_append("\n".join("\t".join(map(str, r[1:])) for r in shown))
        except tk.TclError:
            buglog.caught()
    ttk.Button(bar, text="Close", style="Quiet.TButton", command=w.destroy).pack(side="right")
    cp = ttk.Button(bar, text="Copy all", command=copy)
    cp.pack(side="right", padx=(0, 8))
    cp.state(["disabled"])
    app.us_win = w
    w.us_parts = {"tv": tv, "msg": msg, "copy": cp, "reload": reload}
    over_app(w, app.dlg_parent())
    reload()
    return w
