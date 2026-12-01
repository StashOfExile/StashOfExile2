"""3.4.1 test: the price check card drawn like the game's item card, in three layouts.

Card lab only (tools/card_lab.py): the Price check overlay (pcpop.py) does not use this yet.

Layouts:
- "stats": the item's main stats in large type where the name was, then the mods (tier, text, a search box).
- "game": the game's item card - stats as centered lines in the title bar, mods centered.
- "compact": one line of stats, mods in a dense list, each listing a one-line bar that opens to its card.

Drawing contract (why this module exists - the overlay's refills flickered):
- build() makes the widgets once for an item and a layout, off screen, then swaps them in with one pack call.
- update() changes texts and colors in place: no widget is made or destroyed, so a price refresh never blinks.
- Resizing only changes wrap widths, at most once per 40 ms, and only when the width moved by 8 px or more.

Item and listing data are plain dicts (see SAMPLES in tools/card_lab.py), so the overlay can feed them later."""
import tkinter as tk

LAYOUTS = (("stats", "Stats"), ("game", "Game card"), ("compact", "Compact"))
YELLOW, BLUE, RED, GREEN = "#ffff77", "#8888ff", "#ff4040", "#6fc06a"
GOLD, BAR = "#7a6a43", "#2a2315"
EDGE, RULE = "#4a4131", "#5a4d36"     # (box edge, the card's divider line)


class CardView:
    """The card's content inside a scrolling parent frame. P: the overlay palette (bg, text, muted, line, field)."""

    def __init__(self, parent, P, body="Segoe UI", head=None, on_toggle=None):
        self.parent, self.P, self.body, self.head = parent, P, body, head or body
        self.on_toggle = on_toggle
        self.frame = None
        self.key = None              # (item id, layout) the widgets were built for
        self.open = set()            # compact layout: which listings are open
        self._wraps = []             # (label, margin) pairs: wraplength = width - margin
        self._width = 0
        self._wrap_job = None
        self.refs = {}

    # ------------------------------------------------------------------ public
    def show(self, item, listings, layout):
        """Draw this item. Same item and layout as last time: texts change in place."""
        key = (item.get("id"), layout, tuple(sorted(self.open)) if layout == "compact" else ())
        if key != self.key:
            self.build(item, listings, layout)
            self.key = key
        else:
            self.update(item, listings)

    def resized(self, width):
        """The scroll area is this wide now. Wrap widths follow, debounced."""
        if abs(width - self._width) < 8:
            return
        self._width = width
        if self._wrap_job is None:
            self._wrap_job = self.parent.after(40, self._rewrap)

    # ------------------------------------------------------------------ drawing
    def build(self, item, listings, layout):
        P = self.P
        old = self.frame
        self._wraps, self.refs = [], {"mods": [], "rows": []}
        f = tk.Frame(self.parent, bg=P["bg"])         # (built unpacked: nothing shows until it is whole)
        self.frame = f
        getattr(self, "_head_" + layout)(f, item)
        self._mods(f, item, layout)
        self._price(f, item)
        self._listings(f, listings, layout)
        tk.Frame(f, bg=P["bg"], height=10).pack(fill="x")
        f.pack(fill="x")
        if old is not None:
            old.destroy()
        self._width = 0
        self.resized(self.parent.winfo_width() or 420)

    def update(self, item, listings):
        r = self.refs
        if "price" in r:
            r["price"].configure(text=item.get("price") or "")
            r["basis"].configure(text=item.get("basis") or "")
        for (box, lbl), m in zip(r["mods"], item.get("mods") or []):
            self._paint_mod(box, lbl, m)
        if "searched" in r:
            r["searched"].configure(text=self._searched(item))
        for labels, l_ in zip(r["rows"], listings):
            for name, lbl in labels.items():
                v = l_.get(name)
                if v is not None and lbl.cget("text") != str(v):
                    lbl.configure(text=str(v))

    def _rewrap(self):
        self._wrap_job = None
        w = max(200, self._width)
        for lbl, margin in self._wraps:
            try:
                lbl.configure(wraplength=max(120, w - margin))
            except tk.TclError:
                pass

    # ------------------------------------------------------------------ pieces
    def _lab(self, parent, text, fg=None, size=10, bold=False, bg=None, wrap=None, **pk):
        P = self.P
        l_ = tk.Label(parent, text=text, bg=bg or parent["bg"], fg=fg or P["text"],
                      font=(self.body, size, "bold") if bold else (self.body, size),
                      justify=pk.pop("justify", "center"), anchor=pk.pop("anchor", "center"))
        if pk.pop("grid", None) is None:
            l_.pack(**pk)
        if wrap is not None:
            self._wraps.append((l_, wrap))
        return l_

    def _box(self, parent, **pk):
        b = tk.Frame(parent, bg="#0a0907", highlightthickness=1, highlightbackground=GOLD)
        b.pack(fill="x", **pk)
        return b

    def _head_stats(self, f, item):
        box = self._box(f, padx=8, pady=(8, 0))
        self.refs["card"] = box
        bar = tk.Frame(box, bg=BAR)
        bar.pack(fill="x")
        grid = tk.Frame(bar, bg=BAR)
        grid.pack(fill="x", padx=8, pady=(8, 2))
        for i, (v, k) in enumerate(item.get("head") or []):
            grid.columnconfigure(i, weight=1, uniform="h")
            cell = tk.Frame(grid, bg=BAR)
            cell.grid(row=0, column=i, sticky="ew")
            self._lab(cell, v, fg=YELLOW, size=15, bold=True)
            self._lab(cell, k, fg="#c9b88f", size=9)
        sub = "   ".join(f"{k} {v}" for k, v in item.get("sub") or [])
        self._lab(bar, f"{sub}   {item.get('mod_count', '')} Mods".strip(), fg="#c9b88f", size=9, wrap=60,
                  pady=(0, 8))
        tk.Frame(box, bg=GOLD, height=1).pack(fill="x")

    def _head_game(self, f, item):
        box = self._box(f, padx=8, pady=(8, 0))
        self.refs["card"] = box
        bar = tk.Frame(box, bg=BAR)
        bar.pack(fill="x")
        heads = item.get("head") or []
        line1 = "  ·  ".join(f"{k} {v}" for v, k in heads[:2])
        line2 = "  ·  ".join([f"{k} {v}" for v, k in heads[2:]] + [f"{item.get('mod_count', '')} Mods"])
        self._lab(bar, line1, fg=YELLOW, size=12, wrap=40, pady=(8, 0))
        self._lab(bar, line2, fg=YELLOW, size=12, wrap=40, pady=(0, 8))
        tk.Frame(box, bg=GOLD, height=1).pack(fill="x")
        sub = "   ".join(f"{k}: {v}" for k, v in item.get("sub") or [])
        if sub:
            self._lab(box, sub, fg="#a99c88", size=10, wrap=40, pady=(8, 2))
            self._sep(box)

    def _head_compact(self, f, item):
        box = self._box(f, padx=8, pady=(8, 0))
        self.refs["card"] = box
        bar = tk.Frame(box, bg=BAR)
        bar.pack(fill="x")
        bits = [f"{v} {k}" for v, k in item.get("head") or []] + [f"{item.get('mod_count', '')} Mods"]
        self._lab(bar, "  ·  ".join(bits), fg=YELLOW, size=10, wrap=30, pady=4)

    def _sep(self, parent, padx=24, pady=(4, 4)):
        tk.Frame(parent, bg=RULE, height=1).pack(fill="x", padx=padx, pady=pady)

    def _mods(self, f, item, layout):
        box = self.refs["card"]
        rows = tk.Frame(box, bg=box["bg"])
        rows.pack(fill="x", padx=4, pady=(4, 0))
        rows.columnconfigure(1, weight=1)
        centered = layout != "compact"
        for i, m in enumerate(item.get("mods") or []):
            if layout == "stats" and m.get("tier"):
                self._lab(rows, m["tier"], fg="#ffffff", size=8, bg="#1d1a15", grid=True,
                          ).grid(row=i, column=0, sticky="ew", padx=(0, 4), pady=1)
            lbl = self._lab(rows, m.get("text") or "", size=10, grid=True, wrap=86 if layout == "stats" else 60,
                            justify="center" if centered else "left", anchor="center" if centered else "w")
            lbl.grid(row=i, column=1, sticky="ew", pady=1)
            box_ = tk.Label(rows, width=2, font=(self.body, 9, "bold"), cursor="hand2", relief="flat",
                            highlightthickness=1, highlightbackground=EDGE)
            box_.grid(row=i, column=2, padx=(4, 0), pady=1)
            self._paint_mod(box_, lbl, m)
            for w in (box_, lbl):
                w.bind("<Button-1>", lambda _e, i=i: self.on_toggle and self.on_toggle(i))
            self.refs["mods"].append((box_, lbl))
        self._sep(box, pady=(8, 0))
        foot = tk.Frame(box, bg=box["bg"])
        foot.pack(fill="x", padx=8, pady=4)
        self.refs["searched"] = self._lab(foot, self._searched(item), fg="#a99c88", size=9, side="left")
        if item.get("corrupted"):
            self._lab(foot, "Corrupted", fg=RED, size=10, side="right")

    def _paint_mod(self, box, lbl, m):
        on = bool(m.get("on"))
        box.configure(text="✓" if on else "", bg="#2b3a5c" if on else "#14120f", fg="#ffffff")
        lbl.configure(fg=BLUE if on else "#a99c88")

    @staticmethod
    def _searched(item):
        mods = item.get("mods") or []
        return f"{sum(1 for m in mods if m.get('on'))} of {len(mods)} searched"

    def _price(self, f, item):
        P = self.P
        b = tk.Frame(f, bg=P.get("field", P["bg"]), highlightthickness=1, highlightbackground=P["line"])
        b.pack(fill="x", padx=8, pady=(8, 0))
        self.refs["price"] = self._lab(b, item.get("price") or "", fg="#ffffff", size=16, bold=True, side="left",
                                       padx=8, pady=8)
        self.refs["basis"] = self._lab(b, item.get("basis") or "", fg="#a99c88", size=9, side="right", padx=8)

    def _listings(self, f, listings, layout):
        P = self.P
        hd = tk.Frame(f, bg=P["bg"])
        hd.pack(fill="x", padx=8, pady=(12, 4))
        self._lab(hd, "SIMILAR LISTINGS", fg="#c9b88f", size=9, bold=True, side="left")
        self._lab(hd, "cheapest first", fg="#a99c88", size=9, side="right")
        for i, l_ in enumerate(listings):
            refs = {}
            card = self._box(f, padx=8 if layout != "compact" else 6, pady=(0, 8))
            if layout == "compact":
                bar = tk.Frame(card, bg=BAR, cursor="hand2")
                bar.pack(fill="x")
                opened = i in self.open
                arrow = self._lab(bar, "▾" if opened else "▸", fg="#a99c88", size=9, side="left", padx=(8, 2))
                refs["price"] = self._lab(bar, l_["price"], fg="#ffffff", size=10, bold=True, side="left")
                refs["when"] = self._lab(bar, l_["when"], fg="#a99c88", size=9, side="right", padx=(0, 8))
                refs["match_txt"] = self._lab(bar, f"✓ {l_['match']} of {l_['of']}", fg=GREEN, size=9, side="right",
                                              padx=8)
                for w in (bar, arrow, *bar.winfo_children()):
                    w.bind("<Button-1>", lambda _e, i=i: self._flip(i))
                if opened:
                    self._listing_body(card, l_, refs)
            else:
                top = tk.Frame(card, bg=BAR)
                top.pack(fill="x")
                if layout == "stats":
                    refs["stats"] = self._lab(top, l_["stats"], fg=YELLOW, size=9, side="left", padx=8, pady=4,
                                              wrap=110, justify="left", anchor="w")
                    refs["match_txt"] = self._lab(top, f"✓ {l_['match']} of {l_['of']}", fg=GREEN, size=9,
                                                  side="right", padx=8)
                    self._listing_body(card, l_, refs, stats=False)
                    foot = tk.Frame(card, bg=card["bg"])
                    foot.pack(fill="x")
                    tk.Frame(foot, bg="#3b3427", height=1).pack(fill="x")
                    refs["price"] = self._lab(foot, l_["price"], fg="#ffffff", size=11, bold=True, side="left",
                                              padx=8, pady=2)
                    refs["when"] = self._lab(foot, l_["when"], fg="#a99c88", size=9, side="right", padx=8)
                else:
                    refs["price"] = self._lab(top, l_["price"], fg="#ffffff", size=11, bold=True, side="left",
                                              padx=8, pady=2)
                    refs["when"] = self._lab(top, l_["when"], fg="#a99c88", size=9, side="right", padx=(0, 8))
                    refs["match_txt"] = self._lab(top, f"✓ {l_['match']} of {l_['of']}", fg=GREEN, size=9,
                                                  side="right", padx=8)
                    self._listing_body(card, l_, refs)
            self.refs["rows"].append(refs)

    def _listing_body(self, card, l_, refs, stats=True):
        body = tk.Frame(card, bg=card["bg"])
        body.pack(fill="x", padx=8, pady=4)
        if stats:
            refs["stats"] = self._lab(body, l_["stats"], fg="#a99c88", size=9, wrap=60)
            self._sep(body, padx=24, pady=(2, 2))
        for text, hit in l_.get("mods") or []:
            self._lab(body, ("✓ " if hit else "") + text, fg=BLUE if hit else "#a99c88", size=9, wrap=60)
        if l_.get("corrupted"):
            self._lab(body, "Corrupted", fg=RED, size=9)

    def _flip(self, i):
        (self.open.discard if i in self.open else self.open.add)(i)
        if self.on_toggle:
            self.on_toggle(None)          # (the owner redraws: the open set is part of the build key)
