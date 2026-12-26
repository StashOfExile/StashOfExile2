"""Card C's SIMILAR LISTINGS on the canvas: one row per listing in aligned columns, and a listing opened as the
game draws the item, in its thin frame. Mixed into canvascard.CanvasCard.

More listings add rows; opening or closing one shows or hides its view, made the first time it opens. A listing
whose content changed has its own items made again; nothing else on the card changes."""
import re

from ..core import cardlayout as L
from ..style import C
from . import tokens as T


def _avg_hits(text):
    """"Physical Damage: 72-118" -> 95.0; "146-222, 12-339" adds each range's middle."""
    return sum((float(a) + float(b)) / 2 for a, b in re.findall(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", text))


def weapon_lines(props):
    """Owner, 6 Dec: a martial weapon in an open listing shows only its quality, physical, elemental and total DPS,
    critical hit chance and attacks per second; no damage ranges, no item class. None for anything else."""
    aps = next((p for p in props if p.startswith("Attacks per Second")), None)
    if aps is None:
        return None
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


def _content(l_):
    """What a listing's items are made from: a change here makes that listing's items again."""
    return (l_.get("cur"), l_.get("ilvl"), l_.get("quality"), l_.get("name"), l_.get("base"), l_.get("rarity"),
            tuple(map(tuple, l_.get("mods") or ())), tuple(l_.get("flags") or ()), tuple(l_.get("props") or ()),
            l_.get("req"), bool(l_.get("amt")))


class CardList:
    def _tcl(self, *a, **kw):
        from .canvascard import tc
        return tc(*a, **kw)

    # ------------------------------------------------------------------ the list
    def _list_node(self, listings):
        self._lrows, self._wells, self._lsig, self._cells, self._well_nodes = {}, {}, {}, {}, {}
        self.refs.update(rows=[], wells={}, arrows={}, listing_mods=[])
        self.rect("ldiv", T.DIVIDER)
        self.rect("lhead", T.WELL_TITLE_BG)            # r212 owner: its own strip, like the mods' strips
        self.text("lhead.t", T.tracked("Similar Listings"), (self.body, -T.HEAD_PX, "bold"), T.HEAD)
        self.text("lhead.c", "cheapest first", (self.body, -T.BODY_PX), T.MUTED)
        self.ltab = L.Table("ltab", [], expand=4)
        # Owner's 10 listings, then ten more a press, each press one request (A156 19)
        self.rect("lmorebox", T.SECONDARY[0], outline=T.SECONDARY[1], tags=("lmore", "hand"))
        self.text("lmore.t", "", (self.body, -T.BODY_PX), T.SECONDARY[2], tags=("lmore", "hand"))
        self.lmore = L.Row("lmorerow", [L.Cell("lmorebox", box=L.Box("lmorebox", [L.Row("lmorein", [self._tcl("lmore.t", pad=(12, 4, 12, 4))])]))],
                           center=True, mt=8, mb=4, hidden=True)
        self.lbox = L.Box("list", [L.Rule("ldiv", mt=4, mb=4),
                                   L.Row("lhead", [self._tcl("lhead.t", pad=(8, 0, 0, 0)),
                                                   self._tcl("lhead.c", "right", pad=(0, 0, 8, 0))], mb=2),
                                   self.ltab, self.lmore], hidden=True)
        return self.lbox

    def _update_list(self, listings, item=None):
        more = str((item or {}).get("more") or "")
        self.on_more = (item or {}).get("on_more")
        moved = self.set_text("lmore.t", more)
        if self.lmore.hidden != (not more):
            self.lmore.hidden, moved = not more, True
        n_now = len(self._lrows)
        for i in range(len(listings), n_now):          # fewer listings than before: the extra rows go
            self.drop(self._lrows.pop(i, ()))
            self.drop(self._wells.pop(i, ()))
            self._lsig.pop(i, None)
            self._cells.pop(i, None)
            self._well_nodes.pop(i, None)
            moved = True
        rows = self.refs["rows"] = self.refs.get("rows", [])[:len(listings)]
        for i, l_ in enumerate(listings):
            sig = _content(l_)
            if i in self._lrows and self._lsig.get(i) != sig:
                self.drop(self._lrows.pop(i))
                self.drop(self._wells.pop(i, ()))
            if i not in self._lrows:
                self._lsig[i] = sig
                self._listing_row(i, l_)
                if i < len(rows):
                    rows[i] = self._row_refs(i, l_)
                else:
                    rows.append(self._row_refs(i, l_))
                moved = True
            else:
                moved = self.set_text(f"l{i}.amt", str(l_.get("amt") or l_.get("price") or "")) or moved
                moved = self.set_text(f"l{i}.when", str(l_.get("when") or "")) or moved
                moved = self.set_image(f"l{i}.pic", l_.get("cur_img")) or moved
            if i in self.open and i not in self._wells:
                self._open_well(i, l_)
                moved = True
        self._data = list(listings)
        if self.lbox.hidden != (not listings):
            self.lbox.hidden, moved = not listings, True
        self._assemble()
        return moved

    def _row_refs(self, i, l_):
        return {("amt" if l_.get("amt") else "price"): self.it[f"l{i}.amt"], "when": self.it[f"l{i}.when"]}

    def _assemble(self):
        rows = []
        for i in sorted(self._lrows):
            if i:
                rows.append(L.Rule(f"l{i}.div", mt=1, mb=1))
            rows.append(self._cells[i])
            if i in self._well_nodes:
                self._well_nodes[i].hidden = i not in self.open
                rows.append(self._well_nodes[i])
        self.ltab.rows = rows

    def _keys_made(self, fn, *a):
        before = set(self.it)
        fn(*a)
        made = [k for k in self.it if k not in before]
        self.sink(made)
        return made

    def _listing_row(self, i, l_):
        self._lrows[i] = self._keys_made(self._row_items, i, l_)

    def _row_items(self, i, l_):
        """The arrow, amount, currency picture and name at the left; iLvl and quality right of center; when it was
        listed at the right. No seller name. A click opens the row."""
        P = self.P
        body = (self.body, -T.BODY_PX)
        tags = ("lrow", "hand")
        self._well_nodes.pop(i, None)
        if i:
            self.rect(f"l{i}.div", T.DIVIDER)
        self.rect(f"l{i}.hit", P["bg"], at=f"l{i}.arrow:row", tags=tags)
        q = str(l_.get("quality") or "").lstrip("+")
        self.refs["arrows"][i] = self.text(f"l{i}.arrow", "▾" if i in self.open else "▸", (self.body, -10), T.MUTED,
                                           tags=tags)
        self.text(f"l{i}.amt", str(l_.get("amt") or l_.get("price") or ""), body + ("bold",), P["text"], tags=tags)
        self.image(f"l{i}.pic", l_.get("cur_img"), tags=tags)
        self.text(f"l{i}.cur", (l_.get("cur") or "") if l_.get("amt") else "", body, P["text"], tags=tags)
        self.text(f"l{i}.ilvl", f"iLvl {l_['ilvl']}" if l_.get("ilvl") else "", body, T.MUTED, tags=tags)
        self.text(f"l{i}.q", f"Q {q}" if q else "", body, T.MUTED, tags=tags)
        self.text(f"l{i}.when", str(l_.get("when") or ""), body, T.MUTED, tags=tags)
        for k in ("hit", "arrow", "amt", "pic", "cur", "ilvl", "q", "when"):
            self._by_item[self.it[f"l{i}.{k}"]] = i
        tc = self._tcl
        self._cells[i] = [tc(f"l{i}.arrow", pad=(0, 1, 4, 1)), tc(f"l{i}.amt", align="e", pad=(0, 1, 4, 1)),
                          L.Cell(f"l{i}.pic", pad=(0, 2, 4, 2)), tc(f"l{i}.cur", pad=(0, 1, 0, 1)),
                          L.Cell(f"l{i}.fill", width=0), tc(f"l{i}.ilvl", align="e", pad=(0, 1, 0, 1)),
                          tc(f"l{i}.q", align="e", pad=(12, 1, 0, 1)), tc(f"l{i}.when", align="e", pad=(12, 1, 0, 1))]

    def flip(self, i):
        """r212 owner, no flicker: opening or closing a listing shows or hides its view; nothing else changes."""
        if i in self.open:
            self.open.discard(i)
        else:
            self.open.add(i)
            if i not in self._wells and i < len(getattr(self, "_data", ())):
                self._open_well(i, self._data[i])
        self.cv.itemconfigure(self.it[f"l{i}.arrow"], text="▾" if i in self.open else "▸")
        self._assemble()
        self.relayout()

    # ------------------------------------------------------------------ an open listing
    def _open_well(self, i, l_):
        self._wells[i] = self._keys_made(self._well, i, l_)

    def _well(self, i, l_):
        """One listing as the game shows an item (A157, owner: "carry on from the title band to the whole card"): black,
        the name in its framed band, everything centered, a line in the item's color fading out between its parts, the
        tiers at the far left and the price at the foot."""
        from .band import readable
        P, k, tc = self.P, f"w{i}", self._tcl
        sans = T.sans()
        rcol = T.RARITY.get(l_.get("rarity"), P["text"])
        mods = [(tuple(m) + ("explicit", ""))[:4] for m in l_.get("mods") or []]
        name, base = l_.get("name") or "", l_.get("base") or ""
        self.rect(k, T.BG_PANEL)
        ink = readable(rcol)
        self.band(k + ".t", rcol)
        self.text(k + ".name", name or base, (self.body, -T.NAME_PX_LONG, "bold"), ink, align="center", wrap=True)
        under = base if name and base and base not in name else ""     # (the base type in the band too, as the game has it)
        title = [L.Row(k + ".tr", [tc(k + ".name", "fill", align="center", wrap=True, pad=(16, 0, 16, 0))])]
        if under:
            self.text(k + ".base", under, (self.body, -T.BODY_PX), ink, align="center", wrap=True)
            title.append(L.Row(k + ".tb", [tc(k + ".base", "fill", align="center", wrap=True, pad=(16, 0, 16, 0))]))
        kids = [L.Box(k + ".t", title, pad=(0, 4, 0, 4)), L.Rule(k + ".tg", h=4)]
        n = [0]

        def line(text, fg, px=T.SANS_PX, bold=False):
            n[0] += 1
            key = f"{k}.x{n[0]}"
            self.text(key, text, (sans, -px) + (("bold",) if bold else ()), fg, align="center", wrap=True)
            return L.Row(key + "r", [tc(key, "fill", align="center", wrap=True, pad=(24, 0, 24, 0))])

        def fade():
            n[0] += 1
            key = f"{k}.r{n[0]}"
            self.band(key, rcol, "line")
            return L.Rule(key, h=2, padl=60, padr=60, mt=4, mb=4)

        def value(text):
            """"Item Level: 48": the label gray, its numbers white. Too long for one line: gray, wrapped."""
            font = (sans, -T.SANS_PX)
            if self.measure_text(text, font) > 240:
                return line(text, T.SANS_MUTED)
            n[0] += 1
            key, cells = f"{k}.v{n[0]}", []
            for j, part in enumerate(x for x in re.split(r"([+-]?\d[\d.,/%-]*)", text) if x):
                self.text(f"{key}.{j}", part, font, T.VALUE if part.lstrip("+-")[:1].isdigit() else T.LABEL)
                cells.append(L.Cell(f"{key}.{j}", pad=(0, T.LINE_GAP, 0, T.LINE_GAP)))
            return L.Row(key, cells, center=True)

        def part(rows):
            if rows:
                kids.extend(([fade()] if len(kids) > 2 else []) + rows)

        # (owner, 6 Dec: a weapon shows its few numbers alone, no class and no requirements)
        weapon = weapon_lines(l_.get("props") or [])
        props = weapon if weapon is not None else list(l_.get("props") or [])
        part([line(x, T.LABEL) for x in props if ":" not in x])
        part([value(x) for x in props if ":" in x] + ([value(f"Item Level: {l_['ilvl']}")] if l_.get("ilvl") else [])
             + ([value(l_["req"])] if weapon is None and l_.get("req") else []))
        for gi, kinds in enumerate((("enchant",), ("implicit",), None)):
            g = [m for m in mods if (m[2] in kinds if kinds else m[2] not in ("enchant", "implicit"))]
            part(self._well_mods(f"{k}.m{gi}", g, sans))
        from ..core.modifiable import verdict
        blk = []                                        # card C: each listing says whether it can be modified
        flags = set(l_.get("flags") or ())
        if l_.get("corrupted"):
            flags.add("corrupted")
        if flags:
            from ..pccard import flag_words
            cells = []
            for j, (word, col, bold) in enumerate(flag_words(flags, P)):
                self.text(f"{k}.f{j}", word, (sans, -T.SANS_PX) + (("bold",) if bold else ()), col)
                cells.append(tc(f"{k}.f{j}", pad=(0, 0, 8, 0)))
            blk.append(L.Row(k + ".flags", cells, center=True))
        ok, said = verdict(l_.get("flags"), getattr(self, "_gclass", ""), l_.get("base") or "")
        self.text(k + ".v", said, (sans, -12, "bold"), T.GOOD if ok else T.CORRUPTED, align="center")
        blk.append(L.Row(k + ".vr", [tc(k + ".v", "fill", align="center")]))
        part(blk)
        ask = f"{l_['amt']} {l_.get('cur') or ''}".strip() if l_.get("amt") else str(l_.get("price") or "")
        if ask:
            part([line(ask, T.ASK)])
        self.refs["wells"][i] = k
        self._well_nodes[i] = L.Box(k, kids, pad=(0, 0, 0, 8), mt=2, mb=4)

    def _well_mods(self, k, mods, sans):
        """The mods in the middle, each one's tier at the far left (P red, S blue)."""
        out, tc = [], self._tcl
        tier_font = (sans, -12, "bold")
        tier_w = self.measure_text("000", tier_font)
        for r_, (text, hit, kind, tier_) in enumerate(mods):
            key = f"{k}.{r_}"
            at = str(tier_ or "")
            self.text(key + ".tier", at, tier_font, self.mod_col("crafted") if at == "C" else self.col(C["red"]) if at[:1] == "P"
                      else self.col(C["blue"]) if at[:1] == "S" else T.TIER)
            crafted = kind == "crafted" or at == "C"   # owner, 6 Dec: crafted keeps its own color
            ink = self.mod_col("crafted") if crafted else T.MOD if kind in ("explicit", "implicit") else self.mod_col(kind)
            self.text(key, ("✓ " if hit else "") + text, (sans, -T.SANS_PX), ink, align="center", wrap=True)
            self.refs["listing_mods"].append((self.it[key], kind))
            out.append(L.Row(key + "r", [tc(key + ".tier", width=tier_w, pad=(0, 1, 0, 0)),
                                         tc(key, "fill", align="center", wrap=True, pad=(0, 0, tier_w + 2 * 2, 0))], padl=12, padr=12))
        return out
