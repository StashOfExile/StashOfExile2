"""3.4.1 test: the price check card in three layouts, in the app's theme.

Card lab only (tools/card_lab.py): the Price check overlay (pcpop.py) does not use this yet.

Layouts:
- "compact": one line of stats where the name was, a dense mod list, each listing a one-line row that opens.
- "stats": the item's main stats in large type where the name was, then the mods.
- "game": the stats as centered lines, the mods centered, like the game's item card.

Drawing contract (why this module exists - the overlay's refills flickered and its resizing lagged):
- build() makes the widgets once for an item and a layout, unpacked, then shows them with one pack call.
- update() changes texts and colors in place: no widget is made or destroyed, so a price refresh never blinks.
- While a resize goes on, the card keeps its width: nothing reflows under the mouse. 120 ms after the last size
  change it takes the new width and rewraps once (settle()).

Colors come from the palette (overlaywin.theme_palette) and the style tokens C / MOD_COL, so every theme works.
Item and listing data are plain dicts (see SAMPLES in tools/card_lab.py), so the overlay can feed them later."""
import tkinter as tk

from .style import C, MOD_COL

LAYOUTS = (("compact", "Compact"), ("stats", "Stats"), ("game", "Game card"))
SETTLE_MS = 120


def _ink(c, bg):
    try:
        from .pcpop import ink
        return ink(c, bg)
    except Exception:
        return c


class CardView:
    """The card's content in a parent frame (the frame inside a scrolling canvas). P: the overlay palette."""

    def __init__(self, parent, P, on_toggle=None, on_settled=None):
        self.parent, self.P = parent, P
        self.body = P.get("font") or "Segoe UI"
        self.head = P.get("hfont") or self.body
        self.on_toggle, self.on_settled = on_toggle, on_settled
        self.frame = None
        self.key = None              # (item id, layout, open rows) the widgets were built for
        self.open = set()            # compact layout: which listings are open
        self._wraps = []             # (label, margin): wraplength = width - margin
        self._width = 0
        self._job = None
        self.refs = {}

    # ------------------------------------------------------------------ public
    def show(self, item, listings, layout):
        """Draw this item. Same item, layout and open rows as last time: texts change in place."""
        key = (item.get("id"), layout, tuple(sorted(self.open)) if layout == "compact" else ())
        if key != self.key:
            self.build(item, listings, layout)
            self.key = key
        else:
            self.update(item, listings)

    def resized(self, width, apply):
        """The scroll area is this wide now. apply(width) sets the card's width; it runs once the resize stops."""
        self._pending = (width, apply)
        if self._job is not None:
            self.parent.after_cancel(self._job)
        self._job = self.parent.after(SETTLE_MS, self.settle)

    def settle(self):
        self._job = None
        width, apply = getattr(self, "_pending", (0, None))
        if apply is None or abs(width - self._width) < 4:
            return
        self._width = width
        apply(width)
        for lbl, margin in self._wraps:
            try:
                lbl.configure(wraplength=max(120, width - margin))
            except tk.TclError:
                pass
        if self.on_settled:
            self.on_settled()

    # ------------------------------------------------------------------ colors
    def col(self, c):
        return _ink(c, self.P["bg"])

    def mod_col(self, kind="explicit"):
        return self.col(MOD_COL.get(kind, MOD_COL["explicit"]))

    # ------------------------------------------------------------------ drawing
    def build(self, item, listings, layout):
        P = self.P
        old = self.frame
        self._wraps, self.refs = [], {"mods": [], "rows": []}
        f = tk.Frame(self.parent, bg=P["bg"])
        self.frame = f
        getattr(self, "_head_" + layout)(f, item)
        self._mods(f, item, layout)
        self._price(f, item)
        self._listings(f, listings, layout)
        tk.Frame(f, bg=P["bg"], height=8).pack(fill="x")
        if self._width:                                # (the width it settled at: wrap before showing)
            for lbl, margin in self._wraps:
                lbl.configure(wraplength=max(120, self._width - margin))
        f.pack(fill="x")
        if old is not None:
            old.destroy()

    def update(self, item, listings):
        r = self.refs
        r["price"].configure(text=item.get("price") or "")
        r["basis"].configure(text=item.get("basis") or "")
        for (box, lbl), m in zip(r["mods"], item.get("mods") or []):
            self._paint_mod(box, lbl, m)
        r["searched"].configure(text=self._searched(item))
        for labels, l_ in zip(r["rows"], listings):
            for name, lbl in labels.items():
                v = l_.get(name)
                if v is not None and lbl.cget("text") != str(v):
                    lbl.configure(text=str(v))

    # ------------------------------------------------------------------ pieces
    def _lab(self, parent, text, fg=None, size=10, bold=False, head=False, wrap=None, place=True, **pk):
        l_ = tk.Label(parent, text=text, bg=parent["bg"], fg=fg or self.P["text"],
                      font=(self.head if head else self.body, size, "bold") if bold else
                      (self.head if head else self.body, size),
                      justify=pk.pop("justify", "left"), anchor=pk.pop("anchor", "w"))
        if place:
            l_.pack(**pk)
        if wrap is not None:
            self._wraps.append((l_, wrap))
        return l_

    def _band(self, f):
        P = self.P
        b = tk.Frame(f, bg=P.get("band", P["bg"]))
        b.pack(fill="x")
        tk.Frame(f, bg=P["line"], height=1).pack(fill="x")
        return b

    def _top_line(self, bar, item, **pk):
        self._lab(bar, item.get("top") or "", fg=self.P["muted"], size=9, **pk)

    def _head_compact(self, f, item):
        P = self.P
        bar = self._band(f)
        row = tk.Frame(bar, bg=bar["bg"])
        row.pack(fill="x", padx=12, pady=(8, 0))
        self._top_line(row, item, side="left")
        self._lab(row, f"{item.get('mod_count', '')} mods", fg=P["muted"], size=9, side="right")
        stats = "  ·  ".join(f"{v} {k}" for v, k in item.get("head") or [])
        self._lab(bar, stats, fg=self.col(C["rare"]), size=11, bold=True, wrap=24, fill="x", padx=12, pady=(2, 8))

    def _head_stats(self, f, item):
        P = self.P
        bar = self._band(f)
        self._top_line(bar, item, fill="x", padx=12, pady=(8, 0))
        grid = tk.Frame(bar, bg=bar["bg"])
        grid.pack(fill="x", padx=8, pady=(4, 0))
        for i, (v, k) in enumerate(item.get("head") or []):
            grid.columnconfigure(i, weight=1, uniform="h")
            cell = tk.Frame(grid, bg=bar["bg"])
            cell.grid(row=0, column=i, sticky="ew")
            self._lab(cell, v, fg=self.col(C["rare"]), size=16, bold=True, anchor="center", fill="x")
            self._lab(cell, k, fg=P["muted"], size=9, anchor="center", fill="x")
        sub = "   ".join(f"{k} {v}" for k, v in item.get("sub") or [])
        self._lab(bar, f"{sub}   {item.get('mod_count', '')} mods".strip(), fg=P["muted"], size=9, anchor="center",
                  justify="center", wrap=24, fill="x", padx=12, pady=(4, 8))

    def _head_game(self, f, item):
        P = self.P
        bar = self._band(f)
        heads = item.get("head") or []
        lines = ["  ·  ".join(f"{k} {v}" for v, k in heads[:2]),
                 "  ·  ".join([f"{k} {v}" for v, k in heads[2:]] + [f"{item.get('mod_count', '')} mods"])]
        for i, t in enumerate(lines):
            self._lab(bar, t, fg=self.col(C["rare"]), size=12, head=True, anchor="center", justify="center",
                      wrap=24, fill="x", padx=12, pady=(8 if i == 0 else 0, 8 if i else 0))
        sub = "   ".join(f"{k}: {v}" for k, v in item.get("sub") or [])
        if sub:
            self._lab(f, sub, fg=P["muted"], size=9, anchor="center", justify="center", wrap=24, fill="x",
                      padx=12, pady=(8, 0))

    def _mods(self, f, item, layout):
        P = self.P
        centered = layout == "game"
        hd = tk.Frame(f, bg=P["bg"])
        hd.pack(fill="x", padx=12, pady=(12, 4))
        self._lab(hd, "MODS SEARCHED", fg=P["head"], size=9, bold=True, head=True, side="left")
        self.refs["searched"] = self._lab(hd, self._searched(item), fg=P["muted"], size=9, side="right")
        rows = tk.Frame(f, bg=P["bg"])
        rows.pack(fill="x", padx=12)
        rows.columnconfigure(1, weight=1)
        for i, m in enumerate(item.get("mods") or []):
            box = tk.Label(rows, bg=P["bg"], font=("Segoe UI Symbol", 10), cursor="hand2")
            box.grid(row=i, column=0, sticky="n", padx=(0, 4))
            lbl = self._lab(rows, m.get("text") or "", size=10, place=False, wrap=96 if layout != "game" else 72,
                            justify="center" if centered else "left", anchor="center" if centered else "w")
            lbl.configure(cursor="hand2")
            lbl.grid(row=i, column=1, sticky="ew")
            if m.get("tier") and layout != "game":
                tk.Label(rows, text=m["tier"], bg=P["bg"], fg=P["muted"], font=(self.body, 8)).grid(
                    row=i, column=2, sticky="ne", padx=(4, 0))
            self._paint_mod(box, lbl, m)
            for w in (box, lbl):
                w.bind("<Button-1>", lambda _e, i=i: self.on_toggle and self.on_toggle(i))
            self.refs["mods"].append((box, lbl))
        if item.get("corrupted"):
            self._lab(f, "⊘ Corrupted", fg=self.col(C["red"]), size=9, bold=True, padx=12, pady=(4, 0), fill="x")

    def _paint_mod(self, box, lbl, m):
        on = bool(m.get("on"))
        box.configure(text="☑" if on else "☐", fg=self.P["accent"] if on else self.P["muted"])
        lbl.configure(fg=self.mod_col() if on else self.P["muted"])

    @staticmethod
    def _searched(item):
        mods = item.get("mods") or []
        return f"{sum(1 for m in mods if m.get('on'))} of {len(mods)} searched"

    def _price(self, f, item):
        P = self.P
        b = tk.Frame(f, bg=P.get("field", P["bg"]), highlightthickness=1, highlightbackground=P["line"])
        b.pack(fill="x", padx=12, pady=(12, 0))
        self.refs["price"] = self._lab(b, item.get("price") or "", fg=P["big"], size=16, bold=True, head=True,
                                       side="left", padx=8, pady=8)
        self.refs["basis"] = self._lab(b, item.get("basis") or "", fg=P["muted"], size=9, side="right", padx=8)

    def _listings(self, f, listings, layout):
        P = self.P
        hd = tk.Frame(f, bg=P["bg"])
        hd.pack(fill="x", padx=12, pady=(16, 4))
        self._lab(hd, "SIMILAR LISTINGS", fg=P["head"], size=9, bold=True, head=True, side="left")
        self._lab(hd, "cheapest first", fg=P["muted"], size=9, side="right")
        for i, l_ in enumerate(listings):
            refs = {}
            tk.Frame(f, bg=P["line"], height=1).pack(fill="x", padx=12)
            row = tk.Frame(f, bg=P["bg"])
            row.pack(fill="x", padx=12)
            opened = layout != "compact" or i in self.open
            top = tk.Frame(row, bg=P["bg"], cursor="hand2" if layout == "compact" else "")
            top.pack(fill="x", pady=4)
            parts = []
            if layout == "compact":
                parts.append(self._lab(top, "▾" if opened else "▸", fg=P["muted"], size=9, side="left",
                                       padx=(0, 4)))
            refs["price"] = self._lab(top, l_["price"], fg=P["big"], size=10, bold=True, side="left")
            refs["when"] = self._lab(top, l_["when"], fg=P["muted"], size=9, side="right")
            self._lab(top, f"✓ {l_['match']} of {l_['of']}", fg=self.col(C["green"]), size=9, side="right",
                      padx=(0, 8))
            if layout == "compact":
                for w in (top, *top.winfo_children()):
                    w.bind("<Button-1>", lambda _e, i=i: self._flip(i))
            if opened:
                body = tk.Frame(row, bg=P["bg"])
                body.pack(fill="x", padx=(16 if layout == "compact" else 0, 0), pady=(0, 4))
                c = layout == "game"
                al = dict(anchor="center" if c else "w", justify="center" if c else "left")
                refs["stats"] = self._lab(body, l_["stats"], fg=P["text"], size=9, wrap=48, fill="x", **al)
                for text, hit in l_.get("mods") or []:
                    self._lab(body, ("✓ " if hit else "") + text, fg=self.mod_col() if hit else P["muted"],
                              size=9, wrap=48, fill="x", **al)
                if l_.get("corrupted"):
                    self._lab(body, "⊘ Corrupted", fg=self.col(C["red"]), size=9, fill="x", **al)
            self.refs["rows"].append(refs)

    def _flip(self, i):
        (self.open.discard if i in self.open else self.open.add)(i)
        if self.on_toggle:
            self.on_toggle(None)          # (the owner redraws: the open rows are part of the build key)
