"""3.3.0 owner: Craft Cost Tracker (BETA, under Craft Helper): the steps of a craft on the left, the stash count before
and after on the right, and what it all cost at today's prices."""
import time
import tkinter as tk
from tkinter import ttk

from . import craftcost as CC
from .config import SETTINGS
from .style import C, M, S_, XS, BODY, SMALL, Tooltip
from .ui.dropdown import dropdown
from .ui.sortable import sortable


def by_value(sorter, col, hidden):
    """Cost cells mix units, 1.5 div and 30 exalted: col sorts by the divine value kept in the hidden column."""
    cell = sorter._cell
    sorter._cell = lambda iid: sorter.tree.set(iid, hidden) if sorter.col == col else cell(iid)
    return sorter


def _num(text):
    try:
        return float(str(text).replace(",", ".").strip())
    except ValueError:
        return None


class CraftCostView:
    def __init__(self, app, parent):
        self.app, self.d = app, CC.load()
        if not CC.current(self.d):
            CC.new_craft(self.d)
        self.name, self.base, self.ilvl, self.base_cost = tk.StringVar(), tk.StringVar(), tk.StringVar(), \
            tk.StringVar()
        self.cur, self.qty, self.res, self.pick = tk.StringVar(), tk.StringVar(value="1"), tk.StringVar(), \
            tk.StringVar()
        self.page = tk.Frame(parent, bg=C["panel"])
        self.page.pack(fill="both", expand=True)
        self._build()
        self.show()

    @property
    def craft(self):
        return CC.current(self.d)

    def _fmt(self, x):
        from .pricefmt import fmt_div
        return fmt_div(x) if x is not None else "—"

    # ---- layout
    def _build(self):
        p = self.page
        top = tk.Frame(p, bg=C["panel"])
        top.pack(fill="x", padx=M, pady=(M, S_))
        self.picker = dropdown(top, self.pick, [], on_pick=lambda _v: self._open_picked(), width=34)
        self.picker.pack(side="left")
        Tooltip(self.picker, "Craft")
        ttk.Button(top, text="New craft", style="Quiet.TButton", command=self.new).pack(side="left", padx=(S_, 0))
        ttk.Button(top, text="Delete craft", style="Quiet.TButton", command=self.delete).pack(side="left",
                                                                                            padx=(S_, 0))
        self.league_lbl = tk.Label(top, text="", bg=C["panel"], fg=C["muted"], font=("Segoe UI", BODY))
        self.league_lbl.pack(side="right")

        body = tk.Frame(p, bg=C["panel"])
        body.pack(fill="both", expand=True, padx=M, pady=(0, M))
        body.columnconfigure(0, weight=3, uniform="cc")
        body.columnconfigure(1, weight=2, uniform="cc")
        body.rowconfigure(0, weight=1)

        left = tk.Frame(body, bg=C["panel2"], highlightthickness=1, highlightbackground=C["line"])
        left.grid(row=0, column=0, sticky="nsew", padx=(0, S_))
        tk.Label(left, text="Log each step of your craft: the currency you used and what it gave.", bg=C["panel2"],
                 fg=C["text"], font=("Segoe UI", BODY), anchor="w").pack(fill="x", padx=S_, pady=(S_, 0))
        start = tk.Frame(left, bg=C["panel2"])
        start.pack(fill="x", padx=S_, pady=S_)
        from . import makeitem as MI
        fields = (("Craft name", self.name, None, 22), ("Base", self.base, sorted(MI.bases()), 24),
                  ("Item level", self.ilvl, None, 6), ("Base cost, divines", self.base_cost, None, 10))
        for col, (label, var, values, w) in enumerate(fields):
            tk.Label(start, text=label, bg=C["panel2"], fg=C["muted"], font=("Segoe UI", SMALL), anchor="w").grid(
                row=0, column=col, sticky="w", padx=(0 if col == 0 else S_, 0))
            e = dropdown(start, var, values, on_pick=lambda _v: self._save_start(), width=w, free=True) if values \
                else ttk.Entry(start, textvariable=var, width=w)
            e.grid(row=1, column=col, sticky="w", padx=(0 if col == 0 else S_, 0))
            e.bind("<FocusOut>", lambda ev: self._save_start())
            e.bind("<Return>", lambda ev: self._save_start())
            if values:
                e.bind("<KeyRelease>", lambda ev, cb=e, allv=values: self._filter_bases(ev, cb, allv))

        wrap = tk.Frame(left, bg=C["panel2"])
        wrap.pack(fill="both", expand=True, padx=S_)
        self.tree = ttk.Treeview(wrap, columns=("used", "result", "cost", "cost_div"), show="headings",
                                 displaycolumns=("used", "result", "cost"), selectmode="browse")
        for c, t, w, a in (("used", "Used", 240, "w"), ("result", "Result", 240, "w"), ("cost", "Cost", 90, "e")):
            self.tree.heading(c, text=t, anchor=a)
            self.tree.column(c, width=w, anchor=a, stretch=c != "cost")
        by_value(sortable(self.tree, {"used": "word", "result": "word", "cost": "number"}), "cost", "cost_div")
        self.tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._sel())
        self.why = tk.Label(left, text="", bg=C["panel2"], fg=C["muted"], font=("Segoe UI", SMALL), anchor="w")
        self.why.pack(fill="x", padx=S_)

        add = tk.Frame(left, bg=C["panel2"])
        add.pack(fill="x", padx=S_, pady=S_)
        add.columnconfigure(2, weight=1)
        for col, label in enumerate(("Currency used", "How many", "What it gave")):
            tk.Label(add, text=label, bg=C["panel2"], fg=C["muted"], font=("Segoe UI", SMALL), anchor="w").grid(
                row=0, column=col, sticky="w", padx=(0 if col == 0 else S_, 0))
        cb = dropdown(add, self.cur, CC.CURRENCY, width=28, free=True)
        cb.grid(row=1, column=0, sticky="w")
        sp = ttk.Spinbox(add, from_=1, to=9999, textvariable=self.qty, width=5)
        sp.grid(row=1, column=1, sticky="w", padx=(S_, 0))
        re_ = ttk.Entry(add, textvariable=self.res)
        re_.grid(row=1, column=2, sticky="ew", padx=(S_, 0))
        ttk.Button(add, text="Add step", style="Primary.TButton", command=self.add_step).grid(row=1, column=3,
                                                                                              padx=(S_, 0))
        foot = tk.Frame(left, bg=C["panel2"])
        foot.pack(fill="x", padx=S_, pady=(0, S_))
        self.total_lbl = tk.Label(foot, text="", bg=C["panel2"], fg=C["text"], font=("Segoe UI", BODY, "bold"),
                                  anchor="w")
        self.total_lbl.pack(side="left", fill="x", expand=True)
        self.del_btn = ttk.Button(foot, text="Remove step", style="Quiet.TButton", command=self.del_step,
                                  state="disabled")
        self.del_btn.pack(side="right")

        right = tk.Frame(body, bg=C["panel2"], highlightthickness=1, highlightbackground=C["line"])
        right.grid(row=0, column=1, sticky="nsew", padx=(S_, 0))
        tk.Label(right, text="STASH SCAN", bg=C["panel2"], fg=C["muted"], font=("Segoe UI", SMALL, "bold"),
                 anchor="w").pack(fill="x", padx=S_, pady=(S_, XS))
        tk.Label(right, text="Count your currency before a craft and after it.", bg=C["panel2"], fg=C["text"],
                 font=("Segoe UI", BODY), anchor="w", wraplength=360, justify="left").pack(fill="x", padx=S_)
        self.fresh = tk.Frame(right, bg=C["panel2"])
        self.fresh.pack(fill="x", padx=S_, pady=(XS, XS))
        self.fresh_lbl = tk.Label(self.fresh, text="", bg=C["panel2"], fg=C["orange"], font=("Segoe UI", SMALL),
                                  anchor="w")
        self.fresh_lbl.pack(side="left")
        self.fresh_btn = ttk.Button(self.fresh, text="Open Wealth", style="Quiet.TButton",
                                    command=lambda: self.app.shell.open("wealth"))
        self.scan = ttk.Treeview(right, columns=("before", "now", "used"), show="tree headings", height=8)
        self.scan.heading("#0", text="Currency", anchor="w")
        for c, t in (("before", "Before"), ("now", "Now"), ("used", "Used")):
            self.scan.heading(c, text=t)
            self.scan.column(c, width=64, anchor="e", stretch=False)
        self.scan.column("#0", width=180)
        sortable(self.scan, {"#0": "word", "before": "number", "now": "number", "used": "number"})
        self.scan.pack(fill="both", expand=True, padx=S_)
        row = tk.Frame(right, bg=C["panel2"])
        row.pack(fill="x", padx=S_, pady=S_)
        ttk.Button(row, text="Count before", style="Quiet.TButton", command=self.take_before).pack(side="left")
        self.use_btn = ttk.Button(row, text="Add as a step", style="Quiet.TButton", command=self.add_scan_step,
                                  state="disabled")
        self.use_btn.pack(side="left", padx=(S_, 0))

    # ---- show
    def show(self):
        c = self.craft
        self.picker.configure(values=[self._label(x) for x in reversed(self.d["crafts"])])
        self.pick.set(self._label(c))
        self.name.set(c.get("name") or "")
        self.base.set(c.get("base") or "")
        self.ilvl.set("" if c.get("ilvl") is None else str(c["ilvl"]))
        self.base_cost.set("" if c.get("base_cost") is None else f"{c['base_cost']:g}")
        t = self.tree
        t.delete(*t.get_children())
        for i, s in enumerate(c.get("steps") or []):
            cost, _parts = CC.step_cost(s)
            used = " · ".join(f"{u['name']} ×{u['qty']}" if u["qty"] != 1 else u["name"] for u in s["used"])
            t.insert("", "end", iid=str(i), values=(used, s.get("result") or "", self._fmt(cost),
                                                    "" if cost is None else f"{float(cost):.9f}"))
        tot, missing = CC.total(c)
        n = len(c.get("steps") or [])
        self.total_lbl.configure(text=f"Total {self._fmt(tot)} · {n} step{'s' if n != 1 else ''}"
                                      + (f" · ✕ {missing} with no price" if missing else ""))
        tot_l, n_l = CC.league_total(self.d, SETTINGS.get("league") or None)
        self.league_lbl.configure(text=f"This league: {self._fmt(tot_l)} on {n_l} craft{'s' if n_l != 1 else ''}")
        self.show_scan()
        self._sel()

    def _label(self, c):
        if not c:
            return ""
        when = time.strftime("%b %d %H:%M", time.localtime(c["ts"]))
        return f"{when} · {c.get('name') or c.get('base') or 'New craft'}"

    def _sel(self):
        sel = self.tree.selection()
        self.del_btn.configure(state="normal" if sel else "disabled")
        if not sel:
            self.why.configure(text="")
            return
        s = self.craft["steps"][int(sel[0])]
        _c, parts = CC.step_cost(s)
        self.why.configure(text="  ·  ".join(f"{q} × {n} at {self._fmt(p)}" for n, q, p in parts))

    # ---- edit
    def _filter_bases(self, ev, cb, allv):
        """r74 owner: type part of a base ("mnemonic") and the list shows only the bases with it."""
        if ev.keysym in ("Return", "Up", "Down", "Escape", "Tab"):
            return
        q = cb.get().strip().lower()
        cb.configure(values=[v for v in allv if q in v.lower()] if q else allv)

    def _save_start(self):
        c = self.craft
        c["name"] = self.name.get().strip()
        c["base"] = self.base.get().strip()
        il = _num(self.ilvl.get())
        c["ilvl"] = int(il) if il else None
        c["base_cost"] = _num(self.base_cost.get())
        CC.save(self.d)
        self.show()

    def _open_picked(self):
        lab = self.pick.get()
        c = next((x for x in self.d["crafts"] if self._label(x) == lab), None)
        if c:
            self.d["open"] = c["id"]
            CC.save(self.d)
            self.show()

    def delete(self):
        from tkinter import messagebox
        c = self.craft
        if not c or not messagebox.askyesno("Delete craft", f"Delete {self._label(c)}?", parent=self.page):
            return
        CC.delete(self.d, c["id"])
        if not CC.current(self.d):
            CC.new_craft(self.d)
        CC.save(self.d)
        self.show()

    def new(self):
        CC.new_craft(self.d)
        CC.save(self.d)
        self.show()

    def add_step(self):
        name, q = self.cur.get().strip(), _num(self.qty.get())
        if not name or not q or q <= 0:
            return
        self.craft["steps"].append(CC.stamp({"used": [{"name": name, "qty": int(q)}], "result": self.res.get().strip()}))
        CC.save(self.d)
        self.res.set("")
        self.show()

    def del_step(self):
        sel = self.tree.selection()
        if sel:
            del self.craft["steps"][int(sel[0])]
            CC.save(self.d)
            self.show()

    # ---- stash count before and after (Wealth's Scan stash)
    def _now(self):
        from .wealth import WEALTH
        return {n: h.get("qty", 0) for n, h in WEALTH.holdings.items()}

    def take_before(self):
        self.craft["before"] = self._now()
        CC.save(self.d)
        self.show_scan()

    def scan_age(self):
        """Seconds since your last stash scan or count in Wealth, or None when there is none."""
        from .wealth import WEALTH
        ts = [h.get("ts") or 0 for h in WEALTH.holdings.values()]
        return (time.time() - max(ts)) if ts and max(ts) else None

    def show_scan(self):
        age = self.scan_age()                            # (owner r73: ask for a fresh scan, not last week's counts)
        if age is None or age > 15 * 60:
            from .dashboard_page import ago
            self.fresh_lbl.configure(text="⚠ No stash scan yet." if age is None
                                     else f"⚠ Last stash scan {ago(time.time() - age)}.")
            self.fresh_btn.pack(side="left", padx=(S_, 0))
        else:
            self.fresh_lbl.configure(text="✓ Stash scanned in the last 15 minutes.")
            self.fresh_btn.pack_forget()
        s = self.scan
        s.delete(*s.get_children())
        before = self.craft.get("before")
        if not before:
            self.use_btn.configure(state="disabled")
            return
        now = self._now()
        used = {u["name"]: u["qty"] for u in CC.used_between(before, now)}
        for n in sorted(before, key=lambda n: (-used.get(n, 0), n)):
            if n in used or before[n]:
                s.insert("", "end", text=n, values=(before[n], now.get(n, 0), used.get(n, "")))
        self.use_btn.configure(state="normal" if used else "disabled")

    def add_scan_step(self):
        used = CC.used_between(self.craft.get("before"), self._now())
        if not used:
            return
        self.craft["steps"].append(CC.stamp({"used": used, "result": self.res.get().strip()}))
        self.craft["before"] = self._now()
        CC.save(self.d)
        self.res.set("")
        self.show()
