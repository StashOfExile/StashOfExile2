"""3.4.1 test: the price check card in three layouts, in the app's theme.

The Price check overlay's Compact layout (pcpop.py, through pccard_feed.py) and the card lab (tools/card_lab.py).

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

from .style import MOD_COL, C

LAYOUTS = (("card", "Card"), ("compact", "Compact"), ("stats", "Stats"), ("game", "Game card"))
OPENS = ("compact", "card")      # layouts whose listings open one at a time
# A mod's kind as a word before its text - the words the overlay and the app's card use. Owner 1 Dec: Fractured,
# Desecrated and Crafted mods show by their color alone; a Crafted mod has "C" where its tier would be.
KIND_WORD = {"implicit": "Implicit", "enchant": "Enchant", "rune": "Rune"}
SCREEN_PART = 0.8                # the card's first height: this part of the screen's height


def flag_words(flags, P):
    """[(word, color, bold)] for a set of flags, the game's order: Fractured, Desecrated and Crafted in their mod
    colors, Corrupted in red and bold, the rest in the text color. Both layouts use it."""
    from .pricecheck_page import FLAG_MARKS
    out = []
    for key, _mark, word in FLAG_MARKS:
        if key not in (flags or ()):
            continue
        if key in ("corrupted", "twice_corrupted"):
            out.append((word, _ink(C["red"], P["bg"]), True))
        elif key in MOD_COL:
            out.append((word, _ink(MOD_COL[key], P["bg"]), False))
        else:
            out.append((word, P["text"], False))
    return out


def price_box_colors(P):
    """(background, border) for the price box: the accent, strong enough to find at a glance (owner, 3.4.1)."""
    return tint(P["accent"], P.get("field", P["bg"]), 0.16), P["accent"]


def tint(col, bg, part):
    """col mixed into bg: part of col, the rest bg (both #rrggbb)."""
    try:
        a = [int(col[i:i + 2], 16) for i in (1, 3, 5)]
        b = [int(bg[i:i + 2], 16) for i in (1, 3, 5)]
        return "#" + "".join(f"{round(x * part + y * (1 - part)):02x}" for x, y in zip(a, b))
    except (TypeError, ValueError, IndexError):
        return bg


def first_size(widget, width=430):
    """(w, h) for a card nobody has sized yet: 80% of the screen's height."""
    return width, max(260, int(widget.winfo_screenheight() * SCREEN_PART))
SETTLE_MS = 120
PIC = 64                         # the item picture in the Card layout's window


def _ink(c, bg):
    try:
        from .pcpop import ink
        return ink(c, bg)
    except Exception:
        return c


class CardView:
    """The card's content in a parent frame (the frame inside a scrolling canvas). P: the overlay palette."""

    def __init__(self, parent, P, on_toggle=None, on_settled=None, mods_slot=None):
        self.parent, self.P = parent, P
        self.mods_slot = mods_slot       # (frame) -> draws the mods itself: the overlay's own rows, Min / Max and drag
        self.body = P.get("font") or "Segoe UI"
        self.head = P.get("hfont") or self.body
        self.on_toggle, self.on_settled = on_toggle, on_settled
        self.frame = None
        self.key = None              # (item id, layout, open rows) the widgets were built for
        self.open = {0}              # compact layout: which listings are open
        self._item_id = None
        self._wraps = []             # (label, margin): wraplength = width - margin
        self._flows = []             # (row, boxes, margin): boxed stats that wrap to the width
        self._width = 0
        self._job = None
        self.refs = {}

    # ------------------------------------------------------------------ public
    def show(self, item, listings, layout):
        """Draw this item. Same item, layout and open rows as last time: texts change in place."""
        if item.get("id") != self._item_id:            # (a new item: its cheapest listing starts open)
            self._item_id, self.open = item.get("id"), {0}
        key = (item.get("id"), layout, tuple(sorted(self.open)) if layout in OPENS else ())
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
        self._reflow(width)
        if self.on_settled:
            self.on_settled()

    # ------------------------------------------------------------------ boxed stats
    def _chips(self, parent, texts, fg, size=9, bold=False, margin=24, **pk):
        """Stats as boxes in a row that wraps: each its own outlined box, so a stat reads as one thing."""
        P = self.P
        row = tk.Frame(parent, bg=parent["bg"])
        row.pack(fill="x", **pk)
        boxes = []
        for t in texts:
            boxes.append(tk.Label(row, text=t, bg=parent["bg"], fg=fg, padx=4, pady=0,
                                  font=(self.body, size, "bold") if bold else (self.body, size),
                                  highlightthickness=1, highlightbackground=P["line"]))
        self._flows.append((row, boxes, margin))
        self._flow_one(row, boxes, max(120, (self._width or 400) - margin))
        return row

    @staticmethod
    def _flow_one(row, boxes, width):
        x = r = c = 0
        for b in boxes:
            w = b.winfo_reqwidth() + 4
            if c and x + w > width:
                r, c, x = r + 1, 0, 0
            b.grid(row=r, column=c, sticky="w", padx=(0, 4), pady=(0, 4))
            c, x = c + 1, x + w

    def _reflow(self, width):
        for row, boxes, margin in self._flows:
            try:
                self._flow_one(row, boxes, max(120, width - margin))
            except tk.TclError:
                pass

    # ------------------------------------------------------------------ colors
    def col(self, c):
        return _ink(c, self.P["bg"])

    def mod_col(self, kind="explicit"):
        return self.col(MOD_COL.get(kind, MOD_COL["explicit"]))

    # ------------------------------------------------------------------ drawing
    def build(self, item, listings, layout):
        P = self.P
        old = self.frame
        self._wraps, self._flows, self.refs = [], [], {"mods": [], "rows": []}
        f = tk.Frame(self.parent, bg=P["bg"])
        self.frame = f
        if layout == "card":
            self._card(f, item, listings)
        else:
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
        pic = r.get("pic")
        if pic is not None and item.get("pic") is not None and str(pic.cget("image")) != str(item["pic"]):
            pic.configure(image=item["pic"], width=PIC, height=PIC)    # (the picture arrived after the build)
            pic.image = item["pic"]
        for (box, lbl), m in zip(r["mods"], item.get("mods") or []):
            self._paint_mod(box, lbl, m)
        if r.get("searched") is not None:
            r["searched"].configure(text=r.get("searched_fmt", self._searched)(item))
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
        self._chips(bar, [f"{v} {k}" for v, k in item.get("head") or []], self.col(C["rare"]), size=11, bold=True,
                    padx=12, pady=(4, 4))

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
        if self.mods_slot is not None:
            slot = tk.Frame(f, bg=P["bg"])
            slot.pack(fill="x")
            self.refs["mods_slot"] = slot
            self.mods_slot(slot)
            self._flags(f, item, padx=12, pady=(4, 0), fill="x")
            return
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
            lbl = self._lab(rows, self._mod_text(m), size=10, place=False, wrap=96 if layout != "game" else 72,
                            justify="center" if centered else "left", anchor="center" if centered else "w")
            lbl.configure(cursor="hand2")
            lbl.grid(row=i, column=1, sticky="ew")
            tier = "C" if m.get("kind") == "crafted" else m.get("tier")
            if tier and layout != "game":
                tk.Label(rows, text=tier, bg=P["bg"], fg=P["muted"], font=(self.body, 8)).grid(
                    row=i, column=2, sticky="ne", padx=(4, 0))
            self._paint_mod(box, lbl, m)
            for w in (box, lbl):
                w.bind("<Button-1>", lambda _e, i=i: self.on_toggle and self.on_toggle(i))
            self.refs["mods"].append((box, lbl))
        self._flags(f, item, padx=12, pady=(4, 0), fill="x")

    @staticmethod
    def _mod_text(m):
        word = KIND_WORD.get(m.get("kind") or "")
        return f"{word} · {m.get('text') or ''}" if word else m.get("text") or ""

    def _flags(self, parent, thing, **pk):
        """Corrupted, Mirrored and the like: words, the game's order. Each word in its color (owner, 3.4.1:
        Fractured, Desecrated and Crafted as their mods are; Corrupted red)."""
        flags = set(thing.get("flags") or ())
        if thing.get("corrupted"):
            flags.add("corrupted")
        if not flags:
            return
        pk.pop("anchor", None)
        pk.pop("justify", None)
        row = tk.Frame(parent, bg=parent["bg"])
        row.pack(**pk)
        self.refs.setdefault("flag_words", [])
        for word, col, bold in flag_words(flags, self.P):
            lb = tk.Label(row, text=word, bg=parent["bg"], fg=col, font=(self.body, 9, "bold" if bold else "normal"))
            lb.pack(side="left", padx=(0, 8))
            self.refs["flag_words"].append(lb)

    def _paint_mod(self, box, lbl, m):
        on = bool(m.get("on"))
        box.configure(text="☑" if on else "☐", fg=self.P["accent"] if on else self.P["muted"])
        lbl.configure(fg=self.mod_col(m.get("kind") or "explicit") if on else self.P["muted"])

    @staticmethod
    def _searched(item):
        mods = item.get("mods") or []
        return f"{sum(1 for m in mods if m.get('on'))} of {len(mods)} searched"

    def _price(self, f, item):
        P = self.P
        fill, edge = price_box_colors(P)
        b = tk.Frame(f, bg=fill, highlightthickness=2, highlightbackground=edge, highlightcolor=edge)
        b.pack(fill="x", padx=12, pady=(12, 0))
        self.refs["price_box"] = b
        if item.get("msg"):                              # (searching, waiting, nothing found: a line, not a price)
            self.refs["price"] = self._lab(b, item.get("price") or "", fg=P["text"], size=11, wrap=40, side="left",
                                           padx=8, pady=8)
        else:
            self.refs["price"] = self._lab(b, item.get("price") or "", fg=P["big"], size=16, bold=True, head=True,
                                           side="left", padx=8, pady=8)
        self.refs["basis"] = self._lab(b, item.get("basis") or "", fg=P["muted"], size=9, side="right", padx=8)

    def _listings(self, f, listings, layout, title="SIMILAR LISTINGS", gap=16):
        P = self.P
        if not listings:
            return
        hd = tk.Frame(f, bg=f["bg"])
        hd.pack(fill="x", padx=12, pady=(gap, 4))
        self._lab(hd, title, fg=P["head"], size=9 if title.isupper() else 12, bold=True, head=True, side="left")
        self._lab(hd, "cheapest first", fg=P["muted"], size=9, side="right")
        for i, l_ in enumerate(listings):
            refs = {}
            tk.Frame(f, bg=P["line"], height=1).pack(fill="x", padx=12)
            row = tk.Frame(f, bg=P["bg"])
            row.pack(fill="x", padx=12)
            opened = layout not in OPENS or i in self.open
            top = tk.Frame(row, bg=P["bg"], cursor="hand2" if layout in OPENS else "")
            top.pack(fill="x", pady=4)
            parts = []
            if layout in OPENS:
                parts.append(self._lab(top, "▾" if opened else "▸", fg=P["muted"], size=9, side="left",
                                       padx=(0, 4)))
            refs["price"] = self._lab(top, l_["price"], fg=P["big"], size=11 if layout == "card" else 10, bold=True,
                                      side="left")
            refs["when"] = self._lab(top, l_["when"], fg=P["muted"], size=9, side="right")
            self._lab(top, f"✓ {l_['match']} of {l_['of']}", fg=self.col(C["green"]), size=9, side="right",
                      padx=(0, 8))
            if layout in OPENS:
                for w in (top, *top.winfo_children()):
                    w.bind("<Button-1>", lambda _e, i=i: self._flip(i))
            if opened:
                body = tk.Frame(row, bg=P["bg"])
                body.pack(fill="x", padx=(16 if layout in OPENS else 0, 0), pady=(0, 4))
                c = layout == "game"
                al = dict(anchor="center" if c else "w", justify="center" if c else "left")
                if layout in OPENS:
                    self._chips(body, [t for t in str(l_["stats"]).split(" · ") if t], P["text"], margin=64)
                else:
                    refs["stats"] = self._lab(body, l_["stats"], fg=P["text"], size=9, wrap=48, fill="x", **al)
                for mod in l_.get("mods") or []:
                    text, hit, kind = (tuple(mod) + ("explicit",))[:3]
                    shown = self._mod_text({"text": text, "kind": kind})
                    # (3.4.1 owner: every mod in its kind's color, as the Full layout draws them; ✓ marks yours)
                    lb = self._lab(body, ("✓ " if hit else "") + shown, fg=self.mod_col(kind), size=9, wrap=48,
                                   fill="x", **al)
                    self.refs.setdefault("listing_mods", []).append((lb, kind))
                self._flags(body, l_, fill="x", **al)
            self.refs["rows"].append(refs)

    # ------------------------------------------------------------------ the Card layout (owner, 4 Dec: frame v3)
    def _plate(self, parent, sunken=False, pady=(0, 4)):
        """A square panel inside the card frame: one thin line around it, nothing rounded."""
        P = self.P
        p = tk.Frame(parent, bg=P.get("field", P["bg"]) if sunken else P["bg"], highlightthickness=1,
                     highlightbackground=P["line"], highlightcolor=P["line"], bd=0)
        p.pack(fill="x", pady=pady)
        return p

    def _card(self, f, item, listings):
        """Name plate, the picture beside a small price, the type line, the mods, the listings: each a plate inside
        one frame. The price stays small (owner, 4 Dec: the listings are what a player reads)."""
        P = self.P
        frame = tk.Frame(f, bg=P.get("band", P["bg"]), highlightthickness=1, highlightbackground=P["line"],
                         highlightcolor=P["line"], bd=0)
        frame.pack(fill="x", padx=8, pady=(8, 0))
        box = tk.Frame(frame, bg=frame["bg"])
        box.pack(fill="x", padx=4, pady=4)

        msg = item.get("msg")
        name = self._plate(box)                          # (r138 owner: the name alone - the count was cut off)
        if not msg:                                      # r140 owner: the price in the header, where the eye lands
            self.refs["price"] = self._lab(name, item.get("price") or "", fg=P["big"], size=15, bold=True,
                                           side="right", padx=8, pady=4)
        self._lab(name, item.get("name") or "Item", fg=self.col(item.get("rarity_col") or P["text"]), size=13,
                  head=True, side="left", fill="x", expand=True, padx=8, pady=4, wrap=170 if not msg else 40)

        win = self._plate(box, sunken=True)
        pic = tk.Label(win, bg=win["bg"], bd=0, highlightthickness=1, highlightbackground=P["line"])
        if item.get("pic") is not None:
            pic.configure(image=item["pic"], width=PIC, height=PIC)
            pic.image = item["pic"]
        else:
            pic.configure(width=8, height=4)               # (text units: about a 64 px square until it loads)
        pic.pack(side="left", padx=8, pady=4)
        self.refs["pic"] = pic
        col = tk.Frame(win, bg=win["bg"])
        col.pack(side="left", fill="x", expand=True, pady=4)
        if msg:                                          # (searching, waiting, nothing found: said here)
            self.refs["price"] = self._lab(col, item.get("price") or "", fg=P["text"], size=10, wrap=PIC + 64,
                                           fill="x")
        self.refs["basis"] = self._lab(col, item.get("basis") or "", fg=P["muted"], size=9, fill="x")

        tl = self._plate(box)
        self._lab(tl, item.get("type_line") or "", fg=P["text"], size=10, head=True, side="left", padx=8, pady=4)
        self._lab(tl, item.get("type_meta") or "", fg=P["muted"], size=9, side="right", padx=8)

        mods = self._plate(box, pady=(0, 8) if listings else (0, 0))
        self._mods(mods, item, "card")

        # r137 owner: the listings below your item, each drawn as the trade site draws an item
        if listings:
            lp = self._plate(box, pady=(0, 0))
            self._listing_items(lp, listings)

    def _listing_items(self, f, listings):
        """r141 owner: the listings as a table, one row each - the price, big, with its currency's picture, the item
        level, the quality and when; no name, to save room. A click opens a row: the item as the game draws it, a
        line between each of the game's sections. Only the first row is open to start."""
        P = self.P
        hd = tk.Frame(f, bg=f["bg"])
        hd.pack(fill="x", padx=12, pady=(4, 2))
        self._lab(hd, "Similar Listings", fg=P["head"], size=12, bold=True, head=True, side="left")
        self._lab(hd, "cheapest first", fg=P["muted"], size=9, side="right")
        tbl = tk.Frame(f, bg=f["bg"])
        tbl.pack(fill="x", padx=8, pady=(0, 4))
        tbl.columnconfigure(1, weight=1)
        for c, word in ((1, "Price"), (2, "iLvl"), (3, "Quality"), (4, "Listed")):
            tk.Label(tbl, text=word, bg=tbl["bg"], fg=P["muted"], font=(self.body, 9),
                     anchor="w" if c == 1 else "e").grid(row=0, column=c, sticky="ew", padx=(0, 8), pady=(0, 2))
        r = 1
        for i, l_ in enumerate(listings):
            tk.Frame(tbl, bg=P["line"], height=1).grid(row=r, column=0, columnspan=5, sticky="ew")
            r += 1
            refs, opened = {}, i in self.open
            band = P.get("band", P["bg"]) if opened else tbl["bg"]
            cells = [tk.Label(tbl, text="▾" if opened else "▸", bg=band, fg=P["muted"], font=(self.body, 9))]
            pc = tk.Frame(tbl, bg=band)
            refs["amt" if l_.get("amt") else "price"] = self._lab(pc, l_.get("amt") or l_["price"], fg=P["big"],
                                                                   size=12, bold=True, side="left")
            img = l_.get("cur_img")
            if img is not None:
                pic = tk.Label(pc, image=img, bg=band, bd=0)
                pic.image = img
                pic.pack(side="left", padx=(4, 0))
            elif l_.get("cur"):
                self._lab(pc, l_["cur"], fg=P["text"], size=10, side="left", padx=(4, 0))
            cells.append(pc)
            for key, txt in (("ilvl", l_.get("ilvl") or "—"), ("quality", l_.get("quality") or "—"),
                             ("when", l_.get("when") or "")):
                lb = tk.Label(tbl, text=str(txt), bg=band, fg=P["text"] if key != "when" else P["muted"],
                              font=(self.body, 9), anchor="e")
                if key == "when":
                    refs["when"] = lb
                cells.append(lb)
            for c, w in enumerate(cells):
                w.grid(row=r, column=c, sticky="nsew", padx=(4 if c == 0 else 0, 8), ipady=2)
            for w in (*cells, *pc.winfo_children()):
                w.configure(cursor="hand2")
                w.bind("<Button-1>", lambda _e, i=i: self._flip(i))
            r += 1
            self.refs["rows"].append(refs)
            if opened:
                body = tk.Frame(tbl, bg=f["bg"], highlightthickness=1, highlightbackground=P["line"], bd=0)
                body.grid(row=r, column=0, columnspan=5, sticky="ew", pady=(0, 4))
                self._game_body(body, l_)
                r += 1

    def _game_body(self, body, l_):
        """One listing as the game's item text: its lines, then requirements, enchants, implicits, the mods and the
        flags, a line between each section as the game draws one (r141 owner)."""
        from .pricecheck_page import RARITY_COL
        P = self.P
        mid = dict(anchor="center", justify="center", fill="x")
        rcol = self.col(C.get(RARITY_COL.get(l_.get("rarity"), ""), P["text"]))
        mods = [(tuple(m) + ("explicit", ""))[:4] for m in l_.get("mods") or []]
        top = ([("base", l_["base"])] if l_.get("base") else []) + [("prop", x) for x in l_.get("props") or []]
        sections = [top,
                    [("prop", l_["req"])] if l_.get("req") else [],
                    [("mod", m) for m in mods if m[2] == "enchant"],
                    [("mod", m) for m in mods if m[2] == "implicit"],
                    [("mod", m) for m in mods if m[2] not in ("enchant", "implicit")]]
        first = True
        for sec in sections:
            if not sec:
                continue
            if not first:
                tk.Frame(body, bg=P["line"], height=1).pack(fill="x", padx=24, pady=4)
            first = False
            for what, v in sec:
                if what == "base":
                    self._lab(body, v, fg=rcol, size=10, head=True, wrap=40, **mid)
                elif what == "prop":
                    self._lab(body, v, fg=P["muted"], size=9, wrap=48, **mid)
                else:
                    text, hit, kind, tier_ = v
                    inner = tk.Frame(tk.Frame(body, bg=body["bg"]), bg=body["bg"])
                    inner.master.pack(fill="x")
                    inner.pack(anchor="center")
                    if tier_:
                        tk.Label(inner, text=tier_, bg=body["bg"], fg=P["muted"], font=(self.body, 8)).pack(
                            side="left", padx=(0, 4))
                    lb = self._lab(inner, ("✓ " if hit else "") + text, fg=self.mod_col(kind), size=9,
                                   side="left", wrap=96, justify="center")
                    self.refs.setdefault("listing_mods", []).append((lb, kind))
        flags = set(l_.get("flags") or ())
        if flags:
            tk.Frame(body, bg=P["line"], height=1).pack(fill="x", padx=24, pady=4)
            self._flags(body, l_, anchor="center")
        tk.Frame(body, bg=body["bg"], height=4).pack(fill="x")

    def _flip(self, i):
        (self.open.discard if i in self.open else self.open.add)(i)
        if self.on_toggle:
            self.on_toggle(None)          # (the owner redraws: the open rows are part of the build key)
