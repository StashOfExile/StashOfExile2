"""Codex › Boss Ledger (BETA, owner's mockup of 6 Dec 2026): every boss, grouped Pinnacle, Map bosses and Towers;
its runs from the Session timer, its numbers, what the app knows about it, the drops you logged and its recent runs.

The numbers come from bossledger.py; this file only draws them. Nothing here reads the game: the Session timer
already keeps each map run and who spoke in it. All of it stays on this PC."""
import tkinter as tk
from tkinter import ttk

from .. import bossledger as BL
from .. import buglog
from ..core import leagues as LG
from ..chrome import section
from ..style import C, Tooltip, autowrap, flowify
from ..ui import fieldmark

ALL = "All"
SORTS = ("Most runs", "A to Z", "Last run")
RESISTS = ("Fire", "Cold", "Lightning", "Chaos")
TILES = (("runs", "Runs"), ("encounters", "Encounters"), ("best", "Fastest"), ("usual", "Usual run"), ("deaths", "Deaths"),
         ("clean", "Runs without a death"), ("last", "Last run"))

HEADS = (("#0", "boss", "Boss", "w"), ("area", "area", "Area", "w"), ("runs", "runs", "Runs", "center"),
         ("drops", "drops", "Drops", "center"))

NO_LINES = "No boss lines found: check that Output Dialogue To Chat is on."

HOW = {"encounters": "Runs where the log shows the boss speak."}


def _ui(w):
    """The screen's size factor: 1 at 96 DPI. Column widths grow with it, so text never clips on a big screen."""
    try:
        return max(1.0, float(w.tk.call("tk", "scaling")) / (96 / 72))
    except tk.TclError:
        return 1.0


def _secs(v):
    from ..tracker import fmt_time
    return "-" if v is None else fmt_time(v)


def _ago(ts):
    from ..focus import ago
    return ago(ts) if ts else "-"


class BossLedgerView:
    """Built once, hidden; a pick, a search or new runs change only the parts that show them."""

    def __init__(self, app, parent):
        self.app, self.rows, self.boss = app, [], None
        self.q, self.group = tk.StringVar(), ALL
        self.league, self.sort, self.drop = tk.StringVar(), tk.StringVar(value=SORTS[0]), tk.StringVar()
        from ..config import SETTINGS
        self.league.set(SETTINGS.get("league") or LG.ALL_LEAGUES)
        self.page = tk.Frame(parent, bg=C["panel"])
        self._bar()
        # owner, 7 Dec 2026: the list takes about 45% and the split drags
        body = ttk.PanedWindow(self.page, orient="horizontal")
        body.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self._list(body)
        self._detail(body)
        self.page.pack(fill="both", expand=True)

    # ---------------------------------------------------------------- the toolbar
    def _bar(self):
        from ..style import SegBar
        from ..ui.dropdown import dropdown
        P = C["panel"]
        bar = tk.Frame(self.page, bg=P)
        bar.pack(fill="x", padx=16, pady=(12, 8))
        se = fieldmark.nolinks(ttk.Entry(bar, textvariable=self.q, width=28))
        se.pack(side="left")
        Tooltip(se, "Search bosses or maps")
        from ..ui.hint import hint
        hint(se, self.q, "Search bosses")
        self.q.trace_add("write", lambda *_: self.fill())
        self.seg = SegBar(bar, (ALL,) + tuple(g for g, _k in BL.GROUPS), command=self._group, bg=P)
        self.seg.pack(side="left", padx=(12, 0))
        self.lb = lb = dropdown(bar, self.league, [], on_pick=lambda _v: self.refresh(), width=18,
                                postcommand=self._leagues)
        lb.pack(side="left", padx=(12, 0))
        ttk.Button(bar, text="Export CSV", command=self.export).pack(side="right")
        srt = tk.Frame(bar, bg=P)                    # the Sort word and its pick wrap together
        srt.pack(side="right", padx=(0, 12))
        tk.Label(srt, text="Sort", bg=P, fg=C["muted"]).pack(side="left", padx=(0, 8))
        sb = dropdown(srt, self.sort, SORTS, on_pick=lambda _v: self._combo_sort(), width=12)
        sb.pack(side="left")
        flowify(bar)                                 # i0502: in the Drawer the row wraps, the league and Sort stay

    def _group(self, value):
        self.group = value
        self.fill()

    def _leagues(self):
        from ..config import SETTINGS
        tr = getattr(self.app, "tk_sessions", None)
        lgs = LG.choices(SETTINGS.get("league") or "", list(getattr(tr, "items", None) or []), time_key="started")
        self.lb.configure(values=lgs)
        return lgs

    # ---------------------------------------------------------------- the list, left
    def _list(self, body):
        left = tk.Frame(body, bg=C["panel"])
        body.add(left, weight=9)
        u = _ui(body)
        self.tree = ttk.Treeview(left, columns=("area", "runs", "drops"), show="tree headings", selectmode="browse")
        self.col_sort = None                         # (column, high to low or Z to A): a clicked heading
        for cid, col, title, anc in HEADS:
            self.tree.heading(cid, text=title, anchor=anc, command=lambda c=col: self.sort_by(c))
        self.tree.column("#0", width=int(240 * u), minwidth=int(120 * u), stretch=True)
        self.tree.column("area", width=int(170 * u), minwidth=int(80 * u), stretch=True)
        self.tree.column("runs", width=int(64 * u), minwidth=int(48 * u), anchor="e", stretch=False)
        self.tree.column("drops", width=int(64 * u), minwidth=int(48 * u), anchor="e", stretch=False)
        sb = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.count = tk.Label(left, text="", bg=C["panel"], fg=C["muted"], anchor="w")
        self.count.pack(side="bottom", fill="x", pady=(8, 0))
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._picked())
        for g, _k in BL.GROUPS:
            self.tree.insert("", "end", iid="g:" + g, text=g.upper(), open=True)

    def sort_by(self, col):
        """A clicked heading: words A to Z, numbers high to low; the same heading again turns it around."""
        first = BL.SORT_COLS[col]
        self.col_sort = (col, not self.col_sort[1]) if self.col_sort and self.col_sort[0] == col else (col, first)
        for cid, c, title, anc in HEADS:
            mark = (" ▼" if self.col_sort[1] else " ▲") if c == col else ""
            self.tree.heading(cid, text=title + mark)
        self.fill()

    def _combo_sort(self):
        self.col_sort = None
        for cid, _c, title, _a in HEADS:
            self.tree.heading(cid, text=title)
        self.fill()

    def _shown(self):
        q = self.q.get().strip().lower()
        out = [r for r in self.rows if (self.group == ALL or r["group"] == self.group)
               and (not q or q in r["boss"].lower() or any(q in a.lower() for a in r["areas"]))]
        if self.col_sort:
            return BL.sort_rows(out, *self.col_sort)
        key = {"A to Z": lambda r: r["boss"].lower(), "Last run": lambda r: -r["last"]}.get(self.sort.get())
        return sorted(out, key=key) if key else out

    def fill(self):
        """The list: rows move, change or hide in place; nothing is rebuilt."""
        t, shown = self.tree, self._shown()
        want = {"b:" + r["boss"] for r in shown}
        for g, _k in BL.GROUPS:
            for iid in t.get_children("g:" + g):
                if iid not in want:
                    t.detach(iid)
        n = {g: 0 for g, _k in BL.GROUPS}
        for r in shown:
            iid, g = "b:" + r["boss"], "g:" + r["group"]
            more = len(r["areas"]) - 1
            area = (r["areas"][0] + (f" +{more}" if more > 0 else "")) if r["areas"] else ""
            vals = (area, r["runs"] or "-", (len(r["drops"]) or "-") if r["chase"] else "")
            text = r["boss"]
            if t.exists(iid):
                if t.item(iid, "values") != tuple(str(v) for v in vals) or t.item(iid, "text") != text:
                    t.item(iid, text=text, values=vals)
            else:
                t.insert(g, "end", iid=iid, text=text, values=vals)
            t.move(iid, g, n[r["group"]])
            n[r["group"]] += 1
        for g, _k in BL.GROUPS:
            if n[g] and (self.group == ALL or self.group == g):
                t.reattach("g:" + g, "", [x for x, _y in BL.GROUPS].index(g))
            else:
                t.detach("g:" + g)
        ran = sum(1 for r in self.rows if r["runs"])
        self.count.configure(text=f"{len(self.rows)} bosses · {ran} with a run")
        if self.boss is None and shown:
            # the most run boss opens first; i0502 item 50: with no runs yet, the first row the list shows, not
            # one further down
            first = next((kid for g in t.get_children() for kid in t.get_children(g)), "b:" + shown[0]["boss"])
            self.select(shown[0]["boss"] if shown[0]["runs"] else first[2:])
            t.yview_moveto(0)                        # (the group's heading stays in view)
        elif self.boss is not None:
            self._show(self.boss)

    def select(self, boss):
        iid = "b:" + boss
        if self.tree.exists(iid):
            self.tree.selection_set(iid)
            self.tree.see(iid)
        self._show(boss)

    def _picked(self):
        sel = self.tree.selection()
        if sel and sel[0].startswith("b:"):
            self._show(sel[0][2:])

    # ---------------------------------------------------------------- the detail, right
    def _detail(self, body):
        P2 = C["panel2"]
        o, d = section(body, "Boss")
        body.add(o, weight=11)
        self.d_outer = o
        head = tk.Frame(d, bg=P2)
        head.pack(fill="x")
        self.d_name = tk.Label(head, text="", bg=P2, fg=C["text"], font=("Segoe UI", 16), anchor="w")
        self.d_name.pack(side="left")
        self.d_where = tk.Label(head, text="", bg=P2, fg=C["muted"], anchor="w")
        self.d_where.pack(side="left", padx=(12, 0))
        from ..ui.outlink import OutLink
        self.d_page = OutLink(head, "poe2db", bg=P2)         # packed only for a boss with a page
        tiles = tk.Frame(d, bg=P2)
        tiles.pack(fill="x", pady=(8, 0))
        self.d_tiles = {}
        for i, (k, label) in enumerate(TILES):
            f = tk.Frame(tiles, bg=P2)
            f.pack(side="left", padx=(0, 16))
            v = tk.Label(f, text="-", bg=P2, fg=C["text"], font=("Segoe UI", 16, "bold"), anchor="w")
            v.pack(anchor="w")
            tk.Label(f, text=label, bg=P2, fg=C["muted"], anchor="w").pack(anchor="w")
            if k in HOW:
                Tooltip(v, HOW[k])
            self.d_tiles[k] = (f, v)
        flowify(tiles)                               # i0502: the tiles wrap on a narrow page, none cut off
        self.d_hint = tk.Label(d, text="", bg=P2, fg=C["muted"], anchor="w")
        self.d_hint.pack(fill="x", pady=(4, 0))
        cols = tk.Frame(d, bg=P2)
        cols.pack(fill="x", pady=(16, 0))
        cols.columnconfigure(0, weight=1, uniform="c")
        cols.columnconfigure(1, weight=1, uniform="c")
        self._info(cols)
        self._drops(cols)
        self._runs(d)

    def _info(self, cols):
        P2 = C["panel2"]
        f = tk.Frame(cols, bg=P2)
        f.grid(row=0, column=0, sticky="nwe", padx=(0, 16))
        tk.Label(f, text="BOSS INFO", bg=P2, fg=C["accent"], font=("Segoe UI", 9, "bold")).pack(anchor="w")
        row = tk.Frame(f, bg=P2)
        row.pack(fill="x", pady=(4, 0))
        self.d_res = {}
        for i, el in enumerate(RESISTS):
            c = tk.Frame(row, bg=P2)
            c.pack(side="left", padx=(0, 16))
            v = tk.Label(c, text="-", bg=P2, fg=C["text"], font=("Segoe UI", 12, "bold"))
            v.pack(anchor="w")
            tk.Label(c, text=el, bg=P2, fg=C["muted"]).pack(anchor="w")
            self.d_res[el] = v
        flowify(row)
        self.d_immune = tk.Label(f, text="", bg=P2, fg=C["text"], anchor="w", justify="left", wraplength=360)
        self.d_immune.pack(fill="x", pady=(8, 0))
        self.d_deals = tk.Label(f, text="", bg=P2, fg=C["text"], anchor="w", justify="left", wraplength=360)
        self.d_deals.pack(fill="x")

    def _drops(self, cols):
        P2 = C["panel2"]
        f = self.d_chase = tk.Frame(cols, bg=P2)
        f.grid(row=0, column=1, sticky="nwe")
        top = tk.Frame(f, bg=P2)
        top.pack(fill="x")
        tk.Label(top, text="CHASE DROPS", bg=P2, fg=C["accent"], font=("Segoe UI", 9, "bold")).pack(side="left")
        self.d_found = tk.Label(top, text="", bg=P2, fg=C["muted"])
        self.d_found.pack(side="right")
        self.d_droplist = tk.Frame(f, bg=P2)
        self.d_droplist.pack(fill="x", pady=(4, 0))
        self._drop_rows = []
        self.d_known = tk.Frame(f, bg=P2)            # this fight's chase drops
        self.d_known.pack(fill="x", pady=(8, 0))
        self._known_rows = []
        self.d_asof = autowrap(tk.Label(f, text="", bg=P2, fg=C["muted"], anchor="w"))
        self.d_asof.pack(fill="x", pady=(4, 0))
        add = tk.Frame(f, bg=P2)
        add.pack(fill="x", pady=(8, 0))
        # owner, 8 Dec 2026: every chase drop in one list you can type in; a name not on it can still be typed
        from ..bosses import chase_items
        from ..imagepick import ImagePick
        self.d_log = ttk.Button(add, text="Log a drop", style="Primary.TButton", command=self.log_drop,
                                state="disabled")
        self.d_log.pack(side="right", padx=(8, 0))   # (packed first: it keeps its width in a narrow pane)
        self.d_pick = ImagePick(add, chase_items, self._chase_pic, textvariable=self.drop, width=20, bg=P2)
        self.d_pick.pack(side="left", fill="x", expand=True)
        self.d_pick.entry.bind("<Return>", lambda ev: self.log_drop(), add="+")
        self.d_add, self._drop_narrow = add, False
        add.bind("<Configure>", self._drop_row_fit, add="+")

        self.drop.trace_add("write", lambda *_: self.d_log.configure(
            state="normal" if self.drop.get().strip() and self.boss else "disabled"))

    def _drop_row_fit(self, _e=None):
        """d65 owner: one layout at every width. In a narrow pane such as the Drawer, the drop list was squeezed
        to a few letters beside Log a drop: there the list takes the full row and the button goes under it."""
        try:
            w = self.d_add.winfo_width()
            narrow = 1 < w < self.d_log.winfo_reqwidth() + 8 + self.d_pick.winfo_reqwidth() * 3 // 4
        except tk.TclError:
            return
        if narrow == self._drop_narrow:
            return
        self._drop_narrow = narrow
        self.d_log.pack_forget()
        self.d_pick.pack_forget()
        if narrow:
            self.d_pick.pack(side="top", fill="x")
            self.d_log.pack(side="top", anchor="e", pady=(4, 0))
        else:
            self.d_log.pack(side="right", padx=(8, 0))
            self.d_pick.pack(side="left", fill="x", expand=True)

    def _chase_pic(self, name):
        """A chase drop's picture: the link poe.ninja already sent with its prices (uniques, Lineage gems and the
        rest: the app's one picture list), from the game's image server, downloaded once and kept on this PC.
        No extra poe.ninja request. None: the name stands alone."""
        try:
            from ..rates_view import Icons, LocalIcons
            if getattr(self, "_icons", None) is None:
                self._local = LocalIcons(self.page, size=24)
                self._icons = Icons(self.page, lambda: self.d_pick.refresh_pictures(), size=24)
            return self._icons.get(self._local.url(name))
        except Exception:
            buglog.caught()
            return None

    def _runs(self, d):
        P2 = C["panel2"]
        tk.Label(d, text="RECENT RUNS", bg=P2, fg=C["accent"], font=("Segoe UI", 9, "bold")).pack(anchor="w",
                                                                                                  pady=(16, 4))
        cols = (("no", "Run", 60), ("when", "When", 110), ("time", "Time", 70), ("deaths", "Deaths", 60),
                ("drop", "Drop logged", 200))
        self.d_runs = ttk.Treeview(d, columns=[c for c, _t, _w in cols], show="headings", height=8)
        for c, title, w in cols:
            self.d_runs.heading(c, text=title, anchor="w", command=lambda c=c: self.sort_runs(c))
            self.d_runs.column(c, width=int(w * _ui(d)), minwidth=int(40 * _ui(d)), anchor="w", stretch=True)
        self.d_runs.configure(displaycolumns=("no", "when", "time", "deaths", "drop"))
        self.d_runs.pack(fill="both", expand=True)
        self._run_cols, self.run_sort = cols, None

    def sort_runs(self, col):
        """A clicked heading of Recent runs: numbers high to low, words A to Z; again turns it around."""
        first = col != "drop"
        self.run_sort = (col, not self.run_sort[1]) if self.run_sort and self.run_sort[0] == col else (col, first)
        for c, title, _w in self._run_cols:
            self.d_runs.heading(c, text=title + ((" ▼" if self.run_sort[1] else " ▲") if c == col else ""))
        r = self._row(self.boss)
        if r:
            self._show_runs(r)

    def _row(self, boss):
        return next((r for r in self.rows if r["boss"] == boss), None)

    def _show(self, boss):
        r = self._row(boss)
        if r is None:
            return
        self.boss = boss
        self.d_name.configure(text=boss)
        self.d_where.configure(text=" · ".join(r["areas"][:3]) + f" · {r['group']}")
        vals = {"runs": r["runs"], "encounters": "-" if r["encounters"] is None else r["encounters"], "best": _secs(r["best"]), "usual": _secs(r["usual"]),
                "deaths": r["deaths"], "clean": r["clean"], "last": _ago(r["last"])}
        for k, (_f, v) in self.d_tiles.items():       # owner, 8 Dec 2026: every boss shows the same tiles
            v.configure(text=str(vals[k]))
        heard = [x["encounters"] for x in self.rows if x["encounters"] is not None]
        self.d_hint.configure(text=NO_LINES if r["encounters"] == 0 and heard and not any(heard) else "")
        from ..bosses import boss_page
        self.d_page.set_url(boss_page(r["members"]))
        self.d_page.pack(side="right") if self.d_page.url else self.d_page.pack_forget()
        self._show_info(r)
        self.d_chase.grid() if r["chase"] else self.d_chase.grid_remove()
        self._show_drops(r)
        self._show_known(r)
        self._show_runs(r)
        self.d_log.configure(state="normal" if self.drop.get().strip() else "disabled")

    def _show_info(self, r):
        from ..bosses import info
        i = next((info(m) for m in r["members"] if info(m)), {})
        res = i.get("resist") or {}
        for el, v in self.d_res.items():
            v.configure(text=res.get(el, "-"))
        imm, dmg = i.get("immune") or [], i.get("damage") or []
        self.d_immune.configure(text=("Immune: " + ", ".join(imm)) if imm else "")
        self.d_deals.configure(text=("Deals: " + ", ".join(dmg)) if dmg else "")

    def _show_drops(self, r):
        P2 = C["panel2"]
        ds = r["drops"]
        self.d_found.configure(text=f"✓ {len(ds)} logged" if ds else "")
        while len(self._drop_rows) < len(ds):
            row = tk.Frame(self.d_droplist, bg=P2)
            lab = tk.Label(row, text="", bg=P2, fg=C["text"], anchor="w")
            lab.pack(side="left", fill="x", expand=True)
            x = tk.Label(row, text="×", bg=P2, fg=C["muted"], cursor="hand2")
            x.pack(side="right")
            Tooltip(x, "Remove this drop")
            self._drop_rows.append((row, lab, x))
        for i, (row, lab, x) in enumerate(self._drop_rows):
            if i < len(ds):
                d = ds[i]
                lab.configure(text="✓ " + BL.drop_words(d))
                x.bind("<Button-1>", lambda e, d=d: self.forget(d))
                row.pack(fill="x")
            else:
                row.pack_forget()

    def _show_known(self, r):
        """This fight's chase drops, one name a row. r191 owner: no "2 sources" count; the boss's poe2db link above
        names where the list comes from."""
        from ..bosses import chase, chase_asof
        P2 = C["panel2"]
        items = chase().get(r["boss"]) or []
        while len(self._known_rows) < len(items):
            row = tk.Frame(self.d_known, bg=P2)
            lab = tk.Label(row, text="", bg=P2, fg=C["text"], anchor="w")
            lab.pack(side="left", fill="x", expand=True)
            self._known_rows.append((row, lab))
        for i, (row, lab) in enumerate(self._known_rows):
            if i < len(items):
                lab.configure(text=items[i])
                row.pack(fill="x")
            else:
                row.pack_forget()
        game, day = chase_asof()
        self.d_asof.configure(text=f"Drops as of {game}, checked {day}." if items and game and day else "")

    def _show_runs(self, r):
        t = self.d_runs
        cols = ("no", "when", "time", "deaths") + (("drop",) if r["chase"] else ())
        if tuple(t.cget("displaycolumns")) != cols:
            t.configure(displaycolumns=cols)
        t.delete(*t.get_children())
        by_run = {d.get("run"): d["item"] for d in r["drops"]}
        runs = list(BL.recent(r["runs_list"]))
        if self.run_sort:
            col, down = self.run_sort
            key = {"no": lambda x: x["no"], "when": lambda x: x.get("at") or 0, "time": lambda x: x.get("secs") or 0,
                   "deaths": lambda x: int(x.get("deaths") or 0),
                   "drop": lambda x: str(by_run.get(x["no"], "\uffff")).lower()}[col]
            runs.sort(key=key, reverse=down)
        for x in runs:
            t.insert("", "end", values=(f"#{x['no']}", _ago(x.get("at")), _secs(x.get("secs")), int(x.get("deaths") or 0),
                                        by_run.get(x["no"], "-")))

    # ---------------------------------------------------------------- actions
    def log_drop(self):
        r = self._row(self.boss) if self.boss else None
        item = self.drop.get().strip()
        if r is None or not item:
            return None
        from ..config import SETTINGS
        lg = LG.picked(self.league.get(), SETTINGS.get("league") or "") or (SETTINGS.get("league") or "")
        d = BL.log_drop(r["areas"][0] if r["areas"] else self.boss, item, r["runs"], lg, boss=self.boss)
        self.drop.set("")
        self.refresh()
        return d

    def forget(self, d):
        BL.forget_drop(d)
        self.refresh()

    def export(self):
        from tkinter import filedialog
        import csv
        try:
            path = filedialog.asksaveasfilename(parent=self.page.winfo_toplevel(), defaultextension=".csv",
                                                initialfile="boss_ledger.csv", filetypes=[("CSV", "*.csv")])
            if not path:
                return None
            with open(path, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows(BL.csv_rows(self._shown()))
            return path
        except OSError:
            buglog.caught()
            from tkinter import messagebox
            messagebox.showerror("Export CSV", "The file couldn't be saved. Pick another folder and try again.",
                                 parent=self.page.winfo_toplevel())
            return None

    # ---------------------------------------------------------------- data
    def entries(self):
        from ..leaderboard import map_entries
        tr = getattr(self.app, "tk_sessions", None)
        return map_entries(list(getattr(tr, "items", None) or []), getattr(self.app, "tk_session", None))

    def refresh(self):
        from ..config import SETTINGS
        try:
            lg = LG.picked(self.league.get(), SETTINGS.get("league") or "")
            self.rows = BL.ledger(self.entries(), lg)
        except Exception:
            buglog.caught()
            self.rows = []
        self.fill()
