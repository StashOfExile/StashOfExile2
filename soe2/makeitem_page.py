"""3.3.0 owner: Make an Item (a page under Price Checks, mockup C): the item as the game shows it on the left, the
mods its base can roll on the right. Each mod shows its tier, item level and chance to roll; the item can be price
checked to see whether it's already for sale."""
import tkinter as tk
from tkinter import ttk

from . import buglog
from . import makeitem as MI
from .config import SETTINGS
from .style import C, M, S_, XS, BODY, SMALL, HEAD, Tooltip

class MakeItemView:
    def __init__(self, app, parent):
        self.app, self.mods, self.rid, self.opts, self.total = app, [], None, [], 0
        cfg = SETTINGS.setdefault("make_item", {})
        self.base = tk.StringVar(value=cfg.get("base") or "Sapphire Ring")
        self.ilvl = tk.StringVar(value=str(cfg.get("ilvl") or 82))
        self.q = tk.StringVar()
        self.page = tk.Frame(parent, bg=C["panel"])
        self.page.pack(fill="both", expand=True)
        self._build()
        self.reload()

    # ---- layout
    def _build(self):
        p = self.page
        bar = tk.Frame(p, bg=C["panel2"], highlightthickness=1, highlightbackground=C["line"])
        bar.pack(fill="x", padx=M, pady=(M, S_))
        self.result = tk.Label(bar, text="", bg=C["panel2"], fg=C["muted"], font=("Segoe UI", BODY), anchor="w")
        self.result.pack(side="left", padx=M, pady=S_)
        self.check_btn = ttk.Button(bar, text="Price check this item", style="Primary.TButton", command=self.price)
        self.check_btn.pack(side="right", padx=S_, pady=S_)
        self.open_btn = ttk.Button(bar, text="Open in Bulk Pricing", style="Quiet.TButton", command=self.open_check)

        body = tk.Frame(p, bg=C["panel"])
        body.pack(fill="both", expand=True, padx=M, pady=(0, M))
        body.columnconfigure(0, weight=1, uniform="mi")
        body.columnconfigure(1, weight=1, uniform="mi")
        body.rowconfigure(0, weight=1)

        self.card = tk.Frame(body, bg=C["bg"], highlightthickness=2, highlightbackground=C["gold_dim"])
        self.card.grid(row=0, column=0, sticky="nsew", padx=(0, S_))

        right = tk.Frame(body, bg=C["panel2"], highlightthickness=1, highlightbackground=C["line"])
        right.grid(row=0, column=1, sticky="nsew", padx=(S_, 0))
        top = tk.Frame(right, bg=C["panel2"])
        top.pack(fill="x", padx=S_, pady=(S_, XS))
        se = ttk.Entry(top, textvariable=self.q)
        se.pack(side="left", fill="x", expand=True)
        Tooltip(se, "Search mods")
        names = sorted(MI.bases())
        cb = ttk.Combobox(top, textvariable=self.base, values=names, width=24)
        cb.pack(side="left", padx=(S_, 0))
        Tooltip(cb, "Base")
        sp = ttk.Spinbox(top, from_=1, to=100, textvariable=self.ilvl, width=5, command=self.reload)
        sp.pack(side="left", padx=(S_, 0))
        Tooltip(sp, "Item level")
        cb.bind("<<ComboboxSelected>>", lambda e: self.reload())
        cb.bind("<Return>", lambda e: self.reload())
        sp.bind("<Return>", lambda e: self.reload())
        self.q.trace_add("write", lambda *_: self.fill())

        wrap = tk.Frame(right, bg=C["panel2"])
        wrap.pack(fill="both", expand=True, padx=S_, pady=(0, XS))
        self.tree = ttk.Treeview(wrap, columns=("tier", "ilvl", "chance"), show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="Mod", anchor="w")
        self.tree.heading("tier", text="Tier")
        self.tree.heading("ilvl", text="Item level")
        self.tree.heading("chance", text="Chance")
        self.tree.column("#0", width=320, stretch=True)
        for c, w in (("tier", 50), ("ilvl", 80), ("chance", 120)):
            self.tree.column(c, width=w, anchor="e", stretch=False)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.tag_configure("head", foreground=C["accent"])
        self.tree.tag_configure("off", foreground=C["muted"])
        self.tree.bind("<Double-1>", lambda e: self.add())
        self.tree.bind("<Return>", lambda e: self.add())
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._sel())
        low = tk.Frame(right, bg=C["panel2"])
        low.pack(fill="x", padx=S_, pady=(0, S_))
        self.add_btn = ttk.Button(low, text="+ Add mod", style="Quiet.TButton", command=self.add, state="disabled")
        self.add_btn.pack(side="left")

    # ---- data
    def reload(self):
        base = self.base.get().strip()
        try:
            ilvl = max(1, min(100, int(self.ilvl.get())))
        except ValueError:
            ilvl = 82
        if base not in MI.bases():
            return
        cfg = SETTINGS.setdefault("make_item", {})
        if cfg.get("base") != base:
            self.mods = []
        cfg.update(base=base, ilvl=ilvl)
        self.opts = MI.options(base, ilvl)
        self.total = MI.total_weight(self.opts)
        keep = {o["key"] for o in self.opts}
        self.mods = [m for m in self.mods if m["key"] in keep]
        self.rid = None
        self.fill()
        self.draw_card()

    def fill(self):
        t = self.tree
        t.delete(*t.get_children())
        words = [w for w in self.q.get().lower().split() if w]
        for side, head in (("Prefix", "PREFIXES"), ("Suffix", "SUFFIXES")):
            rows = [o for o in self.opts if o["side"] == side and all(w in o["text"].lower() for w in words)]
            if not rows:
                continue
            hid = t.insert("", "end", text=head, open=True, tags=("head",))
            for o in sorted(rows, key=lambda o: (o["tpl"].lower(), o["tier"])):
                why = MI.can_add(self.mods, o)
                text = o["text"] + ("  · Desecrated" if o["desecrated"] else "")
                chance = f"✕ {why}" if why else MI.pct(MI.chance(o, self.total))
                t.insert(hid, "end", iid=o["key"], text=text, values=(f"T{o['tier']}", o["ilvl"], chance),
                         tags=("off",) if why else ())
        self._sel()

    def _sel(self):
        o = self._picked()
        self.add_btn.configure(state="normal" if o and not MI.can_add(self.mods, o) else "disabled")

    def _picked(self):
        sel = self.tree.selection()
        return next((o for o in self.opts if sel and o["key"] == sel[0]), None)

    def add(self):
        o = self._picked()
        if not o or MI.can_add(self.mods, o):
            return
        self.mods.append(o)
        self.rid = None
        self.fill()
        self.draw_card()

    def remove(self, key):
        self.mods = [m for m in self.mods if m["key"] != key]
        self.rid = None
        self.fill()
        self.draw_card()

    # ---- the item, as the game shows it
    def draw_card(self):
        cd = self.card
        for w in cd.winfo_children():
            w.destroy()
        dark, edge, rare, magic = C["bg"], C["gold_dim"], C["rare"], C["magic"]
        head = tk.Frame(cd, bg=C["panel2"])
        head.pack(fill="x")
        tk.Label(head, text=f"Rare {self.base.get()}", bg=C["panel2"], fg=rare,
                 font=("Segoe UI", HEAD, "bold")).pack(pady=(S_, 0))
        tk.Label(head, text=f"Item level {SETTINGS.get('make_item', {}).get('ilvl', '')}", bg=C["panel2"], fg=rare,
                 font=("Segoe UI", BODY)).pack(pady=(0, S_))
        tk.Frame(cd, bg=edge, height=1).pack(fill="x")
        rows = tk.Frame(cd, bg=dark)
        rows.pack(fill="both", expand=True, padx=M, pady=M)
        rows.columnconfigure(1, weight=1)
        r = 0
        for side, letter, col in (("Prefix", "P", C["red"]), ("Suffix", "S", C["blue"])):
            for m in [m for m in self.mods if m["side"] == side]:
                tk.Label(rows, text=f"{letter}{m['tier']}", bg=dark, fg=col,
                         font=("Segoe UI", BODY, "bold")).grid(row=r, column=0, sticky="w", padx=(0, S_), pady=2)
                tk.Label(rows, text=m["text"], bg=dark, fg=C["purple"] if m["desecrated"] else magic, anchor="w",
                         font=("Segoe UI", BODY)).grid(row=r, column=1, sticky="w", pady=2)
                c = MI.chance(m, self.total)
                info = tk.Label(rows, text=f"ilvl {m['ilvl']} · {MI.pct(c)}", bg=dark, fg=C["muted"],
                                font=("Segoe UI", SMALL))
                info.grid(row=r, column=2, sticky="e", padx=(S_, S_))
                if c is not None:
                    Tooltip(info, f"{m['weight']:,} of {self.total:,} weight at item level "
                                  f"{SETTINGS['make_item']['ilvl']}")
                x = tk.Label(rows, text="✕", bg=dark, fg=C["muted"], cursor="hand2", font=("Segoe UI", BODY))
                x.grid(row=r, column=3, sticky="e", padx=(XS, 0))
                x.bind("<Button-1>", lambda e, k=m["key"]: self.remove(k))
                x.bind("<Enter>", lambda e, w=x: w.configure(fg=C["red"]))
                x.bind("<Leave>", lambda e, w=x: w.configure(fg=C["muted"]))
                Tooltip(x, "Remove mod")
                r += 1
        foot = tk.Frame(cd, bg=dark, highlightthickness=0)
        foot.pack(fill="x", side="bottom")
        tk.Frame(foot, bg=C["line"], height=1).pack(fill="x")
        n_p = sum(1 for m in self.mods if m["side"] == "Prefix")
        n_s = sum(1 for m in self.mods if m["side"] == "Suffix")
        tk.Label(foot, text=f"Prefixes {n_p} of {MI.MAX_SIDE}    Suffixes {n_s} of {MI.MAX_SIDE}", bg=dark,
                 fg=C["muted"], font=("Segoe UI", SMALL)).pack(side="left", padx=M, pady=S_)
        tk.Label(foot, text="Chance: one roll on a blank base", bg=dark, fg=C["muted"],
                 font=("Segoe UI", SMALL)).pack(side="right", padx=M, pady=S_)
        self.check_btn.configure(state="normal" if self.mods else "disabled")
        self.show_result()

    # ---- price check: is it already for sale?
    def price(self):
        if not self.mods:
            return
        text = MI.item_text(self.base.get(), SETTINGS["make_item"]["ilvl"], self.mods)
        try:
            self.rid = self.app.add_item_text(text)
        except Exception:
            buglog.caught()
            self.rid = None
        self.show_result()

    def show_result(self):
        from .pricefmt import fmt_div
        rec = self.app.records.get(self.rid) if self.rid is not None and hasattr(self.app, "records") else None
        if not rec:
            self.result.configure(text="")
            self.open_btn.pack_forget()
            return
        st = rec.get("state")
        if st == "done":
            if rec.get("est") is not None:
                txt, col = f"✓ {rec.get('total', 0)} listings · Price {fmt_div(rec['est'])}", C["good"]
            else:
                txt, col = "✕ No listings", C["red"]
        elif st == "error":
            txt, col = "✕ " + (rec.get("label") or "Couldn't price it."), C["red"]
        else:
            txt, col = "… Searching", C["muted"]
            self.page.after(600, self.show_result)
        self.result.configure(text=txt, fg=col)
        self.open_btn.pack(side="right", padx=(0, S_), pady=S_)

    def open_check(self):
        rid = self.rid
        self.app.shell.open("checks")
        tree = getattr(self.app, "tree", None)
        if rid is not None and tree is not None and tree.exists(str(rid)):
            tree.selection_set(str(rid))
            tree.see(str(rid))
