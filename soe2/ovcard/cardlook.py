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


def _avg_hits(text):
    """"Physical Damage: 72-118" -> 95.0; "146-222, 12-339" adds each range's middle."""
    import re
    return sum((float(a) + float(b)) / 2 for a, b in re.findall(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", text))


def weapon_lines(props):
    """Owner, 6 Dec: a martial weapon in an open listing shows only its quality, physical, elemental and total DPS,
    critical hit chance and attacks per second; no damage ranges, no item class. None for anything else."""
    aps = next((p for p in props if p.startswith("Attacks per Second")), None)
    if aps is None:
        return None
    import re
    try:
        speed = float(re.findall(r"[\d.]+", aps.split(":", 1)[1])[0])
    except (IndexError, ValueError):
        return None
    dmg = {k: 0.0 for k in ("Physical", "Elemental", "Chaos")}
    for p in props:
        for k in dmg:
            if p.startswith(k + " Damage"):
                dmg[k] = _avg_hits(p.split(":", 1)[1])
    out = [p for p in props if p.startswith("Quality")]
    if dmg["Physical"]:
        out.append(f"Physical DPS: {dmg['Physical'] * speed:.0f}")
    if dmg["Elemental"]:
        out.append(f"Elemental DPS: {dmg['Elemental'] * speed:.0f}")
    out.append(f"Total DPS: {sum(dmg.values()) * speed:.0f}")
    out += [p for p in props if p.startswith("Critical Hit Chance")]
    out.append(aps)
    return out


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
            self.refs["price"] = self._px(top, num, T.PRICE_PX, T.PRICE_NUM, bold=True, side="right",
                                          padx=(8, 4))
        name = item.get("name") or "Item"                  # owner, 5 Dec: wraps at a word, never cut mid-word
        self._px(top, name, T.NAME_PX if len(name) <= 24 else T.NAME_PX_LONG,
                 self.col(item.get("rarity_col") or P["text"]), bold=True, side="left", fill="x", expand=True,
                 wrap=170 if not msg else 40)

        strip = tk.Frame(box, bg=box["bg"])                # the picture, the basis, the currency
        strip.pack(fill="x", pady=(2, 0))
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
        meta.pack(fill="x", pady=(2, 0))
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
        self._px(hd, T.tracked("Similar Listings"), T.HEAD_PX, T.HEAD, bold=True, side="left")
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
                well = Panel(tbl, "well", pad=(0, 0))
                well.grid(row=r, column=0, columnspan=8, sticky="ew", pady=(2, 4))
                self._game_body(well.body, l_)
                r += 1

    def _game_body(self, body, l_):
        """One listing as the game's item text, centered (owner, 5 Dec): the name in its own title band, then
        layers a surface step apart with a crisp line between - the base, properties and requirements; the mods,
        enchants and implicits first; the flags. Text in a clean sans; the title in Cinzel."""
        from ..pricecheck_page import RARITY_COL
        P = self.P
        sans = T.sans()
        rcol = self.col(C.get(RARITY_COL.get(l_.get("rarity"), ""), P["text"]))
        mods = [(tuple(m) + ("explicit", ""))[:4] for m in l_.get("mods") or []]
        name, base = l_.get("name") or "", l_.get("base") or ""

        def line(parent, text, fg, px=T.SANS_PX, bold=False):
            return tk.Label(parent, text=text, bg=parent["bg"], fg=fg, font=(sans, -px) + (("bold",) if bold else ()),
                            justify="center", anchor="center", wraplength=max(160, (self._width or 400) - 96))

        def block(bg, top_rule=True):
            if top_rule:
                tk.Frame(body, bg=T.WELL_RULE, height=1).pack(fill="x")
            b = tk.Frame(body, bg=bg)
            b.pack(fill="x")
            if top_rule:
                tk.Frame(b, bg=bg, height=2).pack(fill="x")
            return b

        title = block(T.WELL_TITLE_BG, top_rule=False)
        tk.Label(title, text=name or base, bg=title["bg"], fg=rcol, font=(self.body, -T.NAME_PX_LONG, "bold")).pack(
            fill="x", pady=2)
        props = [base] if name and base and base not in name else []
        weapon = weapon_lines(l_.get("props") or [])
        props += weapon if weapon is not None else list(l_.get("props") or [])
        if weapon is None and (props or l_.get("req")):
            blk = block(T.WELL_BLOCK_BG[0])
            for x in props:
                line(blk, x, T.SANS_TEXT if x == base else T.SANS_MUTED).pack(fill="x")
            if l_.get("req"):
                if props:
                    tk.Frame(blk, bg=T.DIVIDER, height=1).pack(fill="x", padx=24, pady=2)
                line(blk, l_["req"], T.SANS_MUTED).pack(fill="x")
            tk.Frame(blk, bg=blk["bg"], height=2).pack(fill="x")
        elif props:                                       # owner, 6 Dec: a weapon's few lines, no requirements
            blk = block(T.WELL_BLOCK_BG[0])
            for x in props:
                line(blk, x, T.SANS_TEXT if x == base else T.SANS_MUTED).pack(fill="x")
            tk.Frame(blk, bg=blk["bg"], height=2).pack(fill="x")
        groups = [[m for m in mods if m[2] == "enchant"], [m for m in mods if m[2] == "implicit"],
                  [m for m in mods if m[2] not in ("enchant", "implicit")]]
        if any(groups):
            blk = block(T.WELL_BLOCK_BG[1])
            first = True
            for g in groups:
                if not g:
                    continue
                if not first:
                    tk.Frame(blk, bg=T.DIVIDER, height=1).pack(fill="x", padx=24, pady=2)
                first = False
                grid = tk.Frame(blk, bg=blk["bg"])     # owner, 5 Dec: tiers in a column, mods left-aligned
                grid.pack(fill="x", padx=12)
                grid.columnconfigure(1, weight=1)
                for r_, (text, hit, kind, tier_) in enumerate(g):
                    tk.Label(grid, text=tier_ or "", bg=blk["bg"],
                             fg=self.mod_col("crafted") if tier_ == "C" else T.TIER, font=(sans, -12, "bold"), width=3,
                             anchor="w").grid(row=r_, column=0, sticky="nw", pady=(2, 1))
                    crafted = kind == "crafted" or tier_ == "C"   # owner, 6 Dec: crafted keeps its own color
                    ink = self.mod_col("crafted") if crafted else T.MOD if kind in ("explicit", "implicit") \
                        else self.mod_col(kind)
                    lb = line(grid, ("✓ " if hit else "") + text, ink)
                    lb.configure(anchor="w", justify="left")
                    lb.grid(row=r_, column=1, sticky="w", pady=1)
                    self._wraps.append((lb, 96))
                    self.refs.setdefault("listing_mods", []).append((lb, kind))
            tk.Frame(blk, bg=blk["bg"], height=4).pack(fill="x")
        if l_.get("flags"):
            blk = block(T.WELL_BLOCK_BG[2])
            self._flags(blk, l_, anchor="center", pady=4, font=(sans, -T.SANS_PX))

    def _sep(self, body):
        tk.Frame(body, bg=T.DIVIDER, height=1).pack(fill="x", padx=24, pady=4)
