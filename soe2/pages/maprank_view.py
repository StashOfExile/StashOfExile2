"""Rank maps one at a time, approved mockup i0564: one map on a card, its group's progress on the left, the rank
buttons in three groups, Back and Skip, Next up and Just ranked. It takes the Map Library list's place on the page;
Back to the list brings the list back. Built once: a rank, a skip or a pick changes the labels in place.
In the Drawer the group list hides; everything else stays."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from .. import maplib as ML
from ..core import maprank as MR
from ..style import C, Tooltip
from ..ui import fieldmark

NEXT_N = 4
NARROW = 720
DONE = "Every map here is ranked."


class MapRankView:
    """Mixed into App with MapLibraryPage."""

    def build_mr_view(self, page):
        P1 = C["panel"]
        v = self.mr_view = tk.Frame(page, bg=P1)
        self.mr = {"set": None, "only_new": True, "skipped": set(), "hist": [], "recent": [], "cur": None,
                   "back": None, "pos": 0}
        self._mr_toolbar(v)
        cols = tk.Frame(v, bg=P1)
        cols.pack(fill="both", expand=True)
        self.mr_left = self._mr_sets(cols)
        self.mr_left.pack(side="left", fill="y", padx=(0, 16))
        right = self.mr_right = tk.Frame(cols, bg=P1)
        right.pack(side="left", fill="both", expand=True)
        self._mr_card(right)
        self._mr_lists(right)
        for k, r in (("s", "S"), ("a", "A"), ("b", "B"), ("c", "C"), ("d", "D"), ("x", "Avoid")):
            v.bind(f"<KeyPress-{k}>", lambda _e, rr=r: self.mr_rank(rr))
        v.bind("<Left>", lambda _e: self.mr_back())
        v.bind("<Right>", lambda _e: self.mr_skip())
        v.bind("<Escape>", lambda _e: self.mr_close())
        v.bind("<Configure>", self._mr_resized, add="+")
        return v

    def _mr_toolbar(self, v):
        from ..ui.chips import ChipRow
        P1 = C["panel"]
        bar = tk.Frame(v, bg=P1)
        bar.pack(fill="x", pady=(0, 8))
        self.mr_q = tk.StringVar()
        self.mr_q.trace_add("write", lambda *_a: self.root.after_idle(self.mr_refresh))
        ent = fieldmark.nolinks(ttk.Entry(bar, textvariable=self.mr_q, width=24))
        ent.pack(side="left")
        Tooltip(ent, "Search maps")
        row = self.mr_chips = ChipRow(bar)
        row.pack(side="left", padx=(12, 0))
        row.add("new", "Not ranked yet", on=True, fn=self.mr_chip, tip="Only maps you have not ranked yet")
        row.add("all", "All maps", fn=self.mr_chip)
        ttk.Button(bar, text="‹ Back to the list", command=self.mr_close).pack(side="right")
        self.mr_bar = bar
        self.ml_rank_ask = tk.BooleanVar(value=self.rank_ask_on())
        sw = ttk.Checkbutton(bar, text="Ask me on the Overlay", variable=self.ml_rank_ask, style="Card.TCheckbutton",
                             command=lambda: self.rank_ask_set(bool(self.ml_rank_ask.get())))
        sw.pack(side="right", padx=(0, 12))
        Tooltip(sw, "Ask me to rank a map I have not ranked, on the overlay")
        from ..style import flowify
        flowify(bar)                                     # the Drawer: the row wraps, nothing is cut off

    def _mr_sets(self, parent):
        P2 = C["panel2"]
        left = tk.Frame(parent, bg=P2, width=250, padx=12, pady=12, highlightthickness=1,
                        highlightbackground=C["line"])
        left.pack_propagate(False)
        tk.Label(left, text="WHERE YOU ARE", bg=P2, fg=C["muted"], font=("Segoe UI", 9, "bold"), anchor="w").pack(
            fill="x", pady=(0, 8))
        self.mr_rows = {}
        for title, _kinds in MR.SETS:
            row = tk.Frame(left, bg=P2, padx=8, pady=8, cursor="hand2", highlightthickness=1,
                           highlightbackground=P2)
            top = tk.Frame(row, bg=P2)
            top.pack(fill="x")
            name = tk.Label(top, bg=P2, fg=C["text"], font=("Segoe UI", 10), anchor="w")
            name.pack(side="left")
            ct = tk.Label(top, bg=P2, fg=C["muted"], font=("Segoe UI", 9))
            ct.pack(side="right")
            bar = tk.Canvas(row, height=4, bg=P2, highlightthickness=0)
            bar.pack(fill="x", pady=(4, 0))
            for wdg in (row, top, name, ct, bar):
                wdg.bind("<Button-1>", lambda _e, t=title: self.mr_pick_set(t))
            self.mr_rows[title] = (row, top, name, ct, bar)
        return left

    def _mr_card(self, right):
        P2, SUNK = C["panel2"], C["odd"]
        card = tk.Frame(right, bg=P2, padx=24, pady=16, highlightthickness=1, highlightbackground=C["line"])
        card.pack(fill="x")
        w = self.mr_w = {}
        head = tk.Frame(card, bg=P2)
        head.pack(fill="x")
        w["set"] = tk.Label(head, bg=P2, fg=C["text"], font=("Segoe UI", 12, "bold"))
        w["set"].pack(side="left")
        w["pos"] = tk.Label(head, bg=P2, fg=C["muted"], font=("Segoe UI", 9))
        w["pos"].pack(side="right")
        w["pos_tip"] = Tooltip(w["pos"], "")
        box = tk.Frame(card, bg=SUNK, pady=16, highlightthickness=1, highlightbackground=C["line"])
        box.pack(fill="x", pady=(12, 12))
        w["name"] = tk.Label(box, bg=SUNK, fg=C["text"], font=("Segoe UI", 20, "bold"))
        w["name"].pack()
        w["chips"] = tk.Label(box, bg=SUNK, fg=C["muted"], font=("Segoe UI", 9))
        w["chips"].pack(pady=(8, 0))
        facts = tk.Frame(card, bg=P2)
        facts.pack(fill="x", pady=(0, 16))
        for key, cap in (("runs", "YOUR RUNS"), ("com", "PLAYERS")):
            f = tk.Frame(facts, bg=C["panel"], padx=12, pady=8, highlightthickness=1, highlightbackground=C["line"])
            f.pack(side="left", fill="x", expand=True, padx=(0, 10 if key == "runs" else 0))
            tk.Label(f, text=cap, bg=C["panel"], fg=C["muted"], font=("Segoe UI", 9), anchor="w").pack(fill="x")
            w[key] = tk.Label(f, bg=C["panel"], fg=C["text"], font=("Segoe UI", 10), anchor="w")
            w[key].pack(fill="x")
            w[key + "_tip"] = Tooltip(f, "")
        self._mr_rate(card)
        self._mr_nav(card)

    def _mr_rate(self, card):
        P2 = C["panel2"]
        rate = tk.Frame(card, bg=P2)
        rate.pack()
        self.mr_btns, self.mr_groups = {}, []
        for word in MR.WORDS:
            g = tk.Frame(rate, bg=P2)
            g.pack(side="left", padx=8)
            self.mr_groups.append(g)
            tk.Label(g, text=word.upper(), bg=P2, fg=C["muted"], font=("Segoe UI", 9, "bold")).pack(fill="x")
            ttk.Separator(g).pack(fill="x", pady=(2, 8))
            btns = tk.Frame(g, bg=P2)
            btns.pack()
            for r in [x for x in MR.RANKS if MR.WORD[x] == word]:
                b = tk.Frame(btns, bg=C["panel"], width=78, height=54, cursor="hand2", highlightthickness=1,
                             highlightbackground=C["gold_dim"])
                b.pack(side="left", padx=4)
                b.pack_propagate(False)
                big = tk.Label(b, text="✕ Avoid" if r == "Avoid" else r, bg=C["panel"], fg=C["text"],
                               font=("Segoe UI", 12, "bold"))
                big.pack(pady=(8, 0))
                small = tk.Label(b, text=f"press {MR.KEYS[r]}", bg=C["panel"], fg=C["muted"], font=("Segoe UI", 9))
                small.pack()
                for wdg in (b, big, small):
                    wdg.bind("<Button-1>", lambda _e, rr=r: self.mr_rank(rr))
                b.big = big
                self.mr_btns[r] = b
            tk.Label(g, text=MR.MEANS[word], bg=P2, fg=C["muted"], font=("Segoe UI", 9)).pack(pady=(8, 0))

    def _mr_nav(self, card):
        P2 = C["panel2"]
        nav = tk.Frame(card, bg=P2)
        nav.pack(pady=(16, 0))
        self.mr_back_btn = ttk.Button(nav, text="‹ Back", command=self.mr_back)
        self.mr_back_btn.pack(side="left", padx=8)
        self.mr_back_tip = Tooltip(self.mr_back_btn, "")
        skip = ttk.Button(nav, text="Skip", command=self.mr_skip)
        skip.pack(side="left", padx=8)
        Tooltip(skip, "Leave it for later. It stays in Not ranked yet")
        prog = tk.Frame(card, bg=P2)
        prog.pack(fill="x", pady=(16, 0))
        w = self.mr_w
        w["at"] = tk.Label(prog, bg=P2, fg=C["muted"], font=("Segoe UI", 9))
        w["at"].pack(side="left")
        w["left"] = tk.Label(prog, bg=P2, fg=C["muted"], font=("Segoe UI", 9))
        w["left"].pack(side="right")                     # packed before the bar, so the bar gives way
        w["bar"] = tk.Canvas(prog, height=5, bg=P2, highlightthickness=0, width=60)
        w["bar"].pack(side="left", fill="x", expand=True, padx=8)
        Tooltip(w["left"], "Maps left to rank. Skipped maps come back at the end.")

    def _mr_lists(self, right):
        P1, P2 = C["panel"], C["panel2"]
        tk.Label(right, text="S A B C D X rank · ← back · → skip · Esc close", bg=P1, fg=C["muted"],
                 font=("Segoe UI", 9), anchor="w").pack(fill="x", pady=(8, 0))
        lists = tk.Frame(right, bg=P1)
        lists.pack(fill="x", pady=(12, 0))
        self.mr_lists = {}
        for key, cap in (("next", "NEXT UP"), ("recent", "RECENTLY RANKED")):
            f = tk.Frame(lists, bg=P2, padx=16, pady=8, highlightthickness=1, highlightbackground=C["line"])
            f.pack(side="left", fill="both", expand=True, padx=(0, 16 if key == "next" else 0))
            tk.Label(f, text=cap, bg=P2, fg=C["muted"], font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
            rows = []
            for _i in range(NEXT_N):
                row = tk.Frame(f, bg=P2)
                row.pack(fill="x", pady=2)
                a = tk.Label(row, bg=P2, fg=C["text"], font=("Segoe UI", 9), anchor="w")
                a.pack(side="left")
                b = tk.Label(row, bg=P2, fg=C["muted"], font=("Segoe UI", 9))
                b.pack(side="right")
                rows.append((a, b))
            self.mr_lists[key] = rows

    def _mr_resized(self, e):
        if e.widget is not self.mr_view:
            return
        narrow = e.width < NARROW
        if narrow != getattr(self, "_mr_narrow", None):
            self._mr_narrow = narrow
            if narrow:
                self.mr_left.pack_forget()
            else:
                self.mr_left.pack(side="left", fill="y", padx=(0, 16), before=self.mr_right)
            for g in self.mr_groups:
                g.pack_configure(padx=4 if narrow else 9)
            for b in self.mr_btns.values():
                b.configure(width=62 if narrow else 78)
                b.pack_configure(padx=2 if narrow else 4)
                b.big.configure(font=("Segoe UI", 10 if narrow else 13, "bold"))

    # ---------------- what it shows
    def mr_names(self, title):
        kinds = dict(MR.SETS).get(title, ())
        q = self.mr_q.get().strip().lower() if hasattr(self, "mr_q") else ""
        return sorted((n for n, e in ML.library().items() if e.get("kind") in kinds and (not q or q in n.lower())),
                      key=str.lower)

    def mr_queue(self):
        m = self.mr
        return MR.queue(self.mr_names(m["set"]), ML.ranks(), m["skipped"], m["only_new"])

    def mr_open(self):
        """Rank maps one at a time: the first group with maps left, the list hidden."""
        m = self.mr
        if m["set"] is None:
            ranks = ML.ranks()
            m["set"] = next((t for t, done, n in MR.progress(ML.library(), ranks) if done < n), MR.SETS[0][0])
        self.ml_list_view.pack_forget()
        self.mr_view.pack(fill="both", expand=True)
        self.mr_refresh()
        self.mr_view.focus_set()

    def mr_close(self):
        self.mr_view.pack_forget()
        self.ml_list_view.pack(fill="both", expand=True)
        self.ml_fill()

    def mr_chip(self, key):
        self.mr_chips.set("new", key == "new")
        self.mr_chips.set("all", key == "all")
        self.mr["only_new"] = key == "new"
        self.mr["back"] = None
        self.mr_refresh()

    def mr_pick_set(self, title):
        m = self.mr
        m.update(set=title, back=None, hist=[], pos=0)
        self.mr_refresh()

    def mr_refresh(self):
        """Every label from the state, in place."""
        try:
            self._mr_paint_sets()
            self._mr_paint_card()
            self._mr_paint_lists()
        except tk.TclError:
            buglog.caught()

    def _mr_paint_sets(self):
        prog = {t: (d, n) for t, d, n in MR.progress(ML.library(), ML.ranks())}
        P2 = C["panel2"]
        for title, (row, top, name, ct, bar) in self.mr_rows.items():
            if title not in prog:
                row.pack_forget()
                continue
            row.pack(fill="x", pady=1)
            d, n = prog[title]
            on = title == self.mr["set"]
            bg = C["sel"] if on else P2
            for wdg in (row, top, name, ct, bar):
                wdg.configure(bg=bg)
            row.configure(highlightbackground=C["accent"] if on else P2)
            name.configure(text=("▸ " if on else "") + title, font=("Segoe UI", 10, "bold" if on else "normal"))
            ct.configure(text=f"{d} of {n}" + (" ✓" if d == n else ""))
            bar.delete("all")
            width = max(int(bar.winfo_width()), 40)
            bar.create_rectangle(0, 0, width, 4, fill=C["key"], outline="")
            if d:
                bar.create_rectangle(0, 0, max(2, int(width * d / n)), 4, outline="",
                                     fill=C["accent"] if on else C["muted"])

    def _mr_paint_card(self):
        from ..tracker import fmt_time
        m, w = self.mr, self.mr_w
        q = self.mr_queue()
        cur = m["back"] or (q[0] if q else None)
        m["cur"] = cur
        w["set"].config(text=m["set"] or "")
        done = len(m["hist"])
        total = done + len(q) + (1 if m["back"] and m["back"] not in q else 0)
        at = f"{min(done + 1, total)} of {total}" if total else "0 of 0"
        w["pos"].config(text=at)
        w["pos_tip"].text = f"{done} done, {total} in all."
        e = ML.library().get(cur) or {}
        w["name"].config(text=cur or DONE)
        w["chips"].config(text=f"{e.get('kind', '')} · Level {e['level']}" if e.get("level") else e.get("kind", ""))
        s = self.ml_stats().get(cur) if cur else None
        w["runs"].config(text=f"{s['runs']} runs · Avg {fmt_time(s['avg'])} · Best {fmt_time(s['best'])}" if s
                         else "–")
        w["runs_tip"].text = MR.runs_tip(s)
        c = ML.community().get(cur) if cur else None
        w["com"].config(text=MR.players_text(c))
        w["com_tip"].text = MR.players_tip(c)
        mine = ML.ranks().get(cur)
        for r, b in self.mr_btns.items():
            b.configure(highlightbackground=C["accent"] if r == mine else C["gold_dim"], cursor="hand2" if cur else "arrow")
            b.big.configure(fg=C["text"] if cur else C["muted"],
                            text=("✕ Avoid" if r == "Avoid" else r) + (" ✓" if r == mine else ""))
        self.mr_back_btn.state(["!disabled"] if m["hist"] else ["disabled"])
        self.mr_back_tip.text = "Back to the map before this one" if m["hist"] else "Nothing before this one yet"
        w["at"].config(text=at)
        w["left"].config(text=f"{len(q)} left")
        bar = w["bar"]
        bar.delete("all")
        width = max(int(bar.winfo_width()), 40)
        bar.create_rectangle(0, 0, width, 5, fill=C["key"], outline="")
        if total and done:
            bar.create_rectangle(0, 0, max(2, int(width * done / total)), 5, fill=C["muted"], outline="")

    def _mr_paint_lists(self):
        lib, ranks = ML.library(), ML.ranks()
        q = [n for n in self.mr_queue() if n != self.mr["cur"]][:NEXT_N]
        for (a, b), n in zip(self.mr_lists["next"], q + [None] * NEXT_N):
            e = lib.get(n) or {}
            a.config(text=n or "")
            b.config(text=f"{e.get('kind', '')} · {e['level']}" if n and e.get("level") else e.get("kind", ""))
        recent = self.mr["recent"][:NEXT_N]
        for (a, b), n in zip(self.mr_lists["recent"], recent + [None] * NEXT_N):
            a.config(text=n or "")
            b.config(text=MR.rank_text(ranks.get(n)) if n else "")

    # ---------------- actions
    def mr_rank(self, rank):
        m = self.mr
        cur = m["cur"]
        if not cur:
            return
        ML.set_rank([cur], rank)
        m["hist"].append(cur)
        m["recent"] = [cur] + [n for n in m["recent"] if n != cur]
        m["skipped"].discard(cur)
        m["back"] = None
        try:
            self.tracker_fill_maps()
        except Exception:
            buglog.caught()
        self.mr_refresh()

    def mr_skip(self):
        m = self.mr
        if m["cur"]:
            m["skipped"].add(m["cur"])
        m["back"] = None
        self.mr_refresh()

    def mr_back(self):
        m = self.mr
        if m["hist"]:
            m["back"] = m["hist"].pop()
            self.mr_refresh()
