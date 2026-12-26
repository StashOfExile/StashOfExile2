"""Card C's BASE AND PROPERTIES and MODS SEARCHED on the canvas: strips, ticks, tiers, texts, ranges, the Min and
Max boxes and the Fractured or Desecrated only ticks. Mixed into canvascard.CanvasCard.

The rows come from ovcard/cardrows.py with the overlay's callbacks added (rows dict, see CanvasCard.show). A tick
is two canvas items, its box and its text; drag-to-tick finds them under the mouse. The Min and Max boxes are the
only widgets here, made once per item as window items and changed in place after that."""
import tkinter as tk

from .. import buglog
from ..core import cardlayout as L
from ..ui import fieldmark
from . import tokens as T

TICK_FONT = "Segoe UI Symbol"


def _tc(key, side="left", pad=(0, 0, 0, 0), **kw):
    from .canvascard import tc
    return tc(key, side, pad, **kw)


class CardMods:
    # ------------------------------------------------------------------ building
    def _mods_nodes(self, rows, item):
        self.rows = rows
        out = []
        if rows.get("props") is not None:
            out.append(self._props_box(rows))
        if rows.get("mods"):
            out.append(self._mods_box(rows))
        return out

    def _fz(self, n, tick=False, head=False):
        from ..pcpop import fz
        return fz(self.P, n, head=head, tick=tick)

    def _strip(self, key, title, minmax, extra=None):
        """A strip: the title band with its words, and Min and Max over the boxes' columns."""
        P = self.P
        self.rect(key, T.WELL_TITLE_BG)
        self.text(key + ".t", title, (self.head, self._fz(9, head=True), "bold"), P["head"], tags=extra or ())
        cells = [_tc(key + ".t", pad=(8, 1, 0, 1))]
        if minmax:
            ew = self._box_width()
            for k, word in (("max", "Max"), ("min", "Min")):
                self.text(f"{key}.{k}", word, (self.body, self._fz(9)), P["muted"], align="center")
                cells.append(L.Cell(f"{key}.{k}", "right", align="center", width=ew,
                                    pad=(4, 1 + 2, 8 if k == "max" else 0, 1 + 2)))
        return cells

    def _box_width(self):
        w = getattr(self, "_ew", None)
        if w is None:
            e = fieldmark.shown(tk.Entry(self.cv, width=5, font=(self.body, self._fz(9)), relief="flat",
                                         highlightthickness=1))           # only measured, never shown
            w = self._ew = e.winfo_reqwidth()
            e.destroy()
        return w

    def _entry(self, key, font, row_on, value):
        P = self.P
        e = fieldmark.nolinks(tk.Entry(self.cv, width=5, bg=P.get("field", P["bg"]), fg=P["text"],
                                       insertbackground=P["text"], relief="flat", highlightthickness=1,
                                       highlightbackground=P["line"], highlightcolor=P["accent"], justify="center",
                                       font=font, state="normal" if row_on else "disabled",
                                       disabledbackground=P["bg"], disabledforeground=P["muted"]))
        if value and row_on:                            # a gray box shows empty, as before
            e.insert(0, value)
        self.window(key, e)
        return e

    def _tick(self, key, row, text_font, on_fg, off_fg, can=True, box_font=None):
        """A tick and its text as canvas items, and the tick dict drag-to-tick works on."""
        P = self.P
        on = row["on"]
        tags = ("tick", "hand") if can else ()
        cb = self.text(key + ".cb", ("☑" if on else "☐") if can else "·",
                       box_font or (TICK_FONT, self._fz(10, tick=True)),
                       P["accent"] if on else P["muted"], tags=tags)
        tl = self.text(key + ".tl", row.get("text", ""), text_font, on_fg if on or not can else off_fg, wrap=True,
                       tags=tags)
        if not can:
            return None
        t = {"cb": cb, "tl": tl, "on": on, "apply": row.get("apply"), "fg": (on_fg, off_fg), "P": P, "key": key}
        self._by_item[cb] = self._by_item[tl] = t
        self.ticks.append(t)
        return t

    def _props_box(self, rows):
        P = self.P
        self.rect("props", P["bg"], outline=P.get("divider") or P["line"])
        self.text("props.n", "", (self.body, self._fz(9)), P["muted"])
        head_cells = self._strip("props.h", "", True, extra=("fold", "hand"))
        head_cells.insert(1, _tc("props.n", pad=(8, 1, 0, 1)))
        head = L.Row("props.h", head_cells)
        kids = [head]
        self.nodes["props.h.min"], self.nodes["props.h.max"] = head_cells[-1], head_cells[-2]
        self.nodes["props.n"] = head_cells[1]
        rar = rows.get("rarity")
        if rar is not None:                             # r134 owner: Item rarity on the overlay too
            self.text("p.rar.t", "Item rarity", (self.body, self._fz(9)), P["muted"])
            self.window("p.rar.box", rar(self.cv))      # owner, 25 Dec: as wide as the Min and Max boxes under it,
            self.refs["_winw"]["p.rar.box"] = 2 * self._box_width() + 4       # its name over theirs
            tick = self.measure_text("☐", (TICK_FONT, self._fz(10, tick=True)))
            kids.append(L.Row("p.rar", [_tc("p.rar.t", pad=(tick + 8, 0, 0, 0)), L.Cell("p.rar.box", "right")],
                              padl=8, padr=8, mt=2, mb=2, mid=True))
        fnt, box_font = (self.body, self._fz(10)), (self.body, self._fz(9))
        self.refs["props_boxes"] = {}
        flags = [r for r in rows["props"] if r.get("flag")]
        for r in rows["props"]:
            if r.get("flag"):
                continue
            key = r["key"]
            t = self._tick(key, r, fnt, P["text"], P["muted"])
            t["texts"] = r.get("texts")
            t["prop"] = r.get("prop")
            cells = [_tc(key + ".cb"), _tc(key + ".tl", "fill", pad=(4, 0, 0, 0), wrap=True)]
            if r["vals"]:
                boxes = {}
                for k in ("max", "min"):
                    v = r[k]
                    boxes[k] = self._entry(f"{key}.{k}", box_font, r["on"], "" if v is None else str(v))
                    cells.insert(-1, L.Cell(f"{key}.{k}", "right", pad=(4, 0, 0, 0)))
                t["boxes"] = boxes
                self.refs["props_boxes"][r["prop"]] = boxes
                self.rows["wire_prop"](boxes, r, t)
            kids.append(L.Row(key, cells, padl=8, padr=8, mt=1, mb=1, mid=True))
        kids += self._flag_rows(flags, fnt)
        box = L.Box("props", kids, pad=(1, 1, 1, 1), mt=8, mb=2)
        self.nodes["props.rows"] = kids[1:]
        return box

    def _flag_rows(self, flags, font):
        """The item flags under the properties, in columns of one width, read down the left column first."""
        cells = []
        room = max((self.measure_text(w, font) for r in flags for w in (r["text"], r["text"] + " only")), default=0) + 12
        for r in flags:
            t = self._tick(r["key"], r, font, self.P["text"], self.P["muted"])
            t["flag"], t["redraw"], t["drag"] = r["flag"], True, r.get("drag")     # drawn again: the word changes
            self._flag_mark(t, r)
            cells.append(L.Row(r["key"] + ".row", [_tc(r["key"] + ".cb"), _tc(r["key"] + ".tl", pad=(4, 0, 0, 0), width=room)]))
        return [L.Grid("flags", cells, padl=8, padr=8, mt=1, mb=1)]

    def _flag_mark(self, t, r):
        self.cv.itemconfigure(t["cb"], text={"any": "☐", "yes": "☑", "no": "☒"}[r["state"]])

    def _mods_box(self, rows):
        from ..pcpop import MOD_STRIPS, hd
        P = self.P
        self.rect("mods", P["bg"], outline=P.get("divider") or P["line"])
        kids, last = [], None
        fnt, box_font = (self.body, self._fz(10)), (self.body, 9)
        tier_font = (self.body, self._fz(9), "bold")
        tier_w = self.measure_text("000", tier_font)
        for r in rows["mods"]:
            g = r["g"]
            if g != last:
                last = g
                word = MOD_STRIPS[g] if g else " AND ".join(
                    w for w, k in (("IMPLICIT", False), ("AUGMENT", True))
                    if any(x["g"] == 0 and bool(x.get("augment")) == k for x in rows["mods"]))
                cells = self._strip(f"s{g}", hd(P, word), rows["vals"])
                kids.append(L.Row(f"s{g}", cells))
            key = r["key"]
            t = self._tick(key, r, fnt, r["on_fg"], r["off_fg"], can=r["can"])
            if t is not None and r.get("added"):
                self.cv.itemconfigure(t["cb"], text="✕", fill=P["text"])
                t["added"] = t["redraw"] = True
            cells = [_tc(key + ".cb")]
            if P.get("look") == "card":                 # owner, 5 Dec: your mods' tiers, as the listings show
                self.text(key + ".tier", r["tier"], tier_font, r["tier_col"])
                cells.append(_tc(key + ".tier", width=tier_w, pad=(4, 0, 0, 0)))
            if r["vals"]:
                from .cardrows import mod_box_values
                lo, hi, typed, _auto = mod_box_values(r["mod"])
                boxes = {}
                for k, v in (("max", hi), ("min", lo)):
                    boxes[k] = e = self._entry(f"{key}.{k}", box_font, r["on"], "" if v is None else f"{v:g}")
                    e.configure(highlightbackground=P["accent"] if typed else P["line"])
                    cells.append(L.Cell(f"{key}.{k}", "right", pad=(4, 0, 0, 0)))
                t["boxes"] = boxes
                self.rows["wire_mod"](boxes, r, t)
            if r["range"]:                              # card C: the tier's range beside the value
                self.text(key + ".rng", r["range"], (self.body, self._fz(9)), P["muted"])
                cells.append(_tc(key + ".rng", "right", pad=(8, 0, 4, 0), optional=True))
            col = [L.Row(key + ".tlrow", [_tc(key + ".tl", "fill", wrap=True)])]
            if r["only"]:                               # r211 owner: the tick sits under the text
                col.append(self._only(key, r))
            cells.append(L.Cell(key + ".col", "fill", box=L.Box(key + ".colbox", col), pad=(4, 0, 0, 0)))
            if t is not None:
                t["mod"] = r["mod"]
            kids.append(L.Row(key, cells, padl=8, padr=8, mt=1, mb=1))
        return L.Box("mods", kids, pad=(1, 1, 1, 1), mt=8, mb=2)

    def _only(self, key, r):
        """3.0.6 owner: right under a fractured or desecrated mod, a small tick to search it only as that."""
        o = r["only"]
        k = key + ".only"
        self.text(k + ".l", "└", (self.body, self._fz(9)), o["col"])
        t = self._tick(k, {"on": o["on"], "text": o["word"], "apply": o["apply"]}, (self.body, self._fz(9)),
                       o["col"], o["col"], box_font=(TICK_FONT, self._fz(9, tick=True)))
        self.cv.itemconfigure(t["cb"], fill=o["col"])
        t["redraw"] = True                              # it may tick its mod too: the card is filled again
        return L.Row(k, [_tc(k + ".l", pad=(0, 0, 4, 0)), _tc(k + ".cb", pad=(0, 0, 4, 0)),
                         _tc(k + ".tl", pad=(0, 0, 4, 0))])

    def measure_text(self, text, font):
        s = self._scratch
        self.cv.itemconfigure(s, text=text, font=font, width=0)
        x0, _y0, x1, _y1 = self.cv.bbox(s)
        return x1 - x0

    # ------------------------------------------------------------------ in place
    def _update_mods(self, rows):
        """Ticks, colors, the fold and the boxes from this fill's rows; nothing is made or deleted."""
        from ..pcpop import hd
        P = self.P
        self.rows = rows
        moved = False
        if rows.get("props") is not None:
            opened = rows["opened"]
            arrow = ("▾ " if opened else "▸ ") + hd(P, "BASE, PROPERTIES, AND FLAGS")
            moved = self.set_text("props.h.t", arrow) or moved
            moved = self.set_text("props.n", f"{rows['nset']} set") or moved
            for n in [self.nodes["props.h.min"], self.nodes["props.h.max"]] + self.nodes["props.rows"]:
                if n.hidden == opened:
                    n.hidden, moved = not opened, True
            if self.nodes["props.n"].hidden != opened:
                self.nodes["props.n"].hidden, moved = opened, True
            by_key = {r["key"]: r for r in rows["props"]}
            for t in self.ticks:
                r = by_key.get(t["key"])
                if r is not None:
                    t["apply"] = r.get("apply")
                    moved = self._set_tick(t, r["on"], boxes=(r.get("min"), r.get("max"))) or moved
                    if t.get("flag"):
                        t["drag"] = r.get("drag")
                        self.paint(t, r["on"])
                        self._flag_mark(t, r)
                        moved = self.set_text(t["key"] + ".tl", r["text"]) or moved
        by_key = {r["key"]: r for r in rows.get("mods") or ()}
        for t in self.ticks:
            r = by_key.get(t["key"])
            if r is not None:
                t["apply"] = r.get("apply")
                vals = None
                if t.get("boxes"):
                    from .cardrows import mod_box_values
                    lo, hi, typed, _a = mod_box_values(r["mod"])
                    vals = ("" if lo is None else f"{lo:g}", "" if hi is None else f"{hi:g}", typed)
                self._set_tick(t, r["on"], boxes=vals)
            elif t["key"].endswith(".only"):
                r = by_key.get(t["key"][:-5])
                if r is not None and r["only"]:
                    t["apply"] = r["only"]["apply"]
                    self._set_tick(t, r["only"]["on"])
        return moved

    def _set_tick(self, t, on, boxes=None):
        """A tick shows on or off; its boxes turn on or off and show this fill's values, except the one you are in."""
        moved = False
        if t["on"] != on or t.get("texts"):
            t["on"] = on
            moved = self.paint(t, on)
        for e, v in zip(((t.get("boxes") or {}).get(k) for k in ("min", "max")), boxes or ()):
            if e is None:
                continue
            want = "" if v is None or not on else str(v)
            try:
                if not on:                              # a gray box keeps what it showed, as before
                    e.configure(state="disabled")
                    continue
                e.configure(state="normal")
                if str(e) != str(e.focus_get() or "") and e.get() != want:
                    e.delete(0, "end")
                    e.insert(0, want)
            except (tk.TclError, KeyError):
                buglog.caught()
        if boxes and len(boxes) == 3 and t.get("boxes"):
            for e in t["boxes"].values():
                try:
                    e.configure(highlightbackground=self.P["accent"] if boxes[2] else self.P["line"])
                except tk.TclError:
                    buglog.caught()
        return moved

    def paint(self, t, on):
        """A tick's box and text show on or off, in place; -> True when its words changed."""
        P = t["P"]
        cv = self.cv
        if t.get("added"):                              # (its ✕ takes it off)
            return False
        try:
            cv.itemconfigure(t["cb"], text="☑" if on else "☐", fill=P["accent"] if on else t["fg"][1])
            if t["tl"] is not None:
                cv.itemconfigure(t["tl"], fill=t["fg"][0] if on else t["fg"][1])
                if t.get("texts"):
                    word = t["texts"][0 if on else 1]
                    return self.set_text(t["key"] + ".tl", word)
        except tk.TclError:
            buglog.caught()
        return False

    def shown_ticks(self):
        """The ticks on screen now: a folded part's ticks are left out."""
        return [t for t in self.ticks if t["key"] + ".cb" in self._shown]

    def tick_at(self, x_root, y_root):
        """The tick whose box or text room is under this screen point, or None."""
        cv = self.cv
        try:
            x = cv.canvasx(x_root - cv.winfo_rootx())
            y = cv.canvasy(y_root - cv.winfo_rooty())
        except tk.TclError:
            return None
        out = getattr(self, "_out", {})
        for t in self.shown_ticks():
            for part in (".cb", ".tl"):
                r = out.get(t["key"] + part)
                if r and r[0] <= x < r[2] and r[1] <= y < r[3]:
                    return t
        return None
