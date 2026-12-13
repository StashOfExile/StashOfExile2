"""3.3.0 owner: Craft Cost Tracker (BETA, under Craft Helper): the steps of a craft on the left, the stash count before
and after on the right, and what it all cost at today's prices."""
import time
import tkinter as tk
from tkinter import ttk

from . import craftcost as CC
from . import makeitem as MI
from .config import SETTINGS
from .core import itemfill as IF
from .listkit import fit_columns
from .style import C, M, S_, XS, BODY, SMALL, Tooltip, flowify
from .ui.dropdown import dropdown
from .ui import itempaste
from .ui.itempaste import PasteBox
from .ui.sortable import sortable
from .ui import fieldmark


def _num(text):
    try:
        return float(str(text).replace(",", ".").strip())
    except ValueError:
        return None


class ItemView:
    """r188 owner: the item so far, beside Stash Scan - its base, then the prefixes and suffixes it was copied in with
    and the changes its steps made. A panel like the others: the theme's header strip, then its rows. Rows are kept
    and reused: a new step changes their text in place."""

    def __init__(self, parent):
        from .chrome import PanelHead
        bg = C["panel2"]
        self.frame = tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=C["line"])
        self.head = PanelHead(self.frame, "Item")
        self.head.pack(fill="x")
        body = self.body = tk.Frame(self.frame, bg=bg)
        body.pack(fill="x", padx=S_, pady=(XS, S_))
        self.base = tk.Label(body, text="", bg=bg, fg=C["rare"], font=("Segoe UI", BODY, "bold"), anchor="w")
        self.base.pack(fill="x")
        self.sides = {}
        for side, word, col in (("Prefix", "PREFIXES", C["red"]), ("Suffix", "SUFFIXES", C["blue"])):
            head = tk.Label(body, text="", bg=bg, fg=col, font=("Segoe UI", SMALL, "bold"), anchor="w")
            head.pack(fill="x", pady=(XS, 0))
            rows = tk.Frame(body, bg=bg)
            rows.pack(fill="x")
            self.sides[side] = {"word": word, "head": head, "rows": rows, "labels": []}

    def show(self, base, ilvl, view):
        self.head.configure(text=f"ITEM · Item level {ilvl}" if base and ilvl else "ITEM")
        self.base.configure(text=base or "No base yet.", fg=C["rare"] if base else C["muted"])
        for side, part in self.sides.items():
            texts = view.get(side) or []
            part["head"].configure(text=f"{part['word']} · {len(texts)} of {MI.MAX_SIDE}")
            labels = part["labels"]
            while len(labels) < len(texts):
                labels.append(tk.Label(part["rows"], text="", bg=C["panel2"], fg=C["magic"],
                                       font=("Segoe UI", BODY), anchor="w", justify="left"))
            for i, lab in enumerate(labels):
                if i < len(texts):
                    lab.configure(text=texts[i].replace(" / ", "\n"))
                    if not lab.winfo_manager():
                        lab.pack(fill="x")
                elif lab.winfo_manager():
                    lab.pack_forget()

    def shown(self, side):
        return [str(lab.cget("text")).replace("\n", " / ") for lab in self.sides[side]["labels"]
                if lab.winfo_manager()]


class CraftCostView:
    def __init__(self, app, parent):
        self.app, self.d = app, CC.load()
        self._pool_key, self._pool_opts, self._pool_names = None, [], []
        self.name, self.base, self.ilvl, self.base_cost = tk.StringVar(), tk.StringVar(), tk.StringVar(), \
            tk.StringVar()
        self.cur, self.qty, self.res, self.pick = tk.StringVar(), tk.StringVar(value="1"), tk.StringVar(), \
            tk.StringVar()
        self.page = tk.Frame(parent, bg=C["panel"])
        self.page.pack(fill="both", expand=True)
        itempaste.watch(app)                             # r188: the copy key fills this page only while it's in front
        self._build()
        self.show()

    @property
    def craft(self):
        """The open craft to write to. With none saved, a change such as a copied item or a step starts one."""
        return CC.current(self.d) or CC.new_craft(self.d)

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
        self.del_craft_btn = ttk.Button(top, text="Delete craft", style="Quiet.TButton", command=self.delete)
        self.del_craft_btn.pack(side="left", padx=(S_, 0))
        self.league_lbl = tk.Label(top, text="", bg=C["panel"], fg=C["muted"], font=("Segoe UI", BODY))
        self.league_lbl.pack(side="right")
        flowify(top)                                      # the Drawer: the row wraps, nothing past the edge

        body = self.body = tk.Frame(p, bg=C["panel"])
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
        fields = (("Craft name", self.name, None, 22), ("Base", self.base, sorted(MI.bases()), 24),
                  ("Item level", self.ilvl, None, 6), ("Base cost, divines", self.base_cost, None, 10))
        for col, (label, var, values, w) in enumerate(fields):
            cell = tk.Frame(start, bg=C["panel2"])            # each name over its box; the boxes wrap in the Drawer
            cell.pack(side="left", padx=(0 if col == 0 else S_, 0))
            tk.Label(cell, text=label, bg=C["panel2"], fg=C["muted"], font=("Segoe UI", SMALL), anchor="w").pack(
                anchor="w")
            e = dropdown(cell, var, values, on_pick=lambda _v: self._save_start(), width=w, free=True) if values \
                else fieldmark.nolinks(ttk.Entry(cell, textvariable=var, width=w))
            e.pack(anchor="w")
            e.bind("<FocusOut>", lambda ev: self._save_start())
            e.bind("<Return>", lambda ev: self._save_start())
            if values:
                e.bind("<KeyRelease>", lambda ev, cb=e, allv=values: self._filter_bases(ev, cb, allv))
        flowify(start)

        self.paste = PasteBox(left, self._fill_from).pack(fill="x", padx=S_, pady=(0, S_))   # r188 owner

        wrap = tk.Frame(left, bg=C["panel2"])
        wrap.pack(fill="both", expand=True, padx=S_)
        self.tree = ttk.Treeview(wrap, columns=("used", "result", "cost", "cost_div"), show="headings",
                                 displaycolumns=("used", "result", "cost"), selectmode="browse")
        for c, t, w, a in (("used", "Used", 240, "w"), ("result", "Result", 240, "w"), ("cost", "Cost", 90, "e")):
            self.tree.heading(c, text=t, anchor=a)
            self.tree.column(c, width=w, anchor=a, stretch=c != "cost")
        # Cost cells mix units, 1.5 div and 30 exalted: Cost sorts by the divine value kept in the hidden column
        sortable(self.tree, {"used": "word", "result": "word", "cost": "number"},
                 values={"cost": lambda iid: self.tree.set(iid, "cost_div")})
        fit_columns(self.tree, lambda cid: {"cost": 60}.get(cid, 100))
        self.tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._sel())
        self.why = tk.Label(left, text="", bg=C["panel2"], fg=C["muted"], font=("Segoe UI", SMALL), anchor="w")
        self.why.pack(fill="x", padx=S_)

        self._build_add(left)
        self._build_right(body)
        from .chrome import EmptyState
        self.empty = EmptyState(body, "", "No crafts yet.", button=("New craft", self.new))

    def _build_add(self, left):
        """Under the steps: Currency used and How many, What it gave on a row of its own, then the total and the
        buttons. r189 owner, step 13: What it gave is as wide as the panel, so its list shows whole mod lines."""
        add = tk.Frame(left, bg=C["panel2"])
        add.pack(fill="x", padx=S_, pady=S_)
        add.columnconfigure(2, weight=1)
        for col, label in enumerate(("Currency used", "How many")):
            tk.Label(add, text=label, bg=C["panel2"], fg=C["muted"], font=("Segoe UI", SMALL), anchor="w").grid(
                row=0, column=col, sticky="w", padx=(0 if col == 0 else S_, 0))
        cb = dropdown(add, self.cur, CC.CURRENCY, width=28, free=True)
        cb.grid(row=1, column=0, sticky="w")
        sp = fieldmark.nolinks(ttk.Spinbox(add, from_=1, to=9999, textvariable=self.qty, width=5))
        sp.grid(row=1, column=1, sticky="w", padx=(S_, 0))
        tk.Label(add, text="What it gave", bg=C["panel2"], fg=C["muted"], font=("Segoe UI", SMALL), anchor="w").grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(S_, 0))
        # r188 owner: the mods the base can roll, searchable as you type; any other words still work
        self.res_box = dropdown(add, self.res, [], width=30, free=True)
        self.res_box.grid(row=3, column=0, columnspan=3, sticky="ew")
        self.res_box.bind("<KeyRelease>", self._filter_results, add="+")
        foot = tk.Frame(left, bg=C["panel2"])
        foot.pack(fill="x", padx=S_, pady=(0, S_))
        self.total_lbl = tk.Label(foot, text="", bg=C["panel2"], fg=C["text"], font=("Segoe UI", BODY, "bold"),
                                  anchor="w")
        self.total_lbl.pack(side="left", fill="x", expand=True)
        btns = tk.Frame(foot, bg=C["panel2"])            # the two buttons wrap together, Remove step before Add step
        btns.pack(side="right")
        self.add_btn = ttk.Button(btns, text="Add step", style="Primary.TButton", command=self.add_step)
        self.add_btn.pack(side="right")
        for v in (self.cur, self.qty):                       # i0502 #11: gray until a currency and a count are set
            v.trace_add("write", lambda *_: self.add_greys())
        self.add_greys()
        self.del_btn = ttk.Button(btns, text="Remove step", style="Quiet.TButton", command=self.del_step,
                                  state="disabled")
        self.del_btn.pack(side="right", padx=(0, S_))
        flowify(foot)                                     # the buttons drop under the total when it is narrow

    def _build_right(self, body):
        """Right: the item so far, then Stash Scan."""
        right = tk.Frame(body, bg=C["panel2"], highlightthickness=1, highlightbackground=C["line"])
        right.grid(row=0, column=1, sticky="nsew", padx=(S_, 0))
        self.itemview = ItemView(right)
        self.itemview.frame.pack(fill="x", padx=S_, pady=(S_, S_))
        tk.Label(right, text="SCAN STASH", bg=C["panel2"], fg=C["muted"], font=("Segoe UI", SMALL, "bold"),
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
        self.scan.column("#0", width=180, stretch=False)
        fit_columns(self.scan, lambda cid: {"#0": 90, "before": 64}.get(cid, 52), with_tree=True)
        sortable(self.scan, {"#0": "word", "before": "number", "now": "number", "used": "number"})
        self.scan.pack(fill="both", expand=True, padx=S_)
        row = tk.Frame(right, bg=C["panel2"])
        row.pack(fill="x", padx=S_, pady=S_)
        ttk.Button(row, text="Count my stash", style="Quiet.TButton", command=self.take_before).pack(side="left")
        self.use_btn = ttk.Button(row, text="Add to the craft", style="Quiet.TButton", command=self.add_scan_step,
                                  state="disabled")
        self.use_btn.pack(side="left", padx=(S_, 0))
        flowify(row)

    # ---- show
    def show(self):
        c = CC.current(self.d)
        if c is None:                                    # nothing saved: the empty state covers the craft panels
            self.picker.configure(values=[])
            self.pick.set("")
            self.league_lbl.configure(text="")
            self.del_craft_btn.state(["disabled"])
            self.empty.place(relx=0, rely=0, relwidth=1, relheight=1)
            return
        self.del_craft_btn.state(["!disabled"])
        if self.empty.winfo_manager():
            self.empty.place_forget()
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
        self._show_item(c)
        tot, missing = CC.total(c)
        n = len(c.get("steps") or [])
        if not n and not c.get("base_cost"):             # i0502 item 49: nothing spent yet reads —, not 0.000 div
            tot = None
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

    # ---- r188 owner: the base's mod pool, the item so far, and copying a base in
    def _pool(self, c):
        """The mods this craft's base can roll at its item level, the same list Make an Item uses."""
        key = (c.get("base") or "", c.get("ilvl") or 82)
        if key != self._pool_key:
            self._pool_key = key
            opts = MI.options(key[0], key[1]) if key[0] in MI.bases() else []
            self._pool_opts, self._pool_names = opts, IF.pool_names(opts)
        return self._pool_opts

    def _show_item(self, c):
        opts = self._pool(c)
        self.res_box.configure(values=IF.filter_names(self._pool_names, ""))
        view = IF.item_view(c.get("mods"), c.get("steps"), opts)
        self.itemview.show(c.get("base") or "", c.get("ilvl"), view)

    def _filter_results(self, ev):
        if ev.keysym in ("Return", "Up", "Down", "Escape", "Tab"):
            return
        self.res_box.configure(values=IF.filter_names(self._pool_names, self.res_box.get()))

    def take_copy(self, text):
        """The copy key's one read -> this page, only when it is a base this page knows. -> "Craft Cost Tracker" when
        it took it, else None and the page is unchanged: the copy goes on to Price Checks."""
        if IF.read_copy(text, MI.bases())["error"]:
            return None
        return "Craft Cost Tracker" if self.paste.feed(text) else None

    def _fill_from(self, text):
        """A copied base -> the open craft's base, item level and mods. A craft with steps keeps them: the copy starts
        a new craft; one with none starts over from the copy. -> (took it, the status line)."""
        got = IF.read_copy(text, MI.bases())
        if got["error"]:
            return False, f"✕ {got['error']}."
        if self.craft.get("steps"):
            CC.new_craft(self.d)
        opts = MI.options(got["base"], got["ilvl"] or 82)
        mods, missed = IF.match_mods(got["mods"], opts + MI.crafted_options(opts))
        CC.fill_from_copy(self.craft, got["base"], got["ilvl"], mods,
                          got["name"] if got["name"] != got["base"] else "")
        CC.save(self.d)
        self.show()
        n = len(mods)
        line = f"✓ {got['base']} · {n} mod{'s' if n != 1 else ''}"
        return True, line + (f" · ✕ {len(missed)} not found" if missed else "")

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
        c = CC.current(self.d)
        if not c or not messagebox.askyesno("Delete craft", f"Delete {self._label(c)}?", parent=self.page):
            return
        CC.delete(self.d, c["id"])
        CC.save(self.d)
        self.show()

    def new(self):
        CC.new_craft(self.d)
        CC.save(self.d)
        self.show()

    def add_greys(self):
        b = getattr(self, "add_btn", None)
        if b is not None:
            q = _num(self.qty.get())
            b.state(["!disabled"] if self.cur.get().strip() and q and q > 0 else ["disabled"])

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
