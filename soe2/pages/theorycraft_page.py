"""The Forge › Theorycraft, Phase 1 (owner OK 11 Dec 2026; plan relay R-A53 section 5; mockup
U2Xb68Qq9mGiK38yLvjzjJ): your builds on the left, the open build's five steps on the right.

The builds are saved in theorycraft.json in the data folder, on every change. Picks come from Game Search's bundled
data. GGG ToS: no game files, no network, no screen, clipboard or key reads; nothing leaves the PC except a Markdown
file you export yourself."""
import tkinter as tk
from tkinter import filedialog, simpledialog, ttk

from .. import buglog
from ..config import load_json, save_json
from ..core import theorycraft as TC
from ..style import C, M, S_, ScrollArea, Tooltip
from ..ui import fieldmark

KEY = "theorycraft"
EMPTY = "No builds yet."                                  # waits for the owner's OK
NEW_NAME = "New build"


class TheorycraftView:
    def __init__(self, app, body):
        self.app, self.body = app, body
        try:
            self.store = TC.load(load_json)
        except Exception:
            buglog.caught()
            self.store = TC.empty()
        self.cur = None
        self.page = tk.Frame(body, bg=C["panel"])
        self.page.pack(fill="both", expand=True)
        self.page.columnconfigure(1, weight=1)
        self.page.rowconfigure(0, weight=1)
        self._left()
        self._right()
        self.show_list()

    # ---- the builds list
    def _left(self):
        from ..chrome import section
        outer, f = section(self.page, "My builds", expand=True)
        outer.grid(row=0, column=0, sticky="nsw", padx=(M, S_), pady=M)
        self.list_title = outer.section_bar
        self.q = tk.StringVar()
        ent = fieldmark.nolinks(ttk.Entry(f, textvariable=self.q, width=26))
        ent.pack(fill="x")
        from ..ui.hint import hint
        hint(ent, self.q, "Search builds")
        self.q.trace_add("write", lambda *_a: self.show_list())
        tv = self.tv = ttk.Treeview(f, columns=("sum",), show="tree headings", height=14, selectmode="browse")
        tv.heading("#0", text="Build", anchor="w")
        tv.heading("sum", text="Progress", anchor="w")
        tv.column("#0", width=150, stretch=True)
        tv.column("sum", width=130, stretch=False)
        tv.pack(fill="both", expand=True, pady=(S_, 0))
        from ..ui.sortable import sortable
        sortable(tv, {"#0": "word", "sum": "word"})
        tv.bind("<<TreeviewSelect>>", lambda e: self.picked())
        tv.bind("<F2>", lambda e: (self.rename(), "break")[-1])
        if hasattr(self.app, "list_register"):
            self.app.list_register(KEY, tv, delete=lambda sel: self.delete(), multi=False)
        tv.menu_actions = lambda sel: [("Rename", self.rename), ("Duplicate", self.duplicate)]
        btns = tk.Frame(f, bg=C["panel2"])
        btns.pack(fill="x", pady=(S_, 0))
        ttk.Button(btns, text="New build", style="Primary.TButton", command=self.new).pack(side="left")
        self.dup_btn = ttk.Button(btns, text="Duplicate", command=self.duplicate, state="disabled")
        self.dup_btn.pack(side="left", padx=(S_, 0))
        if hasattr(self.app, "undo_button"):
            self.app.undo_button(btns, KEY, side="left", padx=(S_, 0))

    def _right(self):
        from ..chrome import EmptyState
        from .theorycraft_steps import StepsPanel
        self.right = tk.Frame(self.page, bg=C["panel"])
        self.right.grid(row=0, column=1, sticky="nsew", padx=(0, M), pady=M)
        self.scroll = ScrollArea(self.right, C["panel"])
        self.steps = StepsPanel(self.scroll.inner, self)
        self.steps.pack(fill="x")
        foot = tk.Frame(self.scroll.inner, bg=C["panel"])
        foot.pack(fill="x", pady=(4, 0))
        tk.Label(foot, text=TC.CREDIT, bg=C["panel"], fg=C["muted"], font=("Segoe UI", 9)).pack(side="left")
        self.export_btn = ttk.Button(foot, text="Export Markdown", command=self.export)
        self.export_btn.pack(side="right")
        from ..ui import fax
        self.fax_btn = None
        if not fax.gone():
            self.fax_btn = ttk.Button(foot, text="Send a fax", command=self.fax)
            self.fax_btn.pack(side="right", padx=(0, S_))
        Tooltip(self.export_btn, "Saves this build as a Markdown file, with the workflow's credit.")
        self.empty = EmptyState(self.right, text=EMPTY, button=(NEW_NAME, self.new))

    def show_list(self):
        from ..inplace import tv_sync
        rows = [(b["id"], {"text": b["name"], "values": (TC.summary(b),)})
                for b in TC.search_builds(self.store, self.q.get())]
        tv_sync(self.tv, rows)
        n = len(self.store["builds"])
        try:
            self.list_title.set_title(f"My builds · {n}")
        except Exception:
            pass
        if self.cur is None or TC.find(self.store, self.cur) is None:
            self.cur = rows[0][0] if rows else None
        if self.cur and self.cur in self.tv.get_children() and self.cur not in self.tv.selection():
            self.tv.selection_set(self.cur)
        self.show_build()

    def show_build(self):
        b = TC.find(self.store, self.cur) if self.cur else None
        if b is None:
            self.scroll.pack_forget()
            self.empty.place(relx=0.5, rely=0.4, anchor="center")
            self.dup_btn.configure(state="disabled")
            return
        self.empty.place_forget()
        if not self.scroll.winfo_manager():
            self.scroll.pack(fill="both", expand=True)
        self.dup_btn.configure(state="normal")
        self.steps.show(b)

    def picked(self):
        sel = self.tv.selection()
        if sel and sel[0] != self.cur:
            self.steps.set_defense()                     # (a half-typed defense note is kept first)
            self.cur = sel[0]
            self.show_build()

    # ---- builds
    def new(self):
        name = simpledialog.askstring(NEW_NAME, "Name:", initialvalue=NEW_NAME, parent=self.page)
        if name is None:
            return
        b = TC.new_build(self.store, name.strip() or NEW_NAME)
        self.cur = b["id"]
        self.q.set("")
        self.save()
        self.show_list()

    def rename(self):
        b = TC.find(self.store, self.cur)
        if b is None:
            return
        name = simpledialog.askstring("Rename build", "Name:", initialvalue=b["name"], parent=self.page)
        if name and name.strip():
            TC.rename(self.store, b["id"], name)
            self.save()
            self.show_list()

    def duplicate(self):
        b = TC.duplicate(self.store, self.cur) if self.cur else None
        if b is not None:
            self.cur = b["id"]
            self.save()
            self.show_list()

    def delete(self):
        gone = TC.delete(self.store, self.cur) if self.cur else None
        if gone is None:
            return
        self.cur = None
        self.save()
        self.show_list()
        if hasattr(self.app, "push_undo"):
            self.app.push_undo(KEY, gone[1]["name"], lambda: self.undo_delete(gone))

    def undo_delete(self, gone):
        TC.restore(self.store, gone)
        self.cur = gone[1]["id"]
        self.save()
        self.show_list()

    # ---- called by the steps
    def search(self, text):
        from .. import gamesearch
        return gamesearch.search(text)

    def save(self):
        try:
            TC.save(save_json, self.store)
        except Exception:
            buglog.caught()
            self.say("Theorycraft couldn't save. Check that the data folder can be written to.")

    def build_changed(self, b):
        if b["id"] in self.tv.get_children():
            self.tv.item(b["id"], values=(TC.summary(b),))

    def say(self, text):
        fn = getattr(self.app, "_say", None)
        if callable(fn):
            fn(text, 6)

    def fax(self):
        from ..ui import fax
        if self.fax_btn is not None:
            self.fax_btn.destroy()
            self.fax_btn = None
        return fax.send(self.page, over=self.page.winfo_toplevel())

    def export(self):
        b = TC.find(self.store, self.cur)
        if b is None:
            return
        self.steps.set_defense()
        safe = "".join(ch for ch in b["name"] if ch.isalnum() or ch in " _-").strip() or "build"
        path = filedialog.asksaveasfilename(parent=self.page, defaultextension=".md", initialfile=f"{safe}.md",
                                            filetypes=[("Markdown", "*.md")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(TC.markdown(b))
            self.say(f"Saved {b['name']} as Markdown.")
        except OSError:
            buglog.caught()
            self.say("The Markdown file couldn't be saved. Pick another folder.")
