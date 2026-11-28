"""3.3.0 owner: Play Time (a Wealth tab) - each day's played, active and AFK time, where it went, and your Wealth
gain per active hour. Read from Client.txt on this PC (playtime.py); nothing is sent."""
import threading
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import ttk

from . import buglog
from . import playtime as PT
from .style import C, M, S_, XS, BODY, SMALL, Tooltip

RANGES = (("Last 7 days", 7), ("Last 30 days", 30), ("All time", None))
COLS = (("played", "Played", 90), ("active", "Active", 90), ("afk", "AFK", 80), ("map", "Maps", 80),
        ("hideout", "Hideout", 80), ("town", "Town", 70), ("runs", "Map runs", 70), ("deaths", "Deaths", 60),
        ("trades", "Trades", 60), ("worth", "Net worth", 90), ("gain", "Gain", 80), ("perhour", "Per active hour", 110))


class PlayTimeView:
    def __init__(self, app, parent):
        self.app, self.dd, self.busy = app, PT.days(), False
        self.rng, self.q = tk.StringVar(value=RANGES[0][0]), tk.StringVar()
        self.page = tk.Frame(parent, bg=C["panel"])
        self.page.pack(fill="both", expand=True)
        self._build()
        self.show()

    def _build(self):
        p = self.page
        bar = tk.Frame(p, bg=C["panel"])
        bar.pack(fill="x", padx=M, pady=(M, S_))
        se = ttk.Entry(bar, textvariable=self.q, width=18)
        se.pack(side="left")
        Tooltip(se, "Search days, like 2026-11")
        self.q.trace_add("write", lambda *_: self.show())
        cb = ttk.Combobox(bar, textvariable=self.rng, values=[r for r, _d in RANGES], state="readonly", width=14)
        cb.pack(side="left", padx=(S_, 0))
        cb.bind("<<ComboboxSelected>>", lambda e: self.show())
        self.status = tk.Label(bar, text="", bg=C["panel"], fg=C["muted"], font=("Segoe UI", SMALL))
        self.status.pack(side="left", padx=(M, 0))
        self.read_btn = ttk.Button(bar, text="Read Client.txt", style="Quiet.TButton", command=self.refresh)
        self.read_btn.pack(side="right")

        self.tiles = tk.Frame(p, bg=C["panel"])
        self.tiles.pack(fill="x", padx=M)

        self.scan = tk.Frame(p, bg=C["panel"])                  # owner: start-of-day and end-of-day stash scans
        self.scan.pack(fill="x", padx=M, pady=(S_, 0))
        self.scan_lbl = tk.Label(self.scan, text="", bg=C["panel"], fg=C["text"], font=("Segoe UI", BODY))
        self.scan_lbl.pack(side="left")
        self.scan_btn = ttk.Button(self.scan, text="Scan stash", style="Quiet.TButton",
                                   command=lambda: self.app.wealth_show_page("Overview"))

        wrap = tk.Frame(p, bg=C["panel"])
        wrap.pack(fill="both", expand=True, padx=M, pady=(S_, M))
        self.tree = ttk.Treeview(wrap, columns=[c for c, _t, _w in COLS], show="tree headings")
        self.tree.heading("#0", text="Day", anchor="w")
        self.tree.column("#0", width=110, stretch=False)
        for c, t, w in COLS:
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="e", stretch=c == "perhour")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

    # ---- reading Client.txt (a background thread: the first read takes a few seconds)
    def refresh(self):
        import time as _t
        if self.busy or _t.time() - getattr(self, "_read_at", 0) < 60:    # (once a minute at most)
            return
        self._read_at = _t.time()
        from .gamelog import find_log
        cfg = self.app.tracker_cfg() if hasattr(self.app, "tracker_cfg") else {}
        path = find_log(cfg.get("log_path"))
        if not path:
            self.status.configure(text="✕ Client.txt not found.")
            return
        try:
            from . import identity
            mine = list(identity.cfg().get("mine") or {})
        except Exception:
            buglog.caught()
            mine = []
        self.busy = True
        self.status.configure(text="… Reading Client.txt")
        self.read_btn.configure(state="disabled")

        def work():
            try:
                dd = PT.refresh(path, mine)
            except Exception:
                buglog.caught()
                dd = None
            try:
                self.page.after(0, lambda: self._done(dd))
            except (RuntimeError, tk.TclError):
                pass
        threading.Thread(target=work, daemon=True).start()

    def _done(self, dd):
        self.busy = False
        if not self.page.winfo_exists():
            return
        self.read_btn.configure(state="normal")
        if dd is None:
            self.status.configure(text="✕ Couldn't read Client.txt.")
            return
        self.dd = dd
        self.status.configure(text=f"✓ Read at {datetime.now().strftime('%H:%M')}")
        self.show()

    # ---- show
    def _range(self):
        n = dict(RANGES).get(self.rng.get())
        return (datetime.now() - timedelta(days=n - 1)).strftime("%Y-%m-%d") if n else None

    def _tile(self, parent, head, value, sub, tip):
        f = tk.Frame(parent, bg=C["panel2"], highlightthickness=1, highlightbackground=C["line"])
        f.pack(side="left", padx=(0, S_), pady=XS, ipadx=M, ipady=XS)
        tk.Label(f, text=head, bg=C["panel2"], fg=C["muted"], font=("Segoe UI", SMALL, "bold")).pack(anchor="w")
        v = tk.Label(f, text=value, bg=C["panel2"], fg=C["text"], font=("Segoe UI", 16, "bold"))
        v.pack(anchor="w")
        tk.Label(f, text=sub, bg=C["panel2"], fg=C["muted"], font=("Segoe UI", SMALL)).pack(anchor="w")
        Tooltip(v, tip)

    def show(self):
        since = self._range()
        today = datetime.now().strftime("%Y-%m-%d")
        week = (datetime.now() - timedelta(days=6)).strftime("%Y-%m-%d")
        for w in self.tiles.winfo_children():
            w.destroy()
        for head, frm in (("TODAY", today), ("LAST 7 DAYS", week), ("ALL TIME", None)):
            t = PT.totals(self.dd, frm)
            self._tile(self.tiles, head, PT.hours(PT.active(t)), f"active · {PT.hours(t['afk'])} AFK",
                       f"{PT.hours(t['played'])} with the game open, minus {PT.hours(t['afk'])} in AFK mode.")
        worth = PT.wealth_by_day()
        days_ = sorted(worth)
        if len(days_) >= 2:
            first = since if since and since in worth else next((d for d in days_ if not since or d >= since),
                                                                 days_[0])
            g = PT.gain_per_hour(self.dd, worth, first, days_[-1])
            if g:
                gain, secs, per = g
                self._tile(self.tiles, "WEALTH PER ACTIVE HOUR", f"{per:,.1f} div",
                           f"{gain:+,.0f} div in {PT.hours(secs)}",
                           f"Net worth from your stash scans on {first} and {days_[-1]}, over the active time "
                           f"between them.")
        self._scan_line(worth, today)
        t = self.tree
        t.delete(*t.get_children())
        q = self.q.get().strip()
        prev = None                                       # (the last earlier day with a stash scan)
        rows = []
        for day in sorted(set(self.dd) | set(worth)):
            w_ = worth.get(day)
            gain = per = None
            if w_ is not None and prev is not None:
                gain = w_ - worth[prev]
                g = PT.gain_per_hour(self.dd, worth, prev, day)
                per = g[2] if g else None
            if w_ is not None:
                prev = day
            if (since and day < since) or (q and q not in day):
                continue
            rows.append((day, w_, gain, per))
        for day, w_, gain, per in rows:
            v = self.dd.get(day) or PT._day()
            t.insert("", 0, text=day, values=(
                PT.hours(v["played"]), PT.hours(PT.active(v)), PT.hours(v["afk"]), PT.hours(v["map"]),
                PT.hours(v["hideout"]), PT.hours(v["town"]), v["runs"], v["deaths"], v["trades"],
                f"{w_:,.0f} div" if w_ is not None else "—", f"{gain:+,.0f}" if gain is not None else "—",
                f"{per:,.1f} div" if per is not None else "—"))

    def _scan_line(self, worth, today):
        """Start of day and end of day: a stash scan each, so each day's gain is known."""
        from . import features as FEAT
        if not FEAT.on("wealth"):
            self.scan.pack_forget()
            return
        if PT.scanned_today(worth):
            self.scan_lbl.configure(text="✓ Stash scanned today.", fg=C["good"])
            self.scan_btn.configure(text="End-of-day scan")
        else:
            self.scan_lbl.configure(text="⚠ No stash scan today.", fg=C["orange"])
            self.scan_btn.configure(text="Start-of-day scan")
        self.scan_btn.pack(side="left", padx=(S_, 0))
