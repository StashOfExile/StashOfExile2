"""The Session tracker utility (2.0 beta 9): its window, the timer overlay over the game, and its hotkeys.

Mixed into App. The logic is in tracker.py, the game log reading in gamelog.py. Wealth is only READ: at the start
the tracker notes what your Wealth holds; at the end it compares, both at the same (latest) prices."""
import copy
import os
import sys
import time
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, ttk

from . import buglog
from .config import save_json, SETTINGS
from .gamelog import find_log, LogReader
from .overlay import game_active, key_label, parse_key
from .style import ScrollArea, C, SegBar, Tooltip
from .chrome import section as chrome_section
from . import tracker as TR
from .tracker import fmt_time, Session, Sessions

DEFAULTS = {"overlay": True, "locked": False, "x": 60, "y": 260, "w": 230, "h": 190, "opacity": 225,
            "lines": {"session": True, "map": True, "maps": True, "avg": True, "where": True, "rank": True},   # 2.70.1: where   # 2.54.0: no profit (Strat Tracker has it)
            "key_pause": "", "key_camp_prev": "", "key_camp_next": "", "ask_count": True, "log_path": "",
            "character": "", "character_guess": "", "alerts_bar": True, "autostart": False,
            "clock": True, "key_stopwatch": "Ctrl+Shift+S",       # the Stopwatch's start / stop key
            "merged": True, "layout": "xpbar"}   # 2.39.0 clock; 2.55.0: one overlay window; 2.74.0: Bar
DEFAULT_KEYS = {"key_pause": "Pause",            # 2.74.3: the keyboard's Pause key (was Ctrl+Alt+P; start / stop's
                "key_overlay": "F6"}             # Ctrl+Alt+S is gone - Ctrl+Alt keys got in the way of game input)           # 2.59.0: F6 shows / hides the whole overlay       # 2.10.0: set once, change them in Options
# 2.127.0: Settings › Keybinds › ↺ Defaults - every keybind as the app comes (key id as all_hotkeys gives it)
DEFAULT_HOTKEYS = {"checks:pc_key": "Ctrl+D", "checks:pc_close_key": "Esc", "checks:poe2db_key": "Ctrl+Shift+D",
                   "checks:ninja_key": "Ctrl+Shift+N",  # 3.3.0 owner
                   "tracker:key_pause": DEFAULT_KEYS["key_pause"],
                   "tracker:key_overlay": DEFAULT_KEYS["key_overlay"], "tracker:key_camp_prev": "",
                   "tracker:key_camp_next": "", "tracker:key_stopwatch": "Ctrl+Shift+S",
                   "checks:ledger_key": "Ctrl+Alt+N", "overlay:hideout_key": "F5",
                   "checks:look_key": "Ctrl+Shift+R",   # (= screenread.DEFAULT_KEY; GGG policy, owner)
                   "checks:drawer_key": "Ctrl+Shift+Space"}   # (drawer build: the Drawer key)
# 2.54.0: the Session timer times your play; money lives in one place, Money Makers › Strat Tracker.
# Profit (Wealth at Stop minus at Start) is gone from here: its tiles, overlay line, options and Stop count.
LINE_NAMES = [("session", "Session timer"), ("map", "Map timer"), ("where", "Map name"), ("maps", "Maps done"),
              ("avg", "Average map time"), ("rank", "Map rank: S-D")]                  # 2.76.0: its own part
# (3.4.6 owner, 1 Dec: Map name has its own switch again, apart from Map timer. The Bar and the Panel had kept
# showing it under Map timer's switch since 2.132.6.)


class _BarTitle:
    """2.69.0: a section strip's title that old code sets like a Label (.config(text=...))."""

    def __init__(self, bar):
        self.bar = bar

    def config(self, text=None, **_kw):
        if text is not None:
            self.bar.set_title(text)
    configure = config

    def cget(self, key):
        return self.bar.title if key == "text" else ""


class TrackerPage:
    # ---------------- set-up
    def tracker_cfg(self):
        cfg = SETTINGS.setdefault("tracker", {})
        for k, v in DEFAULTS.items():
            cfg.setdefault(k, copy.deepcopy(v))
        from . import overlaywin as _ow                    # 3.4.1 owner: the one opacity and lock, for every window
        if _ow.CURRENT_OPACITY[0] is None:
            _ow.CURRENT_OPACITY[0] = max(_ow.OPACITY_MIN, int(cfg.get("opacity", _ow.OPACITY_DEFAULT)))
            _ow.UNLOCKED[0] = not bool(cfg.get("mlocked"))
        for k, v in DEFAULTS["lines"].items():
            cfg["lines"].setdefault(k, v)
        if not cfg.get("ov_2701"):                   # 2.70.1: no Hide timer button any more - each part has its switch
            cfg["ov_2701"] = True
            cfg["overlay"] = True
            cfg["alerts_bar"] = True                 # (the overlay's × used to switch these off without saying so)
        if not cfg.get("ov_2961"):                   # 2.96.1: no "Mechanic Helper bar" switch any more - a bar that
            cfg["ov_2961"] = True                    # was off keeps its helpers' switches off, one by one
            if not cfg.get("alerts_bar", True):
                b = cfg.setdefault("bar", {})
                for k in ("breach", "ritual", "remnant"):
                    b[k] = False
            cfg["alerts_bar"] = True
            try:                                     # the act timer has no switch: always on (its times reach the
                from . import campaign as _CP        # Leaderboards only if you share data)
                _CP.cfg()["splits"] = True
                _CP.save()
            except Exception:
                buglog.caught()
        if not cfg.get("keys_210"):                  # 2.10.0: start / stop and pause get a key (only if you had none)
            cfg["keys_210"] = True
            for k, v in DEFAULT_KEYS.items():
                if not cfg.get(k):
                    cfg[k] = v
        if not cfg.get("keys_2743"):                 # 2.74.3: no start / stop key; pause on the Pause key
            cfg["keys_2743"] = True
            cfg.pop("key_toggle", None)
            if cfg.get("key_pause") in (None, "", "Ctrl+Alt+P"):
                cfg["key_pause"] = "Pause"
        return cfg

    def tracker_save(self):
        save_json("settings.json", SETTINGS)

    # ---------------- 2.44.0: Overlays - everything shown over the game, in one window
    # Nav phase 2: the Overlay page is ONE page with tabs (listed in the sidebar): Helpers (first - its home), On the
    # Overlay, Look, Options - then Sessions, the Session timer's records (Map Runs takes them in nav phase 4).
    # Overlay Settings (a child page, 2.82.0 - 2.143.0) is gone: its parts are these tabs; the overlay's look moved
    # here from Settings › Appearance. The overlay's one on / off switch sits above every tab.
    OVH_TABS = ("Helpers", "On the Overlay", "Layout and Style", "Options", "Sessions")
    # what older code and old links ask for -> the tab it is on now
    OVH_OLD = {"Mechanic Helper": "Helpers", "Settings": "Helpers", "Overlay": "Helpers", "Notes": "On the Overlay",
               "Look": "Layout and Style", "Appearance": "Layout and Style",
               "Session timer": "Sessions"}                    # 3.3.0 owner: Look was Appearance; d63 owner: Layout and Style

    def _helpers_howto(self, parent):
        """3.3.0 owner: one plain place that says how to use the helpers, with the Read Key shown as a key and a
        button to change it. One line on the panel itself, no box of its own. It follows the key when it changes,
        and goes while no key is set: that state has its own line and button."""
        P2 = C["panel2"]
        row = tk.Frame(parent, bg=P2)
        line = tk.Frame(row, bg=P2)
        # 3.3.0 owner: the first wording read as generic. It names the key as yours and says what a press does.
        tk.Label(line, text="Your Read Key is", bg=P2, fg=C["text"], font=("Segoe UI", 10, "bold")).pack(
            side="left", padx=(0, 8))
        cap = tk.Label(line, text="", bg=C["bg"], fg=C["text"], font=("Segoe UI", 10, "bold"), padx=8, pady=1,
                       highlightthickness=1, highlightbackground=C["line"])
        cap.pack(side="left")
        tk.Label(line, text="One press in game runs the helper for what is on your screen.", bg=P2,
                 fg=C["text"], font=("Segoe UI", 10)).pack(side="left", padx=(8, 12))
        link = tk.Label(line, text="Change key", bg=P2, fg=C["accent"], cursor="hand2",
                        font=("Segoe UI", 10, "underline"))
        link.pack(side="left")
        link.bind("<Button-1>", lambda e: self.look_key_open())
        Tooltip(link, "Opens Settings, Keybinds, with the Read Key's row lit.")

        def paint(_e=None):
            k = self.look_key_label()
            try:
                if k:
                    cap.config(text=k)
                    if not line.winfo_manager():
                        line.pack(anchor="w")
                elif line.winfo_manager():
                    line.pack_forget()
            except tk.TclError:
                pass
        row.bind("<Map>", paint, add="+")
        self._helpers_howto_paint = paint
        paint()
        return row

    def build_overlays_hub(self, body):
        P1 = C["panel"]
        self.ovh_bar = None
        self._ovh_head(body)
        bar = SegBar(body, list(self.OVH_TABS), command=lambda v: self.ovh_show(), size=10, pad=(16, 4))
        bar.pack(anchor="w", padx=8, pady=(8, 0))
        self.ovh_tabs = bar
        self.ovh_pages = {t: tk.Frame(body, bg=P1) for t in self.OVH_TABS}
        if getattr(self, "shell", None) is not None:          # its tabs are listed in the sidebar, under Overlay
            self.shell.register_tabs("tracker", bar)
            self.shell.tab_frames = getattr(self.shell, "tab_frames", {})
            self.shell.tab_frames["tracker"] = self.ovh_pages      # (Go to anything opens a part on its own tab)
        self.build_tracker_window(self.ovh_pages["Sessions"])     # (first: the Session timer runs from here)
        self.build_ov_settings()
        self.ovh_show()

    def _ovh_head(self, body):
        """The overlay's one on / off switch, above every tab (the sidebar's ✓ / – says it too)."""
        P1 = C["panel"]
        head = tk.Frame(body, bg=P1)
        head.pack(fill="x", padx=16, pady=(8, 0))
        # 2.92.2 (feedback): one master switch for everything over the game (P2.5: one ON | OFF switch)
        self.tk_ov_master = tk.StringVar(value="on" if self.ov_enabled() else "off")
        sw = ttk.Checkbutton(head, text="Overlay", variable=self.tk_ov_master, onvalue="on", offvalue="off",
                             style="Bar.TCheckbutton", command=lambda: self.ov_enable(self.tk_ov_master.get() == "on"))
        sw.pack(side="left")
        self.tk_ov_master_btns = {"on": sw, "off": sw}
        self.tk_ov_state = tk.Label(head, text="", bg=P1, fg=C["muted"], font=("Segoe UI", 9), anchor="w")
        self.tk_ov_state.pack(side="left", padx=(12, 0))
        from .style import Tooltip
        Tooltip(sw, "Turns everything on the Overlay on or off; helpers keep their settings.")
        self.tk_ov_master.trace_add("write", lambda *_: self._ovh_state_paint())
        self._ovh_state_paint()

    def _ovh_state_paint(self):
        lab = getattr(self, "tk_ov_state", None)
        if lab is None:
            return
        key = key_label(self.tracker_cfg().get("key_overlay")) or ""
        if self.tk_ov_master.get() == "on":
            txt = "✓ On: on the Overlay while the game is in front." + (f" {key} shows or hides it." if key else "")
        else:
            txt = "– Off: the Overlay is hidden."
        try:
            lab.config(text=txt)
        except tk.TclError:
            pass

    def ovh_show(self):
        """The tab picked in the sidebar is the one shown."""
        cur = self.ovh_tabs.value
        for name, f in self.ovh_pages.items():
            if name != cur:
                f.pack_forget()
        self.ovh_pages[cur].pack(fill="both", expand=True)
        if cur == "Sessions":
            self.tracker_view()

    def ovh_open(self, tab):
        """Open the Overlay page on one of its tabs (the ⚙ on the overlay, Quick settings' All settings…, old links:
        "Mechanic Helper" / "Settings" -> Helpers, "Notes" -> On the Overlay, "Look" and "Appearance" -> Layout and Style)."""
        tab = self.OVH_OLD.get(tab, tab)
        if tab not in self.OVH_TABS:
            tab = self.OVH_TABS[0]
        self.shell.open_tab("tracker", tab)

    def build_tracker_window(self, body):
        cfg = self.tracker_cfg()
        P1, P2 = C["panel"], C["panel2"]
        self.tk_session, self.tk_sessions = None, Sessions()
        self.tk_reader, self.tk_waiting_count, self.tk_finishing = None, False, False
        self.tk_overlay = None
        # ---- top: start / pause, and where the log is
        tpo, top = chrome_section(body, "Session")                             # 2.69.0
        tpo.pack(fill="x", padx=8, pady=(8, 8))
        # 2.131.2 (feedback: clipped text and cropped buttons): no ▶ in a button's words - a PC without that symbol
        # in the
        # font draws it from another, wider one, and the button cut its words; the state label keeps its own room
        self.tk_start_btn = ttk.Button(top, text="Start session", style="Primary.TButton", command=self.tracker_toggle)
        self.tk_start_btn.pack(side="left")
        self.tk_pause_btn = ttk.Button(top, text="Pause", command=self.tracker_pause_toggle, state="disabled")
        self.tk_pause_btn.pack(side="left", padx=8)
        self.tk_state = tk.Label(top, text="Not tracking", bg=P2, fg=C["muted"], font=("Segoe UI", 12, "bold"),
                                 anchor="w", width=16)
        self.tk_state.pack(side="left", padx=12)
        # 2.70.1: the session timer's own switch (Overlay › On the Overlay › Numbers)
        self.tk_timer_var = tk.BooleanVar(value=bool(cfg["lines"].get("session", True)))
        # (nav phase 2: the overlay's ON | OFF switch is above every tab of the Overlay page - _ovh_head)
        # (P2.5: no "In game: Pause / resume ..." line here - the keys are in Settings › Hotkeys)
        self.tk_keys_lbl = tk.Label(top, text="", bg=P2, fg=C["muted"], font=("Segoe UI", 9))       # (never shown)
        self.tracker_keys_hint()
        from .style import flowify
        flowify(top)                                         # 2.98.0: wraps in a narrow window
        self.tk_strip = tk.Frame(body, bg=C["warn_bg"], padx=12, pady=8, highlightthickness=1, highlightbackground=C["accent"])
        self.tk_strip_lbl = tk.Label(self.tk_strip, text="", bg=C["warn_bg"], fg=C["text"], anchor="w", justify="left",
                                     wraplength=640)
        self.tk_strip_lbl.pack(side="left", fill="x", expand=True)
        self.tk_strip_btns = tk.Frame(self.tk_strip, bg=C["panel2"])
        self.tk_strip_btns.pack(side="right")
        lrow = tk.Frame(body, bg=P1)
        lrow.pack(fill="x", padx=12)
        self.tk_log_lbl = tk.Label(lrow, text="", bg=P1, fg=C["muted"], anchor="w", font=("Segoe UI", 9))
        self.tk_log_lbl.pack(side="left", fill="x", expand=True)
        # 2.0 beta 21: only shown when Client.txt can't be found. 2.59.0: the file is set in Settings › General › Game
        self.tk_pick_btn = ttk.Button(lrow, text="Set Client.txt in Settings › General",
                                      command=lambda: self.settings_open("Advanced", "game"))
        self.tk_log_lbl.bind("<Button-3>", lambda e: self.settings_open("Advanced", "game"))

        # ---- the numbers
        nums = tk.Frame(body, bg=P1)
        nums.pack(fill="x", padx=8, pady=(8, 8))
        self.tk_nums = {}
        for i, (k, label) in enumerate((("time", "Session"), ("where", "Where you are"), ("map", "This map"),
                                        ("maps", "Maps"), ("avg", "Average map"), ("best", "Fastest map"))):
            f = tk.Frame(nums, bg=P2, padx=8, pady=8, highlightthickness=1, highlightbackground=C["line"])
            f.grid(row=i // 3, column=i % 3, sticky="nsew", padx=(0, 8), pady=(0, 8))
            tk.Label(f, text=label, bg=P2, fg=C["muted"], font=("Segoe UI", 9)).pack(anchor="w")
            v = tk.Label(f, text="-", bg=P2, fg=C["text"], font=("Segoe UI", 10 if k == "where" else 13, "bold"), anchor="w")
            v.pack(anchor="w")
            self.tk_nums[k] = v
        for c in range(3):
            nums.columnconfigure(c, weight=1, uniform="n")
        led = tk.Frame(body, bg=P1)                    # 2.54.0: where the money went
        led.pack(fill="x", padx=8, pady=(0, 4))
        tk.Label(led, text="Profit is tracked per farming setup in Farming Strategies › Strat Tracker.", bg=P1, fg=C["muted"],
                 font=("Segoe UI", 9)).pack(side="left")
        ttk.Button(led, text="Open Strat Tracker", style="Quiet.TButton",
                   command=self.tracker_open_ledger).pack(side="left", padx=8)
        # (2.10.0's "Alerts while you play" panel is the Mechanic Helper tab since 2.44.0: build_overlays_hub)

        # ---- this session's maps / past sessions
        vrow = tk.Frame(body, bg=P1)
        vrow.pack(fill="x", padx=8, pady=(4, 8))
        self.tk_view = SegBar(vrow, ["This session's maps", "Map stats", "Past sessions"],
                              command=lambda v: self.tracker_view(),
                              size=9, pad=(12, 4))
        self.tk_view.pack(side="left")
        # (nav phase 2: no ⚙ button here - the overlay's settings are the Overlay page's other tabs)
        self.tk_pages = {}
        pm = tk.Frame(body, bg=P1)
        tv = ttk.Treeview(pm, columns=("n", "map", "lvl", "time", "entries", "deaths", "rank"), show="headings",
                          height=4)
        for cid, title, w, a in (("n", "#", 40, "e"), ("map", "Map", 220, "w"), ("lvl", "Level", 60, "e"),
                                 ("time", "Time in it", 90, "e"), ("entries", "Times entered", 100, "e"),
                                 ("deaths", "Deaths", 70, "e"), ("rank", "Rank", 70, "center")):
            tv.heading(cid, text=title)
            tv.column(cid, width=w, anchor=a, stretch=(cid == "map"))
        tv.pack(fill="both", expand=True)
        self.tk_maps = tv
        from .chrome import EmptyState                    # 2.120.0: one empty look everywhere (P4, 2.108.0: it said
        self.tk_maps_empty = EmptyState(pm, "🗺", "No maps yet this session\nPress Start session.")   # nothing)
        self.tk_maps_empty.place(relx=0.5, rely=0.45, anchor="center")
        self.list_register("tracker", tv)
        self.tk_pages["This session's maps"] = pm
        ph = tk.Frame(body, bg=P1)
        hv = ttk.Treeview(ph, columns=("when", "len", "maps", "avg", "note"), show="headings", height=4)
        for cid, title, w, a in (("when", "Started", 120, "w"), ("len", "Length", 70, "e"), ("maps", "Maps", 50, "e"),
                                 ("avg", "Avg map", 70, "e"), ("note", "Note", 260, "w")):
            hv.heading(cid, text=title)
            hv.column(cid, width=w, anchor=a, stretch=(cid == "note"))
        hv.pack(fill="both", expand=True)
        hv.bind("<Double-1>", self.tracker_edit_note)
        self.tk_hist = hv
        self.list_register("tracker", hv, delete=self.tracker_remove_sessions)          # 2.4.0
        prow = tk.Frame(ph, bg=P1)
        prow.pack(fill="x")
        tk.Label(prow, text="Double-click a session to write a note like 'T15 Breach + Delirium'. Delete removes "
                            "the selected ones, and Ctrl+Z undoes it.", bg=P1,
                 fg=C["muted"], font=("Segoe UI", 9), anchor="w").pack(side="left")
        ttk.Button(prow, text="Export CSV", command=self.tracker_export_sessions).pack(side="right", pady=(4, 0))
        self.undo_button(prow, "tracker").pack(side="right", padx=8, pady=(4, 0))
        self.tk_pages["Past sessions"] = ph
        self.tk_pages["Map stats"] = self._tracker_stats_page(body)
        # (nav phase 2: the options are the Overlay page's other tabs - build_ov_settings)
        tk.Label(body, text="Reads only Path of Exile 2's own log file, Client.txt, on your PC: never the game's memory, "
                            "never its servers, never sends keys or clicks.", bg=P1, fg=C["steel"], font=("Segoe UI", 9),
                 anchor="w").pack(side="bottom", fill="x", padx=12, pady=(0, 8))
        self.tracker_view()
        self.tracker_fill_history()
        self.root.after(1000, self.tracker_tick)
        self.root.after(2000, self.tracker_restore_live)  # 2.127.0: the session from before a close / update / crash
        if cfg.get("autostart"):                         # 2.14.0: a session starts with the app (once Client.txt is read)
            self.root.after(4000, self.tracker_autostart)
        # (the numbers show while a session runs - beta 10; 2.70.1: each part has its switch in Options)

    # ---------------- 2.1.0: statistics for every map you ran, with a leaderboard of your fastest runs
    def _tracker_stats_page(self, body):
        P1, P2 = C["panel"], C["panel2"]
        page = tk.Frame(body, bg=P1)
        srow = tk.Frame(page, bg=P1)
        srow.pack(fill="x", pady=(0, 4))
        ttk.Button(srow, text="Export CSV", command=self.tracker_export_runs).pack(side="right")
        self.tk_stats_sum = tk.Label(srow, text="", bg=P1, fg=C["text"], anchor="w", justify="left",
                                     font=("Segoe UI", 9, "bold"))
        self.tk_stats_sum.pack(side="left", fill="x", expand=True)
        split = tk.Frame(page, bg=P1)
        split.pack(fill="both", expand=True)
        split.columnconfigure(0, weight=3, uniform="s")
        split.columnconfigure(1, weight=2, uniform="s")
        split.rowconfigure(0, weight=1)
        left = tk.Frame(split, bg=P1)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        cols = (("map", "Map", 170, "w"), ("runs", "Runs", 50, "e"), ("best", "Best", 65, "e"),
                ("avg", "Average", 70, "e"), ("deaths", "Deaths", 55, "e"), ("last", "Last run", 90, "w"))
        tv = ttk.Treeview(left, columns=[c[0] for c in cols], show="headings", height=6, selectmode="browse")
        self.tk_stats_titles = {c[0]: c[1] for c in cols}
        for cid, title, w, a in cols:
            tv.heading(cid, text=title, command=lambda c=cid: self.tracker_stats_sort(c))
            tv.column(cid, width=w, anchor=a, stretch=(cid == "map"))
        sb = ttk.Scrollbar(left, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tv.pack(fill="both", expand=True)
        tv.bind("<<TreeviewSelect>>", lambda e: self.tracker_board())
        self.tk_stats = tv
        rgo, right = chrome_section(split, "Leaderboard", padx=8, pady=8)      # 2.69.0
        rgo.grid(row=0, column=1, sticky="nsew")
        self.tk_board_title = _BarTitle(rgo.section_bar)
        ttk.Button(right, text="🏆 Global leaderboards", style="Quiet.TButton",          # 2.86.0
                   command=lambda: self.shell.open("leaderboards")).pack(anchor="e")
        bcols = (("rank", "#", 30, "e"), ("time", "Time", 70, "e"), ("when", "When", 110, "w"), ("lvl", "Level", 50, "e"),
                 ("deaths", "Deaths", 55, "e"))
        bv = ttk.Treeview(right, columns=[c[0] for c in bcols], show="headings", height=6, selectmode="none")
        for cid, title, w, a in bcols:
            bv.heading(cid, text=title)
            bv.column(cid, width=w, anchor=a, stretch=(cid == "when"))
        bv.tag_configure("gold", foreground="#ffd25a")
        bv.tag_configure("live", foreground=C["green"])
        bv.pack(fill="both", expand=True, pady=(4, 0))
        self.tk_board = bv
        tk.Label(right, text="Your fastest runs of the map you pick, timed inside the map. "
                             "Hideout visits and visits under 30 seconds don't count.",
                 bg=P2, fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left", wraplength=320).pack(fill="x", pady=(4, 0))
        # ---- 2.7.0: maps per day
        dyo, day = chrome_section(page, "Maps per day, last 14 days", padx=8, pady=8)   # 2.69.0
        dyo.pack(fill="x", pady=(8, 0))
        self.tk_daily = tk.Canvas(day, height=110, bg=P2, highlightthickness=0)
        self.tk_daily.pack(fill="x")
        self.tk_daily.bind("<Configure>", lambda e: self.tracker_draw_daily())
        self.tk_stats_sort_col, self.tk_stats_rev = "runs", True
        return page

    def tracker_draw_daily(self):
        """Bars: maps each day; the number on top, a red dot when you died that day."""
        from .tracker import daily_maps
        cv = getattr(self, "tk_daily", None)
        if cv is None:
            return
        cv.delete("all")
        rows = daily_maps(self.tk_sessions.items, self.tk_session)
        w, h = max(cv.winfo_width(), 300), int(cv.cget("height"))
        top, bottom = 16, 18
        most = max((r[1] for r in rows), default=0) or 1
        slot = w / len(rows)
        bw = max(6, min(34, slot * 0.6))
        for i, (d, maps, deaths, secs) in enumerate(rows):
            x = slot * i + slot / 2
            bh = (h - top - bottom) * maps / most
            y1 = h - bottom
            if maps:
                cv.create_rectangle(x - bw / 2, y1 - bh, x + bw / 2, y1, fill=C["accent"], outline="")
                cv.create_text(x, y1 - bh - 7, text=str(maps), fill=C["text"], font=("Segoe UI", 8, "bold"))
                if deaths:
                    cv.create_oval(x + bw / 2 - 3, y1 - bh - 3, x + bw / 2 + 5, y1 - bh + 5, fill=C["red"], outline="")
            else:
                cv.create_line(x - bw / 2, y1 - 1, x + bw / 2, y1 - 1, fill=C["line"])
            label = "today" if i == len(rows) - 1 else d.strftime("%a %d")
            cv.create_text(x, h - 7, text=label, fill=C["muted"], font=("Segoe UI", 7))
        if not any(r[1] for r in rows):
            cv.create_text(w / 2, (h - bottom) / 2, text="No maps in the last 14 days.", fill=C["muted"],
                           font=("Segoe UI", 9))

    def _csv_path(self, name):
        from tkinter import filedialog
        return filedialog.asksaveasfilename(defaultextension=".csv", initialfile=name, filetypes=[("CSV", "*.csv")])

    def tracker_export_runs(self):
        """2.2.0: every map run (all sessions) as a spreadsheet file."""
        from .csvexport import write_map_runs
        path = self._csv_path("map_runs.csv")
        if path:
            n = write_map_runs(path, self.tk_sessions.items, self.tk_session)
            self._say(f"Saved {n} map runs to {path}.", 8)

    def tracker_export_sessions(self):
        from .csvexport import write_sessions
        path = self._csv_path("sessions.csv")
        if path:
            n = write_sessions(path, self.tk_sessions.items)
            self._say(f"Saved {n} sessions to {path}.", 8)

    def tracker_stats_sort(self, col):
        self.tk_stats_rev = (not self.tk_stats_rev) if self.tk_stats_sort_col == col else (col != "map")
        self.tk_stats_sort_col = col
        for cid, title in self.tk_stats_titles.items():
            self.tk_stats.heading(cid, text=title + ((" ▼" if self.tk_stats_rev else " ▲") if cid == col else ""))
        self.tracker_fill_stats()

    def tracker_fill_stats(self):
        from .tracker import map_stats
        st = map_stats(self.tk_sessions.items, self.tk_session)
        self.tk_stats_data = st
        tv = self.tk_stats
        keep = tv.selection()
        tv.delete(*tv.get_children())
        key = {"map": lambda kv: kv[0].lower(), "runs": lambda kv: kv[1]["runs"], "best": lambda kv: kv[1]["best"],
               "avg": lambda kv: kv[1]["avg"], "deaths": lambda kv: kv[1]["deaths"],
               "last": lambda kv: kv[1]["last"]}[self.tk_stats_sort_col]
        for name, d in sorted(st.items(), key=key, reverse=self.tk_stats_rev):
            tv.insert("", "end", iid=name, values=(name, d["runs"], fmt_time(d["best"]), fmt_time(d["avg"]), d["deaths"],
                                                   datetime.fromtimestamp(d["last"]).strftime("%b %d")))
        runs = sum(d["runs"] for d in st.values())
        if st:
            most = max(st.items(), key=lambda kv: kv[1]["runs"])
            fast = min(st.items(), key=lambda kv: kv[1]["best"])
            self.tk_stats_sum.config(text=f"{runs:,} map runs · {len(st)} different maps · most run: {most[0]} "
                                          f"({most[1]['runs']}) · fastest: {fast[0]} in {fmt_time(fast[1]['best'])}")
        else:
            self.tk_stats_sum.config(text="No maps yet.")
        self.tracker_draw_daily()
        if keep and tv.exists(keep[0]):
            tv.selection_set(keep[0])
        elif tv.get_children():
            tv.selection_set(tv.get_children()[0])
        self.tracker_board()

    def tracker_board(self):
        bv = self.tk_board
        bv.delete(*bv.get_children())
        sel = self.tk_stats.selection()
        d = getattr(self, "tk_stats_data", {}).get(sel[0]) if sel else None
        if not d:
            self.tk_board_title.config(text="Leaderboard")
            return
        self.tk_board_title.config(text=f"🏆 {sel[0]}: your fastest runs")
        for i, r in enumerate(d["list"][:10]):
            tags = ("live",) if r.get("live") else (("gold",) if i == 0 else ())
            bv.insert("", "end", values=(i + 1, fmt_time(r["time"]),
                                         "now, running" if r.get("live") else
                                         datetime.fromtimestamp(r["when"]).strftime("%b %d %H:%M"),
                                         r["level"] or "-", r["deaths"]), tags=tags)

    # ---------------- nav phase 2: the Overlay page's settings tabs (were Overlay ↳ Overlay Settings' cards)
    def build_ov_settings(self):
        """Helpers (every helper in one table), On the Overlay (what shows on it), Look (Layout, Style, Opacity - was
        Settings › Appearance › Overlay) and Options (how it behaves, the Campaign Helper's options)."""
        P1 = C["panel"]
        self.tk_ov_switches = {}
        self.ovh_areas = {}
        for t in ("Helpers", "On the Overlay", "Layout and Style", "Options"):
            sa = ScrollArea(self.ovh_pages[t], bg=P1)
            sa.pack(fill="both", expand=True, padx=8, pady=8)
            self.ovh_areas[t] = sa
        self.tk_opt_area = self.ovh_areas["Options"]
        self._ov_on_overlay(self.ovh_areas["On the Overlay"].inner)
        self._ov_options(self.ovh_areas["Options"].inner)
        mo, mb = chrome_section(self.ovh_areas["Helpers"].inner, "Helpers",
                                "Helpers read the screen once each time you press your Read Key. "
                                "Each row: on or off, what it does, its options. They never act in the game. "
                                "No screen read runs by itself: GGG's rule is one read per key press. "
                                "Each read shows for a second on the Overlay. Your Read Key is only for this. "
                                "Set it in Settings › Keybinds. A helper marked BETA still has rough edges.")
        mo.pack(fill="x")
        self.look_needed(mb, C["panel2"]).pack(fill="x")      # (no Read Key yet: one line, Set the Read Key)
        self._helpers_howto(mb).pack(fill="x", pady=(0, 8))
        self.build_alerts_panel(mb, sections=self.ovh_areas["Helpers"].inner).pack(fill="x")
        self.build_overlay_look(self.ovh_areas["Layout and Style"].inner)
        self.tracker_campaign_card(self.ovh_areas["Options"].inner)        # 2.96.1: its own card, full width

    def _ov_rows(self, parent, items, prefix="", min_w=330, strong=False, most=3, band=False, start=2, info=False,
                 pad=8):
        """Switches with what each does in one gray line under it, in as many columns as fit (2.98.0: fewer when the
        page is narrow, so nothing is cut off). items: (label, var, command, line[, tip[, extra]]); extra(cell) adds
        what else that switch has, under its line. start: the columns before the page has a width, for a window
        that is measured before it shows. info: a tip shows on an ⓘ beside the name, not on the switch. pad: a
        band's padding and the gap under it, smaller on a short screen.
        -> the grid frame."""
        from .style import Tooltip
        P2 = C["panel2"]
        # band (owner, 8 Dec 2026, from his UI references): each switch is its own row band - a darker strip the
        # full width of its column, the name bold at its left - so the rows read apart at a glance.
        CB = C["odd"] if band else P2
        g = tk.Frame(parent, bg=P2)
        g.pack(fill="x")
        cells = []
        for it in items:
            label, v, fn, line = it[:4]
            cell = tk.Frame(g, bg=CB, padx=pad if band else 0, pady=pad if band else 0)
            tip = it[4] if len(it) > 4 else ""
            head = tk.Frame(cell, bg=CB) if info and tip else cell
            if head is not cell:
                head.pack(anchor="w")
            cb = ttk.Checkbutton(head, text=label, variable=v, command=fn,
                                 style="Row.Strong.Card.TCheckbutton" if band else
                                 "Strong.Card.TCheckbutton" if strong else "Card.TCheckbutton")
            if head is not cell:
                cb.pack(side="left")
            else:
                cb.pack(anchor="w")
            tk.Label(cell, text=line, bg=CB, fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left",
                     wraplength=min_w - 36).pack(anchor="w", padx=(2, 0))
            if head is not cell:
                ti = tk.Label(head, text="ⓘ", bg=CB, fg=C["muted"], font=("Segoe UI", 9), cursor="question_arrow")
                ti.pack(side="left", padx=(4, 0))
                Tooltip(ti, tip)
                cell.info_mark = ti
            elif tip:
                Tooltip(cb, tip)
            if len(it) > 5 and it[5]:
                it[5](cell)
            self.tk_ov_switches[prefix + label] = cb
            cells.append(cell)
        st = {"n": 0}
        g.hidden = set()                                  # cells a search filters out (Overlay › Helpers)

        def place(n, again=False):
            if n == st["n"] and not again:
                return
            st["n"] = n
            for c in range(4):
                g.columnconfigure(c, uniform="", weight=0, minsize=0)
            for cell in cells:
                if cell in g.hidden:
                    cell.grid_remove()
            for i, cell in enumerate(c for c in cells if c not in g.hidden):
                if band:
                    cell.grid(row=i // n, column=i % n, sticky="nsew", padx=(0, 0 if i % n == n - 1 else 8),
                              pady=(0, pad))
                else:
                    cell.grid(row=i // n, column=i % n, sticky="nw", padx=(0, 24), pady=(2, 8))
            for c in range(n):
                g.columnconfigure(c, uniform="ovr", weight=1)

        def fit(_e=None):
            w = g.winfo_width()
            place(max(1, min(most, w // min_w)) if w > 1 else start)
        place(start)
        g.bind("<Configure>", lambda e: fit(), add="+")
        g.replace = lambda: place(st["n"], again=True)
        return g

    def _ov_on_overlay(self, po):
        """On the Overlay: one switch per part - on = it's on the overlay; off = it's gone (2.96.1: no doubles)."""
        cfg = self.tracker_cfg()
        from . import campaign as CP
        from . import focus as F
        self.tk_line_vars = {}
        lines = {"session": "How long this session has run.", "map": "Time in the map you're in.",
                 "maps": "Maps run this session.", "avg": "Your average time per map this session.",
                 "rank": "Your rank for the map you're in - click it to rank the map.",
                 "where": "The name of the map you're in, or your last map."}
        nums = []
        for k, label in LINE_NAMES:
            v = self.tk_timer_var if k == "session" and getattr(self, "tk_timer_var", None) is not None else \
                tk.BooleanVar(value=bool(cfg["lines"].get(k, True)))
            self.tk_line_vars[k] = v
            nums.append((label, v, self.tracker_options_changed, lines.get(k, "")))
        self.tk_ses_own_var = tk.BooleanVar(value=bool(cfg.get("ses_own")))          # 3.4.0 owner
        from .ova8 import SES_OWN, SES_OWN_TIP                                       # (Quick settings has it too)
        nums.append((SES_OWN, self.tk_ses_own_var, self.ses_own_switch, SES_OWN_TIP))
        self.ingame_clock_var = tk.BooleanVar(value=bool(cfg.get("clock", True)))     # 2.39.0 (2.52.0: was in Settings)
        nums.append(("Clock", self.ingame_clock_var, self.on_ingame_clock,
                     "The time of day. Settings › Appearance › Clock sets how it reads.", None,
                     lambda cell: ttk.Button(cell, text="Clock settings",          # 3.4.6 owner, 1 Dec: straight there
                                             command=lambda: self.open_settings_tab("Appearance")).pack(
                         anchor="w", padx=(2, 0), pady=(4, 0))))
        no, nb = chrome_section(po, "Numbers", "The Session timer's numbers on the overlay.")
        no.pack(fill="x", pady=(0, 8))
        self._ov_rows(nb, nums)
        bc = self.bar_cfg()
        # tools: Notes / Calc / Exchange rates are one switch each (the feature and its place on the bar)
        oc = self._ensure_overlay().cfg
        self.tk_notes_var = tk.BooleanVar(value=bool(oc.get("notes_enabled", True)) and bool(bc.get("notes", True)))
        self.tk_calc_var = tk.BooleanVar(value=bool(self.calc_cfg()["on"]) and bool(bc.get("calc", True)))
        self.tk_ovr_var = tk.BooleanVar(value=bool(self.ovr_cfg()["on"]))       # 2.91.0
        self.tk_bar_vars = {"regex": tk.BooleanVar(value=bool(bc.get("regex", True)))}
        self.tk_bar_vars["notes"], self.tk_bar_vars["calc"] = self.tk_notes_var, self.tk_calc_var
        self.tk_bar_vars["vendor"] = tk.BooleanVar(value=bool(bc.get("vendor", True)) and bool(CP.cfg()["vendor"]))
        self.tk_bar_vars["app"] = tk.BooleanVar(value=bool(bc.get("app", True)))        # drawer build: App ▸
        self.tk_bar_vars["stopwatch"] = tk.BooleanVar(value=bool(bc.get("stopwatch", True)))
        ov_ = self.tk_ovr_var
        to, tb = chrome_section(po, "Tools", "Menus on the overlay: click one to open it; App ▸ opens the app.")
        to.pack(fill="x", pady=(0, 8))
        self._ov_rows(tb, (("Notes ▾", self.tk_notes_var, lambda: (self.tracker_bar_switch(), self.tracker_notes_switch()),
                            "Your own notes in a window on the Overlay."),
                           ("Calc ▾", self.tk_calc_var, lambda: (self.tracker_bar_switch(), self.tracker_calc_switch()),
                            "A small calculator. Type 12k for 12,000."),
                           ("Stopwatch ▾", self.tk_bar_vars["stopwatch"], self.tracker_bar_switch,
                            "A stopwatch. Its key starts and stops it."),
                           ("Regex ▾", self.tk_bar_vars["regex"], self.tracker_bar_switch,
                            "Your Regex favorites: click one to copy it."),
                           ("Rates ▾", ov_, lambda: self.ovr_switch(bool(ov_.get())),
                            "The exchange rates you pick, in your order.", None,
                            lambda cell: ttk.Button(cell, text="Pick currencies", command=self.ovr_pick).pack(
                                anchor="w", padx=(2, 0), pady=(4, 0))),
                           ("App ▸", self.tk_bar_vars["app"], self.tracker_bar_switch,
                            "Opens the Drawer.")), prefix="bar:")
        # (the lines above the bar: in Helpers, beside League Plan and Campaign)
        self.tk_fline_var = tk.BooleanVar(value=bool(F.cfg()["line"]))
        self.tk_cline_var = tk.BooleanVar(value=bool(CP.cfg()["line"]))

    def _ov_options(self, po):
        """Options: how the overlay behaves - Lock position, Click-through, Hide from captures, Reset position."""
        cfg = self.tracker_cfg()
        P2 = C["panel2"]
        o, box = chrome_section(po, "Options", "How the Overlay behaves.")
        o.pack(fill="x", pady=(0, 8))
        self.tk_lock = tk.BooleanVar(value=bool(cfg.get("mlocked")))      # 2.59.0: ONE lock for the whole overlay
        self.tk_auto = tk.BooleanVar(value=bool(cfg.get("autostart")))           # 2.14.0
        self.overlay_hide_capture()                                                    # (2.89.1: its one-time reset)
        # 2.120.1 (feedback: the name "Mouse" was confusing): the two names other overlays use - Lock position and
        # Click-through - side by side here and in Quick settings. Each works on its own, as 2.74.3 asked.
        self.tk_ct = tk.BooleanVar(value=self.click_through_on())
        self.tk_hidecap = tk.BooleanVar(value=bool(cfg.get("hide_capture", False)))
        from .ovquick import HIDECAP, hidecap_gray, hidecap_tip
        self.tk_ask_session = tk.BooleanVar(value=self.session_ask_on())
        self._ov_rows(box, (
            ("Lock position", self.tk_lock, lambda: self.overlay_lock(bool(self.tk_lock.get())),
             "The overlay stays where it is - the 🔒 on the overlay too."),
            ("Click-through", self.tk_ct,
             lambda: self.ov_click_through_set(bool(self.tk_ct.get())),
             "Your clicks go through the overlay to the game.",
             "Your clicks go through the overlay to the game - its buttons can't be clicked then (the Pause key "
             "still works). Notes and the calculator always take clicks."),
            (HIDECAP, self.tk_hidecap,
             lambda: self.ov_hidecap_set(bool(self.tk_hidecap.get())),
             "Screenshots, recordings and streams won't show the Overlay.",
             hidecap_tip("On: screenshots, recordings and streams show none of it - the bar, alert cards, Vaal Lens "
                         "and its marks, tags. Off: they show it all. Your Read Key reads see through it either way.")),
            ("Start a session with StashOfExile2", self.tk_auto, self.tracker_options_changed,
             "The Session timer starts by itself when the app starts."),
            ("Ask to start a session", self.tk_ask_session,
             lambda: self.session_ask_set(bool(self.tk_ask_session.get())),
             "Entering a map with no session asks to start one.")), min_w=380)
        hidecap_gray(self.tk_ov_switches.get(HIDECAP))
        from .style import Tooltip
        op = tk.Frame(box, bg=P2)
        op.pack(fill="x", pady=(4, 0))
        rp = ttk.Button(op, text="Reset position", command=self.overlay_reset_position)      # 2.130.0 (feedback)
        rp.pack(side="left")
        tk.Label(op, text="Puts the overlay back in its own place, wherever you dragged it.", bg=P2, fg=C["muted"],
                 font=("Segoe UI", 9), anchor="w").pack(side="left", padx=(12, 0))
        Tooltip(rp, "Put the overlay back in its own place, wherever you dragged it.")
        # (2.96.1: Your character name is gone - deaths are counted for the character the game's log names; the keys
        # are in Settings › Hotkeys. Nav phase 2: no "Overlay appearance…" button - Look is the tab beside this one)

    def tracker_campaign_card(self, parent):
        """2.96.1: Campaign - its options, full width (nav phase 2: on Overlay › Options)."""
        o, camp = chrome_section(parent, "Campaign Helper", "The Campaign Helper's options. It is turned on or off in "
                                                            "Overlay › Helpers.")
        o.pack(fill="x", pady=(0, 8))
        self.tk_camp_card = o
        self.tk_ov_switches = getattr(self, "tk_ov_switches", {})
        self.tk_cvendor_var = self.tk_bar_vars["vendor"]          # 2.92.2: the same switch as Vendor ▾ on the bar
        vv = self.tk_cvendor_var
        cb = ttk.Checkbutton(camp, text="Vendor ▾ - on the overlay the whole campaign", variable=vv,
                             style="Card.TCheckbutton", command=lambda: self.camp_vendor_switch(vv))
        cb.pack(anchor="w")
        tk.Label(camp, text="Vendor searches to copy into the shop's search box, as a menu on the overlay.", bg=C["panel2"],
                 fg=C["muted"], font=("Segoe UI", 9), anchor="w").pack(anchor="w", padx=(2, 0))
        self.tk_ov_switches["Vendor ▾ - on the overlay the whole campaign"] = cb
        self.camp_options(parent, into=camp)
        return o

    def ov_campaign_options_open(self):
        """The Campaign Helper's row on Helpers: its options are on Overlay › Options."""
        self.ovh_open("Options")
        sa, card = getattr(self, "tk_opt_area", None), getattr(self, "tk_camp_card", None)
        if sa is not None and card is not None:
            try:
                self.root.update_idletasks()
                sa.canvas.yview_moveto(card.winfo_y() / max(1, sa.inner.winfo_height()))
            except tk.TclError:
                pass

    def ov_hidecap_set(self, on):
        """2.85.2: the bar in / out of screen captures (2.132.0: Overlay › Options, and it means always)."""
        self.tracker_cfg()["hide_capture"] = bool(on)
        try:
            self.overlay_click_through()
        except Exception:
            buglog.caught()
        for v in (getattr(self, "tk_hidecap", None), getattr(self, "ovq_hidecap", None)):   # Options, Quick settings
            try:
                if v is not None and bool(v.get()) != bool(on):
                    v.set(bool(on))
            except tk.TclError:
                buglog.caught()                                   # a closed Quick settings: its box is gone
        self.tracker_save()
        self.overlay_click_through()

    def ov_click_through_set(self, on):
        """Click-through: clicks go through the overlay's bar to the game (Options and Quick settings)."""
        self.tracker_cfg()["click_through"] = bool(on)
        self.tracker_save()
        self.overlay_click_through()
        for name in ("tk_ct", "ovq_ct"):
            v = getattr(self, name, None)
            if v is not None and bool(v.get()) != bool(on):
                v.set(bool(on))

    def tracker_view(self):
        if self.tk_view.get() == "Map stats":
            self.tracker_fill_stats()
        for name, f in self.tk_pages.items():
            if name == self.tk_view.get():
                f.pack(fill="both", expand=True, padx=8, pady=(0, 8))
            else:
                f.pack_forget()

    def tracker_options_changed(self):
        cfg = self.tracker_cfg()
        for k, v in self.tk_line_vars.items():
            cfg["lines"][k] = bool(v.get())
        cfg["autostart"] = bool(self.tk_auto.get())
        self.overlay_lock(bool(self.tk_lock.get()))           # (saves, and redraws the overlay with its parts)

    # 2.70.1: the overlay's switches
    def tracker_timer_switch(self):
        """Timer over the game: the session's time only - the other numbers, the switches and Notes stay."""
        if getattr(self, "tk_line_vars", None) is None:
            self.tracker_cfg()["lines"]["session"] = bool(self.tk_timer_var.get())
            self.tracker_save()
            return self.merged_build()
        return self.tracker_options_changed()

    def tracker_notes_switch(self):
        on = bool(self.tk_notes_var.get())
        self.overlay.cfg["notes_choice"] = True                # (kept as you set it, not switched back on at start)
        self.overlay.set_notes(on)
        self.merged_build()

    def tracker_calc_switch(self):
        """2.74.0: the calculator over the game on / off (off: its window and Calc ▾ go)."""
        on = bool(self.tk_calc_var.get())
        self.calc_cfg()["on"] = on
        if not on:
            self.calc_ov_close(remember=False)
        self.calc_save()
        self.merged_build()

    def rank_ask_set(self, on):
        """2.76.0: the map rank cards on / off (2.120.0: the switch is on the Map Library)."""
        self.tracker_cfg()["rank_ask"] = bool(on)
        self.tracker_save()

    def tracker_fline_switch(self, var=None):
        from . import focus as F
        F.cfg()["line"] = bool((var or self.tk_fline_var).get())
        F.save()
        self.merged_build()

    def tracker_bar_switch(self):
        """2.73.0: a feature's switch on the overlay's bar shown or not (the feature keeps working)."""
        b = self.bar_cfg()
        for k, v in self.tk_bar_vars.items():
            b[k] = bool(v.get())
        if not b.get("regex"):
            self.rx_ov_close()
        if not b.get("stopwatch", True):
            self.sw_close(remember=False)
        self.tracker_save()
        self.tracker_helpers_sync()
        self.merged_build()

    SPOTS = {"xpbar": {"bottom": "Bottom, on the XP bar", "top": "Top"},
             "panel": {"left": "Left", "right": "Right"},
             "split": {"bottom": "Bottom, by the orbs", "top": "Top"}}

    def ov_spots(self):
        """2.130.0: the places the overlay can sit, for its layout -> {key: name}."""
        return self.SPOTS.get(self.merged_layout(), self.SPOTS["xpbar"])

    def ov_spot(self):
        """Where it sits (its layout's own: the Bar bottom / top, the Panel left / right)."""
        spots = self.ov_spots()
        v = (self.tracker_cfg().get("spot") or {}).get(self.merged_layout())
        return v if v in spots else next(iter(spots))

    def ov_spot_set(self, key):
        """Quick settings › Place: there it goes (a dragged place is forgotten)."""
        if key not in self.ov_spots():
            return
        self.tracker_cfg().setdefault("spot", {})[self.merged_layout()] = key
        self.overlay_reset_position(say=False)

    # 3.4.0 owner (2560 x 1440 screenshot: the box at x 312..700, y 1025..1230): the Panel's own place on the left is
    # just right of the life globe and its stat lines, above the flask bar. The game's UI scales with its height,
    # so both are shares of the game window's height, from its left / top.
    PANEL_LEFT_X = 312 / 1440
    PANEL_LEFT_TOP = 1025 / 1440                 # (before its height is known)
    PANEL_LEFT_BOTTOM = 1230 / 1440

    def ov_game_rect(self):
        """The game window (left, top, width, height) in this app's own pixels, else the main screen. Read in the app
        window's DPI awareness, as the Drawer does: a read in other pixels put the Panel off its place on Windows."""
        from .alerts_page import game_rect
        hw = None
        if sys.platform == "win32":
            try:
                hw = self._hwnd()
            except Exception:
                hw = None
        r = game_rect(dpi_hwnd=hw) if hw else game_rect()
        return r or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())

    def ov_panel_xy(self, w=0, h=0):
        """The Panel's own place (not dragged), on the game window -> (x, y). w, h: the Panel's size, once known.
        Left: by the life globe, its bottom above the flask bar. Right: at the game's right edge."""
        gx, gy, gw, gh = self.ov_game_rect()
        if self.ov_spot() == "right":
            return gx + gw - int(gw * 0.02) - w, gy + int(gh * 0.18)
        x = gx + int(round(gh * self.PANEL_LEFT_X))
        y = gy + int(round(gh * self.PANEL_LEFT_BOTTOM)) - h if h else gy + int(round(gh * self.PANEL_LEFT_TOP))
        return x, max(gy, y)

    def overlay_reset_position(self, say=True):
        """2.130.0 (feedback: a button to move the bar overlay back to its default bottom centered location):
        every place the overlay was dragged to is forgotten - each layout and style goes back to its own spot."""
        cfg = self.tracker_cfg()
        for k in ("mx", "my", "x", "y", "hud_pos", "hud_res", "lt_pos", "lt_res", "sp_pos", "sp_res", "ses_xy", "fr_xy"):
            cfg.pop(k, None)
        self.tracker_save()
        try:
            self.merged_set()
        except Exception:
            self.log_error("putting the overlay back")
        if say:
            self._say("The overlay is back in its place.", 5)

    def overlay_lock(self, on):
        """2.59.0: one lock for everything over the game (the timer, the switches, Notes) - the 🔒 on the overlay and
        Lock it in Options are the same switch."""
        cfg = self.tracker_cfg()
        cfg["mlocked"] = cfg["locked"] = bool(on)
        from .overlaywin import set_all_unlocked            # 3.4.1 owner: every overlay window follows the one lock
        set_all_unlocked(not on)
        self.overlay.cfg["notes_locked"] = bool(on)
        if getattr(self, "tk_lock", None) is not None and bool(self.tk_lock.get()) != bool(on):
            self.tk_lock.set(bool(on))
        v = getattr(self, "ovq_lock", None)
        if v is not None and bool(v.get()) != bool(on):
            v.set(bool(on))
        self.tracker_save()
        self.overlay.save_settings()
        self.merged_build()
        if self.overlay.notes is not None:                  # a dropped-down note (Strip, Minimal)
            self.overlay.restyle()
        self.calc_ov_restyle()                               # 2.74.0: the calculator follows the one lock
        self.music_restyle()                                 # 2.134.0: and Music Controls
        self.temple_pad_restyle()                            # 2.136.0: and Vaal Lens
        if getattr(self, "ovr_win", None) is not None:      # 2.96.1 (feedback: it stayed locked): the rates window too
            self.ovr_build()
        if getattr(self, "rx_ov_win", None) is not None:    # 2.127.0: and Regex favorites
            self.rx_ov_show()

    def _tk_keys_text(self):
        from .overlay import key_label
        cfg = self.tracker_cfg()
        if getattr(self, "tk_key_msg", None) is not None:
            self.tk_key_msg.config(text=f"Show or hide the overlay: {key_label(cfg.get('key_overlay')) or 'none'}     "
                                        f"Pause or resume the timer: {key_label(cfg.get('key_pause')) or 'none'}, "
                                        f"or ⏸ / ▶ on the overlay")

    def tracker_keys_hint(self):
        """The keys next to Start (2.10.0), so you know they exist."""
        from .overlay import key_label
        cfg = self.tracker_cfg()
        parts = [f"{what} {key_label(cfg[k])}" for k, what in (("key_pause", "Pause or resume"),) if cfg.get(k)]
        if getattr(self, "tk_keys_lbl", None) is not None:
            self.tk_keys_lbl.config(text=("In game: " + "  ·  ".join(parts)) if parts else "")

    # ---------------- the game log
    def tracker_pick_log(self):
        p = filedialog.askopenfilename(parent=self.root, title="Find Path of Exile 2's Client.txt in its logs folder",
                                       filetypes=[("Client.txt", "Client.txt"), ("Text", "*.txt"), ("All files", "*.*")])
        if p:
            self.tracker_set_log(p)

    def tracker_set_log(self, p):
        """2.59.0: Settings › General › Game sets the game's log file ('' = find it by itself)."""
        self.tracker_cfg()["log_path"] = p
        self.tracker_save()
        self.tk_reader = None
        if getattr(self, "tk_log_lbl", None) is not None:
            self.tracker_open_log()
        self.game_log_text()

    def game_log_text(self):
        lbl = getattr(self, "log_path_lbl", None)
        if lbl is None:
            return
        mine = self.tracker_cfg().get("log_path") or ""
        found = find_log(mine or None)
        txt = ("✓ Found by itself" if not mine else "✓ Picked by you") if found else \
            "! Not found - press Change… and pick Client.txt in the game's logs folder."
        try:
            lbl.config(text=txt, fg=C["text"] if found else C["red"])
            tip = getattr(self, "log_path_tip", None)
            if tip is not None:
                tip.text = str(found or "")             # (the full path, one hover away)
        except tk.TclError:
            pass

    def tracker_open_log(self):
        """-> True if the log is being followed."""
        if self.tk_reader is not None and not self.tk_reader.error:
            return True
        path = find_log(self.tracker_cfg().get("log_path"))
        if not path:
            self.tk_log_lbl.config(text="Client.txt wasn't found, so maps aren't counted. The timer still "
                                        "works. It's in the game's logs folder, usually:\n"
                                        "  Steam: C:\\Program Files (x86)\\Steam\\steamapps\\common\\Path of Exile 2\\logs\n"
                                        "  Standalone: C:\\Program Files (x86)\\Grinding Gear Games\\Path of Exile 2\\logs\n"
                                        "The same folders can be in your Steam library on another drive.",
                                   fg=C["good"], justify="left")
            if not self.tk_pick_btn.winfo_ismapped():
                self.tk_pick_btn.pack(side="right", anchor="n", before=self.tk_log_lbl)   # 2.34.0: keeps its room
            return False
        self.tk_pick_btn.pack_forget()
        self.tk_reader = LogReader(path)
        evs = self.tk_reader.start()
        self.tk_last_area = next((e for e in reversed(evs) if e[0] == "area"), None)
        if self.tk_last_area is not None:                # Round 18: started in your hideout - no Campaign Bar there
            self.campaign_where(self.tk_last_area)
        self.tk_others = {e[2]["who"].lower() for e in evs if e[0] == "party"}       # 2.7.0: other players seen
        from . import identity as ID                     # 3.3.0: who you are, for the whole app (identity.py)
        for e in evs:
            if e[0] == "party":
                ID.note("party", e[2], e[1])
        if hasattr(self, "run_bg"):                      # each start, into memory only: who joined your areas
            self.run_bg(lambda: ID.backfill(path), lambda _n: self.camp_refresh()
                        if hasattr(self, "camp_refresh") else None)
        self.tk_last_scene = next((e for e in reversed(evs) if e[0] == "scene" and e[2]["name"] != "Atlas"), None)
        size = os.path.getsize(path) / 1048576 if os.path.exists(path) else 0
        self.tk_log_lbl.config(text=f"Following {path} ({size:,.0f} MB - only new lines are read). "
                                    "Right-click here to use a different Client.txt.", fg=C["muted"])
        return True

    def tracker_char_hint(self):
        if getattr(self, "tk_char_hint", None) is None:          # (2.96.1: the name box is gone)
            return
        cfg = self.tracker_cfg()
        guess = cfg.get("character_guess")
        if (cfg.get("character") or "").strip():
            txt = "Only this character's deaths count - party members' deaths don't."
        elif guess:
            txt = (f"Counting deaths for {guess} (worked out from the log). Not you? Type your character's name. "
                   "Party members' deaths don't count.")
        else:
            txt = ("Deaths count for you only, not party members. Leave it empty and the app works it out, or type "
                   "your character's name.")
        self.tk_char_hint.config(text=txt)

    def tracker_is_me(self, who):
        """Is this death yours? Your character name (Options) if you set it; otherwise anyone who hasn't joined or
        left your area (the game only logs that for other players). The first death counted that way names you."""
        from . import identity as ID
        cfg = self.tracker_cfg()
        mine = (cfg.get("character") or "").strip().lower()
        w = (who or "").strip().lower()
        if mine:
            return w == mine
        if w in getattr(self, "tk_others", set()) or ID.is_other(w):
            return False
        if cfg.get("character_guess", "").lower() != w:
            cfg["character_guess"] = who
            self.tracker_save()
            if hasattr(self, "tk_char_hint"):
                self.tracker_char_hint()
        return True

    def identity_log(self, kind, ts, data):
        """One log event for identity.py. The log named a different one of your characters than the one assumed:
        the time since the character screen went to the wrong run, so both acts are Personal."""
        from . import campaign as CP
        from . import identity as ID
        try:
            what = ID.note(kind, data, ts)
            if what == "switch":
                CP.mark_personal(data.get("was"))
                CP.mark_personal(ID.current())
            if what and hasattr(self, "camp_refresh"):
                self.camp_refresh()
        except Exception:
            buglog.caught()

    def tracker_tick(self):
        try:
            s = self.tk_session
            if s is not None and s.ended is None and self.tk_reader is not None:
                changed = False
                for kind, ts, data in self.tk_reader.poll():
                    self.identity_log(kind, ts, data)         # 3.3.0: first - everything below asks who you are
                    if kind == "party":
                        self.tk_others = getattr(self, "tk_others", set()) | {data["who"].lower()}
                        continue
                    if kind in ("area", "level"):              # 2.73.1: League Focus watches these too
                        self.focus_log(kind, data)
                        self.maprank_log(kind, data)          # 2.76.0: ask for a rank after a map
                    self.campaign_log(kind, ts, data)         # 2.77.0: the Campaign Helper
                    if kind == "death" and not self.tracker_is_me(data["who"]):
                        continue                              # a party member died, not you
                    changed |= s.feed(kind, ts, data)
                    if kind == "afk" and data["on"] and s.running():
                        s.pause(ts)
                        self.tk_afk_paused = True             # 2.7.0: AFK off resumes it (only a pause AFK made)
                        self.tk_pause_btn.config(text="Resume")
                        changed = True
                    elif kind == "afk" and not data["on"] and getattr(self, "tk_afk_paused", False):
                        self.tk_afk_paused = False
                        if s.paused_at is not None and s.ended is None:
                            s.resume(ts)
                            self.tk_pause_btn.config(text="Pause")
                            changed = True
                if changed:
                    self.tracker_fill_maps()
                now = time.time()                             # 2.127.0: a crash keeps all but the last few seconds
                if changed or now - getattr(self, "tk_live_at", 0) >= TR.LIVE_EVERY:
                    self.tk_live_at = now
                    TR.save_live(s, now)
            self.tracker_game_watch()
            self.focus_tick()                                 # 2.73.1: a League Focus poke due?
            self.tracker_draw()
        except Exception:
            self.log_error("session tracker")
        self.root.after(1000, self.tracker_tick)

    # ---------------- 2.69.3: the game closed (or crashed) while a session runs -> ask to end it
    GAME_GONE_SECS = 15          # closed this long before asking (a restart of the game is quicker)
    ASK_SECS = 600               # then the card closes and the session stays paused (owner, 22 Dec 2026)
    RESTORED_GRACE = 60          # a session kept from the last time the app ran: the game gets this long to show up

    def tracker_game_watch(self, now=None, is_open=None):
        """Every 5 s while a session is open: is the game's window still there (overlay.game_open: window titles
        only, True when it can't tell)? The session pauses as soon as the game is gone, and GAME_GONE_SECS later you're
        asked: End session / Resume. Only after the game was seen during this session - starting a session before the
        game is fine - or for a session kept from the last time the app ran (the app or PC crashed).
        Owner, 22 Dec 2026: once asked, only Resume starts the clock again. The game coming back doesn't; when the
        card has closed by then it asks once more, so a paused session isn't forgotten.

        tk_game: seen; gone = when it went; asked = the card is up; held = asked and not resumed yet; again = ask
        when the game is back; paused = the game closing paused it."""
        s = self.tk_session
        now = now or time.time()
        if s is None or s.ended is not None:
            self.tk_game = {"seen": False, "gone": None, "asked": False, "held": False, "again": False,
                            "paused": False, "s": None}
            return None
        g = getattr(self, "tk_game", None)
        if g is None or g.get("s") is not s:
            g = self.tk_game = {"seen": False, "gone": None, "asked": False, "held": False, "again": False,
                                "paused": False, "s": s, "since": now,
                                "restored": not getattr(s, "fresh", False)}
        if is_open is None:
            if now - g.get("checked", 0) < 5:
                return None
            g["checked"] = now
            from . import overlay as OV
            is_open = OV.game_open(self.overlay.cfg.get("poe_title") or OV.POE_TITLE)
        if is_open:
            g.update(seen=True, gone=None)
            if g["held"]:
                if not g["again"]:
                    return "asked"
                g.update(asked=True, again=False)
                self.tracker_game_ask(seen=False)
                return "ask"
            back, g["paused"] = g["paused"], False
            if back and s.paused_at is not None:
                s.resume(now)
                self.tk_pause_btn.config(text="Pause")
                self._say("The game is back - the session goes on.", 8)
            return "open"
        if g["gone"] is None:
            g["gone"] = now
            if g["seen"] and s.paused_at is None:              # the time after the game went doesn't count
                s.pause(now)
                g["paused"] = True
                self.tk_pause_btn.config(text="Resume")
        if g["held"]:
            return "asked"
        wait = self.GAME_GONE_SECS if g["seen"] else (self.RESTORED_GRACE if g["restored"] else None)
        if wait is None or now - (g["gone"] if g["seen"] else max(g["gone"], g["since"])) < wait:
            return "waiting"
        g.update(asked=True, held=True)
        self.tk_afk_paused = False                             # AFK off doesn't start it either
        if s.paused_at is None:
            s.pause(now)
            g["paused"] = True
            self.tk_pause_btn.config(text="Resume")
        self.tracker_game_ask(seen=g["seen"])
        return "ask"

    def tracker_game_ask(self, seen=True):
        """seen: the game was seen during this app run and then went. Not seen: a session kept from the last time
        the app ran and the game never showed up, so nothing closed or crashed. Owner's words, 16 Dec 2026."""
        if seen:
            msg = "Path of Exile 2 closed or crashed. End this session?"
            toast = msg + " The time since it closed isn't counted."
        else:
            msg = toast = "Your last session is still open. End it?"
        self._tracker_game_toast_close()
        self._tk_strip(msg, [("End session", self.tracker_game_end), ("Resume", self.tracker_game_resume)])
        self.tk_game_toast = self.app_toast(toast, "Session",
                                            actions=[("End session", self.tracker_game_end),
                                                     ("Resume", self.tracker_game_resume)], secs=self.ASK_SECS)
        self.tk_game_ask_job = self.root.after(self.ASK_SECS * 1000, self.tracker_game_ask_late)

    def tracker_game_ask_late(self):
        """Nobody answered: the card and the Session page's strip close. The session stays paused, nothing is lost.
        A mouse left on the card doesn't hold it open."""
        self.tk_game_ask_job = None
        buglog.record("debug", "Session card", detail=f"no answer in {self.ASK_SECS // 60} minutes: closed, still paused")
        self._tracker_game_toast_close()
        self._tk_strip_close()
        g = getattr(self, "tk_game", None) or {}
        g.update(asked=False, again=g.get("gone") is not None)

    def _tracker_game_toast_close(self):
        """The question is over, however it was answered."""
        job, self.tk_game_ask_job = getattr(self, "tk_game_ask_job", None), None
        if job:
            self.root.after_cancel(job)
        t = getattr(self, "tk_game_toast", None)
        try:
            if t is not None and t.winfo_exists():
                t.destroy()
        except Exception:
            buglog.caught()
        self.tk_game_toast = None

    def tracker_game_end(self):
        self._tracker_game_toast_close()
        self._tk_strip_close()
        self._tracker_finish_now()

    def tracker_game_resume(self):
        """Resume: the clock goes on from here. Asked again only after the game was seen and closed again."""
        s = self.tk_session
        self._tracker_game_answered()
        if s and s.ended is None and s.paused_at is not None:
            s.resume()
            self.tk_pause_btn.config(text="Pause")
        self.tracker_draw()

    def _tracker_game_answered(self):
        g = getattr(self, "tk_game", None) or {}
        if g.get("asked"):
            self._tk_strip_close()
        self._tracker_game_toast_close()
        g.update(seen=False, restored=False, asked=False, held=False, again=False, paused=False)

    def tracker_restore_live(self, now=None):
        """2.127.0 (feedback): the session that was running when the app last closed, updated or crashed. Under
        TR.KEEP_SECS ago: it's the session again - paused for the time the app wasn't running, going on as soon as the
        game is (or comes back). Older: filed in the history as it was at its last save."""
        s, saved = TR.load_live()
        if s is None or self.tk_session is not None:
            return None
        now = now or time.time()
        if now - saved > TR.KEEP_SECS:
            s.stop(min(saved, s.paused_at or saved))
            s.note = (s.note + " (app closed)").strip()
            self.tk_sessions.add(s)
            TR.clear_live()
            self.tracker_fill_history()
            return "filed"
        if s.paused_at is None:
            s.pause(saved)                                 # the time the app wasn't running doesn't count
        self.tk_session = s
        self.tk_game = {"seen": False, "gone": None, "asked": False, "held": False, "again": False, "paused": True,
                        "s": s, "since": now, "restored": True}                  # the game being there resumes it
        self.tracker_open_log()
        self.tk_start_btn.config(text="Stop", style="TButton")
        self.tk_pause_btn.config(state="normal", text="Resume")
        self.tracker_fill_maps()
        self.tracker_draw()
        self._say("Your session from before the app closed is back. It stays paused until the game is in front.", 10)
        if self.tk_overlay is None:
            self.tracker_overlay_show()
        return "restored"

    # ---------------- start / pause / stop
    def tracker_autostart(self):
        if self.tk_session is None or self.tk_session.ended is not None:
            self.tracker_start()

    def tracker_toggle(self):
        if self.tk_session is None or self.tk_session.ended is not None:
            self.tracker_start()
        else:
            self.tracker_stop()

    def tracker_start(self):
        now = time.time()
        s = Session(now=now)
        s.fresh = True                                 # 2.69.3: started in this run of the app (not kept from the last)
        self.tk_session = s
        TR.save_live(s, now)                           # 2.127.0: kept if the app closes, updates or crashes
        self.tracker_open_log()
        la = getattr(self, "tk_last_area", None)
        if la:                                     # where you are right now (from the end of the log)
            s.feed("area", now, la[2])
            sc = getattr(self, "tk_last_scene", None)
            if sc and sc[1] >= la[1]:
                s.feed("scene", now, sc[2])
        self.tk_start_btn.config(text="Stop", style="TButton")
        self.tk_pause_btn.config(state="normal", text="Pause")
        self._tk_strip_close()
        self.tracker_fill_maps()
        self.tracker_draw()
        self._say("Session started.", 8)
        if self.tk_overlay is None:                    # 2.70.1: what shows is up to its switches (Options)
            self.tracker_overlay_show()

    def tracker_pause_toggle(self):
        s = self.tk_session
        if not s or s.ended is not None:
            return
        self.tk_afk_paused = False                         # your own press: AFK off won't undo it
        if s.paused_at is None:
            s.pause()
            self.tk_pause_btn.config(text="Resume")
            self.tracker_draw()
        else:
            self.tracker_game_resume()                         # the same Resume as on the Session card

    def tracker_stop(self):
        s = self.tk_session
        if not s or s.ended is not None:
            return
        self.tracker_finish()

    def tracker_open_ledger(self):
        """2.54.0: Money Makers › Strat Tracker, where profit is tracked."""
        self.shell.open("money")
        self.mm_page.pick("Strat Tracker", notify=False)
        self.mm_show_page()

    def tracker_after_count(self):
        """Wealth finished a count (wealth_page calls this). 2.54.0: the timer no longer waits for one."""

    def tracker_finish(self):
        self._tracker_finish_now()

    # Owner, 6 Dec: a key that needs the Overlay says so while the Overlay is off, instead of doing nothing.
    # Lead review: only the Overlay's own key; Pause and the Campaign step keys work without it
    OV_KEYS = ("overlay", "stopwatch")

    def ov_off_say(self):
        """True when the Overlay is off: a short card near the mouse says where to switch it on."""
        if self.ov_enabled():
            return False
        from . import features as FEAT
        where = ("Turn it on in Settings › General › Features." if not FEAT.on("overlay")
                 else "Turn it on at the top of the Overlay page.")
        try:
            self.toast.show("Overlay is off", [where], C["accent"], 4)
        except Exception:
            self.log_error("saying the Overlay is off")
        return True

    def ev_tracker(self, what):
        if what in self.OV_KEYS and self.ov_off_say():
            return
        if what == "finish":
            self._tracker_finish_now()
        elif what == "toggle":
            self.tracker_toggle()
        elif what == "pause":
            self.tracker_play_click()                          # 2.74.3: as ⏸ / ▶ (starts it when it isn't running)
        elif what == "overlay":
            self.overlay_hide_toggle()
        elif what in ("camp_prev", "camp_next"):                    # 2.77.0: the campaign's ◀ ▶
            self.camp_step(-1 if what == "camp_prev" else 1)
        elif what == "stopwatch":                                   # one press: start or stop
            self.sw_key()

    def _tracker_finish_now(self):
        s = self.tk_session
        self.tk_finishing = False
        if not s or s.ended is not None:
            return
        self._tracker_game_toast_close()                       # stopped by hand while the question was up
        s.stop()
        self.tk_sessions.add(s)
        TR.clear_live()
        self.tk_start_btn.config(text="Start session", style="Primary.TButton")
        self.tk_pause_btn.config(state="disabled", text="Pause")
        msg = f"Session done: {fmt_time(s.elapsed())}, {s.map_count()} map{'s' if s.map_count() != 1 else ''}."
        self._tk_strip(msg, [("OK", self._tk_strip_close)])
        self._say(msg, 15)
        self.tracker_fill_history()
        self.tracker_draw()
        self.root.after(8000, lambda: (self.tk_session is s and s.ended is not None) and self.tracker_overlay_hide())

    def _tk_strip(self, text, actions):
        for w in self.tk_strip_btns.winfo_children():
            w.destroy()
        self.tk_strip_lbl.config(text=text)
        for i, (label, fn) in enumerate(actions):
            ttk.Button(self.tk_strip_btns, text=label, command=fn, style="Primary.TButton" if i == 0 else "TButton").pack(
                side="left", padx=(8, 0))
        if not self.tk_strip.winfo_ismapped():
            self.tk_strip.pack(fill="x", padx=8, pady=(0, 8), after=self.tk_start_btn.master)

    def _tk_strip_close(self):
        self.tk_strip.pack_forget()

    # ---------------- drawing
    def tracker_numbers(self):
        s, now = self.tk_session, time.time()
        if s is None:
            return {}
        avg = s.avg_map_time(now)
        cur = s.current_map_time(now)
        runs = [(m["time"], m["name"]) for m in s.maps if m["time"] >= 30]
        best = f"{fmt_time(min(runs)[0])}  {min(runs)[1]}" if runs else "-"
        return {"time": fmt_time(s.elapsed(now)) + ("  (paused)" if s.paused_at and not s.ended else ""),
                "where": s.location(), "map": fmt_time(cur) if cur is not None else "-", "maps": str(s.map_count()),
                "avg": fmt_time(avg) if avg is not None else "-", "best": best,
                }

    def tracker_draw(self):
        s = self.tk_session
        n = self.tracker_numbers()
        for k, lab in self.tk_nums.items():
            lab.config(text=n.get(k, "-"))
        if s is None or s.ended is not None:
            self.tk_state.config(text="Not tracking", fg=C["muted"])
        elif s.paused_at is not None:
            self.tk_state.config(text="⏸ Paused", fg=C["good"])
        else:
            self.tk_state.config(text="● Tracking", fg=C["green"])
        self.tracker_overlay_draw(n)

    def tracker_fill_maps(self):
        tv = self.tk_maps
        tv.delete(*tv.get_children())
        s = self.tk_session
        emp = getattr(self, "tk_maps_empty", None)
        if emp is not None:
            if s and s.maps:
                emp.place_forget()
            else:
                emp.place(relx=0.5, rely=0.45, anchor="center")
        if not s:
            return
        now = time.time()
        from .maplib import community, ranks
        mine, com = ranks(), community()
        for i, m in enumerate(s.maps):
            t = s.current_map_time(now) if (s.where and s.where.get("map") == i) else m["time"]
            rank = mine.get(m["name"]) or (f"({com[m['name']]['rank']})" if m["name"] in com else "")
            tv.insert("", "end", values=(i + 1, m["name"], m["level"], fmt_time(t), m["entries"], m["deaths"], rank))

    def tracker_fill_history(self):
        hv = self.tk_hist
        hv.delete(*hv.get_children())
        for i, s in reversed(list(enumerate(self.tk_sessions.items))):
            avg = s.avg_map_time()
            hv.insert("", "end", iid=str(i), values=(
                datetime.fromtimestamp(s.started).strftime("%b %d %H:%M"), fmt_time(s.elapsed()), s.map_count(),
                fmt_time(avg) if avg is not None else "-", s.note))

    def tracker_remove_sessions(self, rows):
        """2.4.0: Delete removes the selected past sessions (Ctrl+Z puts them back)."""
        items = self.tk_sessions.items
        idx = sorted({int(r) for r in rows if str(r).isdigit() and int(r) < len(items)}, reverse=True)
        gone = [(i, items[i]) for i in idx if items[i] is not self.tk_session]
        if not gone:
            return
        for i, _s in gone:
            del items[i]
        self.tk_sessions.save()
        label = f"{len(gone)} session{'s' if len(gone) != 1 else ''}"

        def restore():
            for i, s_ in sorted(gone, key=lambda g: g[0]):
                items.insert(min(i, len(items)), s_)
            self.tk_sessions.save()
            self.tracker_fill_history()
        self.push_undo("tracker", label, restore)
        self._say(f"Removed {label}. Ctrl+Z or Undo puts them back.", 8)
        self.tracker_fill_history()

    def tracker_edit_note(self, e):
        iid = self.tk_hist.identify_row(e.y)
        if not iid:
            return
        from tkinter import simpledialog
        s = self.tk_sessions.items[int(iid)]
        from . import cleanguard                               # 3.3.0 owner: a note takes any words
        with cleanguard.paused():
            txt = simpledialog.askstring("Note", "A note for this session:", initialvalue=s.note, parent=self.root)
        if txt is not None:
            s.note = txt.strip()
            self.tk_sessions.save()
            self.tracker_fill_history()

    # ---------------- the timer over the game

    def tracker_overlay_show(self):
        self.tracker_overlay_build()

    def tracker_overlay_hide(self):
        """The timer leaves the overlay window (the switches and Notes stay)."""
        self.mg_timer = False
        self.tk_overlay = None
        self.merged_build()

    def tracker_overlay_build(self):
        """The timer over the game: part of the one overlay window (merged_page.py; 2.59.0: always one window)."""
        self.mg_timer = True
        return self.merged_build()

    # ---------------- the Mechanic Helper switches (2.59.0: part of the one overlay window)
    HELPERS = ("breach", "ritual", "remnant")

    def tracker_helpers_build(self):
        """The four mechanic switches: part of the one overlay window (2.59.0: always one window)."""
        self.tracker_helpers_destroy()
        return self.merged_build()

    def tracker_helpers_destroy(self):
        w, self.tk_helpers = getattr(self, "tk_helpers", None), None
        self.tk_ov_alerts = {}
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                pass

    @staticmethod
    def _ov_rank(where):
        """2.32.0: the map's rank on the timer (yours, else the community's in brackets)."""
        if not where or where == "-":
            return ""
        import time as _t
        from .maplib import community, ranks
        cache = TrackerPage.__dict__.get("_ov_cache")
        if not cache or _t.time() - cache[0] > 5:              # (the timer redraws every second)
            cache = (_t.time(), ranks(), community())
            TrackerPage._ov_cache = cache
        r = cache[1].get(where)
        if r:
            return f"  [{'AVOID' if r == 'Avoid' else r}]"
        c = cache[2].get(where)
        return f"  ({c['rank']})" if c else ""

    def tracker_overlay_draw(self, n):
        self.tracker_helpers_paint()               # 2.49.0: the Mechanic Helper bar stands on its own
        if getattr(self, "fr_wins", None):
            return self.fr_paint(n)                # Bloodsteel and Ledger draw their own page (ovframed.py)
        if self.tk_overlay is None:
            return
        camp = self.ov_camp_mode()
        if camp != getattr(self, "_ov_camp_built", camp) and getattr(self, "mg_win", None) is not None:
            return self.merged_build()                     # 2.124.0: in / out of the campaign - its parts change
        s = self.tk_session
        live = s is not None and s.ended is None
        show_where = bool(self.ov_lines().get("where", True))       # 2.70.1

        def val(k):                                # 2.108.0 (feedback): no "-" after Map: / Avg: while empty
            v = n.get(k)
            return "" if v in (None, "-") else v
        texts = {"session": n.get("time", "0:00") if live else "not tracking",
                 "map": f"Map: {val('map')}" + (f"   {n.get('where', '')}" if show_where and live and
                                                       n.get("where") not in ("-", None) else "")
                        + self._ov_rank(n.get("where") if live else None),
                 "maps": f"Maps: {n.get('maps', '0')}", "avg": f"Avg: {val('avg')}",   # 2.90.0
                 }
        if getattr(self, "tk_ov_cv", None) is not None:    # 2.47.0: the skins' two columns
            where = n.get("where") if show_where and live and n.get("where") not in ("-", None) else ""
            texts.update(map=f"Map: {val('map')}", where=where.strip())      # 2.76.0: the rank is its own part
        try:                                                  # 2.139.0 Map First: the chip and the map part
            texts.update(self.a8_texts(n, live, camp))
        except Exception:
            buglog.caught()
        texts["rank"] = self.rank_text(n.get("where") if live and getattr(self, "_mr_in", None) else None)
        if camp:                                              # 2.124.0: the zone's time, no map numbers
            from . import campaign as _CP
            zt = _CP.zone_time()
            texts.update(map=f"Zone: {fmt_time(zt) if zt is not None else '-'}", where="", rank="", maps="", avg="")
        texts["focus"] = self.focus_line()[0]                 # 2.73.0: League Focus's line
        texts["calendar"] = self.cal_overlay_text()           # 3.3.0 owner: the Calendar's next event
        try:
            texts["profit"] = self.mp_bar_text()              # 2.132.0: Map profit's part on the bar
        except Exception:
            buglog.caught()
        from . import campaign as CP
        texts["campaign"] = "▸ " + CP.line_text() if CP.shown() else ""          # 2.77.0: the campaign line
        for k, lab in self.tk_ov_lbls.items():
            lab.config(text=texts.get(k, ""))
        self.play_refresh()                                   # 2.74.3: ⏸ / ▶ follows the timer
        if getattr(self, "tk_ov_clock", None) is not None:
            from .shell import clock_text
            try:
                self.tk_ov_clock.config(text=clock_text())          # time, and the date under it
            except tk.TclError:
                pass

    def tracker_helpers_paint(self):
        """A helper started or stopped: the bar goes in / out of screen captures to match (2.118.0: there are no
        switches on the bar to repaint any more)."""
        try:
            self.overlay_capture_sync()                            # 2.88.3: hidden from captures only while watching
        except Exception:
            self.log_error("the overlay's capture setting")

    def tracker_helpers_sync(self):
        """2.49.0: the bar shows while the overlay is on - timer or not, session or not - and only while the game is
        in front (like every overlay). 2.118.0: no switches on it, so only a missing bar is built."""
        want = self.merged_wants()
        if want["bar"] and getattr(self, "mg_win", None) is None:
            self.merged_build()
        self.tracker_helpers_paint()


    def tracker_helpers_settings(self):
        """2.26.0: the ⚙ on the timer's bar - 2.44.0: Overlays › Mechanic Helper, where its options are."""
        try:
            self.app_show(focus=True, why="overlay")
        except Exception:
            buglog.caught()
        self.ovh_open("Mechanic Helper")

    # ---------------- hotkeys (fed by the keyboard watcher, on its own thread)
    def tracker_on_key(self, vk, ctrl, alt, shift):
        if self.fl_on_key(vk, ctrl, alt, shift):                       # 2.45.0: Strat Tracker "a run is done"
            return True
        cfg = SETTINGS.get("tracker") or {}
        for key, action in (("key_pause", "pause"), ("key_overlay", "overlay"), ("key_camp_prev", "camp_prev"),
                            ("key_camp_next", "camp_next"), ("key_stopwatch", "stopwatch")):
            k = parse_key(cfg.get(key) or "")
            if k and k == (vk, ctrl, alt, shift):
                self.ui_q.put(("tracker", action))
                return bool(game_active())          # in game: the key is used up; elsewhere it still does its usual job
        return False

    def tracker_status(self):
        s = getattr(self, "tk_session", None)
        if s is None or s.ended is not None:
            return False
        return "warn" if s.paused_at is not None else True

    # ---------------- every hotkey in one list (Settings)
    def all_hotkeys(self):
        """[(what, key text, where it is set, editable key id or None)]"""
        ov = getattr(self, "overlay", None)
        oc = ov.cfg if ov else {}
        tc = self.tracker_cfg()
        # 2.57.0 (feedback: every key in Settings › Hotkeys, nowhere else): the third field is the group the key
        # belongs to (a heading on the Hotkeys page); every key but Ctrl+Alt+C is set here and only here
        # 3.3.0 owner: short action names, the way games and apps label their keybinds
        rows = [("Show/Hide App", SETTINGS.get("drawer_key", "Ctrl+Shift+Space"), "App",
                 "checks:drawer_key"),                        # drawer build: the Drawer key
                ("Price Check", SETTINGS.get("pc_key", "Ctrl+D"), "Price Checks", "checks:pc_key"),
                ("Close Price Check", SETTINGS.get("pc_close_key", "Esc"),
                 "Price Checks", "checks:pc_close_key"),      # 2.121.1
                ("Add to Bulk Pricing", "Ctrl+Alt+C", "Bulk Pricing", None),
                ("Open poe2db", SETTINGS.get("poe2db_key", ""), "Tools", "checks:poe2db_key"),
                ("Open poe.ninja", SETTINGS.get("ninja_key", ""), "Tools", "checks:ninja_key"),
                ("Pause/Resume Timer", tc.get("key_pause", ""), "Overlay", "tracker:key_pause"),
                ("Show/Hide Overlay", tc.get("key_overlay", ""), "Overlay", "tracker:key_overlay"),
                ("Previous Campaign Step", tc.get("key_camp_prev", ""), "Overlay", "tracker:key_camp_prev"),
                ("Next Campaign Step", tc.get("key_camp_next", ""), "Overlay", "tracker:key_camp_next"),
                ("Start/Stop Stopwatch", tc.get("key_stopwatch", ""), "Overlay", "tracker:key_stopwatch"),
                ("Read Key", self.look_key(), "Overlay", "checks:look_key"),       # GGG policy (Nov 2026)
                ("Mark Run Done", SETTINGS.get("ledger_key") or "Ctrl+Alt+N",
                 "Farming Strategies", "checks:ledger_key"),
                ("Go to Hideout", oc.get("hideout_key", ""), "Chat commands", "overlay:hideout_key")]
        rx = self.rx_keys() if hasattr(self, "rx_keys") else []
        at = max((n + 1 for n, r in enumerate(rows) if r[2] == "Tools"), default=len(rows))   # after the last Tools row
        for i, k in enumerate(rx):                     # 2.132.7: Regex keys - each copies one favorite (Regex › Favorites)
            rows.insert(at + i, (f"Regex: {self.rx_ref_label(k['fav'])}", k.get("key", ""), "Regex",
                                 f"rxkey:{i}"))
        for i, c in enumerate(oc.get("commands", []) or []):
            if c.get("cmd"):
                rows.append((f"Send {c.get('name') or c.get('cmd', '')}", c.get("key", ""), "Chat commands",
                             f"cmd:{i}"))
        return rows

    HOTKEY_TIPS = {"checks:look_key": "Pick a key the game does not use.",
                   "checks:ledger_key": "For strats counted by key.",
                   "checks:pc_close_key": "Works on the Drawer and on the price check overlay."}

    def hotkey_clashes(self):
        seen, out = {}, []
        for what, key, _w, _id in self.all_hotkeys():
            k = parse_key(key) if key and key != "Ctrl+Alt+C" else ((0x43, True, True, False) if key == "Ctrl+Alt+C" else None)
            if not k:
                continue
            if k in seen:
                out.append(f"{key_label(key)} is used by \"{seen[k]}\" and \"{what}\"")
            else:
                seen[k] = what
        return out
