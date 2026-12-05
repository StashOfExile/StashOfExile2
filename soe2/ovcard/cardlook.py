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
        """Owner, 5 Dec: one gold frame round the card; inside it one header and flat dark dividers, no boxes."""
        P = self.P
        frame = Panel(f, "frame", pad=(8, 8), mid=P["bg"])
        frame.pack(fill="x", padx=4, pady=(4, 0))
        box = frame.body
        msg = item.get("msg")

        head = tk.Frame(box, bg=box["bg"])                # the picture, the name, what it is, the price
        head.pack(fill="x")
        pic = tk.Label(head, bg=P.get("field", box["bg"]), bd=0, highlightthickness=1,
                       highlightbackground=P["line"])
        if item.get("pic") is not None:
            pic.configure(image=item["pic"], width=PIC, height=PIC)
            pic.image = item["pic"]
        else:
            pic.configure(width=8, height=4)               # about a 64 px square until the picture loads
        pic.pack(side="left", anchor="n", padx=(0, 8))
        self.refs["pic"] = pic
        if not msg:                                      # r140 owner: the price in the header, where the eye lands
            self.refs["price"] = self._lab(head, item.get("price") or "", fg=P["big"], size=18, side="right",
                                           anchor="e", padx=(8, 0))
        col = tk.Frame(head, bg=head["bg"])
        col.pack(side="left", fill="x", expand=True)
        name = item.get("name") or "Item"
        self._lab(col, name, fg=self.col(item.get("rarity_col") or P["text"]), size=16 if len(name) <= 22 else 12,
                  head=True, fill="x", wrap=200 if not msg else 96)
        kind = " · ".join(x for x in (item.get("type_line"), item.get("type_meta")) if x)
        self._lab(col, kind, fg=P["muted"], size=10, fill="x", wrap=200)
        if msg:                                          # searching, waiting or nothing found: said here
            self.refs["price"] = self._lab(col, item.get("price") or "", fg=P["text"], size=10, wrap=96, fill="x")
        self.refs["basis"] = self._lab(col, item.get("basis") or "", fg=P["muted"], size=9, fill="x")

        self._divider(box)
        self._mods(box, item, "card")
        if listings:
            self._divider(box)
            self._listing_items(box, listings)

    def _divider(self, parent, **grid):
        d = tk.Frame(parent, bg=self.P.get("divider", self.P["line"]), height=1)
        if grid:
            d.grid(sticky="ew", **grid)
        else:
            d.pack(fill="x", pady=4)
        return d

    def _rule_fit(self, lbl, width, rivets=False):
        if width > 8 and getattr(lbl, "_rule_w", 0) != width:
            lbl._rule_w = width
            ph = rule(lbl, width, rivets, under=lbl["bg"])
            lbl.configure(image=ph)
            lbl.image = ph

    def _listing_items(self, f, listings):
        """r141 owner: one row per listing in strict columns - Price with its currency's picture, iLvl, Quality,
        Listed; no name. A click opens a row: the item as the game draws it, in a gold frame. The first starts
        open. Owner, 5 Dec: rows split by flat dividers, not boxes."""
        P = self.P
        hd = tk.Frame(f, bg=f["bg"])
        hd.pack(fill="x", pady=(0, 2))
        self._lab(hd, "Similar Listings", fg=P["head"], size=12, head=True, side="left")
        self._lab(hd, "cheapest first", fg=P["muted"], size=9, side="right")
        tbl = tk.Frame(f, bg=f["bg"])
        tbl.pack(fill="x")
        tbl.columnconfigure(3, weight=1)
        for c, word in ((1, "Price"), (4, "iLvl"), (5, "Quality"), (6, "Listed")):
            tk.Label(tbl, text=word, bg=tbl["bg"], fg=P["muted"], font=(self.body, 9),
                     anchor="w" if c == 1 else "e").grid(row=0, column=c, columnspan=2 if c == 1 else 1,
                                                         sticky="ew", padx=(0 if c == 1 else 12, 0))
        r = 1
        for i, l_ in enumerate(listings):
            refs, opened = {}, i in self.open
            self._divider(tbl, row=r, column=0, columnspan=7, pady=2)
            r += 1
            bg = tbl["bg"]
            cells = [tk.Label(tbl, text="▾" if opened else "▸", bg=bg, fg=P["muted"], font=(self.body, 9))]
            amt = tk.Label(tbl, text=l_.get("amt") or l_["price"], bg=bg, fg=P["text"], font=(self.body, 12, "bold"),
                           anchor="e")
            refs["amt" if l_.get("amt") else "price"] = amt
            cells.append(amt)
            img = l_.get("cur_img")
            cur = tk.Label(tbl, bg=bg, bd=0, fg=P["text"], font=(self.body, 10),
                           text="" if img is not None else (l_.get("cur") or ""))
            if img is not None:
                cur.configure(image=img)
                cur.image = img
            cells.append(cur)
            cells.append(tk.Frame(tbl, bg=bg))
            for key, txt, fg in (("ilvl", l_.get("ilvl") or "", P["muted"]),
                                 ("quality", l_.get("quality") or "", self.mod_col("explicit")),
                                 ("when", l_.get("when") or "", P["muted"])):
                lb = tk.Label(tbl, text=str(txt), bg=bg, fg=fg, font=(self.body, 10), anchor="e")
                if key == "when":
                    refs["when"] = lb
                cells.append(lb)
            for c, w in enumerate(cells):
                w.grid(row=r, column=c, sticky="nsew" if c == 3 else ("w" if c in (0, 2) else "e"),
                       padx=(0 if c < 4 else 12, 4 if c in (0, 1) else 0))
                w.configure(cursor="hand2")
                w.bind("<Button-1>", lambda _e, i=i: self._flip(i))
            r += 1
            self.refs["rows"].append(refs)
            if opened:
                well = Panel(tbl, "well", pad=(4, 4))
                well.grid(row=r, column=0, columnspan=7, sticky="ew", pady=(2, 4))
                self._game_body(well.body, l_)
                r += 1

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
