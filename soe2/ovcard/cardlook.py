"""The Card layout of the price check card, in the design system the owner locked on 5 Dec (tokens.py).

Inside one square frame with corner brackets: the name and price on one line; a strip with the item's picture,
what the price is based on and the price's currency; the rarity and base with iLvl and quality; the mods
searched; Similar Listings as rows in fixed columns. Sections are split by 1 px hairlines; an open listing alone
has a thin frame. Mixed into pccard.CardView, which owns refs, wraps and update()."""
import tkinter as tk

from ..style import C
from . import tokens as T
from .cardart import Panel

UNITS = ("div", "exalted", "chaos")


def split_price(text):
    """"≈ 7662 div" -> ("≈ 7662", "div"): the number and the currency word drawn apart."""
    head, _sp, tail = str(text).rpartition(" ")
    return (head, tail) if head and tail in UNITS else (str(text), "")


def short_name(name, most=30):
    return name if len(name) <= most else name[:most - 1].rstrip() + "…"


class CardLook:
    def _px(self, parent, text, px, fg, head=False, bold=False, **pk):
        """A label sized in pixels, as the design system gives sizes."""
        return self._lab(parent, text, fg=fg, size=-px, head=head, bold=bold, **pk)

    def _card(self, f, item, listings):
        P = self.P
        frame = Panel(f, "frame", pad=(8, 8))
        frame.pack(fill="x", padx=4, pady=(4, 0))
        box = frame.body
        msg = item.get("msg")

        top = tk.Frame(box, bg=box["bg"])                  # the name and the price, one line
        top.pack(fill="x")
        if not msg:
            num, unit = split_price(item.get("price") or "")
            self.refs["price_unit"] = self._px(top, unit, T.PRICE_PX, T.PRICE_UNIT, bold=True, side="right")
            self.refs["price"] = self._px(top, num, T.PRICE_PX, T.PRICE_NUM, head=True, bold=True, side="right",
                                          padx=(8, 4))
        name = item.get("name") or "Item"
        self._px(top, short_name(name), T.NAME_PX if len(name) <= 24 else T.NAME_PX_LONG,
                 self.col(item.get("rarity_col") or P["text"]), head=True, side="left")

        strip = tk.Frame(box, bg=box["bg"])                # the picture, the basis, the currency
        strip.pack(fill="x", pady=(4, 0))
        pic = tk.Label(strip, bg=T.BG_CONTROL, bd=0, highlightthickness=1, highlightbackground=T.CONTROL_LINE)
        if item.get("pic") is not None:
            pic.configure(image=item["pic"], width=T.ICON_PX, height=T.ICON_PX)
            pic.image = item["pic"]
        else:
            pic.configure(width=5, height=2)               # about 44 px until the picture loads
        pic.pack(side="left", padx=(0, 8))
        self.refs["pic"] = pic
        cur = item.get("cur_img")
        if cur is not None:
            cl = tk.Label(strip, image=cur, bg=strip["bg"], bd=0)
            cl.image = cur
            cl.pack(side="right")
        col = tk.Frame(strip, bg=strip["bg"])
        col.pack(side="left", fill="x", expand=True)
        if msg:                                          # searching, waiting or nothing found: said here
            self.refs["price"] = self._px(col, item.get("price") or "", T.BODY_PX, P["text"], wrap=96, fill="x")
        self.refs["basis"] = self._px(col, item.get("basis") or "", T.BODY_PX, P["text"], fill="x")

        meta = tk.Frame(box, bg=box["bg"])                 # rarity and base, iLvl and quality
        meta.pack(fill="x", pady=(4, 0))
        self._px(meta, item.get("type_line") or "", T.BODY_PX, P["text"], side="left")
        self._px(meta, item.get("type_meta") or "", T.BODY_PX, T.MUTED, side="right")

        self._divider(box)
        self._mods(box, item, "card")
        if listings:
            self._divider(box)
            self._listing_items(box, listings)

    def _divider(self, parent, **grid):
        d = tk.Frame(parent, bg=T.DIVIDER, height=1)
        if grid:
            d.grid(sticky="ew", **grid)
        else:
            d.pack(fill="x", pady=4)
        return d

    def _listing_items(self, f, listings):
        """One row per listing in fixed columns: the arrow, amount, currency picture and name at the left; iLvl and
        quality right of center; when it was listed at the right. No name. A click opens a row: the item as the
        game draws it, in a thin frame. The first starts open."""
        P = self.P
        hd = tk.Frame(f, bg=f["bg"])
        hd.pack(fill="x", pady=(0, 2))
        self._px(hd, T.tracked("Similar Listings"), T.HEAD_PX, T.HEAD, head=True, side="left")
        self._px(hd, "cheapest first", T.BODY_PX, T.MUTED, side="right")
        tbl = tk.Frame(f, bg=f["bg"])
        tbl.pack(fill="x")
        tbl.columnconfigure(4, weight=1)
        body = (self.body, -T.BODY_PX)
        r = 0
        for i, l_ in enumerate(listings):
            refs, opened = {}, i in self.open
            if i:
                self._divider(tbl, row=r, column=0, columnspan=8, pady=1)
                r += 1
            bg = tbl["bg"]
            amt = tk.Label(tbl, text=l_.get("amt") or l_["price"], bg=bg, fg=P["text"], font=body + ("bold",),
                           anchor="e")
            refs["amt" if l_.get("amt") else "price"] = amt
            img = l_.get("cur_img")
            pic = tk.Label(tbl, bg=bg, bd=0)
            if img is not None:
                pic.configure(image=img)
                pic.image = img
            q = str(l_.get("quality") or "").lstrip("+")
            cells = [tk.Label(tbl, text="▾" if opened else "▸", bg=bg, fg=T.MUTED, font=(self.body, -10)), amt, pic,
                     tk.Label(tbl, text=l_.get("cur") or "" if l_.get("amt") else "", bg=bg, fg=P["text"],
                              font=body, anchor="w"),
                     tk.Frame(tbl, bg=bg),
                     tk.Label(tbl, text=f"iLvl {l_['ilvl']}" if l_.get("ilvl") else "", bg=bg, fg=T.MUTED,
                              font=body, anchor="e"),
                     tk.Label(tbl, text=f"Q {q}" if q else "", bg=bg, fg=T.MUTED, font=body, anchor="e"),
                     tk.Label(tbl, text=l_.get("when") or "", bg=bg, fg=T.MUTED, font=body, anchor="e")]
            refs["when"] = cells[-1]
            for c, w in enumerate(cells):
                w.grid(row=r, column=c, sticky="nsew" if c == 4 else ("e" if c in (1, 5, 6, 7) else "w"),
                       padx=(12 if c in (6, 7) else 0, 4 if c in (0, 1, 2) else 0), pady=T.ROW_PAD)
                w.configure(cursor="hand2")
                w.bind("<Button-1>", lambda _e, i=i: self._flip(i))
            r += 1
            self.refs["rows"].append(refs)
            if opened:
                well = Panel(tbl, "well", pad=(8, 4))
                well.grid(row=r, column=0, columnspan=8, sticky="ew", pady=(2, 4))
                self._game_body(well.body, l_)
                r += 1

    def _game_body(self, body, l_):
        """One listing as the game's item text, centered: its lines, then requirements, enchants, implicits, the
        mods and the flags, a hairline between each section as the game draws one (r141 owner)."""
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
                    self._px(body, v, T.BODY_PX + 1, rcol, wrap=40, **mid)
                elif what == "prop":
                    self._px(body, v, T.BODY_PX, T.MUTED, wrap=48, **mid)
                else:
                    text, hit, kind, tier_ = v
                    inner = tk.Frame(tk.Frame(body, bg=body["bg"]), bg=body["bg"])
                    inner.master.pack(fill="x", pady=T.ROW_PAD // 2)
                    inner.pack(anchor="center")
                    if tier_:
                        tk.Label(inner, text=tier_, bg=body["bg"], fg=T.MUTED, font=(self.body, -11)).pack(
                            side="left", anchor="n", pady=(2, 0), padx=(0, 4))     # level with a wrapped mod's line 1
                    ink = T.MOD if kind in ("explicit", "implicit", "crafted") else self.mod_col(kind)
                    lb = self._px(inner, ("✓ " if hit else "") + text, T.BODY_PX, ink, side="left", wrap=96,
                                  justify="center")
                    lb.pack_configure(anchor="n")
                    self.refs.setdefault("listing_mods", []).append((lb, kind))
        if l_.get("flags"):
            self._sep(body)
            self._flags(body, l_, anchor="center")

    def _sep(self, body):
        tk.Frame(body, bg=T.DIVIDER, height=1).pack(fill="x", padx=24, pady=4)
