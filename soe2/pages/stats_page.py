"""My Stats (n20261208s1, mockup G, owner pick 10 Dec 2026; r198, 11 Dec: My Stats, under Codex): your time, maps
and profit. Tabs: Overview, Map Profit, Play Time. Map Profit moved in fully and Play Time left Wealth; each tab is
the page it was, built the same way, so nothing it did is lost. The Boss Ledger keeps its own page.

Everything stays on this PC. Time comes from the session tracker, never from reading Client.txt.
GGG ToS: looks only - nothing here touches the game, the network or the screen."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from ..config import SETTINGS
from ..core import stats as ST
from ..style import C, M, S_, SegBar

TABS = ("Overview", "Map Profit", "Play Time")
EMPTY = "No maps or sessions yet this league."           # waits for the owner's OK
HOW_PER_HOUR = "Map Profit's divines over the time spent in those maps."   # waits for the owner's OK


def _div(v):
    from ..pricefmt import fmt_div
    return fmt_div(v)


class StatsView:
    """Built once into the Stats page's body. Play Time is built the first time it opens, as it was in Wealth."""

    def __init__(self, app, body):
        self.app, self.body = app, body
        self.built = {}
        P1 = C["panel"]
        self.bar = SegBar(body, list(TABS), command=lambda v: self.show(), size=10, pad=(16, 4))
        self.bar.pack(anchor="w", padx=8, pady=(8, 0))
        shell = getattr(app, "shell", None)
        if shell is not None:
            shell.register_tabs("stats", self.bar)
        self.pages = {n: tk.Frame(body, bg=P1) for n in TABS}
        self._build_overview(self.pages["Overview"])
        try:                                            # built now, as its own page was: other parts of the app
            self._build_tab("Map Profit")               # refresh its list after a map
        except Exception:
            buglog.caught()
        self.show()

    # ---- tabs
    def current(self):
        return self.bar.get()

    def show(self, name=None):
        if name:
            self.bar.pick(name, notify=False)
        cur = self.current()
        for n, f in self.pages.items():
            if n == cur:
                f.pack(fill="both", expand=True)
            else:
                f.pack_forget()
        try:
            self._build_tab(cur)
            self.refresh(cur)
        except Exception:
            buglog.caught()

    def _build_tab(self, name):
        if name in self.built or name == "Overview":
            return
        f = self.pages[name]
        if name == "Map Profit":
            self.app.build_map_profit(f)
            self.built[name] = True
        elif name == "Play Time":
            from ..playtime_page import PlayTimeView
            self.built[name] = PlayTimeView(self.app, f)

    def refresh(self, name=None):
        name = name or self.current()
        if name == "Overview":
            self.refresh_overview()
        elif name == "Map Profit":
            self.app.mp_list_refresh()
        elif name == "Play Time":
            v = self.built.get(name)
            if v is not None and hasattr(v, "refresh"):
                v.refresh()

    def list_key(self):
        """The Undo and Delete keys act on the open tab's own list."""
        return {"Map Profit": "mapprofit"}.get(self.current(), "stats")

    # ---- Overview
    def _build_overview(self, p):
        from ..cards import StatTiles
        from ..chrome import EmptyState, section
        from ..core import leagues as LG
        from ..ui.dropdown import dropdown
        P1 = C["panel"]
        bar = tk.Frame(p, bg=P1)
        bar.pack(fill="x", padx=M, pady=(S_, 0))
        tk.Label(bar, text="League", bg=P1, fg=C["muted"]).pack(side="left", padx=(0, 8))
        self.lg = tk.StringVar(value=SETTINGS.get("league") or LG.ALL_LEAGUES)
        lcb = dropdown(bar, self.lg, self._league_choices(), on_pick=lambda _v: self.refresh_overview(), width=18,
                       postcommand=lambda: lcb.configure(values=self._league_choices()))
        lcb.pack(side="left")
        self.tiles = StatTiles(p, title="")
        self.tiles.pack(fill="x", padx=4)
        self.grid = tk.Frame(p, bg=P1)
        self.grid.pack(fill="both", expand=True, padx=M, pady=(0, M))
        self.grid.columnconfigure(0, weight=3, uniform="st")
        self.grid.columnconfigure(1, weight=2, uniform="st")
        self.grid.rowconfigure(0, weight=1)
        day_o, day_i = section(self.grid, "Play time by day", expand=True)
        day_o.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        map_o, map_i = section(self.grid, "Best maps", expand=True)
        map_o.grid(row=0, column=1, sticky="nsew")
        self.days = self._table(day_i, (("day", "Day", 110, "w"), ("played", "Played", 90, "e"),
                                        ("maps", "Maps", 60, "e"), ("profit", "Profit", 90, "e")),
                                {"day": "date", "maps": "number", "profit": "number"},
                                values={"day": lambda iid: iid})          # (the row id is the day, 2026-12-12)
        self.maps = self._table(map_i, (("map", "Map", 160, "w"), ("runs", "Runs", 60, "e"),
                                        ("avg", "Avg profit", 90, "e")),
                                {"map": "word", "runs": "number", "avg": "number"}, values={})
        self.empty = EmptyState(p, text=EMPTY, button=("Open Map Profit", lambda: self.show("Map Profit")))

    def _league_choices(self):
        from .. import mapprofit as MP
        from ..core import leagues as LG
        try:
            runs = MP.log_read()
        except Exception:
            buglog.caught()
            runs = []
        return LG.choices(SETTINGS.get("league") or "", runs)

    def _league(self):
        """The League pick: "" for All leagues."""
        from ..core import leagues as LG
        return LG.picked(self.lg.get(), SETTINGS.get("league") or "")

    def _table(self, parent, cols, kinds, values):
        from ..listkit import fit_columns
        from ..ui.sortable import fit_heading, sortable
        wrap = tk.Frame(parent, bg=C["panel2"])
        wrap.pack(fill="both", expand=True)
        tv = ttk.Treeview(wrap, columns=[c for c, _t, _w, _a in cols], show="headings", height=10,
                          selectmode="extended")
        for c, t, w, a in cols:
            tv.heading(c, text=t, anchor=a)
            tv.column(c, width=fit_heading(tv, t, w), anchor=a, stretch=a == "w")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tv.pack(side="left", fill="both", expand=True)
        floors = {c: fit_heading(tv, t, w) for c, t, w, _a in cols}
        fit_columns(tv, lambda cid: floors.get(cid, 50))
        sortable(tv, kinds, values=values)
        return tv

    def _sources(self):
        """The tracker's sessions and the Map Profit log, read fresh."""
        from .. import mapprofit as MP
        ss = getattr(self.app, "tk_sessions", None)
        if ss is None:
            from ..tracker import Sessions
            ss = Sessions()
        sessions = list(ss.items)
        cur = getattr(self.app, "tk_session", None)
        if cur is not None and cur not in sessions:
            sessions.append(cur)
        return sessions, MP.log_read()

    def refresh_overview(self):
        from ..cards import Tile
        try:
            sessions, runs = self._sources()
        except Exception:
            buglog.caught()
            sessions, runs = [], []
        league = self._league()
        o = ST.overview(sessions, runs, league)
        per = o["per_hour"]
        self.tiles.set([
            Tile("Played", ST.duration(o["played"]), "this league" if league else "every league", "muted", ""),
            Tile("Maps run", str(o["maps"]), f"avg {ST.duration(o['avg_secs'])}" if o["avg_secs"] else "",
                 "muted", ""),
            Tile("Profit", _div(o["profit"]), "from Map Profit", "muted", ""),
            Tile("Per hour", _div(per) if per is not None else "—", "maps only, hover for how", "muted",
                 HOW_PER_HOUR + f" {_div(o['profit'])} over {ST.duration(o['map_secs'])}."),
        ])
        days = ST.by_day(sessions, runs, league)
        best = ST.best_maps(runs, league)
        self._fill(self.days, [(r["day"], (ST.day_words(r["day"]), ST.duration(r["played"]) if r["played"] else "—", r["maps"],
                                           _div(r["profit"]) if r["maps"] else "—")) for r in days])
        self._fill(self.maps, [(b["map"], (b["map"], b["runs"], _div(b["avg"]))) for b in best])
        if days or best:
            self.empty.place_forget()
            if not self.grid.winfo_manager():
                self.grid.pack(fill="both", expand=True, padx=M, pady=(0, M))
        else:
            self.grid.pack_forget()
            self.empty.place(relx=0.5, rely=0.55, anchor="center")

    @staticmethod
    def _fill(tv, rows):
        """Rows changed in place: a row kept keeps its place and selection."""
        want = {}
        for iid, vals in rows:
            want[str(iid)] = tuple(vals)
        have = set(tv.get_children())
        for iid in have - set(want):
            tv.delete(iid)
        for i, (iid, vals) in enumerate(want.items()):
            if iid in have:
                if tuple(str(v) for v in tv.item(iid, "values")) != tuple(str(v) for v in vals):
                    tv.item(iid, values=vals)
                if tv.index(iid) != i:
                    tv.move(iid, "", i)
            else:
                tv.insert("", i, iid=iid, values=vals)
        s = getattr(tv, "sorter", None)
        if s is not None and s.col:                 # (a column picked for sorting: it stays sorted)
            s.apply()

