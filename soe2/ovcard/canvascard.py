"""Card C, the price check card on the Overlay, drawn as items on one canvas.

On Windows every Tk widget is a native window, and the card's 100 and more Labels and Frames were painted one by
one: a blink on the first draw, on a fold, on a new item, and lag on a resize. A canvas is one window, painted in
one step. Only the Min and Max boxes and the Item rarity dropdown stay real widgets, as window items on it.

Drawing contract:
- build() makes every item for an item once, hidden, then lays them out and shows them in one pass.
- update() changes texts, colors and states in place. A listing opened, a price arriving or more listings add or
  show only their own items; nothing else is made or deleted.
- relayout() places every item from the width alone (core/cardlayout.py). A resize asks for it once per idle
  turn with the newest width; text wraps through the canvas text item's width option.

Colors and sizes: ovcard/tokens.py and the card palette, as the Label card had them."""
import tkinter as tk
import tkinter.font as tkfont

from .. import buglog
from ..core import cardlayout as L
from . import tokens as T
from .cardlist import CardList
from .cardmods import CardMods

LP = 2                         # a Label's border and padding: the canvas text keeps the Label card's spacing
UNITS = ("div", "exalted", "chaos")
EDGE = 11                      # the frame's line, bevel room and padding, inside its 4 px margin


def split_price(text):
    """"≈ 7662 div" -> ("≈ 7662", "div"): the number and the currency word drawn apart."""
    head, _sp, tail = str(text).rpartition(" ")
    return (head, tail) if head and tail in UNITS else (str(text), "")


def tc(key, side="left", pad=(0, 0, 0, 0), **kw):
    """A layout cell for a text item: a Label's padding added round it."""
    return L.Cell(key, side=side, pad=tuple(p + LP for p in pad), **kw)


class CanvasCard(CardMods, CardList):
    """Card C on the canvas cv. app: the price check overlay, for the rows' callbacks."""

    def __init__(self, cv, P, app=None, tail_parent=None, opts_slot=None, beside=False):
        self.beside = beside
        self.cv, self.P, self.app = cv, P, app
        self.body = P.get("body") or P.get("font") or "Segoe UI"
        self.head = P.get("hfont") or self.body
        self.tail_parent, self.opts_slot, self.tail = tail_parent, opts_slot, None
        self.it, self.kind, self.txt, self.at, self.align = {}, {}, {}, {}, {}
        self.nodes, self._shown, self._wrapat, self._wrapset, self._mc = {}, set(), {}, {}, {}
        self.refs, self.ticks, self.boxes = {}, [], {}
        self.root = None
        self.key = self._item_id = self._sig = None
        self.open = {0}
        self.on_more = None
        self._width = self._tall = self._end = 0
        self._job = None
        self.layouts = 0
        self._fonts = {}
        self._scratch = cv.create_text(-9999, -9999, text="", anchor="nw", tags=("scratch",))
        self._by_item = {}             # canvas item -> its tick dict, or a listing's index
        cv.tag_bind("hand", "<Enter>", lambda *_e: self._cursor("hand2"))
        cv.tag_bind("hand", "<Leave>", lambda *_e: self._cursor(""))
        cv.tag_bind("tick", "<ButtonPress-1>", lambda *_e: self._on_tick("press"))
        cv.tag_bind("tick", "<B1-Motion>", lambda *e: self._on_tick("motion", *e))
        cv.tag_bind("tick", "<ButtonRelease-1>", lambda *_e: self._on_tick("release"))
        cv.tag_bind("lrow", "<Button-1>", lambda *_e: self._on_row())
        cv.tag_bind("lmore", "<Button-1>", lambda *_e: self.on_more and self.on_more())
        cv.tag_bind("fold", "<Button-1>", lambda *_e: self.rows["fold"]())

    # ------------------------------------------------------------------ items
    def _current(self):
        got = self.cv.find_withtag("current")
        return self._by_item.get(got[0]) if got else None

    def _on_tick(self, what, e=None):
        """One binding for every tick: a press flips the tick under the mouse; a drag crosses others."""
        start, over, end = self.rows["drag"]
        if what == "press":
            t = self._current()
            if isinstance(t, dict):
                start(t)
        elif what == "motion":
            if e is not None and hasattr(e, "x_root"):
                over(e.x_root, e.y_root)
        else:
            end(self.rows.get("rec"))

    def _on_row(self):
        i = self._current()
        if isinstance(i, int):
            self.flip(i)

    def _cursor(self, c):
        try:
            self.cv.configure(cursor=c)
        except tk.TclError:
            buglog.caught()

    def _new(self, key, kind, item, tags=()):
        if key in self.it:
            self.cv.delete(self.it[key])
        self.it[key], self.kind[key] = item, kind
        self._shown.discard(key)
        return item

    def text(self, key, text, font, fill, align="w", tags=(), wrap=False):
        anchor, justify = {"w": ("nw", "left"), "e": ("ne", "right"), "center": ("n", "center")}[align]
        item = self.cv.create_text(0, 0, text=text, font=font, fill=fill, anchor=anchor, justify=justify,
                                   state="hidden", tags=("card",) + tuple(tags))
        self.txt[key], self.align[key] = (text, font), (align, wrap)
        return self._new(key, "text", item)

    def set_text(self, key, text=None, fill=None):
        """A text changed in place; -> True when its size may have changed."""
        item = self.it.get(key)
        if item is None:
            return False
        kw = {}
        if fill is not None and self.cv.itemcget(item, "fill") != fill:
            kw["fill"] = fill
        moved = False
        if text is not None and self.txt[key][0] != text:
            kw["text"] = text
            self.txt[key] = (text, self.txt[key][1])
            moved = True
        if kw:
            self.cv.itemconfigure(item, **kw)
        return moved

    def rect(self, key, fill, outline="", at=None, tags=()):
        item = self.cv.create_rectangle(0, 0, 0, 0, fill=fill, outline=outline, width=1 if outline else 0,
                                        state="hidden", tags=("card",) + tuple(tags))
        if at:
            self.at[key] = at
        return self._new(key, "box" if outline else "bg", item)

    def image(self, key, img, at=None, tags=()):
        item = self.cv.create_image(0, 0, image=img or "", anchor="center", state="hidden",
                                    tags=("card",) + tuple(tags))
        if at:
            self.at[key] = at
        self._new(key, "image", item)
        self.refs.setdefault("_imgs", {})[key] = img
        return item

    def band(self, key, color, kind="band", at=None, over=0):
        """A picture as big as the box it is at, in a rarity's color (band.py). over: how far past both sides it runs."""
        item = self.cv.create_image(0, 0, anchor="nw", state="hidden", tags=("card",))
        if at:
            self.at[key] = at
        self.refs.setdefault("_bands", {})[key] = [color, kind, over, None, None]
        return self._new(key, "band", item)

    def _band_place(self, key, item, x0, y0, x1, y1):
        from .band import picture
        got = self.refs["_bands"][key]
        x0, x1 = round(x0) - got[2], round(x1) + got[2]
        size = (max(1, x1 - x0), max(1, round(y1 - y0)))
        if got[3] != size:
            got[3], got[4] = size, picture(self.cv, *size, got[0], got[1])
            self.cv.itemconfigure(item, image=got[4])
        self.cv.coords(item, x0, y0)

    def set_image(self, key, img):
        item = self.it.get(key)
        if item is not None and self.refs.get("_imgs", {}).get(key) is not img:
            self.cv.itemconfigure(item, image=img or "")
            self.refs["_imgs"][key] = img
            return True
        return False

    def window(self, key, widget, tags=()):
        item = self.cv.create_window(0, 0, window=widget, anchor="nw", state="hidden", tags=("card",) + tuple(tags))
        self.refs.setdefault("_wins", {})[key] = widget
        return self._new(key, "window", item)

    def sink(self, keys):
        """The backgrounds among these items under their texts, in the order they were made: an outer band
        stays under an inner one."""
        rects = [self.it[k] for k in keys if self.kind.get(k) in ("bg", "box", "band")]
        rest = [self.it[k] for k in keys if self.kind.get(k) not in ("bg", "box", "band")]
        if not rects or not rest:
            return
        low = min(rest)
        for r in rects:
            if r > low:
                self.cv.tag_lower(r, low)

    def drop(self, keys):
        """Deletes these items, and nothing else (a listing whose content changed)."""
        for k in list(keys):
            item = self.it.pop(k, None)
            if item is not None:
                self.cv.delete(item)
                self._by_item.pop(item, None)
            w = self.refs.get("_wins", {}).pop(k, None)
            if w is not None:
                w.destroy()
            for d in (self.kind, self.txt, self.at, self.align, self._wrapat, self._wrapset):
                d.pop(k, None)
            self._shown.discard(k)

    def font(self, px, bold=False, head=False, fam=None):
        return (fam or (self.head if head else self.body), -px) + (("bold",) if bold else ())

    def col(self, c):
        from ..pcpop import ink
        return ink(c, self.P["bg"])

    def mod_col(self, kind="explicit"):
        from ..style import MOD_COL
        return self.col(MOD_COL.get(kind, MOD_COL["explicit"]))

    # ------------------------------------------------------------------ measuring and placing
    def _tkfont(self, font):
        f = self._fonts.get(font)
        if f is None:
            f = self._fonts[font] = tkfont.Font(root=self.cv, font=font)
        return f

    def measure(self, key, avail):
        kind = self.kind.get(key)
        if kind == "text":
            text, font = self.txt[key]
            if avail is not None:                      # owner, 5 Dec: wraps at a word, never cut mid-word
                avail = max(avail, self._longest_word(text, font))
                self._wrapat[key] = avail
            ck = (text, font, avail if self.align[key][1] else None)
            got = self._mc.get(ck)
            if got is None:
                if not text:
                    got = (0, self._tkfont(font).metrics("linespace"))
                else:
                    s = self._scratch
                    self.cv.itemconfigure(s, text=text, font=font, width=ck[2] or 0)
                    x0, y0, x1, y1 = self.cv.bbox(s)
                    got = (x1 - x0, y1 - y0)
                if len(self._mc) > 4000:
                    self._mc.clear()
                self._mc[ck] = got
            return got
        if kind == "window":
            w = self.refs["_wins"][key]
            return self.refs["_winw"].get(key) or w.winfo_reqwidth(), w.winfo_reqheight()
        if kind == "image":
            img = self.refs.get("_imgs", {}).get(key)
            try:
                return (img.width(), img.height()) if img is not None else (0, 0)
            except tk.TclError:
                return 0, 0
        if kind in ("bg", "box") and key in self.refs.get("_sizes", {}):
            return self.refs["_sizes"][key]
        return 0, 0

    def _longest_word(self, text, font):
        ck = ("word", text, font)
        got = self._mc.get(ck)
        if got is None:
            f = self._tkfont(font)
            got = self._mc[ck] = max([f.measure(w) for w in str(text).split()] or [0]) + 2
        return got

    def relayout(self, width=None):
        """Every item placed for this width, in one pass; the scroll area is the card's height."""
        if self.root is None:
            return
        if width:
            self._width = width
        w = self._width or max(1, self.cv.winfo_width())
        self.layouts += 1
        out, end = L.layout(self.root, 0, w, self.measure)
        self._end = out.get("frame", (0, 0, 0, end))[3]
        self._stretch(out)
        self._out = out
        self._place(out)
        self.height = end
        try:
            self.cv.configure(scrollregion=(0, 0, w, max(end, 1)))
        except tk.TclError:
            buglog.caught()

    def _stretch(self, out):
        """Owner, 25 Dec 2026: the gold frame runs the whole height of its half, down to the bottom, however short the
        item is."""
        tall = self._tall or self.cv.winfo_height()
        for key, gap in (("frame", 4), ("root", 0)):
            r = out.get(key)
            if r is not None:
                out[key] = (r[0], r[1], r[2], max(self._end + 4 - gap, tall - gap))

    def _place(self, out):
        cv = self.cv
        for key, item in self.it.items():
            if self.kind[key] == "line":
                continue
            r = out.get(self.at.get(key, key))
            if r is None:
                if key in self._shown:
                    cv.itemconfigure(item, state="hidden")
                    self._shown.discard(key)
                continue
            kind = self.kind[key]
            x0, y0, x1, y1 = r
            if kind == "text":
                align, wrap = self.align[key]
                x = x0 if align == "w" else x1 if align == "e" else (x0 + x1) / 2
                cv.coords(item, x, y0)
                want = int(self._wrapat.get(key, 0)) if wrap else 0
                if self._wrapset.get(key) != want:
                    cv.itemconfigure(item, width=want)
                    self._wrapset[key] = want
            elif kind == "bg":
                cv.coords(item, x0, y0, x1, y1)
            elif kind == "box":
                cv.coords(item, x0, y0, x1 - 1, y1 - 1)
            elif kind == "image":
                cv.coords(item, (x0 + x1) / 2, (y0 + y1) / 2)
            elif kind == "band":
                self._band_place(key, item, x0, y0, x1, y1)
            elif kind == "window":
                cv.coords(item, x0, y0)
                if key in self.refs["_winw"]:
                    cv.itemconfigure(item, width=self.refs["_winw"][key])
            if key not in self._shown:
                cv.itemconfigure(item, state="normal")
                self._shown.add(key)
        self._brackets(out.get("frame"))

    def _brackets(self, r):
        """The frame's small corner brackets, 2 px, 7 px long, over its 1 px line."""
        if r is None:
            return
        x0, y0, x1, y1 = r[0], r[1], r[2] - 1, r[3] - 1
        n = 7
        pts = []
        for px, py, sx, sy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
            pts += [(px, py, px + sx * n, py), (px, py, px, py + sy * n)]
        for i, p in enumerate(pts):
            self.cv.coords(self.it[f"frame.b{i}"], *p)
            if f"frame.b{i}" not in self._shown:
                self.cv.itemconfigure(self.it[f"frame.b{i}"], state="normal")
                self._shown.add(f"frame.b{i}")

    def resized(self, width, tall=0):
        """The canvas is this wide and tall now: laid out again once, at the next idle turn, with the newest size."""
        self._pending, self._next_tall = width, tall
        if self._job is None:
            self._job = self.cv.after_idle(self.settle)

    def settle(self):
        self._job = None
        width, tall = getattr(self, "_pending", 0), getattr(self, "_next_tall", 0)
        moved, self._tall = tall != self._tall, tall
        if width > 1 and width != self._width:
            self.relayout(width)
        elif moved and self.root is not None:              # (only the frame is taller or shorter)
            self._stretch(self._out)
            for key in ("bgpanel", "frame"):
                x0, y0, x1, y1 = self._out[self.at.get(key, key)]
                self.cv.coords(self.it[key], x0, y0, x1 - (key == "frame"), y1 - (key == "frame"))
            self._brackets(self._out["frame"])

    def cancel(self):
        if self._job is not None:
            try:
                self.cv.after_cancel(self._job)
            except tk.TclError:
                buglog.caught()
            self._job = None

    # ------------------------------------------------------------------ public
    def show(self, item, listings, rows):
        """Draws this item. rows: the overlay's rows and callbacks, see pcpop._pcpop_rows. The same item with the
        same rows: changed in place."""
        sig = self.signature(item, rows)
        if item.get("id") != self._item_id:            # a new item: its cheapest listing starts open
            self._item_id, self.open = item.get("id"), {0}
        if sig != self._sig:
            self.build(item, listings, rows)
            self._sig = sig
        else:
            self.update(item, listings, rows)

    @staticmethod
    def signature(item, rows):
        """What the card's items are made for: a change here builds the card again, anything else changes in place."""
        props, mods = rows.get("props"), rows.get("mods") or ()
        ok = (item.get("modifiable") or (True, ""))[0]
        return (item.get("id"), item.get("rec"), item.get("name"), item.get("flags"), item.get("rarity_col"), ok,
                None if props is None else tuple(r["key"] for r in props), rows.get("rarity") is not None,
                tuple((id(r["mod"]), r["text"], r["tier"], r["range"], r["vals"], bool(r["only"]), r["can"],
                       r.get("added")) for r in mods), rows.get("vals"))

    def build(self, item, listings, rows):
        """Every item for this card, made hidden, then laid out and shown in one pass."""
        cv = self.cv
        self.cancel()
        cv.delete("card")
        for w in self.refs.get("_wins", {}).values():
            try:
                w.destroy()
            except tk.TclError:
                buglog.caught()
        self.it, self.kind, self.txt, self.at, self.align = {}, {}, {}, {}, {}
        self.nodes, self._shown, self._wrapat, self._wrapset = {}, set(), {}, {}
        self.refs, self.ticks, self.boxes = {"_imgs": {}, "_wins": {}, "_sizes": {}, "_winw": {}}, [], {}
        self._by_item = {}
        self._gclass = item.get("gclass") or ""
        P = self.P
        self.rect("bgpanel", P["bg"], at="root")
        self.rect("frame", T.BG_PANEL, outline=T.FRAME_LINE)
        for i in range(8):
            self._new(f"frame.b{i}", "line", cv.create_line(0, 0, 0, 0, fill=T.FRAME_TICK, width=2,
                                                             state="hidden", tags=("card",)))
        kids = self._parts(item, listings, rows)
        frame = L.Box("frame", kids, pad=(EDGE, 1, EDGE, EDGE), mt=4)
        self.root = L.Box("root", [frame, L.Rule("gap8", h=8)], pad=(4, 0, 4, 0))
        self._tail(item)
        self.update(item, listings, rows, built=True)
        self.sink(list(self.it))
        self.relayout()

    def _parts(self, item, listings, rows):
        """The card's parts from the top. beside: the listings have a pane of their own, listpane.ListPane."""
        kids = self._head(item) + self._mods_nodes(rows, item)
        return kids if self.beside else kids + [self._list_node(listings)]

    def update(self, item, listings, rows, built=False):
        moved = self._update_head(item)
        moved = self._update_mods(rows) or moved
        if not self.beside:
            moved = self._update_list(listings, item) or moved
        if moved and not built:
            self.relayout()

    # ------------------------------------------------------------------ the head
    def _head(self, item):
        """As the game and the trade site show an item: its name and base type in a band of its rarity's color, the
        item level and requirements in the middle under it, the picture at the left and the price at the right."""
        from .band import readable
        P = self.P
        rare = item.get("rarity_col") or "#c8c8c8"
        ink = readable(rare)
        self.band("titleband", rare, at="title", over=EDGE - 1)
        self.text("name", item.get("name") or "Item", self.font(T.NAME_PX, bold=True), ink, align="center", wrap=True)
        base = item.get("type_line") or ""
        self.text("type_line", base, self.font(T.NAME_PX_LONG), ink, align="center", wrap=True)
        title = L.Box("title", [L.Row("namerow", [tc("name", "fill", align="center", wrap=True)]),
                                L.Row("tl", [tc("type_line", "fill", align="center", wrap=True)], hidden=not base)],
                      pad=(0, 4, 0, 4))
        self.rect("pic", T.BG_CONTROL, outline=T.CONTROL_LINE)
        self.refs["_sizes"]["pic"] = (T.ICON_PX + 2, T.ICON_PX + 2)
        self.refs["pic"] = self.image("picimg", item.get("pic"), at="pic")
        self.text("price.num", "", self.font(T.PRICE_PX, bold=True), T.PRICE_NUM)
        self.text("price.unit", "", self.font(T.PRICE_PX, bold=True), T.PRICE_UNIT)
        self.image("price.cur", None)
        self.text("price.msg", "", self.font(T.BODY_PX), P["text"], align="e", wrap=True)
        self.text("price.basis", "", self.font(12), T.MUTED, align="e")
        self.text("type_meta", item.get("type_meta") or "", self.font(T.BODY_PX), T.MUTED, align="center", wrap=True)
        from ..pccard import flag_words
        flags = set(item.get("flags") or ())
        words = flag_words(flags, P)
        self.refs["flag_words"] = [self.text(f"flag{i}", w, (self.body, -12) + (("bold",) if b else ()), c)
                                   for i, (w, c, b) in enumerate(words)]
        ok, said = item.get("modifiable") or (True, "")
        self.refs["modflag"] = self.text("verdict", said, (self.body, -12, "bold"), T.GOOD if ok else T.CORRUPTED,
                                         align="center", wrap=True)
        self.refs.update(price=self.it["price.num"], price_unit=self.it["price.unit"], basis=self.it["price.basis"],
                         msg=self.it["price.msg"], name=self.it["name"])
        price = L.Box("pricebox", [
            L.Row("priceline", [L.Cell("price.cur", "right", pad=(4, 0, 0, 0)), tc("price.unit", "right", (4, 0, 0, 0)),
                                tc("price.num", "right")]),
            L.Row("pricemsg", [tc("price.msg", "right", wrap=True, maxw=150)]),
            L.Row("basisrow", [tc("price.basis", "right")])])
        self.nodes.update(priceline=price.children[0], pricemsg=price.children[1])
        typ = L.Box("typebox", [L.Row("tm", [tc("type_meta", "fill", align="center", wrap=True)])])
        self.band("div1", rare, "line", over=EDGE - 4)
        return [title,
                L.Row("strip", [L.Cell("pic", width=T.ICON_PX + 2, pad=(0, 0, 8, 0)),
                                L.Cell("price", "right", box=price), L.Cell("type", "fill", box=typ)], mt=6),
                L.Row("flagrow", [tc(f"flag{i}", pad=(4, 0, 4, 0)) for i in range(len(words))], center=True, mt=4,
                      hidden=not words),
                L.Row("verdictrow", [tc("verdict", "fill", align="center", wrap=True)], mt=0 if words else 4),
                L.Rule("div1", mt=4, mb=4)]

    def _update_head(self, item):
        msg = bool(item.get("msg"))
        moved = False
        if self.nodes["priceline"].hidden != msg or self.nodes["pricemsg"].hidden == msg:
            self.nodes["priceline"].hidden, self.nodes["pricemsg"].hidden = msg, not msg
            moved = True
        self.refs["_msg"] = msg
        if msg:
            moved = self.set_text("price.msg", item.get("price") or "", item.get("msg_ink") or self.P["text"]) or moved
        else:
            num, unit = split_price(item.get("price") or "")
            moved = self.set_text("price.num", num) or moved
            moved = self.set_text("price.unit", unit) or moved
            moved = self.set_image("price.cur", item.get("cur_img")) or moved
        moved = self.set_text("price.basis", item.get("basis") or "") or moved
        moved = self.set_text("type_meta", item.get("type_meta") or "") or moved
        if item.get("modifiable"):
            moved = self.set_text("verdict", item["modifiable"][1]) or moved
        if item.get("pic") is not None:                # the picture arrived after the build
            self.set_image("picimg", item["pic"])
        return moved

    def _tail(self, item):
        """Card C's fixed bottom above Search: the listing options, real dropdowns outside the canvas. Made again
        for a new item, as before; the old one goes once the new one is in."""
        holder = self.tail_parent
        if holder is None:
            return
        old = self.tail
        tail = tk.Frame(holder, bg=holder["bg"])
        tail.pack(fill="x", pady=(8, 0))
        slot = tk.Frame(tail, bg=tail["bg"])
        slot.pack(fill="x", pady=(8, 0))
        self.refs["opts_slot"] = slot
        if self.opts_slot:
            self.opts_slot(slot)
        self.tail = tail
        if old is not None:
            try:
                old.destroy()
            except tk.TclError:
                buglog.caught()

    def is_shown(self, widget):
        """Is this widget's window item on the card now? A folded part's boxes are not."""
        return any(w is widget and k in self._shown for k, w in self.refs.get("_wins", {}).items())

    def clear(self):
        """Every item and box of the card gone: another view takes the canvas."""
        self.cancel()
        self.cv.delete("card")
        for w in self.refs.get("_wins", {}).values():
            try:
                w.destroy()
            except tk.TclError:
                buglog.caught()
        self.it, self.refs, self._shown, self._sig, self.root = {}, {}, set(), None, None
        self.cv.delete(self._scratch)

    def items(self):
        """{key: item id} of every item on the card now (tests compare them)."""
        return dict(self.it)

