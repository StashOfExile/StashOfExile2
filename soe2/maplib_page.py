"""Session tracker > Map library (2.32.0): every endgame area with your rank, the community's rank and your runs.
Data and ranks: maplib.py."""
import tkinter as tk
from tkinter import filedialog, ttk

from . import buglog
from . import maplib as ML
from .config import SETTINGS
from .core import leagues as LG
from .core import maprank as MR
from .pages.maplib_side import MapSidePanel
from .pages.maprank_view import MapRankView
from .style import over_app
from .style import C, Tooltip, place_near
from .chrome import Viewport
from .ui.dropdown import dropdown
from .listkit import _menu as menu_theme   # 3.3.0 owner: one menu look across the app
from .listkit import fit_columns
from .ui import fieldmark

def boss_text(name):
    """The map's boss or bosses, with a dot between them since boss names hold commas, or "" with none."""
    from . import bosses as BS
    return " · ".join(BS.bosses_for(name))


NARROW = 720                     # below this page width, the Drawer: the side panel hides


class MapLibraryPage(MapSidePanel, MapRankView):
    """Mixed into App."""

    def build_map_library(self, body):
        """i0564, the approved mockup: search first, chips to filter, the list in groups, the picked map's ranks and
        runs beside it; Rank maps one at a time swaps the list for one map at a time."""
        P1 = C["panel"]
        page = self.ml_page = tk.Frame(body, bg=P1)
        self.ml_list_view = tk.Frame(page, bg=P1)
        self.ml_list_view.pack(fill="both", expand=True)
        self._ml_toolbar(self.ml_list_view)
        self._ml_chips(self.ml_list_view)
        cols = tk.Frame(self.ml_list_view, bg=P1)
        cols.pack(fill="both", expand=True)
        listwrap = self.ml_listwrap = tk.Frame(cols, bg=P1)
        listwrap.pack(side="left", fill="both", expand=True)
        self._ml_table(listwrap)
        self.ml_side = self.build_ml_side(cols)
        self.ml_side.pack(side="right", fill="y", padx=(16, 0), before=listwrap)   # its width first; the list shrinks
        page.bind("<Configure>", self._ml_resized, add="+")
        self.build_mr_view(page)
        return page

    def _ml_toolbar(self, parent):
        P1 = C["panel"]
        bar = tk.Frame(parent, bg=P1)
        bar.pack(fill="x", pady=(0, 8))
        self.ml_q = tk.StringVar()
        self.ml_q.trace_add("write", lambda *_a: self.root.after_idle(self.ml_fill))
        ent = fieldmark.nolinks(ttk.Entry(bar, textvariable=self.ml_q, width=28))
        ent.pack(side="left")
        Tooltip(ent, "Search maps")
        rank = ttk.Button(bar, text="Rank maps one at a time", style="Primary.TButton", command=self.mr_open)
        rank.pack(side="right")
        Tooltip(rank, "Goes through the maps you have not ranked, one at a time")
        exp = ttk.Button(bar, text="Share ▾", command=lambda: self.ml_share_menu(exp))
        exp.pack(side="right", padx=(0, 8))
        Tooltip(exp, "Export, import, take the players' ranks, or upload yours")
        # Finish Line 9: Your runs count this league's sessions; old leagues stay one pick away
        self.ml_league = tk.StringVar(value=SETTINGS.get("league") or LG.ALL_LEAGUES)
        cb = dropdown(bar, self.ml_league, self.ml_league_choices(), width=18,
                      on_pick=lambda _v: (self.ml_fill(), self.root.after(20, self.root.focus_set)))
        cb.configure(postcommand=lambda: cb.configure(values=self.ml_league_choices()))
        cb.pack(side="right", padx=(0, 12))

    def _ml_chips(self, parent):
        from .ui.chips import ChipRow
        row = self.ml_chiprow = ChipRow(parent)
        row.pack(fill="x", pady=(0, 8))
        self.ml_kind, self.ml_words = "All", set()
        row.label("Kind")
        for k in ("All",) + ML.KINDS:
            row.add(f"kind:{k}", k, on=k == "All", fn=self.ml_chip)
        row.label("Your rank")
        for w in MR.WORDS:
            row.add(f"word:{w}", w, fn=self.ml_chip)
        row.label("Show")
        row.add("show:new", "Not ranked yet", fn=self.ml_chip)
        row.add("show:run", "Only maps I have run", fn=self.ml_chip)
        from .style import flowify
        flowify(row)

    def ml_chip(self, key):
        """A chip click: Kind picks one; Your rank and Show turn on or off."""
        row = self.ml_chiprow
        grp, _, val = key.partition(":")
        if grp == "kind":
            row.set(f"kind:{self.ml_kind}", False)
            self.ml_kind = val
            row.set(key, True)
        else:
            row.set(key, not row.on(key))
            if grp == "word":
                self.ml_words.symmetric_difference_update({val})
        self.ml_fill()

    def _ml_table(self, box_parent):
        bvp = Viewport(box_parent)
        bvp.pack(fill="both", expand=True)
        box = bvp.body
        cols = (("map", "Map", 220, "w"), ("kind", "Kind", 90, "w"), ("boss", "Boss", 200, "w"),
                ("level", "Level", 60, "e"),
                ("rank", "Your rank", 110, "w"), ("com", "Players", 120, "w"), ("runs", "Your runs", 84, "e"),
                ("avg", "Avg time", 80, "e"), ("best", "Best", 70, "e"))
        tv = ttk.Treeview(box, columns=[c[0] for c in cols], show="headings", selectmode="extended", height=8)
        self.ml_sort = ("map", False)
        self.ml_titles = {c[0]: c[1] for c in cols}
        for cid, title, w, anchor in cols:
            tv.heading(cid, text=title, command=lambda c=cid: self.ml_sort_by(c))
            tv.column(cid, width=w, minwidth=50, anchor=anchor, stretch=cid in ("map", "boss"))
        floors = {"map": 120, "kind": 60, "boss": 90, "rank": 80, "com": 80, "runs": 72, "avg": 66}
        fit_columns(tv, lambda cid: floors.get(cid, 50))
        tv.tag_configure("grp", foreground=C["blue"], font=("Segoe UI", 9, "bold"))
        tv.tag_configure("learned", font=("Segoe UI", 10, "italic"))
        sb = ttk.Scrollbar(box, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tv.pack(side="left", fill="both", expand=True)
        tv.bind("<Button-3>", self.ml_menu)
        tv.bind("<<TreeviewSelect>>", lambda _e: self.ml_side_fill(), add="+")
        for key, r in (("s", "S"), ("a", "A"), ("b", "B"), ("c", "C"), ("d", "D"), ("x", "Avoid")):
            tv.bind(f"<KeyPress-{key}>", lambda e, rr=r: self.ml_set(rr))
        tv.bind("<BackSpace>", lambda e: self.ml_set(None))
        self.ml_tv = tv
        P1 = C["panel"]
        st = tk.Frame(box_parent, bg=P1)
        st.pack(fill="x", pady=(8, 0))
        self.ml_info = tk.Label(st, text="", bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w")
        self.ml_info.pack(side="left")
        self.ml_sorted = tk.Label(st, text="", bg=P1, fg=C["muted"], font=("Segoe UI", 9))
        self.ml_sorted.pack(side="right")
        Tooltip(self.ml_sorted, "Click a column name to sort")

    def _ml_resized(self, e):
        """The Drawer: the side panel hides; right-click and the keys still rank the picked row."""
        if e.widget is not self.ml_page:
            return
        narrow = e.width < NARROW
        if narrow != getattr(self, "_ml_narrow", None):
            self._ml_narrow = narrow
            if narrow:
                self.ml_side.pack_forget()
            else:
                self.ml_side.pack(side="right", fill="y", padx=(16, 0), before=self.ml_listwrap)

    # ---------------- the list
    def ml_league_choices(self):
        sessions = list(getattr(getattr(self, "tk_sessions", None), "items", None) or [])
        return LG.choices(SETTINGS.get("league") or "", sessions, time_key="started")

    def ml_sessions(self):
        """(sessions, the current one) of the League pick: your league by default, every league with All leagues."""
        cur = SETTINGS.get("league") or ""
        lg = LG.picked(self.ml_league.get() if hasattr(self, "ml_league") else "", cur)
        sessions = LG.keep(self.tk_sessions.items, lg)
        now = self.tk_session
        if now is not None and lg and getattr(now, "league", "") != lg:
            now = None
        return sessions, now

    def ml_stats(self):
        from .tracker import map_stats
        try:
            return map_stats(*self.ml_sessions())
        except Exception:
            buglog.caught()
            return {}

    def ml_all(self):
        """(name, entry, your rank, players, your runs) of every area, before the filters."""
        lib, mine, com, st = ML.library(), ML.ranks(), ML.community(), self.ml_stats()
        return [(n, lib.get(n, {"kind": "Learned" if n in st else "Map", "learned": n in st}), mine.get(n),
                 com.get(n), st.get(n)) for n in set(lib) | set(st) | set(mine)]

    def ml_rows(self, rows=None):
        q = self.ml_q.get().strip().lower()
        chips = getattr(self, "ml_chiprow", None)
        new_only = bool(chips and chips.on("show:new"))
        run_only = bool(chips and chips.on("show:run"))
        kind, words = getattr(self, "ml_kind", "All"), getattr(self, "ml_words", set())
        out = []
        for name, e, r, c, s in self.ml_all() if rows is None else rows:
            if q and q not in name.lower() and q not in boss_text(name).lower():   # a boss finds its maps too
                continue
            if kind != "All" and e["kind"] != kind or not MR.word_fits(r, words):
                continue
            if new_only and r or run_only and not s:
                continue
            out.append((name, e, r, c, s))
        col, rev = self.ml_sort
        order = {r: i for i, r in enumerate(ML.RANKS)}
        keyf = {"map": lambda x: x[0].lower(), "level": lambda x: (-(x[1].get("level") or 0), x[0]),
                "kind": lambda x: (ML.KINDS.index(x[1]["kind"]) if x[1]["kind"] in ML.KINDS else 9, x[0]),
                "boss": lambda x: (not boss_text(x[0]), boss_text(x[0]).lower(), x[0].lower()),
                "rank": lambda x: (order.get(x[2], 9), x[0]), "com": lambda x: (-(x[3] or {}).get("score", 0), x[0]),
                "runs": lambda x: (-(x[4] or {}).get("runs", 0), x[0]),
                "avg": lambda x: ((x[4] or {}).get("avg", 1e9), x[0]),
                "best": lambda x: ((x[4] or {}).get("best", 1e9), x[0])}[col]
        return sorted(out, key=keyf, reverse=rev)

    def ml_fill(self):
        from .tracker import fmt_time
        tv = self.ml_tv
        keep = [n for n in tv.selection() if not n.startswith("grp:")]
        tv.delete(*tv.get_children())
        every = self.ml_all()
        rows = self.ml_rows(every)
        mine = ML.ranks()
        by = {}
        for row in rows:
            by.setdefault(MR.group_of(row[1]["kind"]), []).append(row)
        for title, _kinds in MR.GROUPS:
            part = by.get(title)
            if not part:
                continue
            areas = [x for x in every if MR.group_of(x[1]["kind"]) == title]
            gid = f"grp:{title}"
            tv.insert("", "end", iid=gid, open=True, tags=("grp",), values=(
                f"{title.upper()}   {len(areas)} areas · {sum(1 for x in areas if x[2])} ranked by you",))
            for name, e, r, c, s in part:
                tv.insert(gid, "end", iid=name, tags=("learned",) if e.get("learned") else (), values=(
                    name, e["kind"], boss_text(name) or "–", e.get("level") or "", MR.rank_text(r),
                    MR.players_text(c),
                    s["runs"] if s else "–", fmt_time(s["avg"]) if s else "–", fmt_time(s["best"]) if s else "–"))
        sel = [n for n in keep if tv.exists(n)]
        if not sel:                                     # the first row shown, so the side panel is never blank
            first = next((kid for g in tv.get_children() for kid in tv.get_children(g)), None)
            sel = [first] if first else []
        if sel:
            tv.selection_set(sel)
        self.ml_info.config(text=f"{len(rows)} of {len(every)} shown · {len(mine)} ranked by you · "
                                 f"{sum(1 for v in mine.values() if v == 'Avoid')} to avoid")
        self.ml_sorted_text()
        self.ml_side_fill()

    def ml_sorted_text(self):
        col, rev = self.ml_sort
        down = (col in self.ML_DOWN) != rev
        order = ("Z to A" if rev else "A to Z") if col in ("map", "kind", "boss") else \
            ("high to low" if down else "low to high")
        if getattr(self, "ml_sorted", None) is not None:
            self.ml_sorted.config(text=f"Sorted by {self.ml_titles[col]}, {order}")

    def ml_sort_by(self, col):
        cur, rev = self.ml_sort
        self.ml_sort = (col, not rev if cur == col else False)
        self.ml_sort_marks()
        self.ml_fill()

    ML_DOWN = ("com", "runs", "level")  # numbers: the first click already lists the highest first

    def ml_sort_marks(self):
        """▲ or ▼ on the sorted heading. Words read A to Z, numbers high to low, ranks and times best first."""
        col, rev = self.ml_sort
        for cid, title in self.ml_titles.items():
            down = (col in self.ML_DOWN) != rev
            self.ml_tv.heading(cid, text=title + ((" ▼" if down else " ▲") if cid == col else ""))

    def ml_picked(self):
        return [n for n in self.ml_tv.selection() if not n.startswith("grp:")]

    def ml_set(self, rank, names=None):
        sel = list(names) if names else self.ml_picked()
        if not sel:
            self._say("Select one or more maps first.", 4)
            return
        ML.set_rank(sel, rank)
        self.ml_fill()
        try:
            self.tracker_fill_maps()
        except Exception:
            buglog.caught()

    def ml_menu(self, e):
        tv = self.ml_tv
        row = tv.identify_row(e.y)
        if not row or row.startswith("grp:"):
            return
        if row not in tv.selection():
            tv.selection_set(row)
        m = menu_theme(self.root)
        for r in ML.RANKS:
            m.add_command(label=("✖ Avoid" if r == "Avoid" else f"Rank {r}"), command=lambda rr=r: self.ml_set(rr))
        m.add_command(label="Clear rank", command=lambda: self.ml_set(None))
        lib = ML.library()
        learned = [n for n in self.ml_picked() if lib.get(n, {}).get("learned")]
        if learned:
            m.add_separator()
            m.add_command(label="Not a map", command=lambda: self.ml_not_map(learned))
        m.add_separator()                                    # 3.3.0 owner: a wrong map, for an admin to review
        m.add_command(label="Report a Problem…", command=lambda: self.dr_report("maps", row, row, ""))
        m.tk_popup(e.x_root, e.y_root)

    def ml_not_map(self, names):
        for n in names:
            ML.not_a_map(n)
        self.ml_fill()
        self._say("Forgotten - it won't be counted as a map any more.", 6)

    # ---------------- share: export / import (files) and the community's ranks
    def ml_share_menu(self, btn):
        m = menu_theme(self.root)
        m.add_command(label="Export my ranks…", command=self.ml_export)
        m.add_command(label="Import ranks…", command=self.ml_import)
        m.add_separator()
        m.add_command(label="Take the community's ranks…", command=self.ml_take_community)
        m.add_command(label="Upload my ranks to the community", command=self.ml_upload)     # 2.98.5
        m.tk_popup(btn.winfo_rootx(), btn.winfo_rooty() + btn.winfo_height())

    def ml_export(self, path=None):
        path = path or filedialog.asksaveasfilename(parent=self.root, defaultextension=".json",
                                                    initialfile="map-ranks.json", filetypes=[("Map ranks", "*.json")])
        if not path:
            return None
        n = ML.export_ranks(path)
        self._say(f"Saved {n} map ranks to {path}", 8)
        return n

    def ml_import(self, path=None, mode=None):
        path = path or filedialog.askopenfilename(parent=self.root, filetypes=[("Map ranks", "*.json")])
        if not path:
            return None
        try:
            incoming = ML.read_ranks_file(path)
        except Exception as ex:
            self.app_toast(f"Couldn't import that file: {ex}", "Import map ranks")
            return None
        return self.ml_take(incoming, "Import map ranks", mode)

    def ml_take_community(self, mode=None):
        incoming = {n: c["rank"] for n, c in ML.community().items()}
        if not incoming:
            self.app_toast("No community ranks yet - they arrive with the hourly community sync once players rank maps.",
                           "Community map ranks")
            return None
        return self.ml_take(incoming, "Community map ranks", mode)

    def ml_upload(self):
        """2.98.5: send your map ranks now instead of with the hourly sync. Opt-in (Community data sharing); at most
        once per 45 minutes here and on the board (which also limits each address per day)."""
        from . import board as BRD
        from . import communitymods as CM
        title = "Upload map ranks"
        if not BRD.configured():
            self.app_toast("The community board isn't switched on yet.", title)
            return "off"
        if not self.cm_need_sharing(self.ml_upload):
            return "ask"
        if getattr(self, "_ml_uploading", False):
            return "busy"
        if not CM.maps_unsent():
            self._say("Your map ranks are already up - nothing new to upload.", 6)
            return "none"
        wait = CM.upload_wait()
        if wait:
            self._say(f"Uploaded a little while ago. Try again in {max(1, -(-wait // 60))} min.", 6)
            return "wait"
        self._ml_uploading = True

        def work():
            from .market import MARKET
            from .mods import RULES
            return CM.sync(MARKET, dict(RULES))

        def done(res):
            self._ml_uploading = False
            push = res[0] if res else (False, "busy")
            if push[0]:
                self._say("Map ranks uploaded. Everyone sees them after the community's next update.", 8)
            elif "too soon" in str(push[1]) or "too many" in str(push[1]):
                self._say("The board says it's too soon - try again later.", 6)
            else:
                self._say("Couldn't upload right now - the hourly sync will try again.", 6)
        self._lb_bg(work, done)
        return "sent"

    def ml_take(self, incoming, title, mode=None):
        """Ask how to bring these ranks in: Replace all / Add and update / Add new only (keep mine)."""
        new, same, differ = ML.compare(incoming)
        if mode is None:
            mode = self.ml_ask_mode(title, len(incoming), len(new), len(same), len(differ))
        if not mode:
            return None
        n = ML.apply_import(incoming, mode)
        self.ml_fill()
        self._say(f"{title}: {n} rank{'s' if n != 1 else ''} changed.", 8)
        return n

    def ml_ask_mode(self, title, total, new, same, differ):
        P1 = C["panel"]
        win = tk.Toplevel(self.root, bg=P1)
        over_app(win, self.dlg_parent())               # 2.114.3: over the app, on its monitor
        win.title(title)
        win.transient(self.root)
        win.grab_set()
        res = {"mode": None}
        f = tk.Frame(win, bg=P1, padx=16, pady=12)
        f.pack(fill="both", expand=True)
        tk.Label(f, text=f"{total} ranks: {new} new, {differ} different from yours, {same} the same.", bg=P1,
                 fg=C["text"], font=("Segoe UI", 10, "bold"), anchor="w").pack(fill="x")
        for mode, label, why in (("replace", "Replace all", "your ranks become exactly these"),
                                 ("update", "Add and update", "add the new ones, and take these where they differ"),
                                 ("add", "Add new only", "add the new ones, keep yours where they differ")):
            row = tk.Frame(f, bg=P1)
            row.pack(fill="x", pady=(8, 0))
            ttk.Button(row, text=label, width=16, command=lambda m=mode: (res.update(mode=m), win.destroy())).pack(
                side="left")
            tk.Label(row, text=why, bg=P1, fg=C["muted"]).pack(side="left", padx=8)
        ttk.Button(f, text="Cancel", command=win.destroy, style="Quiet.TButton").pack(anchor="e", pady=(12, 0))
        win.bind("<Escape>", lambda e: win.destroy())
        place_near(self.root, win, self.root.winfo_pointerx() - 150, self.root.winfo_pointery() - 80)
        self.ml_dialog = win
        win.wait_window()
        return res["mode"]
