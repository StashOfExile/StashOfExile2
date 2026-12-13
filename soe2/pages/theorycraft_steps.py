"""Theorycraft's five steps for the open build (mockup U2Xb68Qq9mGiK38yLvjzjJ, owner edits 11 Dec 2026: Defense is
open from the start, no printable page). Every change updates the rows it touches, in place: a status, a note or
a reason changes one widget; a new pick adds one row; nothing is torn down and built again.

The hint lines are the spec's, the owner's own words (claude/build-maker-spec.md)."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from ..core import theorycraft as TC
from ..inplace import set_cfg
from ..ui import fieldmark
from ..style import C, Tooltip

HINT_CORE = "Pick one or two. More than that and you get lost."
HINT_DEFENSE = "Do defense last. Where your validated offense sits on the tree decides which defense fits."
DEFENSE_PARTS = "Defense layer · Auras · Quality of life · Clear and mobility"
VALIDATED_NOTE = "Built from what you mark Works."
STATUS_FG = {"idea": "muted", "testing": "orange", "works": "green", "dropped": "red"}


def _fg(role):
    return C.get(role) or C["text"]


class PickBox(tk.Frame):
    """A search over Game Search's skills, supports, spirit gems, uniques and keywords: type, then pick with a click
    or Enter. on_pick(pick) gets {"n", "c", "k"}."""

    def __init__(self, parent, on_pick, search, bg):
        super().__init__(parent, bg=bg)
        self.on_pick, self.search, self.found = on_pick, search, []
        self.q = tk.StringVar()
        self.entry = fieldmark.nolinks(ttk.Entry(self, textvariable=self.q, width=34))
        self.entry.pack(anchor="w")
        self.lb = tk.Listbox(self, height=6, activestyle="dotbox", bg=C["panel"], fg=C["text"], bd=0,
                             highlightthickness=1, highlightbackground=C["line"], selectbackground=C["accent"])
        self.q.trace_add("write", lambda *_a: self._find())
        self.entry.bind("<Return>", lambda e: self._take(0))
        self.entry.bind("<Down>", lambda e: (self.lb.focus_set(), self.lb.selection_set(0)) if self.found else None)
        self.entry.bind("<Escape>", lambda e: self.close())
        self.lb.bind("<Return>", lambda e: self._take_sel())
        self.lb.bind("<ButtonRelease-1>", lambda e: self._take_sel())
        self.lb.bind("<Escape>", lambda e: self.close())

    def open(self):
        if not self.winfo_manager():
            self.pack(fill="x", pady=(8, 0))
        self.entry.focus_set()

    def close(self):
        self.q.set("")
        self.pack_forget()

    def _find(self):
        t = self.q.get().strip()
        try:
            self.found = TC.picks(self.search(t), t) if len(t) >= 2 else []
        except Exception:
            buglog.caught()
            self.found = []
        self.lb.delete(0, "end")
        for p in self.found:
            self.lb.insert("end", TC.pick_label(p))
        if self.found and not self.lb.winfo_manager():
            self.lb.pack(fill="x", pady=(4, 0))
        elif not self.found and self.lb.winfo_manager():
            self.lb.pack_forget()

    def _take_sel(self):
        sel = self.lb.curselection()
        if sel:
            self._take(sel[0])

    def _take(self, i):
        if 0 <= i < len(self.found):
            self.on_pick(self.found[i])
            self.q.set("")
            self.entry.focus_set()
        return "break"


class Chips(tk.Frame):
    """A wrapping row of removable words: one small × each. set(items) keeps the chips that stay."""

    def __init__(self, parent, on_remove, bg):
        super().__init__(parent, bg=bg)
        self.on_remove, self.bg, self.chips = on_remove, bg, {}

    def set(self, items):
        """items: [(key, text)]."""
        keys = [k for k, _t in items]
        for k in list(self.chips):
            if k not in keys:
                self.chips.pop(k).destroy()
        for k, text in items:
            if k not in self.chips:
                f = tk.Frame(self, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
                tk.Label(f, text=text, bg=C["panel"], fg=C["text"], font=("Segoe UI", 10), padx=8,
                         pady=4).pack(side="left")
                x = tk.Label(f, text="×", bg=C["panel"], fg=C["muted"], font=("Segoe UI", 10), cursor="hand2", padx=4)
                x.pack(side="left")
                x.bind("<Button-1>", lambda e, kk=k: self.on_remove(kk))
                Tooltip(x, "Remove")
                self.chips[k] = f
        for f in self.chips.values():
            f.pack_forget()
        for k in keys:
            self.chips[k].pack(side="left", padx=(0, 8), pady=2)


class VectorRow(tk.Frame):
    """One scaling vector: its name, kind, status and note. The status is a mark and a word; a click moves it on."""

    def __init__(self, parent, panel, v, bg):
        super().__init__(parent, bg=bg)
        self.panel, self.vid = panel, v["id"]
        self.name = tk.Label(self, text=v["n"], bg=bg, fg=C["text"], font=("Segoe UI", 10), anchor="w", width=24)
        self.name.pack(side="left")
        self.kind = tk.Label(self, text=v.get("c") or "", bg=bg, fg=C["muted"], font=("Segoe UI", 9), anchor="w",
                             width=12)
        self.kind.pack(side="left")
        self.status = tk.Label(self, text="", bg=bg, font=("Segoe UI", 9, "bold"), cursor="hand2", width=14,
                               anchor="w", highlightthickness=1)
        self.status.pack(side="left", padx=(0, 8))
        self.status.bind("<Button-1>", lambda e: panel.cycle(self.vid))
        Tooltip(self.status, "Click for the next status")
        self.note = tk.StringVar(value=v.get("note") or "")
        ent = fieldmark.nolinks(ttk.Entry(self, textvariable=self.note))
        ent.pack(side="left", fill="x", expand=True)
        ent.bind("<FocusOut>", lambda e: panel.set_note(self.vid, self.note.get()))
        ent.bind("<Return>", lambda e: panel.set_note(self.vid, self.note.get()))
        self.show(v)

    def show(self, v):
        role = _fg(STATUS_FG[v["status"]])
        set_cfg(self.status, text=TC.STATUS_WORDS[v["status"]], fg=role, highlightbackground=role)
        if self.note.get() != (v.get("note") or "") and self.focus_get() is None:
            self.note.set(v.get("note") or "")


class StepsPanel(tk.Frame):
    """The five steps for one build. app: for saving; build: the build dict, changed in place."""

    def __init__(self, parent, view):
        super().__init__(parent, bg=C["panel"])
        self.view, self.b = view, None
        self.rows, self.groups, self.vrows = {}, {}, {}
        self._steps_bar()
        self._core()
        self._keywords()
        self._vectors()
        self._lower()

    # ---- the frame of each step
    def _box(self, title):
        from ..chrome import section
        outer, inner = section(self, title)
        outer.pack(fill="x", pady=(0, 12))
        return outer, inner

    def _steps_bar(self):
        self.strip = tk.Frame(self, bg=C["panel"])
        self.strip.pack(fill="x", pady=(0, 12))
        self.step_lbls = {}
        for n, word in ((1, "Core"), (2, "Keywords"), (3, "Scaling"), (4, "Validated"), (5, "Defense")):
            lb = tk.Label(self.strip, text=f"{n} {word}", bg=C["panel"], font=("Segoe UI", 9, "bold"), padx=8, pady=2,
                          highlightthickness=1)
            lb.pack(side="left", padx=(0, 8))
            self.step_lbls[n] = lb

    def _core(self):
        _o, f = self._box("1 · Core interaction")
        tk.Label(f, text=HINT_CORE, bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 9), anchor="w").pack(fill="x")
        row = tk.Frame(f, bg=C["panel2"])
        row.pack(fill="x", pady=(8, 0))
        self.core_chips = Chips(row, self.remove_core, C["panel2"])
        self.core_chips.pack(side="left")
        ttk.Button(row, text="Pick from Game Search", command=lambda: self.core_pick.open()).pack(side="left")
        self.core_pick = PickBox(f, self.add_core, self.view.search, C["panel2"])

    def _keywords(self):
        _o, f = self._box("2 · Keywords")
        row = tk.Frame(f, bg=C["panel2"])
        row.pack(fill="x")
        self.kw_chips = Chips(row, self.remove_keyword, C["panel2"])
        self.kw_chips.pack(side="left")
        self.kw_btn = ttk.Button(row, text="Pull keywords from Game Search", command=self.pull_keywords)
        self.kw_btn.pack(side="left")

    def _vectors(self):
        _o, f = self._box("3 · Scaling vectors")
        self.vec_area = tk.Frame(f, bg=C["panel2"])
        self.vec_area.pack(fill="x")
        row = tk.Frame(f, bg=C["panel2"])
        row.pack(fill="x", pady=(8, 0))
        self.vec_kw = tk.StringVar()
        from ..ui.dropdown import dropdown
        self.vec_kw_cb = dropdown(row, self.vec_kw, [], width=16)
        self.vec_kw_cb.pack(side="left", padx=(0, 8))
        ttk.Button(row, text="Find ideas in Game Search", command=lambda: self.vec_pick.open()).pack(side="left")
        self.vec_pick = PickBox(f, self.add_vector, self.view.search, C["panel2"])
        self.drop_head = tk.Label(f, text="", bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 9), cursor="hand2",
                                  anchor="w")
        self.drop_head.bind("<Button-1>", lambda e: self.toggle_dropped())
        self.drop_area = tk.Frame(f, bg=C["panel2"])
        self.drop_open = False

    def _lower(self):
        two = tk.Frame(self, bg=C["panel"])
        two.pack(fill="x")
        two.columnconfigure(0, weight=1, uniform="tc")
        two.columnconfigure(1, weight=1, uniform="tc")
        from ..chrome import section
        vo, self.val_area = section(two, "4 · Validated")
        vo.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.val_rows = tk.Frame(self.val_area, bg=C["panel2"])
        self.val_rows.pack(fill="x")
        tk.Label(self.val_area, text=VALIDATED_NOTE, bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 9),
                 anchor="w").pack(fill="x", pady=(8, 0))
        do, df = section(two, "5 · Defense and other")
        do.grid(row=0, column=1, sticky="nsew")
        for line in (HINT_DEFENSE, DEFENSE_PARTS):
            tk.Label(df, text=line, bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left",
                     wraplength=420).pack(fill="x")
        self.defense = fieldmark.nolinks(tk.Text(df, height=5, wrap="word", bg=C["panel"], fg=C["text"],
                                                 insertbackground=C["text"], bd=0, highlightthickness=1,
                                                 highlightbackground=C["line"], font=("Segoe UI", 10)))
        self.defense.pack(fill="both", expand=True, pady=(8, 0))
        self.defense.bind("<FocusOut>", lambda e: self.set_defense())
        self.val_widgets = {}

    # ---- showing a build
    def show(self, b):
        if b is not self.b:
            self.b = b
            for w in self.vrows.values():
                w.destroy()
            for w in self.groups.values():
                w.destroy()
            self.vrows, self.groups = {}, {}
            self.defense.delete("1.0", "end")
            self.defense.insert("1.0", b.get("defense") or "")
            self.core_pick.close()
            self.vec_pick.close()
        self.refresh()

    def refresh(self):
        b = self.b
        if b is None:
            return
        self.core_chips.set([(p["n"], TC.pick_label(p)) for p in b["core"]])
        self.kw_chips.set([(k, k) for k in b["keywords"]])
        kws = b["keywords"] + [TC.OTHER]
        self.vec_kw_cb.configure(values=kws)
        if self.vec_kw.get() not in kws:
            self.vec_kw.set(kws[0])
        self._refresh_vectors()
        self._refresh_validated()
        done = TC.steps_done(b)
        for n, lb in self.step_lbls.items():
            lit = done.get(n, n == 5 and bool(b.get("defense")))
            set_cfg(lb, bg=C["accent"] if lit else C["panel"], fg=C["panel"] if lit else C["text"],
                    highlightbackground=C["accent"] if lit else C["line"])

    def _refresh_vectors(self):
        b, bg = self.b, C["panel2"]
        groups = TC.by_keyword(b)
        want = [kw for kw, vs in groups if vs]
        for kw in list(self.groups):
            if kw not in want:
                self.groups.pop(kw).destroy()
        shown = set()
        for kw, vs in groups:
            if not vs:
                continue
            g = self.groups.get(kw)
            if g is None:
                g = self.groups[kw] = tk.Frame(self.vec_area, bg=bg)
                tk.Label(g, text=kw, bg=bg, fg=C["accent"], font=("Segoe UI", 10, "bold"), anchor="w").pack(fill="x")
            for v in vs:
                shown.add(v["id"])
                r = self.vrows.get(v["id"])
                if r is not None and r.master is not g:
                    r.destroy()
                    r = None
                if r is None:
                    r = self.vrows[v["id"]] = VectorRow(g, self, v, bg)
                    r.pack(fill="x", pady=2)
                r.show(v)
        for g in self.groups.values():
            g.pack_forget()
        for kw in want:
            self.groups[kw].pack(fill="x", pady=(0, 8))
        self._refresh_dropped(shown)

    def _refresh_dropped(self, shown):
        gone = TC.dropped(self.b)
        bg = C["panel2"]
        for vid in list(self.vrows):
            if vid not in shown and vid not in {v["id"] for v in gone}:
                self.vrows.pop(vid).destroy()
        for v in gone:
            r = self.vrows.get(v["id"])
            if r is not None and r.master is not self.drop_area:
                r.destroy()
                r = None
            if r is None:
                r = self.vrows[v["id"]] = VectorRow(self.drop_area, self, v, bg)
                r.pack(fill="x", pady=2)
            r.show(v)
        if gone:
            set_cfg(self.drop_head, text=f"{'▾' if self.drop_open else '▸'} Tried and dropped · {len(gone)}")
            if not self.drop_head.winfo_manager():
                self.drop_head.pack(fill="x", pady=(8, 0))
            if self.drop_open and not self.drop_area.winfo_manager():
                self.drop_area.pack(fill="x", after=self.drop_head)
        else:
            self.drop_head.pack_forget()
            self.drop_area.pack_forget()

    def _refresh_validated(self):
        vs = TC.validated(self.b)
        ids = [v["id"] for v in vs]
        for vid in list(self.val_widgets):
            if vid not in ids:
                self.val_widgets.pop(vid)[0].destroy()
        for n, v in enumerate(vs, 1):
            w = self.val_widgets.get(v["id"])
            if w is None:
                w = self.val_widgets[v["id"]] = self._val_row(v)
            set_cfg(w[1], text=str(n))
        for f, *_r in self.val_widgets.values():
            f.pack_forget()
        for vid in ids:
            self.val_widgets[vid][0].pack(fill="x", pady=2)

    def _val_row(self, v):
        bg = C["panel2"]
        f = tk.Frame(self.val_rows, bg=bg)
        num = tk.Label(f, text="", bg=bg, fg=C["muted"], width=4, anchor="w")
        num.pack(side="left")
        tk.Label(f, text=v["n"], bg=bg, fg=C["text"], font=("Segoe UI", 10), anchor="w", width=20).pack(side="left")
        for mark, d, tip in (("▼", 1, "Move down"), ("▲", -1, "Move up")):      # (packed right: ▲ shows first)
            b = tk.Label(f, text=mark, bg=bg, fg=C["muted"], cursor="hand2", padx=4)
            b.pack(side="right")
            b.bind("<Button-1>", lambda e, dd=d, vid=v["id"]: self.move(vid, dd))
            Tooltip(b, tip)
        reason = tk.StringVar(value=v.get("reason") or "")
        ent = fieldmark.nolinks(ttk.Entry(f, textvariable=reason))
        ent.pack(side="left", fill="x", expand=True, padx=(0, 4))
        ent.bind("<FocusOut>", lambda e, vid=v["id"]: self.set_reason(vid, reason.get()))
        ent.bind("<Return>", lambda e, vid=v["id"]: self.set_reason(vid, reason.get()))
        return f, num, reason

    # ---- changes
    def changed(self):
        self.view.save()
        self.refresh()
        self.view.build_changed(self.b)

    def add_core(self, pick):
        if TC.add_core(self.b, pick):
            self.changed()

    def remove_core(self, name):
        TC.remove_core(self.b, name)
        self.changed()

    def pull_keywords(self):
        n = TC.add_keywords(self.b, TC.keywords_from_core(self.b))
        if n:
            self.changed()
        else:
            self.view.say("No new keywords from the core picks." if self.b["core"] else
                          "Pick a core skill first.")

    def remove_keyword(self, word):
        TC.remove_keyword(self.b, word)
        self.changed()

    def add_vector(self, pick):
        if TC.add_vector(self.b, self.vec_kw.get(), pick):
            self.changed()

    def cycle(self, vid):
        v = TC.vector(self.b, vid)
        if v is not None:
            TC.set_status(self.b, vid, TC.next_status(v["status"]))
            self.changed()

    def set_note(self, vid, text):
        v = TC.vector(self.b, vid)
        if v is not None and (v.get("note") or "") != text.strip():
            v["note"] = text.strip()
            self.view.save()

    def set_reason(self, vid, text):
        v = TC.vector(self.b, vid)
        if v is not None and (v.get("reason") or "") != text.strip():
            v["reason"] = text.strip()
            self.view.save()

    def move(self, vid, d):
        if TC.move_validated(self.b, vid, d):
            self.changed()

    def set_defense(self):
        if self.b is None:
            return
        text = self.defense.get("1.0", "end").strip()
        if text != (self.b.get("defense") or ""):
            self.b["defense"] = text
            self.changed()

    def toggle_dropped(self):
        self.drop_open = not self.drop_open
        if not self.drop_open:
            self.drop_area.pack_forget()
        self.refresh()
