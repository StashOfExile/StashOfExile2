"""A list of item cards drawn on ONE canvas (3.0.6, Game Search). Only the cards in view are drawn - never one widget
per row - so thousands of rows stay fast. Each card: the item's picture when the app has one, the name in bold with
its kind pill beside it, the stats in an inset block, the properties as label / value pairs, a muted "Requires Level N", the mods or effects one per line
(numbers highlighted and bold), and tag chips in plain words. Data: gamecards.card(row)."""
import bisect
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

from . import gamecards
from .core import changemark, patchdiff
from .style import C
from .themes import mix, raw, self_painted, subscribe
from .ui import hitmark
from .ui.card_sections import CardSections, INSET_PAD
from .core import gs_sections

PAD = 14
ICON = 44
CLOSED_LINES = 3                                       # muted lines shown before more ›; stats all show


def side_by_side():
    """Game Search › Side by side (off by default): a changed entry's old and new lines in two columns."""
    from .config import SETTINGS
    return bool(SETTINGS.get("gs_side_by_side", False))


class CardList(CardSections, tk.Frame):
    def __init__(self, parent, bg, art=None, on_toggle=None, on_wiki=None, on_more=None, on_report=None):
        super().__init__(parent, bg=bg)
        self.bg, self.art, self.on_toggle, self.on_wiki, self.on_more = bg, art, on_toggle, on_wiki, on_more
        self.on_report = on_report                           # 3.3.0 owner: Report a Problem on a result
        self.sb = ttk.Scrollbar(self, orient="vertical", command=self._yview)
        self.sb.pack(side="right", fill="y")
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, yscrollcommand=self._sb_set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self_painted(self.canvas)                            # A134: it draws in the theme's own colors, below
        self._bg_role = next((k for k in ("panel2", "panel", "bg") if C[k].lower() == str(bg).lower()), "panel2")
        subscribe(lambda t: self._retheme(), owner=self.canvas)
        self.fonts = {
            "name": tkfont.Font(family="Segoe UI", size=13, weight="bold"),
            "kind": tkfont.Font(family="Segoe UI", size=9),
            "prop": tkfont.Font(family="Segoe UI", size=10),
            "propb": tkfont.Font(family="Segoe UI", size=10, weight="bold"),
            "line": tkfont.Font(family="Segoe UI", size=10),
            "num": tkfont.Font(family="Segoe UI", size=10, weight="bold"),
            "line_x": tkfont.Font(family="Segoe UI", size=10, overstrike=True),
            "num_x": tkfont.Font(family="Segoe UI", size=10, weight="bold", overstrike=True),
            "mark": tkfont.Font(family="Segoe UI", size=10, weight="bold"),
            "chip": tkfont.Font(family="Segoe UI", size=8),
            "link": tkfont.Font(family="Segoe UI", size=9, underline=True),
            "mono": tkfont.Font(family="Consolas", size=9),
        }
        self.bolds = {}
        self.rows, self.opened, self.more, self.terms = [], set(), 0, []
        self.patchview = None                                # a37: row -> its lines at the patch shown, or Compare
        self.tops, self.layouts, self.total, self.width = [], {}, 0, 0
        self.drawn = False
        self._hits = []
        self.canvas.bind("<Configure>", self._configure)
        self.canvas.bind("<Button-1>", self._click)
        self.canvas.bind("<Motion>", self._motion)
        for ev in ("<Button-3>", "<Button-2>", "<Control-Button-1>"):       # right click (Windows / Linux, macOS)
            self.canvas.bind(ev, self._menu)
        self._hooked = None
        self.bind("<Map>", lambda e: self._hook(), add="+")
        self.after_idle(self._hook)

    # ---------------------------------------------------------------- data
    def set_rows(self, rows, opened, more=0, terms=(), keep_scroll=False):
        y = self.canvas.yview()[0]
        self.rows, self.opened, self.more, self.terms = rows, opened, more, list(terms)
        self.layouts.clear()
        self._layout_all()
        self._redraw()
        self.canvas.yview_moveto(y if keep_scroll else 0)
        self._redraw()

    def refresh_art(self):
        """A picture arrived: lay out again (a card gets room for it) and redraw."""
        y = self.canvas.yview()[0]
        self.layouts.clear()
        self._layout_all()
        self.canvas.yview_moveto(y)
        self._redraw()

    def texts(self):
        """The words of every card (tests): name, kind, props, lines."""
        out = []
        for r in self.rows:
            c = gamecards.card(r)
            out += [r["n"], c["kind"], c["req"]] + [f"{a} {b}" for a, b in c["props"]] + c["lines"] + c["muted"] + c["chips"]
        return "\n".join(x for x in out if x)

    # ---------------------------------------------------------------- scrolling
    def _hook(self):
        top = self.winfo_toplevel()
        if self._hooked is top:
            return
        self._hooked = top
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            top.bind(ev, self._wheel, add="+")

    def _over_me(self, e):
        try:
            w = self.winfo_containing(e.x_root, e.y_root)
        except (tk.TclError, KeyError):
            return False
        while w is not None:
            if w is self:
                return True
            w = w.master
        return False

    def _wheel(self, e):
        if not self.winfo_exists() or not self._over_me(e) or self.total <= self.canvas.winfo_height():
            return
        step = (-1 if e.num == 4 else 1) if getattr(e, "num", None) in (4, 5) else (-1 if e.delta > 0 else 1)
        self.canvas.yview_scroll(step * 3, "units")
        self._redraw()

    def _yview(self, *a):
        self.canvas.yview(*a)
        self._redraw()

    def _sb_set(self, a, b):
        self.sb.set(a, b)

    def _configure(self, e):
        if abs(e.width - self.width) > 2:
            self.width = e.width
            self.layouts.clear()
            self._layout_all()
        self._redraw()

    # ---------------------------------------------------------------- layout
    def _bold(self, font):
        """The font in bold, for a found word."""
        got = self.bolds.get(str(font))
        if got is None:
            got = self.bolds[str(font)] = tkfont.Font(font=font)
            got.configure(weight="bold")
        return got

    def _hits_in(self, s):
        return gamecards.matches(s, self.terms) if self.terms else []

    def _width(self, s, font):
        """How wide a text draws, its found words marked: soe2/ui/hitmark.py"""
        hits = self._hits_in(s)
        return hitmark.width(s, hits, font, self._bold(font)) if hits else font.measure(s)

    def _wrap(self, text, font, width, numbers=False, index=False, mark=True):
        """-> [[(piece, is_number, x)]] lines that fit width; index=True adds each piece's number count, or None.
        mark: its found words are marked, so they take more room."""
        segs = gamecards.segments(text) if numbers else [(text, False)]
        words, n = [], -1
        for piece, isnum in segs:
            n += 1 if isnum else 0
            for i, w in enumerate(piece.split(" ")):
                words.append((w, isnum, n if isnum else None))
        lines, cur, x = [], [], 0
        space = font.measure(" ")
        for w, isnum, num in words:
            if w == "":
                continue
            f = self.fonts["num"] if isnum else font
            ww = self._width(w, f) if mark else f.measure(w)
            if cur and x + space + ww > width:
                lines.append(cur)
                cur, x = [], 0
            if cur:
                x += space
            cur.append((w, isnum, x, num) if index else (w, isnum, x))
            x += ww
        if cur:
            lines.append(cur)
        return lines

    def _layout_all(self):
        self.tops, y = [], 0
        for r in self.rows:
            self.tops.append(y)
            y += self._layout(r)["h"]
        self.more_y = y
        self.total = y + (36 if self.more else 0) + 8
        self.canvas.configure(scrollregion=(0, 0, max(self.width, 1), self.total))

    def _key(self, r):
        return r["n"] + "|" + r["g"] + "|" + (r.get("id") or r.get("t") or "")     # a modifier's tiers share a name

    def _layout(self, r):
        key = self._key(r)
        lay = self.layouts.get(key)
        if lay:
            return lay
        c = gamecards.card(r)
        opened = (r["n"] + "|" + r["g"]) in self.opened
        W = max(self.width, 400)
        img = self.art(r) if self.art else None
        x0 = PAD + (ICON + 10 if img else 0)
        right = W - PAD
        ops, hits, y = [], [], 12
        F = self.fonts
        sec = gs_sections.sections(r, c)                     # r225: the same sections on every row
        y = self._head(ops, hits, r, sec, x0, right, y)       # r223: name, kind tags, class › ascendancy
        state = {"y": y, "cut": False}

        def block_props():
            """The item's properties, then Requires Level: the item card order."""
            state["y"] = self._grid(ops, sec["base"], x0, right, state["y"])
            if sec["req"]:
                ops.append(("text", x0, state["y"] + 2, sec["req"], F["kind"], "muted", "nw", {}))
                state["y"] += F["kind"].metrics("linespace") + 6

        def block_details():
            state["y"] = self._grid(ops, sec["details"], x0, right, state["y"])

        def block_cols():
            """r75 owner: Old vs New side by side - each patch's lines under its league and version."""
            y = state["y"] + 2
            lo, old, ln, new = c["cols"]
            mid = x0 + (right - x0) // 2
            tops = []
            for cx, head, lines, w in ((x0, lo, old, mid - x0 - 12), (mid + 6, ln, new, right - mid - 6)):
                yy = y
                ops.append(("text", cx, yy, head, F["kind"], "accent", "nw", {}))
                yy += F["kind"].metrics("linespace") + 3
                for t in lines:
                    for row in self._wrap(t, F["line"], max(80, w), numbers=True):
                        for wd, isnum, px in row:
                            ops.append(("text", cx + px, yy, wd, F["num"] if isnum else F["line"],
                                        "steel" if isnum else "text", "nw", {}))
                        yy += F["line"].metrics("linespace") + 1
                    yy += 3
                tops.append(yy)
            state["y"], state["cut"] = max(tops) + 2, False

        pv = self.patchview(r) if self.patchview else None

        def block_lines():
            if pv and pv.get("rows") is not None:
                state["y"] = self._compare(ops, pv, x0, right, state["y"] + 2) + 2
                return
            if c.get("cols") and side_by_side():
                return block_cols()
            y = state["y"]
            if sec["base"] or sec["req"]:
                y += 2
            at, top = self._inset_open(ops), y                # r223: the stats in their own inset block
            y += INSET_PAD // 2 + 2
            shown_lines, muted_lines, cut = 0, 0, False      # r227 owner: stats never fold; muted words may
            lines = pv["lines"] if pv and pv.get("lines") is not None else sec["stats"]
            all_lines = [(t, "text") for t in lines] + [(t, "muted") for t in sorted(sec["muted"], key=lambda t: not changemark.of(t))]
            if pv and pv.get("note"):                     # Compare: no data for it at a picked version
                all_lines.append((pv["note"], "muted"))
            for i, (t, col) in enumerate(all_lines):
                slot = lines is sec["stats"] and i < sec["slots"]      # a rune's "Gloves:", muted before its stat
                kind = changemark.of(t) if col == "muted" else None    # "Changed in 1.0": its mark, its color, never cut
                if kind:
                    t, col = changemark.say(kind, t), f"{kind}_line"
                for ln in self._wrap(t, F["line"], right - x0 - 2 * INSET_PAD, 
                                     numbers=not kind and not t.startswith("Compared with "), mark=col == "text" and not slot):
                    if col == "muted" and not opened and muted_lines >= CLOSED_LINES:
                        cut = True
                        break
                    muted_lines += col == "muted"
                    for w, isnum, px in ln:
                        ops.append(("text", x0 + INSET_PAD + px, y, w, F["num"] if isnum else F["line"],
                                    "muted" if slot else "steel" if isnum and col == "text" else col, "nw", {"on": "inset"}))
                        slot = slot and not w.endswith(":")
                    y += F["line"].metrics("linespace") + 1
                    shown_lines += 1
                if cut:
                    break
                y += 3
            y = self._inset_close(ops, at, x0, right, top, y + INSET_PAD // 2) + (6 if shown_lines else 0)
            state["y"], state["cut"] = y, cut

        for fn in (block_props, block_lines, block_details):     # gs_sections.ORDER
            fn()
        y, cut = state["y"], state["cut"]
        # tags as chips
        c = {**c, "chips": [x for x in c["chips"] if x not in changemark.STATUS]}     # its mark says it
        chips = c["chips"] if opened else ([] if r.get("db") else c["chips"][:6])    # (a database row: its tags on open)
        if chips:
            y += 4
            cx, cy = x0, y
            for ch in chips:
                cw = F["chip"].measure(ch) + 14
                if cx + cw > right and cx > x0:
                    cx, cy = x0, cy + 22
                ops.append(("chip", cx, cy, cx + cw, cy + 18, ch, F["chip"], {}))
                cx += cw + 6
            y = cy + 22
        if opened and r.get("db"):
            y += 2
            v = r.get("v")
            ops.append(("text", x0, y, f"Source: {r['src']} · " + (f"Game {v}" if v and v != "none" else "no game version in the file"),
                        F["kind"], "muted", "nw", {}))
            y += F["kind"].metrics("linespace") + 1
            y += 2                                            # (the row id is in the right-click menu, not on the card)
        expandable = cut or opened or len(c["chips"]) > 6 or (r.get("db") and bool(c["chips"]))
        if expandable:
            label = "less ‹" if opened else "more ›"
            ww = F["link"].measure(label)
            ops.append(("text", x0, y + 2, label, F["link"], "accent", "nw", {}))
            hits.append((x0, y, x0 + ww + 6, y + 20, ("toggle", r["n"] + "|" + r["g"])))
            y += 24
        y = max(y, 10 + ICON + 6 if img else y) + 8
        if img:
            ops.append(("image", PAD, 12, img))
        ops.append(("rule", 0, y - 1, W, y - 1))
        lay = {"h": y, "ops": ops, "hits": hits}
        self.layouts[key] = lay
        return lay

    # pm-1215-121, Worm: one legend over Compare instead of a word on every line; each line keeps its symbol and color
    MARK, LEGEND, BAND = changemark.MARK, changemark.LEGEND, changemark.BAND
    # A95, Worm, 19 Dec: what a row's two sides look like. Added: the new line green. Removed: the old line red and
    # struck. Changed: the old numbers that moved struck, the new ones on a filled box. The word beside it says which.
    SIDE = {"added": (None, "green"), "removed": ("red", None)}
    STACK_BELOW = 260                                        # a column narrower than this: A over B
    # A97, Worm, 20 Dec ("Option A for sure, way better", from his UI references): each patch in its own panel with
    # its name on a strip, rows lined up across, a band of the row's color behind each added, removed or changed
    # line, the symbol in the gap between the panels. Narrow: the two panels stacked, the symbol at each line's left.
    GAP = 34                                                 # px between the two panels, the symbols' column

    def _put_lines(self, ops, text, x, y, width, colour="text", strike=False, moved=None, boxed=False, band=None):
        """One line of a column, wrapped, its numbers bold -> the y under it. strike: the whole line struck. moved:
        the numbers, counted in order, that changed: struck when not boxed, else on a filled box. band: a color key
        filled behind each wrapped piece of the line (A97)."""
        F = self.fonts
        lh = F["line"].metrics("linespace")
        for row in self._wrap(text, F["line"], max(80, width), numbers=True, index=True, mark=colour == "text") or [[]]:
            if band and row:
                wd, isnum, px, _n = row[-1]
                end = px + self._width(wd, F["num"] if isnum else F["line"])
                ops.append(("box", x - 4, y - 1, x + end + 4, y + lh + 1, band))
            for wd, isnum, px, num in row:
                hot = moved is not None and num in moved
                f = (F["num_x"] if strike or (hot and not boxed) else F["num"]) if isnum else (F["line_x"] if strike else F["line"])
                c = colour
                if hot and boxed:
                    ops.append(("box", x + px - 2, y, x + px + f.measure(wd) + 2, y + lh, "accent"))
                    c = "bg"
                elif hot:
                    c = "muted"
                elif isnum and colour == "text":
                    c = "steel"
                ops.append(("text", x + px, y, wd, f, c, "nw", {"on": band or "panel_fill"}))
            y += lh + 1
        return y

    def _side(self, ops, kind, text, other, x, y, width, new_side):
        """One side of a Compare row, marked by what the newer patch did to it -> the y under it."""
        if not text:
            return self._put_lines(ops, "—", x, y, width, "muted")
        band = self.BAND.get(kind)
        if kind == "changed":
            mo, mn = patchdiff.moved_numbers(other if new_side else text, text if new_side else other)
            return self._put_lines(ops, text, x, y, width, moved=mn if new_side else mo, boxed=new_side, band=band)
        old_c, new_c = self.SIDE.get(kind, (None, None))
        c = new_c if new_side else old_c
        return self._put_lines(ops, text, x, y, width, c or "text", strike=kind == "removed", band=band)

    def _compare(self, ops, pv, x0, right, y):
        """a37 Compare, A97 look: the legend, then "<Patch A>" and "<Patch B>" each in its own panel, rows lined up.
        Narrow, as in the Drawer: A's panel over B's. -> the y under it."""
        F = self.fonts
        ha, hb = pv["heads"]
        if any(r[0] in self.MARK for r in pv["rows"]):
            lx = x0
            for word, colour in self.LEGEND:
                ops.append(("text", lx, y, word, F["mark"], colour, "nw", {}))
                lx += F["mark"].measure(word) + 18
            y += F["mark"].metrics("linespace") + 8
        colw = (right - x0 - self.GAP) // 2
        if colw - 16 < self.STACK_BELOW:
            gut = max(F["mark"].measure(w) for w, _c in self.MARK.values()) + 10
            for head, side in ((ha, 1), ("vs " + hb, 2)):
                y = self._panel(ops, head, x0, right, y, side == 2, [
                    (row[0], row[side], row[3 - side]) for row in pv["rows"] if row[side]], gut) + 8
            return y
        xa, xb = x0, x0 + colw + self.GAP
        at = len(ops)
        ops.append(None)                                     # the panels' fills, sized once the rows are laid out
        ops.append(None)
        ys = self._strip(ops, ha, xa, xa + colw, y, False)
        self._strip(ops, hb, xb, xb + colw, y, True)
        y0, y = y, ys
        for kind, a, b in pv["rows"]:
            ya = self._side(ops, kind, a, b, xa + 10, y + 4, colw - 20, False)
            yb = self._side(ops, kind, b, a, xb + 10, y + 4, colw - 20, True)
            sym, colour = self.MARK.get(kind, ("", "muted"))
            if sym:
                ops.append(("text", xa + colw + self.GAP // 2, y + 4, sym, F["mark"], colour, "n", {}))
            y = max(ya, yb) + 4
            ops.append(("rule", xa, y, xa + colw, y))
            ops.append(("rule", xb, y, xb + colw, y))
        ops[at] = ("frame", xa, y0, xa + colw, y, "panel_fill")
        ops[at + 1] = ("frame", xb, y0, xb + colw, y, "panel_fill")
        return y + 4

    def _strip(self, ops, head, x1, x2, y, newer):
        """A panel's name strip -> the y under it."""
        F = self.fonts
        h = F["kind"].metrics("linespace") + 10
        ops.append(("box", x1 + 1, y + 1, x2, y + h, "strip"))
        ops.append(("text", x1 + 10, y + 5, head, F["kind"], "accent" if newer else "text", "nw", {}))
        return y + h

    def _panel(self, ops, head, x1, x2, y, newer, rows, gut):
        """One stacked panel: its strip, then its lines, each with its symbol at the left -> the y under it."""
        F = self.fonts
        at = len(ops)
        ops.append(None)
        y0, y = y, self._strip(ops, head, x1, x2, y, newer)
        for kind, text, other in rows:
            sym, colour = self.MARK.get(kind, ("", "muted"))
            if (kind == "added" and not newer) or (kind == "removed" and newer):
                sym = ""
            if sym:
                ops.append(("text", x1 + 8, y + 4, sym, F["mark"], colour, "nw", {}))
            y = self._side(ops, kind, text, other, x1 + 8 + gut, y + 4, x2 - x1 - 16 - gut, newer) + 4
            ops.append(("rule", x1, y, x2, y))
        ops[at] = ("frame", x1, y0, x2, y, "panel_fill")
        return y

    # ---------------------------------------------------------------- drawing
    def _retheme(self):
        with raw():
            self.canvas.configure(bg=C[self._bg_role])
        self._redraw()

    def _redraw(self):
        """A134 owner, "make sure it updates for all themes": every color here is the theme's own or mixed from it, so
        it goes to Tk as it is. Toned a second time, a light theme's stat blocks came out dark with dark text."""
        with raw():
            self._draw()

    def _draw(self):
        cv = self.canvas
        cv.delete("all")
        self._hits = []
        if not self.rows and not self.more:
            return
        top = cv.canvasy(0)
        bottom = top + max(cv.winfo_height(), 200)
        i = max(0, bisect.bisect_right(self.tops, top) - 1)
        col = {"text": C["text"], "muted": C["muted"], "accent": C["accent"], "steel": C["steel"], "green": C["green"],
               "red": C["red"], "bg": C["bg"]}
        ground = str(cv.cget("bg") or C["bg"])                # A97: Compare's panels, strips and bands, from the roles
        col.update({"panel_fill": mix(ground, C["text"], 0.04), "strip": mix(ground, C["text"], 0.10),
                    "inset": mix(ground, C["bg"], 0.6), "ground": ground})
        for kind, (_sym, ck) in changemark.MARK.items():      # its fill, and its words on that fill and on the inset
            col[changemark.BAND[kind]] = band = mix(ground, C[ck], changemark.MIX[kind])
            col[f"{kind}_on_band"] = changemark.legible(C[ck], band, C["text"])
            col[f"{kind}_line"] = changemark.legible(C[ck], col["inset"], C["text"])
        self._imgs = []
        while i < len(self.rows) and self.tops[i] <= bottom:
            r, ty = self.rows[i], self.tops[i]
            lay = self._layout(r)
            for op in lay["ops"]:
                k = op[0]
                if k == "text":
                    _k, x, y, s, f, c, anchor, o = op
                    self._text(cv, x, ty + y, s, f, col[c], anchor, c in ("text", "steel") and col[o.get("on", "ground")])
                elif k == "chip":
                    _k, x1, y1, x2, y2, s, f, _o = op
                    cv.create_rectangle(x1, ty + y1, x2, ty + y2, fill=C["panel"], outline=C["line"])
                    cv.create_text((x1 + x2) / 2, ty + (y1 + y2) / 2, text=s, font=f, fill=C["muted"])
                elif k == "image":
                    _k, x, y, im = op
                    cv.create_image(x, ty + y, image=im, anchor="nw")
                    self._imgs.append(im)
                elif k == "box":
                    _k, x1, y1, x2, y2, c = op
                    cv.create_rectangle(x1, ty + y1, x2, ty + y2, fill=col[c], outline="")
                elif k == "frame":                           # A97: a Compare panel, its fill and a thin line round it
                    _k, x1, y1, x2, y2, c = op
                    cv.create_rectangle(x1, ty + y1, x2, ty + y2, fill=col[c], outline=C["line"])
                elif k == "rule":
                    _k, x1, y1, x2, y2 = op
                    cv.create_line(x1, ty + y1, x2, ty + y2, fill=C["line"])
            for x1, y1, x2, y2, act in lay["hits"]:
                self._hits.append((x1, ty + y1, x2, ty + y2, act))
            i += 1
        if self.more:
            n = min(60, self.more)
            s = f"Show {n} more"
            w = self.fonts["link"].measure(s)
            y = self.more_y + 8
            cv.create_text(PAD, y, text=s, font=self.fonts["link"], fill=C["accent"], anchor="nw")
            self._hits.append((PAD, y, PAD + w, y + 20, ("more", None)))

    def _text(self, cv, x, y, s, f, fill, anchor, on):
        """One piece of text, its found words marked: soe2/ui/hitmark.py. on: the color under it, or False for text
        that is never marked. A tag has its own box, so its words aren't."""
        hits = self._hits_in(s) if on and anchor == "nw" and f is not self.fonts["kind"] else []
        if hits:
            hitmark.draw(cv, x, y, s, hits, f, self._bold(f), fill, hitmark.color(on))
        else:
            cv.create_text(x, y, text=s, font=f, fill=fill, anchor=anchor)

    def _at(self, e):
        x, y = self.canvas.canvasx(e.x), self.canvas.canvasy(e.y)
        for x1, y1, x2, y2, act in self._hits:
            if x1 <= x <= x2 and y1 <= y <= y2:
                return act
        return None

    def row_at(self, e):
        """The row under a mouse event (canvas coordinates), or None."""
        y = self.canvas.canvasy(e.y)
        i = bisect.bisect_right(self.tops, y) - 1
        if 0 <= i < len(self.rows) and y < self.tops[i] + self._layout(self.rows[i])["h"]:
            return self.rows[i]
        return None

    def _menu(self, e):
        """Right click on a card: Report a Problem; on a database card also copy its row id (for gamedb_hide.json)."""
        r = self.row_at(e)
        if not r or not (self.on_report or (r.get("db") and r.get("id"))):
            return
        from .listkit import _menu
        m = _menu(self.canvas)
        if self.on_report:
            m.add_command(label="Report a Problem…", command=lambda: self.on_report(r))
        if r.get("db") and r.get("id"):
            m.add_command(label="Copy id for the hide list", command=lambda: self.copy_id(r["id"]))
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def copy_id(self, rid):
        self.clipboard_clear()
        self.clipboard_append(rid)

    def _click(self, e):
        act = self._at(e)
        if not act:
            return
        kind, arg = act
        if kind == "toggle" and self.on_toggle:
            self.on_toggle(arg)
        elif kind == "wiki" and self.on_wiki:
            self.on_wiki(arg)
        elif kind == "more" and self.on_more:
            self.on_more()

    def _motion(self, e):
        self.canvas.config(cursor="hand2" if self._at(e) else "")
