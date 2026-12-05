"""The Card layout of the price check card, drawn in cardart's panels (owner, 5 Dec: compare.png).

Order, top to bottom: the name plate with the price, the picture well with what the price is based on, the type
line, the mods searched, a riveted rule, then Similar Listings as tiles: the first open, its item drawn with a line
between each of the game's sections. Mixed into pccard.CardView, which owns refs, wraps and update()."""
import tkinter as tk

from ..style import C
from .cardart import Panel, rule

PIC = 64


class CardLook:
    def _card(self, f, item, listings):
        P = self.P
        frame = Panel(f, "frame", pad=(4, 4), mid=P["bg"])
        frame.pack(fill="x", padx=4, pady=(4, 0))
        box = frame.body
        msg = item.get("msg")

        name = Panel(box, "plate", pad=(8, 4))
        name.pack(fill="x", pady=(0, 2))
        nb = name.body
        if not msg:                                      # r140 owner: the price in the header, where the eye lands
            self.refs["price"] = self._lab(nb, item.get("price") or "", fg=P["big"], size=18, side="right")
        self._lab(nb, item.get("name") or "Item", fg=self.col(item.get("rarity_col") or P["text"]), size=16,
                  head=True, side="left", fill="x", expand=True, wrap=170 if not msg else 40)

        win = Panel(box, "sunken", pad=(4, 4))
        win.pack(fill="x", pady=(0, 2))
        wb = win.body
        pic = tk.Label(wb, bg=P.get("field", wb["bg"]), bd=0, highlightthickness=1,
                       highlightbackground=P["line"])
        if item.get("pic") is not None:
            pic.configure(image=item["pic"], width=PIC, height=PIC)
            pic.image = item["pic"]
        else:
            pic.configure(width=8, height=4)               # about a 64 px square until the picture loads
        pic.pack(side="left", padx=(0, 8))
        self.refs["pic"] = pic
        col = tk.Frame(wb, bg=wb["bg"])
        col.pack(side="left", fill="x", expand=True)
        if msg:                                          # searching, waiting or nothing found: said here
            self.refs["price"] = self._lab(col, item.get("price") or "", fg=P["text"], size=10, wrap=PIC + 64,
                                           fill="x")
        self.refs["basis"] = self._lab(col, item.get("basis") or "", fg=P["muted"], size=10, fill="x")

        tl = Panel(box, "raised", pad=(8, 2))
        tl.pack(fill="x", pady=(0, 2))
        self._lab(tl.body, item.get("type_line") or "", fg=P["text"], size=10, side="left")
        self._lab(tl.body, item.get("type_meta") or "", fg=P["muted"], size=10, side="right")

        mods = Panel(box, "raised", pad=(4, 4), mid=P["bg"])
        mods.pack(fill="x")
        self._mods(mods.body, item, "card")

        if listings:
            r = tk.Label(box, bg=box["bg"], bd=0)
            r.pack(fill="x", pady=(4, 2))
            r.bind("<Configure>", lambda e, r=r: self._rule_fit(r, e.width, True), add="+")
            lp = Panel(box, "raised", pad=(4, 4), mid=P["bg"])
            lp.pack(fill="x")
            self._listing_items(lp.body, listings)

    def _rule_fit(self, lbl, width, rivets=False):
        if width > 8 and getattr(lbl, "_rule_w", 0) != width:
            lbl._rule_w = width
            ph = rule(lbl, width, rivets, under=lbl["bg"])
            lbl.configure(image=ph)
            lbl.image = ph

    def _listing_items(self, f, listings):
        """r141 owner: one tile per listing - the price, big, with its currency's picture, the item level, the
        quality and when; no name. A click opens a tile: the item as the game draws it. The first starts open."""
        P = self.P
        hd = tk.Frame(f, bg=f["bg"])
        hd.pack(fill="x", padx=8, pady=(2, 4))
        self._lab(hd, "Similar Listings", fg=P["head"], size=16, head=True, side="left")
        self._lab(hd, "cheapest first", fg=P["muted"], size=10, side="right")
        for i, l_ in enumerate(listings):
            refs, opened = {}, i in self.open
            tile = Panel(f, "tile", pad=(8, 2))
            tile.pack(fill="x", pady=(0, 2))
            tb = tile.body
            row = tk.Frame(tb, bg=tb["bg"], cursor="hand2")
            row.pack(fill="x")
            self._lab(row, "▾" if opened else "▸", fg=P["muted"], size=9, side="left", padx=(0, 8))
            refs["amt" if l_.get("amt") else "price"] = self._lab(row, l_.get("amt") or l_["price"], fg=P["text"],
                                                                   size=16, side="left")
            img = l_.get("cur_img")
            if img is not None:
                cur = tk.Label(row, image=img, bg=row["bg"], bd=0)
                cur.image = img
                cur.pack(side="left", padx=(4, 0))
            elif l_.get("cur"):
                self._lab(row, l_["cur"], fg=P["text"], size=10, side="left", padx=(4, 0))
            refs["when"] = self._lab(row, l_.get("when") or "", fg=P["muted"], size=10, side="right")
            self._lab(row, l_.get("quality") or "", fg=self.mod_col("explicit"), size=10, side="right", padx=(0, 12))
            if l_.get("ilvl"):
                self._lab(row, f"iLvl {l_['ilvl']}", fg=P["muted"], size=10, side="right", padx=(0, 12))
            for w in (row, *row.winfo_children()):
                w.configure(cursor="hand2")
                w.bind("<Button-1>", lambda _e, i=i: self._flip(i))
            self.refs["rows"].append(refs)
            if opened:
                well = Panel(tb, "well", pad=(4, 4))
                well.pack(fill="x", pady=(2, 4))
                self._game_body(well.body, l_)

    def _game_body(self, body, l_):
        """One listing as the game's item text: its lines, then requirements, enchants, implicits, the mods and the
        flags, a line between each section as the game draws one (r141 owner)."""
        from ..pricecheck_page import RARITY_COL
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
                self._sep(body)
            first = False
            for what, v in sec:
                if what == "base":
                    self._lab(body, v, fg=rcol, size=12, head=True, wrap=40, **mid)
                elif what == "prop":
                    self._lab(body, v, fg=P["muted"], size=10, wrap=48, **mid)
                else:
                    text, hit, kind, tier_ = v
                    inner = tk.Frame(tk.Frame(body, bg=body["bg"]), bg=body["bg"])
                    inner.master.pack(fill="x")
                    inner.pack(anchor="center")
                    if tier_:
                        tk.Label(inner, text=tier_, bg=body["bg"], fg=P["muted"], font=(self.body, 9)).pack(
                            side="left", padx=(0, 4))
                    lb = self._lab(inner, ("✓ " if hit else "") + text, fg=self.mod_col(kind), size=10,
                                   side="left", wrap=96, justify="center")
                    self.refs.setdefault("listing_mods", []).append((lb, kind))
        if l_.get("flags"):
            self._sep(body)
            self._flags(body, l_, anchor="center")

    def _sep(self, body):
        r = tk.Label(body, bg=body["bg"], bd=0)
        r.pack(fill="x", padx=24, pady=4)
        r.bind("<Configure>", lambda e, r=r: self._rule_fit(r, e.width), add="+")
