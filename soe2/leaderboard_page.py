"""2.86.0: Overlay ↳ Leaderboards - Campaign, Maps, Bosses & pinnacles, Trials; Mine (this PC) or Everyone (the
community board, opt-in through Community data sharing); this league or all; by class.
Right-click a row on Everyone: Report (and, for reviewers / admins, Hide / Keep). GGG ToS: the game's log only."""
import os
import threading
import time
import tkinter as tk
from tkinter import ttk

from . import board as B
from . import leaderboard as LB
from .config import SETTINGS, save_json
from . import buglog
from .style import C, SegBar, autowrap, flowify
from .ui.dropdown import dropdown

ALL_LEAGUES = "All leagues"
LEVEL_HEADER = "Area level"
LEVEL_TIP = "The map's area level when it was run. Waystone tier 1 is area level 65; tier 16 is 80."
TOPS = (5, 10, 20, 30, 50, 100)             # 2.104.1 (feedback): how many rows a board shows
TIMES = ("mine", "best", "time")
SUB = "   ↳"


HIGH_FIRST = ("n", "lvl", "deaths", "when")    # numbers and dates: the first click puts the highest first


def cell_key(col, text):
    """3.1.0: a cell's sort value, like a spreadsheet. Times sort by seconds, numbers as numbers, the rest A to Z.
    None for an empty cell or "-", which always goes last."""
    t = str(text).replace("↳", "").replace(" (you)", "").strip()
    if t in ("", "-"):
        return None
    if col in TIMES and ":" in t:
        try:
            n = 0.0
            for part in t.split(":"):
                n = n * 60 + float(part)
            return (0, n)
        except ValueError:
            pass
    try:
        return (0, float(t))
    except ValueError:
        return (1, t.lower())


def sorted_groups(groups, desc):
    """[(key, [iids])] -> the iids in order: each group by its key, empty keys last either way."""
    full = [g for g in groups if g[0] is not None]
    full.sort(key=lambda g: g[0], reverse=desc)
    return [i for _k, ids in full + [g for g in groups if g[0] is None] for i in ids]


class LeaderboardPage:
    def build_leaderboards(self, body):
        P1 = C["panel"]
        # P5 (2.108.0): two rows - the board and sharing on top, the filters under it
        top = tk.Frame(body, bg=P1, padx=8, pady=8)
        top.pack(fill="x")
        top2 = tk.Frame(body, bg=P1, padx=8)
        top2.pack(fill="x", pady=(0, 4))
        self.lb_cat = SegBar(top, [n for _k, n in LB.CATS], command=lambda v: self.lb_refresh(), size=10, pad=(12, 4))
        self.lb_cat.pack(side="left")
        from .community_page import chip_text                  # 2.94.0: your community name, as on Money Makers
        self.lb_acct = ttk.Button(top, text=chip_text() + " ▾", command=self.community_open)
        self.lb_acct.pack(side="right")
        self.lb_share_var = tk.BooleanVar(value=bool(SETTINGS.get("lb_share", False)))
        ttk.Checkbutton(top, text="Share my times", variable=self.lb_share_var, command=self.lb_share_switch,
                        style="Bar.TCheckbutton").pack(side="right", padx=(0, 12))
        self.lb_who = SegBar(top2, ["Mine", "Everyone"], value="Everyone", command=lambda v: self.lb_refresh(), size=9,
                             pad=(12, 4))
        self.lb_who.pack(side="left")
        # i0502: each word stays with its pick when the rows wrap in the Drawer
        pair = tk.Frame(top2, bg=P1)
        pair.pack(side="left", padx=(16, 0))
        tk.Label(pair, text="League", bg=P1, fg=C["muted"]).pack(side="left", padx=(0, 4))
        self.lb_league = tk.StringVar(value=SETTINGS.get("league") or ALL_LEAGUES)   # 2.104.1: the league's name
        cb = dropdown(pair, self.lb_league, self.lb_league_names(), on_pick=lambda _v: self.lb_refresh(), width=28)
        cb.pack(side="left")
        self.lb_league_box = cb
        pair = tk.Frame(top2, bg=P1)
        pair.pack(side="left", padx=(12, 0))
        tk.Label(pair, text="Class", bg=P1, fg=C["muted"]).pack(side="left", padx=(0, 4))
        self.lb_cls = tk.StringVar(value="All")
        self.lb_cls_box = dropdown(pair, self.lb_cls, ("All",), on_pick=lambda _v: self.lb_refresh(), width=16)
        self.lb_cls_box.pack(side="left")
        from .style import Tooltip
        Tooltip(self.lb_cls_box, "Your class, from the game's log at each level-up; Everyone's, from classes players shared.")
        pair = tk.Frame(top2, bg=P1)
        pair.pack(side="left", padx=(12, 0))
        tk.Label(pair, text="Show", bg=P1, fg=C["muted"]).pack(side="left", padx=(0, 4))
        top_n = SETTINGS.get("lb_top", 10)
        self.lb_top = tk.StringVar(value=f"Top {top_n if top_n in TOPS else 10}")
        tb = dropdown(pair, self.lb_top, [f"Top {n}" for n in TOPS], on_pick=lambda _v: self.lb_top_pick(), width=8)
        tb.pack(side="left")
        ttk.Button(top2, text="↻ Refresh", style="Quiet.TButton", command=lambda: self.lb_refresh(send=True)).pack(
            side="right")
        flowify(top)
        flowify(top2)
        top3 = tk.Frame(body, bg=P1, padx=8)
        top3.pack(fill="x", pady=(0, 4))
        self.lb_rebuild_btn = ttk.Button(top3, text="Re-read my campaign times", style="Quiet.TButton",
                                         command=self.lb_rebuild)
        self.lb_rebuild_btn.pack(side="left")
        # 2.138.0 (feedback: anywhere that saves player data should offer that option). 3.3.0 owner: in the Drawer
        # it was cut off beside Refresh; it sits on this row, packed before the gray line so it keeps its room.
        exb = ttk.Button(top3, text="Export my times…", style="Quiet.TButton", command=self.lb_export)
        exb.pack(side="right")
        Tooltip(exb, "Saves your fastest maps, bosses, trials and acts to a CSV file.")
        Tooltip(self.lb_rebuild_btn, "Recalculates your act and zone times from the game's log, keeping the faster ones.")
        autowrap(tk.Label(top3, text="Works out your act and zone times again from the game's log.", bg=P1,
                          fg=C["muted"], font=("Segoe UI", 9), anchor="w")).pack(side="left", fill="x", expand=True,
                                                                                 padx=(8, 0))
        self.lb_msg = tk.Label(body, text="", bg=P1, fg=C["muted"], anchor="w", justify="left", padx=12)
        self.lb_msg.pack(fill="x")
        split = tk.Frame(body, bg=P1)
        split.pack(fill="both", expand=True, padx=8, pady=8)
        left = tk.Frame(split, bg=P1, width=380)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        from .chrome import PanelHead, SectionBar          # 3.3.0 look pass: two titled panels
        SectionBar(left, "Boards").pack(fill="x")
        kv = ttk.Treeview(left, columns=("mine", "best", "n"), show="tree headings", selectmode="browse")
        self.lb_sort = {}                                   # 3.1.0: table -> (column, descending), kept across tabs
        self.lb_titles = {"keys": {"#0": "Act / map", "mine": "My best", "best": "Best", "n": "Players"}}
        for cid, title in self.lb_titles["keys"].items():
            kv.heading(cid, text=title, command=lambda c=cid: self.lb_sort_by("keys", c))
        kv.column("#0", width=150)
        for c, w in (("mine", 72), ("best", 64), ("n", 68)):
            kv.column(c, width=w, anchor="e", stretch=False)
        kv.pack(fill="both", expand=True)
        kv.bind("<<TreeviewSelect>>", lambda e: self.lb_board_fill())
        from .chrome import EmptyState                    # 2.120.0: one empty look everywhere
        self.lb_keys_empty = EmptyState(left, "🏆", wrap=200,
                                        text="No times on this board yet\nRun maps with the overlay's timer on, or "
                                             "play the campaign with the Campaign Helper.",
                                        button=("Open the Overlay", lambda: self.shell.open_tab("tracker", "Sessions")))
        self.lb_keys_tv = kv
        right = tk.Frame(split, bg=P1)
        right.pack(side="left", fill="both", expand=True, padx=(8, 0))
        self.lb_title = PanelHead(right, "")              # (the board's name, then its class and league at the right)
        self.lb_title.pack(fill="x")
        cols = (("rank", "#", 40, "e"), ("name", "Player", 170, "w"), ("time", "Time", 80, "e"), ("cls", "Class", 120, "w"),
                ("lvl", LEVEL_HEADER, 84, "e"), ("deaths", "Deaths", 66, "e"), ("league", "League", 120, "w"),
                ("when", "When", 100, "w"))
        bv = ttk.Treeview(right, columns=[c[0] for c in cols], show="headings", selectmode="browse")
        self.lb_titles["board"] = {c[0]: c[1] for c in cols}
        for cid, title, w, a in cols:
            bv.heading(cid, text=title, command=lambda c=cid: self.lb_sort_by("board", c))
            bv.column(cid, width=w, anchor=a, stretch=cid in ("name", "cls"))
        lvl_tip = Tooltip(bv, "")                                # the header's hover (a Treeview heading has no widget)

        def lvl_hover(e, tip=lvl_tip, col="#%d" % (1 + [c[0] for c in cols].index("lvl"))):
            on = bv.identify_region(e.x, e.y) == "heading" and bv.identify_column(e.x) == col
            if (LEVEL_TIP if on else "") != tip.text:
                tip.hide()
                tip.text = LEVEL_TIP if on else ""
                if on:
                    tip._enter()
            tip.at = (bv.winfo_rootx() + e.x, bv.winfo_rooty() + e.y + 22)
        bv.bind("<Motion>", lvl_hover, add="+")
        bv.tag_configure("gold", foreground="#ffd25a")
        bv.tag_configure("me", foreground=C["green"])
        bv.tag_configure("hidden", foreground=C["muted"])
        bv.tag_configure("sub", foreground=C["muted"])          # 3.0.6: a player's other runs (under their best)
        bv.pack(fill="both", expand=True, pady=(4, 0))
        self.lb_board_empty = tk.Label(right, text="Pick a board on the left.", bg=self._lb_field(), fg=C["muted"])
        bv.menu_actions = self.lb_menu_actions
        self.list_register("leaderboards", bv, multi=False)
        self.list_register("leaderboards", kv, multi=False)
        self.lb_tv = bv
        tk.Label(right, text="Impossible times are ignored.",
                 bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left", wraplength=760).pack(
            fill="x", pady=(8, 0))
        self.lb_rows = {}                                     # (filled when the page is opened: on_show)

    @staticmethod
    def _lb_field():
        try:
            return ttk.Style().lookup("Treeview", "fieldbackground") or C["bg"]
        except tk.TclError:
            return C["bg"]

    # ---------------------------------------------------------------- data
    def lb_cat_key(self):
        return next(k for k, n in LB.CATS if n == self.lb_cat.get())

    def lb_mine(self):
        return LB.mine(self.tk_sessions.items if hasattr(self, "tk_sessions") else [], getattr(self, "tk_session", None))

    def lb_league_names(self, more=()):
        """The current league first, then the others your times or the board name, then All leagues. 2.131.0
        (feedback: other players' times seemed missing - they were in another league): each says how many players
        have times there ("Runes of Aldur · 1 player")."""
        cur = SETTINGS.get("league") or ""
        mine = [e.get("league") for e in (getattr(self, "lb_my", None) or [])]
        names = [n for n in dict.fromkeys([cur] + mine + list(more)) if n and n != ALL_LEAGUES]
        return [self.lb_league_label(n) for n in names] + [ALL_LEAGUES]

    def lb_league_label(self, name):
        n = (getattr(self, "lb_lg_n", None) or {}).get(name)
        return f"{name} · {n} player{'s' if n != 1 else ''}" if n else name

    def lb_top_n(self):
        try:
            n = int(str(self.lb_top.get()).split()[-1])
        except (ValueError, IndexError, AttributeError):
            n = 10
        return n if n in TOPS else 10

    def lb_top_pick(self):
        SETTINGS["lb_top"] = self.lb_top_n()
        save_json("settings.json", SETTINGS)
        self.lb_board_fill()

    def lb_filters(self):
        v = self.lb_league.get().split(" · ")[0]           # (2.131.0: the label's player count)
        if v == "This league":                        # (before 2.104.1)
            v = SETTINGS.get("league") or ALL_LEAGUES
            self.lb_league.set(v)
        league = "" if v == ALL_LEAGUES else v
        cls = "" if self.lb_cls.get() in ("All", "") else self.lb_cls.get()
        return league, cls

    def _lb_bg(self, work, done):
        if getattr(self, "mm_sync", False):
            return done(work())
        threading.Thread(target=lambda: self.ui_q.put(("lb_done", done, work())), daemon=True).start()

    def ev_lb_done(self, done, res):
        """(The answer comes back to the window thread through the app's event queue.)"""
        done(res)

    def lb_share_switch(self, ask=True):
        SETTINGS["lb_share"] = bool(self.lb_share_var.get())
        save_json("settings.json", SETTINGS)
        cv = getattr(self, "cy_lb_var", None)                    # 2.94.0: Settings › Privacy & community follows
        if cv is not None and bool(cv.get()) != SETTINGS["lb_share"]:
            cv.set(SETTINGS["lb_share"])
        from . import board as B
        if ask and SETTINGS["lb_share"] and B.configured() and not B.signed_in() and not getattr(self, "mm_sync", False):
            self.mm_join("show your times on the Leaderboards")       # 2.94.0: a name only when you need one
            self.cy_paint()
        if SETTINGS["lb_share"]:                             # 3.3.0: off only stops sending, the board keeps your times
            self.lb_send(force=True)

    def lb_send(self, force=False):
        """Your best times to the board (Community data sharing on, a community name, Share my times on). At most
        every 15 minutes unless forced (the board takes one batch per 10 minutes)."""
        if not (LB.sharing_on() and B.configured() and B.signed_in()):
            return False
        if not force and time.time() - SETTINGS.get("lb_sent", 0) < LB.SEND_EVERY:
            return False
        data = LB.payload(self.lb_mine())
        if not data:
            return False
        SETTINGS["lb_sent"] = time.time()
        parts = LB.parts(data)
        start = int(SETTINGS.get("lb_part", 0) or 0) % len(parts)

        def work():
            """3.3.0: one part per request. The board takes one request per 10 minutes from most players, so the
            rest wait for the next send; the place is kept in lb_part."""
            sent, refused, why = 0, 0, ""
            for i in range(len(parts)):
                ok, d = B.lb_send(parts[(start + i) % len(parts)])
                if not ok:
                    why = str(d)
                    break
                sent += 1
                refused += int((d or {}).get("refused") or 0) if isinstance(d, dict) else 0
            return sent, refused, why

        def done(res):
            sent, refused, why = res
            SETTINGS["lb_part"] = (start + sent) % len(parts)
            save_json("settings.json", SETTINGS)
            msg = getattr(self, "lb_msg", None)
            if why and not sent and why != "too soon":
                buglog.record("net", "leaderboard send", why)
                if msg is not None:
                    msg.config(text=f"Your times were not sent: {why}", fg=C["red"])
            elif refused and msg is not None:
                msg.config(text=f"{refused} of your times were refused as faster than anyone can play.",
                           fg=C["muted"])
        self._lb_bg(work, done)
        return True

    # ---------------------------------------------------------------- showing
    def lb_classes_once(self):
        """2.87.0: once a run, read the classes from the last part of Client.txt (in the background), then refresh."""
        if getattr(self, "_lb_cls_read", False):
            return
        self._lb_cls_read = True
        from .gamelog import find_log
        path = find_log(self.tracker_cfg().get("log_path")) if hasattr(self, "tracker_cfg") else None
        if path:
            threading.Thread(target=lambda: self.ui_q.put(("lb_done", lambda r: r and self.lb_refresh(),
                                                           LB.learn_classes(path))), daemon=True).start()

    def lb_refresh(self, send=False):
        if not hasattr(self, "lb_keys_tv"):
            return
        self.lb_classes_once()
        if send:
            self.lb_send(force=True)
        cat = self.lb_cat_key()
        league, cls = self.lb_filters()
        mine = self.lb_mine()
        self.lb_my = mine
        self.lb_my_keys = {k: (b, n) for k, b, n in LB.keys_of(mine, cat, league or None, cls or None)}
        self.lb_league_box.config(values=self.lb_league_names())
        classes = sorted({e["cls"] for e in mine if e.get("cls")})
        if self.lb_who.get() == "Mine":
            self._lb_keys_fill(None, classes)
            return
        if not B.configured():
            self.lb_msg.config(text="The community board isn't set up yet - showing yours.", fg=C["muted"])
            return self._lb_keys_fill(None, classes)
        if not LB.sharing_on():
            self.lb_msg.config(text="Everyone's times show once Community data sharing is on in Settings. Yours are "
                                    "added then too.", fg=C["muted"])
        self.lb_msg.config(text="Loading…", fg=C["muted"]) if LB.sharing_on() else None
        self._lb_kgen = kgen = getattr(self, "_lb_kgen", 0) + 1     # (2.125.8: only the newest answer is drawn)

        def done(res):
            if kgen != getattr(self, "_lb_kgen", 0):
                return None
            ok, d = res
            if not ok:
                self.lb_msg.config(text=d, fg=C["red"])
                return self._lb_keys_fill(None, classes)
            n = len(d.get("keys") or [])
            most = max([k.get("players") or 0 for k in d.get("keys") or []] or [0])
            self.lb_lg_n = {k: v for k, v in (d.get("league_players") or {}).items() if isinstance(v, int)}
            here = self.lb_lg_n.get(league) if league else max(self.lb_lg_n.values() or [0])
            why = ""
            if n and most <= 1:                    # 2.131.0: say why each board has one player (not a fault)
                why = (f" {here} players have times here, but on different boards so far." if (here or 0) > 1
                       else " Only your times so far - other players' show once they share theirs.")
            self.lb_msg.config(text=f"{n} board{'s' if n != 1 else ''}. Pick one on the left." + why, fg=C["muted"])
            self.lb_league_box.config(values=self.lb_league_names(d.get("leagues") or ()))
            if league:
                self.lb_league.set(self.lb_league_label(league))
            self._lb_keys_fill(d, sorted(set(classes) | set(d.get("classes") or [])))
        self._lb_bg(lambda: B.lb_keys(cat, league, cls), done)

    def _lb_keys_fill(self, d, classes):
        kv = self.lb_keys_tv
        keep = kv.selection()
        kv.delete(*kv.get_children())
        self.lb_cls_box.config(values=["All"] + classes)
        world = {r["key"]: r for r in (d or {}).get("keys") or []}
        keys = list(dict.fromkeys(list(self.lb_my_keys) + list(world)))
        if self.lb_cat_key() == "campaign":
            order = {k: i for i, (k, _b, _n) in enumerate(LB.keys_of(self.lb_my, "campaign"))}
            keys.sort(key=lambda k: (order.get(k, 999), k))
        self.lb_key_pos = {k: i for i, k in enumerate(keys)}
        for k in keys:
            mb = self.lb_my_keys.get(k, (None, 0))[0]
            w = world.get(k) or {}
            shown = k
            if self.lb_cat_key() == "boss":              # 3.3.0 owner: the arena and its boss, from the boss list
                from . import bosses as BS
                who = ", ".join(BS.bosses_for(k))
                shown = f"{k} · {who}" if who else k
            kv.insert("", "end", iid=k, text=shown, values=(LB.fmt(mb), LB.fmt(w.get("best")) if w else "-",
                                                         w.get("players", "") if w else ""))
        if not keys:
            self.lb_msg.config(text="No times yet." if self.lb_who.get() == "Mine"
                               else "", fg=C["muted"])
        if keys:
            self.lb_keys_empty.place_forget()
        else:
            # 2.124.1 (feedback: no zone times seemed to be tracked): say when this board gets times
            self.lb_keys_empty.set_text(
                "No times on this board yet\nA zone is timed from entering it to leaving it, while a character is "
                "still in the campaign, at least 10 s, and not visits after it." if self.lb_cat_key() == "zone" else
                "No times on this board yet\nRun maps with the overlay's timer on, or play the campaign with the "
                "Campaign Helper.")
            self.lb_keys_empty.place(relx=0.5, rely=0.45, anchor="center")
        self.lb_sort_apply("keys")
        sel = keep[0] if keep and kv.exists(keep[0]) else (kv.get_children()[0] if keys else None)
        if sel:
            kv.selection_set(sel)
        else:
            self.lb_board_fill()

    def lb_board_fill(self):
        bv = self.lb_tv
        bv.delete(*bv.get_children())
        self.lb_rows = {}
        self.lb_at = {}
        sel = self.lb_keys_tv.selection()
        if not sel:
            self.lb_title.config(text="")
            self.lb_board_empty.place(in_=bv, relx=0.5, rely=0.45, anchor="center")
            return
        self.lb_board_empty.place_forget()
        key, cat = sel[0], self.lb_cat_key()
        league, cls = self.lb_filters()
        self.lb_title.config(text=f"🏆 {key}" + (f" · {cls}" if cls else "") + (f" · {league}" if league else " · all leagues"))
        if self.lb_who.get() == "Mine":
            # 3.0.6: all your own runs for this entry, fastest first - kept on this PC; only the 10 fastest per league
            # and class are shared
            rows = sorted((e for e in self.lb_my if e["cat"] == cat and e["key"] == key
                           and (not league or e["league"] == league) and (not cls or e.get("cls") == cls)),
                          key=lambda e: e["secs"])
            for i, e in enumerate(rows):
                sub = i > 0
                bv.insert("", "end", iid=f"m{i}", values=(i + 1, ("   ↳ " if sub else "") + (e.get("char") or "me")
                                                          + (f" · run {i + 1}" if sub else ""), LB.fmt(e["secs"]),
                                                          e.get("cls") or "", LB.level_text(e.get("level")), e.get("deaths", 0),
                                                          e["league"], time.strftime("%b %d", time.localtime(e["at"]))),
                          tags=("sub",) if sub else ("gold",))
                self.lb_at[f"m{i}"] = e["at"]
            self.lb_sort_apply("board")
            if rows:
                self.lb_msg.config(text=f"{len(rows)} run{'s' if len(rows) != 1 else ''} on this PC. The "
                                        f"{LB.PER_PLAYER} fastest per league and class are shared; the rest stay here.",
                                   fg=C["muted"])
            return

        # 2.125.8 (feedback: no one else's map times showed; app_log: "Item b1767 already exists"):
        # two looks at one board raced - the slower answer added its rows again and stopped half-way. Only the newest
        # answer is drawn, into a cleared list.
        self._lb_gen = gen = getattr(self, "_lb_gen", 0) + 1

        def done(res):
            if gen != getattr(self, "_lb_gen", 0):
                return None                               # (an older look - a newer one is on its way)
            ok, d = res
            if not ok:
                return self.lb_msg.config(text=d, fg=C["red"])
            bv.delete(*bv.get_children())
            self.lb_rows = {}
            self.lb_at = {}
            rows = d.get("rows") or []
            others = sum(1 for r in rows if not r.get("mine"))
            if rows and not others:                       # (say why it's only you - not a fault)
                self.lb_msg.config(text="Only your time so far.", fg=C["muted"])
            top = self.lb_top_n()
            for place, (_name, runs) in enumerate(self.lb_groups(rows)[:top]):
                for j, r in enumerate(runs):
                    iid = f"b{r['id']}"
                    if bv.exists(iid):
                        continue
                    self.lb_rows[iid] = r
                    sub = j > 0
                    tags = ("hidden",) if r.get("hidden") else ("sub",) if sub else ("me",) if r.get("mine") \
                        else ("gold",) if place == 0 else ()
                    who = r["name"] + (" (you)" if r.get("mine") else "")
                    bv.insert("", "end", iid=iid, values=(
                        "" if sub else place + 1, f"   ↳ run {j + 1}" if sub else who, LB.fmt(r["secs"]),
                        r.get("cls") or "", LB.level_text(r.get("level")), r.get("deaths", 0), r.get("league", ""),
                        time.strftime("%b %d", time.localtime(r["at"]))), tags=tags)
                    self.lb_at[iid] = r["at"]
            self.lb_sort_apply("board")
        top = self.lb_top_n()
        self._lb_bg(lambda: B.lb_board(cat, key, league, cls, limit=min(200, top * LB.PER_PLAYER), per=LB.PER_PLAYER),
                    done)

    def lb_sort_by(self, which, col):
        """A click on a column's header sorts by it: words A to Z, numbers high to low, and times and ranks best
        first (the one exception, owner 8 Dec 2026). A second click turns it round."""
        cur = self.lb_sort.get(which)
        self.lb_sort[which] = (col, not cur[1] if cur and cur[0] == col else col in HIGH_FIRST)
        self.lb_sort_apply(which)

    def lb_sort_apply(self, which):
        tv = self.lb_keys_tv if which == "keys" else self.lb_tv
        col, desc = self.lb_sort.get(which) or (None, False)
        for cid, title in self.lb_titles[which].items():
            tv.heading(cid, text=title + ((" ▼" if desc else " ▲") if cid == col else ""))
        if col is None:
            return
        groups = []
        mine_view = which == "board" and self.lb_who.get() == "Mine"
        for iid in tv.get_children():
            vals = tv.item(iid, "values")
            if which == "board" and not mine_view and groups and str(vals[1]).startswith(SUB):
                groups[-1][1].append(iid)                 # (a player's other runs stay under their best)
                continue
            if col == "#0":
                pos = getattr(self, "lb_key_pos", {}).get(iid, 0)
                k = (0, pos) if self.lb_cat_key() == "campaign" else (1, str(iid).lower())
            elif col == "when":
                at = getattr(self, "lb_at", {}).get(iid)
                k = None if at is None else (0, at)
            else:
                cols = list(self.lb_titles[which])
                i = cols.index(col) - (1 if which == "keys" else 0)
                k = cell_key(col, vals[i]) if i < len(vals) else None
            groups.append((k, [iid]))
        for n, iid in enumerate(sorted_groups(groups, desc)):
            tv.move(iid, "", n)

    @staticmethod
    def lb_groups(rows):
        """3.0.6: the board's rows (fastest first, up to 10 per player) -> [(player, [their runs, fastest first])], the
        players in the order of their best run - so the board isn't ten rows of one name."""
        order, by = [], {}
        for r in sorted(rows, key=lambda r: (r.get("rank_in_player") or 1, r["secs"])):
            who = (r.get("name"), bool(r.get("mine")))
            if who not in by:
                by[who] = []
                order.append(who)
            by[who].append(r)
        order.sort(key=lambda w: min(r["secs"] for r in by[w]))
        return [(w[0], sorted(by[w], key=lambda r: r["secs"])) for w in order]

    # ---------------------------------------------------------------- 3.0.6: campaign times from the game's log
    RECOUNT_EVERY = 600

    def lb_recount_on_open(self):
        """12 Dec 2026 owner: opening the page counts the campaign again from the game's log, at most every 10 minutes,
        from the league's start only. Reads Client.txt only."""
        now = time.time()
        if now - getattr(self, "_lb_recounted", 0) < self.RECOUNT_EVERY:
            return None
        from .core import leagues as LG
        from .gamelog import find_log
        if not LG.started(SETTINGS.get("league"), SETTINGS.get("league_since")):
            return None                                     # no league start, as Standard: the button only
        if not (hasattr(self, "tracker_cfg") and find_log(self.tracker_cfg().get("log_path"))):
            return None                                     # no log found: the button still says why when pressed
        self._lb_recounted = now
        return self.lb_rebuild(learn=False)

    def lb_rebuild(self, learn=True):
        """Rebuild the campaign's act and zone times from Client.txt (the last 64 MB), in the background. Reads the
        game's log only. The faster of old and new is kept; then the times are sent (when sharing is on)."""
        if getattr(self, "_lb_rebuilding", False):
            return None
        from .gamelog import find_log
        path = find_log(self.tracker_cfg().get("log_path")) if hasattr(self, "tracker_cfg") else None
        if not path:
            self._say("Couldn't find the game's log, Client.txt. Pick it in the Overlay's Session timer options.", 8)
            return None
        self._lb_rebuilding = True
        self.lb_rebuild_btn.state(["disabled"])
        self.lb_msg.config(text="Reading the game's log…", fg=C["muted"])

        def done(res):
            self._lb_rebuilding = False
            self.lb_rebuild_btn.state(["!disabled"])
            if res is None:
                self.lb_msg.config(text="Couldn't read the game's log.", fg=C["red"])
                return
            a, z, t = res
            txt = (f"Rebuilt from the log: {a} act time{'s' if a != 1 else ''} and {z} zone time{'s' if z != 1 else ''} "
                   "new or faster" + (", and the whole campaign" if t else "") + ".")
            self.lb_msg.config(text=txt, fg=C["muted"])
            self._say(txt, 8)
            self.lb_send(force=True)
            self.lb_refresh()

        def work():
            try:
                runs = LB.rebuild_campaign(path, learn=learn)
            except Exception:
                buglog.caught()
                return None
            return ("merge", runs)

        def merged(res):
            if res is None:
                return done(None)
            from . import campaign as CP
            done(CP.merge_rebuilt(res[1]))
        self._lb_bg(work, merged)
        return True

    # ---------------------------------------------------------------- reports / reviewers
    def lb_menu_actions(self, sel):
        r = self.lb_rows.get(sel[0]) if sel else None
        if not r:
            return []
        me = B.signed_in() or {}
        acts = []
        if not r.get("mine"):
            acts.append(("⚑ Report this time…", lambda: self.lb_report(r)))
        if (me.get("reviewer") or me.get("admin")) and not r.get("mine"):
            acts += [("Reviewer: hide it", lambda: self.lb_review(r, "hide")),
                     ("Reviewer: keep it, clear reports", lambda: self.lb_review(r, "keep"))]
        return acts

    def lb_report(self, r):
        from tkinter import simpledialog
        if self.mm_need_login("report a time"):
            return
        why = simpledialog.askstring("Report", "What's wrong with this time?", parent=self.root)
        if why is None:
            return
        self._lb_bg(lambda: B.lb_report(r["id"], why), lambda res: (
            self._say("Reported - thanks." if res[0] else res[1], 6), self.lb_board_fill()))

    def lb_review(self, r, vote):
        self._lb_bg(lambda: B.lb_review(r["id"], vote), lambda res: (
            self._say(("Done." if res[0] else res[1]), 6), self.lb_board_fill()))

    def lb_export(self, path=None):
        """2.138.0: your best times (Mine) to a CSV."""
        from . import csvexport
        try:
            entries = LB.best(self.lb_mine())
        except Exception:
            buglog.caught()
            entries = []
        if not entries:
            self._say("No times of yours yet - finish a map, boss, trial or act first.", 6)
            return None
        if path is None:
            from tkinter import filedialog
            path = filedialog.asksaveasfilename(parent=self.dlg_parent(), defaultextension=".csv",
                                                initialfile="my_times.csv", filetypes=[("CSV", "*.csv")])
        if not path:
            return None
        try:
            n = csvexport.write_lb_times(path, entries)
        except OSError as e:
            self._say(f"Couldn't save the CSV ({e.__class__.__name__}).", 8)
            return None
        self._say(f"Saved {n} time{'s' if n != 1 else ''} to {os.path.basename(path)}.", 8)
        return path

