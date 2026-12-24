"""Framed Overlay styles: six looks that differ in outline, layout, buttons and lettering, not only in color.

  bloodsteel  dark steel posts with a red inlay, tools in square sockets, one steel button
  warplate    red lacquer in a bone frame with cut corners, the Session on top, tools as red plates
  muster      a side rail and tiles, each value on its own plate, the campaign as a gold and red bar
  gilt        a bright gold name plate wider than the page under it, centered lettering, no boxes
  ledger      flat and purple, two windows: Campaign and Tools
  bastion     cold cut stone with battlements on top, tools as stone blocks

Everything is drawn here with Pillow at 3x and scaled down; no image files. No curls or ornaments, and no round red or
blue gems: nothing may read as a life or mana orb. The Name badge is in every layout.

GGG ToS: looks only - nothing here touches the game."""
import random
import tkinter as tk
from tkinter import font as tkfont

from .fonts import family

SS = 3
STYLES = {"bloodsteel": "Bloodsteel", "warplate": "Warplate", "muster": "Muster", "gilt": "Gilt", "ledger": "Ledger",
          "bastion": "Bastion"}
BADGE = "STASH OF EXILE 2"
KEY = "#010101"                    # the window's see-through color, outside a shape that isn't a box
TOOLS = (("Notes", "note"), ("Calc", "calc"), ("Stopwatch", "clock"), ("Regex", "regex"),
         ("Rates", "trend"), ("Vendor", "cart"), ("Links", "link"), ("App", "grid"))
MORE_ICONS = {
    "calc": '<rect x="6" y="4" width="12" height="16"/><path d="M9 8h6M9 12h1M14 12h1M9 16h1M14 16h1"/>',
    "cart": '<path d="M3 5h3l2.5 10h9L20 8H7"/><circle cx="10" cy="19" r="1.3"/><circle cx="16" cy="19" r="1.3"/>',
    "link": '<rect x="3" y="9" width="10" height="6"/><rect x="11" y="9" width="10" height="6"/>',
    "lock": '<rect x="6" y="11" width="12" height="9"/><path d="M8.5 11V8a3.5 3.5 0 0 1 7 0v3"/>',
    "pause": '<path d="M9 6v12M15 6v12"/>',
}


def rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) if isinstance(c, str) else tuple(c)


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Art:
    """A picture drawn in 1080p px; k scales it to the game, SS smooths it."""

    def __init__(self, w, h, k):
        from PIL import Image, ImageDraw
        self.w, self.h, self.k = w, h, k
        self.s = SS * k
        self.im = Image.new("RGBA", (round(w * self.s), round(h * self.s)), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def p(self, v):
        return round(v * self.s)

    def pts(self, pts):
        return [(self.p(x), self.p(y)) for x, y in pts]

    def poly(self, pts, fill):
        self.d.polygon(self.pts(pts), fill=rgb(fill) + (255,))

    def box(self, x0, y0, x1, y1, fill):
        self.d.rectangle((self.p(x0), self.p(y0), self.p(x1) - 1, self.p(y1) - 1), fill=rgb(fill) + (255,))

    def line(self, x0, y0, x1, y1, col, w=1.0):
        p = self.p
        if y0 == y1:
            self.d.rectangle((p(x0), p(y0), p(x1) - 1, p(y0) + max(1, p(w)) - 1), fill=rgb(col) + (255,))
        elif x0 == x1:
            self.d.rectangle((p(x0), p(y0), p(x0) + max(1, p(w)) - 1, p(y1) - 1), fill=rgb(col) + (255,))
        else:
            self.d.line(self.pts([(x0, y0), (x1, y1)]), fill=rgb(col) + (255,), width=max(1, p(w)))

    def grad(self, pts, cols, across=False):
        """Fill a shape with a blend of cols, top to bottom or left to right."""
        from PIL import Image, ImageDraw
        P = self.pts(pts)
        x0, x1 = min(a for a, _ in P), max(a for a, _ in P)
        y0, y1 = min(b for _, b in P), max(b for _, b in P)
        n = max(1, (x1 - x0) if across else (y1 - y0))
        strip = Image.new("RGB", (n, 1))
        for i in range(n):
            t = i / max(1, n - 1) * (len(cols) - 1)
            j = min(int(t), len(cols) - 2) if len(cols) > 1 else 0
            strip.putpixel((i, 0), mix(cols[j], cols[min(j + 1, len(cols) - 1)], t - j))
        if not across:
            strip = strip.transpose(Image.Transpose.ROTATE_270)
        fill = strip.resize((max(1, x1 - x0), max(1, y1 - y0)))
        m = Image.new("L", self.im.size, 0)
        ImageDraw.Draw(m).polygon(P, fill=255)
        full = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
        full.paste(fill, (x0, y0))
        full.putalpha(m)
        self.im.alpha_composite(full)

    def edge(self, pts, lit, shade, w=1.0):
        """A beveled outline: lit on sides that face up or left, shaded on the others."""
        P = list(pts)
        for (x0, y0), (x1, y1) in zip(P, P[1:] + P[:1]):
            dx, dy = x1 - x0, y1 - y0
            up = dx > 0 or (dx == 0 and dy < 0)
            if dx == 0 or dy == 0:                            # straight: inside the outline, no overhang at the corners
                off = self.p(w) / self.s
                bx0, bx1, by0, by1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
                if dy == 0:
                    by0, by1 = (by0, by0 + off) if up else (by0 - off, by0)
                else:
                    bx0, bx1 = (bx0, bx0 + off) if up else (bx0 - off, bx0)
                self.box(bx0, by0, max(bx1, bx0 + off), max(by1, by0 + off), lit if up else shade)
                continue
            self.d.line(self.pts([(x0, y0), (x1, y1)]), fill=rgb(lit if up else shade) + (255,),
                        width=max(1, self.p(w)), joint="curve")

    def grain(self, box, amount, seed=3, share=9):
        """Fine metal or stone grain inside box."""
        rnd = random.Random(seed)
        px = self.im.load()
        x0, y0, x1, y1 = (self.p(v) for v in box)
        x1, y1 = min(x1, self.im.width), min(y1, self.im.height)
        for _ in range(max(0, (x1 - x0) * (y1 - y0) // share)):
            x, y = rnd.randrange(x0, x1), rnd.randrange(y0, y1)
            r, g, b, a = px[x, y]
            if a:
                n = rnd.randint(-amount, amount)
                px[x, y] = tuple(max(0, min(255, v + n)) for v in (r, g, b)) + (a,)

    def icon(self, name, cx, cy, size, col):
        from . import lineicons as L
        for n, svg in MORE_ICONS.items():
            L.ICONS.setdefault(n, svg)
        px = max(8, round(size * self.k)) * SS
        ic = L.image(name, px, "#%02x%02x%02x" % rgb(col), stroke=1.7).convert("RGBA")
        self.im.alpha_composite(ic, (max(0, self.p(cx) - ic.width // 2), max(0, self.p(cy) - ic.height // 2)))

    def gear(self, cx, cy, size, col, middle="#0c0a08"):
        from .gearicon import hole, outline
        r = size / 2
        self.poly(outline(cx, cy, r), col)
        h = hole(r)
        self.d.ellipse((self.p(cx - h), self.p(cy - h), self.p(cx + h), self.p(cy + h)), fill=rgb(middle) + (255,))

    def shape(self):
        """The finished picture on the see-through key: Tk cuts a window along one color, so the outline is hard."""
        from PIL import Image, ImageChops
        im = self.im.resize((round(self.w * self.k), round(self.h * self.k)), Image.LANCZOS)
        cut = im.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
        flat = Image.new("RGB", im.size, rgb(KEY))
        body = im.convert("RGB")
        hole = [ImageChops.difference(c, Image.new("L", im.size, v)).point(lambda n: 0 if n else 255)
                for c, v in zip(body.split(), rgb(KEY))]
        hole = ImageChops.multiply(ImageChops.multiply(hole[0], hole[1]), hole[2])
        body.paste((2, 2, 2), (0, 0), hole)                  # a pixel in the key's own color would be a hole
        flat.paste(body, (0, 0), cut)
        return flat


def cut_box(x0, y0, x1, y1, c):
    """A box with its four corners cut off straight."""
    return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]


def square(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


class Page:
    """One Overlay window's content: the picture under it, then Tk text. Sizes are 1080p px."""

    def __init__(self, cv, k):
        self.cv, self.k, self.words, self.art, self.sizes = cv, k, [], None, {}

    def font(self, fam, size, bold=False):
        return (fam if fam == "Segoe UI" else family(fam), -max(9, round(size * self.k)), "bold" if bold else "normal")

    def face(self, s, fam, size):
        """Marcellus draws 1 as I and 0 as O: a text with digits takes Cinzel's."""
        if fam == "Marcellus" and any(c.isdigit() for c in s):
            return "Cinzel", size * .9
        return fam, size

    def wide(self, s, fam, size, bold=False):
        if self.face(s, fam, size)[0] != fam:
            fam, size, bold = "Cinzel", size * .9, True
        key = (s, fam, round(size * self.k * 2), bold)
        if key not in self.sizes:                            # as drawn: Font.measure can come out a few px short
            it = self.cv.create_text(0, 0, text=s, font=self.font(fam, size, bold), anchor="nw")
            x0, _y0, x1, _y1 = self.cv.bbox(it) or (0, 0, 0, 0)
            self.cv.delete(it)
            self.sizes[key] = x1 - x0 - 1
        return self.sizes[key] / self.k

    def text(self, x, y, s, fam, size, col, anchor="w", bold=False, room=None, low=10):
        """Text that never runs past room: it shrinks to low px, then ends in an ellipsis."""
        while room and size > low and self.wide(s, fam, size, bold) > room:
            size -= 0.5
        while room and len(s) > 2 and self.wide(s, fam, size, bold) > room:
            s = s[:-2].rstrip() + "…"
        wide = self.wide(s, fam, size, bold)
        if self.face(s, fam, size)[0] != fam:
            fam, size, bold = "Cinzel", size * .9, True
        c = col if isinstance(col, str) else "#%02x%02x%02x" % tuple(col)
        it = self.cv.create_text(round(x * self.k), round(y * self.k), text=s, fill=c, anchor=anchor,
                                 font=self.font(fam, size, bold), tags=("word",))
        self.words.append((it, s))
        return wide

    def show(self, art):
        from PIL import ImageTk
        self.art = ImageTk.PhotoImage(art.shape(), master=self.cv)
        self.cv.create_image(0, 0, image=self.art, anchor="nw", tags=("art",))
        self.cv.tag_lower("art")
        self.cv.configure(width=self.art.width(), height=self.art.height())


LONGEST = {"state": "CAMPAIGN", "clock": "12:47 AM", "step": "Talk to the Hooded One", "next": "then the Mausoleum",
           "at": "16 / 16", "part": 1.0, "zone": "Cemetery of the Eternals", "you": "Level 99 · 9 under", "got": "Points 24 / 24",
           "session": "10:00:00", "button": "PAUSE SESSION", "on": "Stopwatch"}
SAMPLE = {"state": "CAMPAIGN", "clock": "10:47 AM", "step": "Hand in quests, check boots", "next": "then your waypoint",
          "at": "2 / 16", "part": 2 / 16, "zone": "Clearfell Encampment", "you": "Level 34 · 3 under", "got": "Points 3 / 24",
          "session": "6:17:10", "button": "PAUSE SESSION", "on": "Rates"}


# ------------------------------------------------------------------------------------------------ Bloodsteel
class Bloodsteel:
    IRON = ("#a8a5a0", "#7c7975", "#565451", "#34332f", "#1a1918", "#0c0c0c")
    RED = ("#2e0608", "#560e12", "#7e191d", "#a83034")
    TEXT, SOFT, HEAD, LIT, WARN = "#e6dcc4", "#a89e8a", "#cfa45e", "#ffd9a0", "#efb060"
    FAM, BODY = "Cinzel", "Marcellus"

    def slab(self, a, x0, y0, x1, y1, cols=None):
        q = square(x0, y0, x1, y1)
        a.grad(q, cols or (self.IRON[2], self.IRON[3], self.IRON[4]))
        a.edge(square(x0 + .5, y0 + .5, x1 - 1, y1 - 1), self.IRON[1], self.IRON[5])

    def body(self, a, x0, y0, x1, y1):
        a.box(x0, y0, x1, y1, self.IRON[5])
        a.box(x0 + 1.5, y0 + 1.5, x1 - 1.5, y1 - 1.5, self.RED[2])
        a.grad(square(x0 + 3, y0 + 3, x1 - 3, y1 - 3), ("#171314", "#0b0909"))

    def post(self, a, x0, y0, x1, y1):
        a.grad(square(x0, y0, x1, y1), (self.IRON[4], self.IRON[1], self.IRON[0], self.IRON[2], self.IRON[4]), across=True)
        m = (x0 + x1) / 2
        a.box(m - 3, y0 + 9, m + 3, y1 - 9, self.IRON[5])
        a.grad(square(m - 2, y0 + 10, m + 2, y1 - 10), (self.RED[1], self.RED[3], self.RED[1]), across=True)

    def socket(self, a, x, y, s, on):
        a.box(x, y, x + s, y + s, self.IRON[5])
        a.grad(square(x + 1, y + 1, x + s - 1, y + s - 1), ("#0a0909", "#232020") if not on else ("#3a0c0e", "#7a1a1e"))
        a.edge(square(x + 1, y + 1, x + s - 1.5, y + s - 1.5), self.LIT if on else self.IRON[2], self.LIT if on else self.IRON[4])

    def panel(self, p, d):
        W, H = 300, 436
        a = Art(W, H, p.k)
        a.box(6, 40, W - 6, H - 50, self.IRON[5])            # (no game showing between the posts and the page)
        self.post(a, 4, 40, 20, H - 50)
        self.post(a, W - 20, 40, W - 4, H - 50)
        self.body(a, 22, 42, W - 22, H - 52)
        self.slab(a, 0, 0, W, 40)
        self.slab(a, 0, H - 52, W, H)
        a.grain((0, 0, W, 40), 9)
        a.grain((0, H - 52, W, H), 9, 5)
        a.box(10, 7, W - 10, 33, self.IRON[5])
        a.gear(W - 42, 20, 13, self.SOFT)
        a.icon("lock", W - 22, 20, 15, self.SOFT)
        for y in (120, 206, 256):
            a.line(34, y, W - 34, y, self.RED[2])
        L, R = 36, W - 36
        for i, (n, ic) in enumerate(TOOLS):
            x, y = 38 + (i % 4) * 60, 264 + (i // 4) * 58
            self.socket(a, x, y, 36, n == d["on"])
            a.icon(ic, x + 18, y + 18, 20, self.LIT if n == d["on"] else self.TEXT)
        self.button(a, 26, H - 42, W - 26, H - 10)
        p.show(a)
        p.text(20, 20, BADGE, self.FAM, 13, self.HEAD, bold=True, room=214)
        p.text(L, 58, d["state"], self.FAM, 12, self.HEAD, bold=True)
        p.text(R, 58, d["clock"], self.BODY, 13, self.SOFT, "e")
        p.text(L, 80, d["step"], self.BODY, 15, self.TEXT, room=R - L)
        w = p.wide(d["at"], self.BODY, 13) + 8
        p.text(L, 101, d["next"], self.BODY, 13, self.SOFT, room=R - L - w)
        p.text(R, 101, d["at"], self.BODY, 13, self.SOFT, "e")
        for i, (n, v, c) in enumerate((("ZONE", d["zone"], self.TEXT), ("YOU", d["you"], self.WARN), ("REWARDS", d["got"], self.TEXT))):
            y = 137 + i * 25
            w = p.text(L, y, n, self.FAM, 11, self.SOFT, bold=True)
            p.text(R, y, v, self.BODY, 14, c, "e", room=R - L - w - 12)
        p.text(L, 231, "SESSION", self.FAM, 12, self.HEAD, bold=True)
        p.text(R, 231, d["session"], self.FAM, 27, self.TEXT, "e", bold=True)
        for i, (n, _ic) in enumerate(TOOLS):
            p.text(56 + (i % 4) * 60, 309 + (i // 4) * 58, n, self.BODY, 12, self.LIT if n == d["on"] else self.SOFT, "center", room=56)
        p.text(W / 2, H - 26, d["button"], self.FAM, 14, self.TEXT, "center", bold=True)

    def button(self, a, x0, y0, x1, y1):
        a.box(x0, y0, x1, y1, self.IRON[5])
        a.grad(square(x0 + 1.5, y0 + 1.5, x1 - 1.5, y1 - 1.5), ("#5e5c59", "#33312f", "#1f1e1d"))
        a.edge(square(x0 + 2, y0 + 2, x1 - 2.5, y1 - 2.5), self.IRON[0], self.IRON[4])

    def plate(self, a, W, H):
        self.slab(a, 0, 0, W, H)
        a.grain((0, 0, W, H), 9)
        self.post(a, 0, 0, 10, H)
        self.post(a, W - 10, 0, W, H)
        self.body(a, 11, 3, W - 11, H - 3)

    def tool(self, a, p, x, y, w, h, n, ic, on):
        self.socket(a, x + (w - h) / 2, y, h, on)
        a.icon(ic, x + w / 2, y + h / 2, h * .62, self.LIT if on else self.TEXT)

    def rule(self, a, x, y0, y1):
        a.line(x, y0, x, y1, self.RED[2])


# ------------------------------------------------------------------------------------------------ Warplate
class Warplate:
    BONE = ("#f0e2be", "#c6b288", "#8a774f", "#3c3220")
    RED = ("#a01a1c", "#7c0f12", "#52090c", "#300406")
    TEXT, SOFT, HEAD, LIT, WARN = "#f6ead0", "#c4ae90", "#f0d9a4", "#ffffff", "#ffc36a"
    FAM, BODY = "Marcellus SC", "Marcellus"

    def plate_at(self, a, x0, y0, x1, y1, c, cols, line=1.6):
        a.poly(cut_box(x0, y0, x1, y1, c), "#0a0605")
        a.grad(cut_box(x0 + 1, y0 + 1, x1 - 1, y1 - 1, c), (self.BONE[1], self.BONE[2], self.BONE[3]))
        a.edge(cut_box(x0 + 1.4, y0 + 1.4, x1 - 1.6, y1 - 1.6, c), self.BONE[0], self.BONE[2], .8)
        a.grad(cut_box(x0 + 1 + line, y0 + 1 + line, x1 - 1 - line, y1 - 1 - line, c - .4), cols)

    def panel(self, p, d):
        W, H = 292, 432
        a = Art(W, H, p.k)
        self.plate_at(a, 0, 0, W, H, 16, ("#1c0d0c", "#120908", "#0c0606"), 3)
        self.plate_at(a, 10, 10, W - 10, 112, 11, self.RED[:3])
        for i, (n, ic) in enumerate(TOOLS):
            x, y = 14 + (i % 2) * 134, 262 + (i // 2) * 30
            on = n == d["on"]
            self.plate_at(a, x, y, x + 130, y + 27, 5, (self.BONE[0], self.BONE[1]) if on else self.RED[1:], 1)
            a.icon(ic, x + 18, y + 13.5, 17, "#3a0608" if on else self.TEXT)
        self.plate_at(a, 14, 386, W - 14, H - 14, 9, self.RED)
        for y in (176, 254):
            a.line(24, y, W - 24, y, self.BONE[3])
        a.gear(W - 46, 26, 13, self.SOFT)
        a.icon("lock", W - 26, 26, 15, self.SOFT)
        p.show(a)
        L, R = 24, W - 24
        p.text(L, 26, BADGE, self.FAM, 13, self.HEAD, room=196)
        p.text(W / 2, 62, d["session"], self.BODY, 36, self.LIT, "center")
        p.text(L, 95, "Session", self.FAM, 13, self.HEAD)
        p.text(R, 95, d["clock"], self.BODY, 13, self.HEAD, "e")
        p.text(L, 132, d["step"], self.BODY, 15, self.TEXT, room=R - L)
        w = p.wide(d["at"], self.BODY, 14) + 8
        p.text(L, 156, d["next"], self.BODY, 13, self.SOFT, room=R - L - w)
        p.text(R, 156, d["at"], self.BODY, 14, self.HEAD, "e")
        for i, (n, v, c) in enumerate((("Zone", d["zone"], self.TEXT), ("You", d["you"], self.WARN), ("Rewards", d["got"], self.TEXT))):
            y = 193 + i * 23
            w = p.text(L, y, n, self.FAM, 13, self.SOFT)
            p.text(R, y, v, self.BODY, 14, c, "e", room=R - L - w - 12)
        for i, (n, _ic) in enumerate(TOOLS):
            x, y = 14 + (i % 2) * 134, 262 + (i // 2) * 30
            p.text(x + 33, y + 13.5, n, self.BODY, 14, "#2a0406" if n == d["on"] else self.TEXT, room=90)
        p.text(W / 2, 402, d["button"].title(), self.FAM, 17, self.LIT, "center")

    def button(self, a, x0, y0, x1, y1):
        self.plate_at(a, x0, y0, x1, y1, 6, self.RED, 1)

    def plate(self, a, W, H):
        self.plate_at(a, 0, 0, W, H, 9, self.RED[1:], 2)

    def tool(self, a, p, x, y, w, h, n, ic, on):
        self.plate_at(a, x, y, x + w, y + h, 4, (self.BONE[0], self.BONE[1]) if on else self.RED[2:], .8)
        a.icon(ic, x + w / 2, y + h / 2, h * .62, "#3a0608" if on else self.TEXT)

    def rule(self, a, x, y0, y1):
        a.line(x, y0, x, y1, self.BONE[2])


# ------------------------------------------------------------------------------------------------ Muster
class Muster:
    STEEL = ("#5f84ba", "#3b5a8c", "#253a5e", "#16233a")
    WOOD = ("#4a3c28", "#2b2217", "#17120c")
    GOLD, GOLD2, RED = "#e2b84c", "#8e6a1e", "#b3262a"
    TEXT, SOFT, HEAD, LIT, WARN = "#f1ecdf", "#a9b0bc", "#e2b84c", "#ffe79a", "#ffc05c"
    FAM, BODY = "Segoe UI", "Segoe UI"

    def tile(self, a, x0, y0, x1, y1, on=False, plain=False):
        a.box(x0, y0, x1, y1, "#050505")
        a.grad(square(x0 + 1.5, y0 + 1.5, x1 - 1.5, y1 - 1.5),
               ("#24211c", "#141210") if plain else ((self.GOLD, self.GOLD2, "#4a3208") if on else self.STEEL[1:]))
        a.edge(square(x0 + 1.5, y0 + 1.5, x1 - 2, y1 - 2), "#6e6252" if plain else self.STEEL[0], "#1d1a15")

    def tag(self, a, x0, y0, x1, y1):
        a.box(x0, y0, x1, y1, "#7a6a4a")
        a.box(x0 + 1, y0 + 1, x1 - 1, y1 - 1, "#080706")

    def bar(self, a, x0, y0, x1, y1, part):
        a.box(x0, y0, x1, y1, "#080706")
        m = x0 + 1 + (x1 - x0 - 2) * part
        a.grad(square(x0 + 1, y0 + 1, x1 - 1, y1 - 1), ("#c43a36", "#7c1414", "#4e0a0a"))
        a.grad(square(x0 + 1, y0 + 1, m, y1 - 1), ("#fbe08a", "#d09a2c", "#8a5e12"))
        a.line(m, y0, m, y1, "#fff6d0", 1.2)

    def panel(self, p, d):
        W, H = 316, 372
        a = Art(W, H, p.k)
        a.box(0, 0, W, H, "#060504")
        a.grad(square(1, 1, W - 1, H - 1), self.WOOD)
        a.edge(square(1.5, 1.5, W - 2, H - 2), "#7d6b4c", "#2a2116")
        a.grain((0, 0, W, H), 6)
        a.grad(square(5, 5, 35, H - 5), ("#3a3630", "#151310"))                   # the side rail
        a.edge(square(5, 5, 35, H - 5.5), "#6e6252", "#0c0b09")
        a.icon("flag", 20, 24, 20, self.GOLD)
        a.gear(20, H - 50, 15, self.SOFT)
        a.icon("lock", 20, H - 22, 17, self.SOFT)
        x0, x1 = 40, W - 6
        self.tile(a, x0, 32, x1, 104, plain=True)
        self.bar(a, x0 + 10, 86, x1 - 62, 96, d["part"])
        half = (x1 - x0 - 3) / 2
        cells = ((x0, 108, x1, 48), (x0, 138.5, x0 + half - 4, 35), (x0 + half - 1, 138.5, x1, 66))      # Zone, You, Rewards
        for cx, cy, ce, lab in cells:
            self.tile(a, cx, cy, ce, cy + 27.5)
            self.tag(a, cx + lab, cy + 4, ce - 4, cy + 23.5)
        self.tile(a, x0, 170, x1, 216, plain=True)
        self.button(a, x1 - 116, 178, x1 - 8, 208)
        w4 = (x1 - x0 - 9) / 4
        for i, (n, ic) in enumerate(TOOLS):
            x, y = x0 + (i % 4) * (w4 + 3), 220 + (i // 4) * 74
            self.tile(a, x, y, x + w4, y + 71, on=n == d["on"])
            a.icon(ic, x + w4 / 2, y + 26, 27, "#1c1202" if n == d["on"] else self.TEXT)
            self.tag(a, x + 3, y + 50, x + w4 - 3, y + 68)
        p.show(a)
        p.text(x0 + 4, 18, BADGE, self.FAM, 13, self.HEAD, room=170)
        p.text(x1 - 4, 18, d["clock"], self.BODY, 13, self.SOFT, "e")
        p.text(x0 + 10, 48, d["step"], self.BODY, 15, self.TEXT, room=x1 - x0 - 20)
        p.text(x0 + 10, 70, d["next"], self.BODY, 13, self.SOFT, room=x1 - x0 - 20)
        p.text(x1 - 10, 91, d["at"], self.BODY, 14, self.LIT, "e")
        for (cx, cy, ce, lab), (n, v, c) in zip(cells, (("Zone", d["zone"], self.TEXT), ("You", d["you"].replace("Level ", ""), self.WARN),
                                                        ("Rewards", d["got"].replace("Points ", ""), self.TEXT))):
            p.text(cx + 7, cy + 13.5, n, self.FAM, 12.5, "#ffffff", bold=True, room=lab - 12, low=8)
            p.text((cx + lab + ce - 4) / 2, cy + 13.5, v, self.BODY, 13, c, "center", room=ce - cx - lab - 12)
        p.text(x0 + 10, 193, d["session"], self.BODY, 26, self.TEXT, room=130)
        p.text(x1 - 62, 193, d["button"].split()[0].title(), self.FAM, 15, "#1c1202", "center")
        for i, (n, _ic) in enumerate(TOOLS):
            x, y = x0 + (i % 4) * (w4 + 3), 220 + (i // 4) * 74
            p.text(x + w4 / 2, y + 59, n, self.BODY, 12.5, self.LIT if n == d["on"] else self.TEXT, "center", room=w4 - 9)

    def button(self, a, x0, y0, x1, y1):
        a.box(x0, y0, x1, y1, "#050505")
        a.grad(square(x0 + 1.5, y0 + 1.5, x1 - 1.5, y1 - 1.5), ("#f2cf6c", "#c6952e", "#8c6218"))
        a.edge(square(x0 + 2, y0 + 2, x1 - 2.5, y1 - 2.5), "#fff0b8", "#6a480e")

    def plate(self, a, W, H):
        a.box(0, 0, W, H, "#060504")
        a.grad(square(1, 1, W - 1, H - 1), self.WOOD)
        a.edge(square(1.5, 1.5, W - 2, H - 2), "#7d6b4c", "#2a2116")

    def tool(self, a, p, x, y, w, h, n, ic, on):
        self.tile(a, x, y, x + w, y + h, on=on)
        a.icon(ic, x + w / 2, y + h / 2, h * .66, "#1c1202" if on else self.TEXT)

    def rule(self, a, x, y0, y1):
        a.line(x - 1, y0, x - 1, y1, "#0a0806", 1.5)
        a.line(x + .5, y0, x + .5, y1, "#6e5c3e")


# ------------------------------------------------------------------------------------------------ Gilt
class Gilt:
    GOLD = ("#fff3b4", "#e8bd4e", "#b98322", "#7a5210")
    INK = "#1a1002"
    TEXT, SOFT, HEAD, LIT, WARN = "#f3e6c2", "#cbb88c", "#eac465", "#ffe08a", "#ffb84d"
    FAM, BODY = "Cinzel", "EB Garamond"

    def gold(self, a, x0, y0, x1, y1, c=0):
        q = cut_box(x0, y0, x1, y1, c) if c else square(x0, y0, x1, y1)
        a.poly(q, "#2a1a04")
        q = cut_box(x0 + 1, y0 + 1, x1 - 1, y1 - 1, c) if c else square(x0 + 1, y0 + 1, x1 - 1, y1 - 1)
        a.grad(q, (self.GOLD[2], self.GOLD[1], self.GOLD[0], self.GOLD[1], self.GOLD[2]), across=True)
        a.edge(q, "#fff8d6", self.GOLD[3], .9)

    def page(self, a, x0, y0, x1, y1):
        a.box(x0, y0, x1, y1, "#050402")
        a.grad(square(x0 + 1, y0 + 1, x1 - 1, y1 - 1), ("#1d170d", "#0f0c07", "#0b0905"))
        a.edge(square(x0 + 1, y0 + 1, x1 - 1.5, y1 - 1.5), self.GOLD[3], self.GOLD[3], .8)

    def panel(self, p, d):
        W, H = 324, 446
        a = Art(W, H, p.k)
        X0, X1 = 18, W - 18
        self.page(a, X0, 22, X1, H - 18)
        self.gold(a, 0, 0, W, 44, 8)
        self.gold(a, 62, H - 36, W - 62, H, 8)
        a.gear(24, 22, 15, self.INK, self.GOLD[1])
        a.icon("lock", W - 24, 22, 17, self.INK)
        for y in (150, 236, 304):
            m = (X0 + X1) / 2
            a.grad(square(X0 + 24, y, m, y + 1), ("#1a140b", self.GOLD[1]), across=True)
            a.grad(square(m, y, X1 - 24, y + 1), (self.GOLD[1], "#1a140b"), across=True)
        for i, (n, ic) in enumerate(TOOLS):
            x = 63 + (i % 4) * 66
            y = 325 + (i // 4) * 42
            on = n == d["on"]
            a.icon(ic, x, y, 20, self.LIT if on else self.SOFT)
            if on:
                a.line(x - 22, y + 27, x + 22, y + 27, self.GOLD[1], 2)
        p.show(a)
        m = W / 2
        p.text(m, 22, BADGE, self.FAM, 17, self.INK, "center", bold=True, room=W - 92)
        p.text(X0 + 14, 62, d["state"], self.FAM, 11, self.SOFT, bold=True)
        p.text(X1 - 14, 62, d["clock"], self.BODY, 15, self.SOFT, "e")
        p.text(m, 90, d["step"], self.BODY, 19, self.TEXT, "center", room=X1 - X0 - 28)
        p.text(m, 114, d["next"], self.BODY, 16, self.SOFT, "center", room=X1 - X0 - 28)
        p.text(m, 135, d["at"], self.BODY, 15, self.HEAD, "center")
        for i, (v, c) in enumerate(((d["zone"], self.LIT), (d["you"], self.WARN), (d["got"], self.TEXT))):
            p.text(m, 171 + i * 23, v, self.BODY, 18 if i == 0 else 16, c, "center", room=X1 - X0 - 28)
        p.text(m, 253, "SESSION", self.FAM, 11, self.SOFT, "center", bold=True)
        p.text(m, 280, d["session"], self.FAM, 29, self.LIT, "center", bold=True)
        for i, (n, _ic) in enumerate(TOOLS):
            p.text(63 + (i % 4) * 66, 343 + (i // 4) * 42, n, self.BODY, 14, self.LIT if n == d["on"] else self.TEXT, "center", room=62)
        p.text(m, H - 18, d["button"], self.FAM, 14, self.INK, "center", bold=True)

    def button(self, a, x0, y0, x1, y1):
        self.gold(a, x0, y0, x1, y1, 5)

    def plate(self, a, W, H):
        self.page(a, 0, 0, W, H)
        for y in (1, H - 3):
            a.grad(square(1, y, W - 1, y + 2), (self.GOLD[3], self.GOLD[1], self.GOLD[0], self.GOLD[1], self.GOLD[3]), across=True)

    def tool(self, a, p, x, y, w, h, n, ic, on):
        a.icon(ic, x + w / 2, y + h / 2, h * .74, self.LIT if on else self.SOFT)
        if on:
            a.line(x + 2, y + h - 1, x + w - 2, y + h - 1, self.GOLD[1], 2)

    def rule(self, a, x, y0, y1):
        m = (y0 + y1) / 2
        a.grad(square(x, y0, x + 1, m), ("#1a140b", self.GOLD[1]))
        a.grad(square(x, m, x + 1, y1), (self.GOLD[1], "#1a140b"))


# ------------------------------------------------------------------------------------------------ Ledger
class Ledger:
    """Purple, flat, no lines between rows. Its Panel layout is two windows, Campaign and Tools, each moved on its own."""
    TEXT, SOFT, HEAD, LIT, WARN = "#ece6f5", "#a79bb8", "#c9a2ff", "#eadbff", "#f2b866"
    FAM, BODY = "Marcellus SC", "Segoe UI"
    EDGE, BAND, PAGE = "#5d4391", ("#392759", "#21163a"), ("#15101f", "#0f0b17")
    PIECES = ("campaign", "tools")

    def card(self, a, x0, y0, x1, y1, head=28):
        a.box(x0, y0, x1, y1, self.EDGE)
        a.grad(square(x0 + 1, y0 + 1, x1 - 1, y1 - 1), self.PAGE)
        if head:
            a.grad(square(x0 + 1, y0 + 1, x1 - 1, y0 + head), self.BAND)
            a.line(x0 + 1, y0 + head, x1 - 1, y0 + head, self.EDGE)

    def campaign(self, p, d):
        W, H = 270, 226
        a = Art(W, H, p.k)
        self.card(a, 0, 0, W, H)
        a.icon("route", 17, 14.5, 17, self.HEAD)
        self.button(a, 10, H - 37, W - 10, H - 10)
        p.show(a)
        L, R = 12, W - 12
        p.text(31, 14.5, d["state"].title(), self.FAM, 16, self.HEAD)
        p.text(R, 14.5, d["clock"], self.BODY, 13, self.SOFT, "e")
        p.text(L, 45, d["step"], self.BODY, 15, self.TEXT, room=R - L)
        w = p.wide(d["at"], self.BODY, 13) + 8
        p.text(L, 66, d["next"], self.BODY, 13, self.SOFT, room=R - L - w)
        p.text(R, 66, d["at"], self.BODY, 13, self.SOFT, "e")
        for i, (n, v, c) in enumerate((("Zone", d["zone"], self.TEXT), ("You", d["you"], self.WARN), ("Rewards", d["got"], self.TEXT),
                                       ("Session", d["session"], self.LIT))):
            y = 95 + i * 24 + (3 if n == "Session" else 0)
            w = p.text(L, y, n, self.FAM, 14, self.SOFT)
            p.text(R, y, v, self.BODY, 14 if n != "Session" else 20, c, "e", room=R - L - w - 12)
        p.text(W / 2, H - 23.5, d["button"].title(), self.FAM, 14.5, self.LIT, "center")

    def tools(self, p, d):
        W, H = 270, 164
        a = Art(W, H, p.k)
        self.card(a, 0, 0, W, H)
        a.icon("side", 17, 14.5, 17, self.HEAD)
        a.gear(W - 40, 14.5, 13, self.SOFT)
        a.icon("lock", W - 18, 14.5, 15, self.SOFT)
        for i, (n, ic) in enumerate(TOOLS):
            x, y = 6 + (i % 2) * 130, 34 + (i // 2) * 26
            if n == d["on"]:                                 # lit: a filled button and a brighter word
                a.box(x, y, x + 128, y + 25, self.EDGE)
                a.grad(square(x + 1, y + 1, x + 127, y + 24), ("#4a3375", "#35245a"))
            a.icon(ic, x + 15, y + 12.5, 17, self.LIT if n == d["on"] else self.HEAD)
        p.show(a)
        p.text(31, 14.5, "Tools", self.FAM, 16, self.HEAD)
        for i, (n, _ic) in enumerate(TOOLS):
            x, y = 6 + (i % 2) * 130, 34 + (i // 2) * 26
            p.text(x + 30, y + 12.5, n, self.BODY, 14, self.LIT if n == d["on"] else self.TEXT, room=92)
        p.text(W / 2, H - 13.5, BADGE, self.FAM, 12.5, self.SOFT, "center")

    def button(self, a, x0, y0, x1, y1):
        a.box(x0, y0, x1, y1, "#7a5bb8")
        a.grad(square(x0 + 1, y0 + 1, x1 - 1, y1 - 1), ("#4a3375", "#2f2050"))

    def plate(self, a, W, H):
        self.card(a, 0, 0, W, H, head=0)
        a.line(0, 0, W, 0, self.HEAD, 2)

    def tool(self, a, p, x, y, w, h, n, ic, on):
        if on:
            a.box(x, y, x + w, y + h, self.EDGE)
            a.grad(square(x + 1, y + 1, x + w - 1, y + h - 1), ("#4a3375", "#35245a"))
        a.icon(ic, x + w / 2, y + h / 2, h * .68, self.LIT if on else self.HEAD)

    def rule(self, a, x, y0, y1):
        a.line(x, y0, x, y1, "#3b2d57")


# ------------------------------------------------------------------------------------------------ Bastion
class Bastion:
    STONE = ("#8d97a3", "#5e6771", "#434a53", "#2c3239", "#181c21")
    TEXT, SOFT, HEAD, LIT, WARN = "#e9eff5", "#a5b0bc", "#c3d3e2", "#ffffff", "#f2c07a"
    FAM, BODY = "Metamorphous", "Marcellus"
    NAME = "Cinzel"

    def block(self, a, x0, y0, x1, y1, on=False, seed=1):
        n = random.Random(seed).uniform(-.12, .12)
        top, bot = ("#d7e3ee", "#8ea1b3") if on else (mix(self.STONE[1], "#ffffff" if n > 0 else "#000000", abs(n)), self.STONE[3])
        a.box(x0, y0, x1, y1, "#0b0d10")
        a.grad(square(x0 + 1, y0 + 1, x1 - 1, y1 - 1), (top, bot))
        a.edge(square(x0 + 1, y0 + 1, x1 - 1.5, y1 - 1.5), "#ffffff" if on else self.STONE[0], self.STONE[4], .9)

    def merlons(self, a, x0, x1, y0, y1, n):
        w = (x1 - x0) / (2 * n - 1)
        for i in range(n):
            x = x0 + i * 2 * w
            a.poly(square(x, y0, x + w, y1 + 1), "#0b0d10")
            a.grad(square(x + 1, y0 + 1, x + w - 1, y1 + 1), (self.STONE[1], self.STONE[2]))
            a.line(x + 1, y0 + 1, x + w - 1, y0 + 1, self.STONE[0], 1.4)

    def wall(self, a, x0, y0, x1, y1, course=17, seed=4):
        """Cut stone in courses, each row's joints between the ones above."""
        rnd = random.Random(seed)
        a.box(x0, y0, x1, y1, "#0b0d10")
        y, r = y0, 0
        while y < y1:
            yy = min(y1, y + course)
            x = x0 - (course if r % 2 else 0)
            while x < x1:
                xx = x + 2 * course
                a.grad(square(max(x0, x) + .5, y + .5, min(x1, xx) - .5, yy - .5),
                       (mix(self.STONE[2], self.STONE[1], rnd.random() * .5), mix(self.STONE[3], self.STONE[2], rnd.random() * .5)))
                x = xx
            y, r = yy, r + 1

    def gate(self, a, x0, y0, x1, y1):
        a.box(x0, y0, x1, y1, "#07090b")
        a.grad(square(x0 + 2, y0 + 2, x1 - 1, y1 - 1), ("#0c0f13", "#151a20"))
        a.line(x0, y1 - 1, x1, y1 - 1, self.STONE[1])
        a.line(x1 - 1, y0, x1 - 1, y1, self.STONE[2])

    def panel(self, p, d):
        W, H = 306, 452
        a = Art(W, H, p.k)
        self.merlons(a, 0, W, 0, 16, 8)
        self.wall(a, 0, 16, W, H)
        a.grain((0, 16, W, H), 8)
        a.edge(square(.5, 16.5, W - 1, H - 1), self.STONE[0], "#0b0d10")
        self.gate(a, 14, 26, W - 14, 52)
        a.gear(W - 48, 39, 13, self.SOFT)
        a.icon("lock", W - 28, 39, 15, self.SOFT)
        self.gate(a, 14, 60, W - 14, 222)
        self.gate(a, 14, 230, W - 14, 282)
        self.button(a, W - 124, 238, W - 22, 274)
        for i, (n, ic) in enumerate(TOOLS):
            r = i // 4
            w = 66.5
            x, y = 14 + (i % 4) * (w + 4), 292 + r * 74
            self.block(a, x, y, x + w, y + 70, n == d["on"], seed=i + 2)
            a.icon(ic, x + w / 2, y + 27, 28, "#10151b" if n == d["on"] else self.TEXT)
        for y in (128,):
            a.line(26, y, W - 26, y, self.STONE[3])
        p.show(a)
        L, R = 26, W - 26
        p.text(L, 39, BADGE, self.NAME, 13, self.HEAD, bold=True, room=200)
        p.text(L, 76, d["state"].title(), self.FAM, 12, self.HEAD)
        p.text(R, 76, d["clock"], self.BODY, 13, self.SOFT, "e")
        p.text(L, 97, d["step"], self.BODY, 15, self.TEXT, room=R - L)
        w = p.wide(d["at"], self.BODY, 13) + 8
        p.text(L, 116, d["next"], self.BODY, 13, self.SOFT, room=R - L - w)
        p.text(R, 116, d["at"], self.BODY, 13, self.SOFT, "e")
        for i, (n, v, c) in enumerate((("Zone", d["zone"], self.TEXT), ("You", d["you"], self.WARN), ("Rewards", d["got"], self.TEXT))):
            y = 148 + i * 27
            w = p.text(L, y, n, self.FAM, 11, self.SOFT)
            p.text(R, y, v, self.BODY, 14.5, c, "e", room=R - L - w - 12)
        p.text(L, 256, d["session"], self.BODY, 27, self.LIT, room=120)
        p.text(W - 73, 256, d["button"].split()[0].title(), self.FAM, 14, "#10151b", "center")
        for i, (n, _ic) in enumerate(TOOLS):
            w = 66.5
            p.text(14 + (i % 4) * (w + 4) + w / 2, 292 + (i // 4) * 74 + 56, n, self.BODY, 13, "#10151b" if n == d["on"] else self.TEXT,
                   "center", room=w - 11)

    def button(self, a, x0, y0, x1, y1):
        self.block(a, x0, y0, x1, y1, on=True)

    def plate(self, a, W, H):
        n = max(5, round(W / 40))
        self.merlons(a, 0, W, 0, 6, n)
        self.wall(a, 0, 6, W, H, course=12)
        a.grain((0, 6, W, H), 8)
        self.gate(a, 5, 10, W - 5, H - 4)

    TOP = 5                                                   # (its battlements stand above the row)

    def tool(self, a, p, x, y, w, h, n, ic, on):
        self.block(a, x, y, x + w, y + h, on, seed=len(n))
        a.icon(ic, x + w / 2, y + h / 2, h * .66, "#10151b" if on else self.TEXT)

    def rule(self, a, x, y0, y1):
        a.line(x, y0, x, y1, self.STONE[2], 1.5)


LOOKS = {"bloodsteel": Bloodsteel, "warplate": Warplate, "muster": Muster, "gilt": Gilt, "ledger": Ledger, "bastion": Bastion}
SIDE = {"bloodsteel": 18, "warplate": 14, "muster": 9, "gilt": 12, "ledger": 10, "bastion": 14}


def case(S, s):
    """Small capitals take title case, all-capital faces take capitals."""
    return s.upper() if S.FAM == "Cinzel" else s.title()


def name_font(S):
    return getattr(S, "NAME", S.FAM)


def name_plate(S, a, p, style, x1, y, size=12, h=18):
    """Where the Name badge goes, its right edge at x1: Gilt's is a bright gold plate, the others stand on the frame.
    -> (left edge, the text's right edge, its color)"""
    w = p.wide(BADGE, name_font(S), size, True)
    if style == "gilt":
        S.gold(a, x1 - w - 20, y - h / 2, x1, y + h / 2, 4)
        return x1 - w - 20, x1 - 10, S.INK
    return x1 - w, x1, S.HEAD


def pair(p, S, x, y, name, value, col, room=None, size=13):
    """A small heading and its value on one line. -> the width used"""
    plate = 6 if type(S) is Muster else 0                      # (its value stands on a plate)
    w = p.text(x, y, case(S, name), S.FAM, size - 2, S.SOFT, bold=S.FAM == "Cinzel") + 6 + plate
    return w + p.text(x + w, y, value, S.BODY, size, col, room=room - w if room else None) + plate


def pair_w(p, S, name, value, size=13):
    pad = 12 if type(S) is Muster else 0
    return p.wide(case(S, name), S.FAM, size - 2, S.FAM == "Cinzel") + 6 + pad + p.wide(value, S.BODY, size)


def draw_split(cv, style, k, half, d=SAMPLE):
    """One half of the Split layout: "run" is the campaign and the Session, "tools" the tools, clock and Name badge."""
    S, p = LOOKS[style](), Page(cv, k)
    dy, e = getattr(S, "TOP", 0), SIDE[style]
    W, H = (330, 88 + dy) if half == "run" else (278, 66 + dy)
    a = Art(W, H, k)
    S.plate(a, W, H)
    L, R = e, W - e
    if half == "run":
        y1, y2, y3 = 18 + dy, 42 + dy, 68 + dy
        bw = 74
        if style == "muster":                                # a plate under each value, as in its Panel
            S.tag(a, L - 3, y2 - 11, R + 3, y2 + 11)
        elif style != "ledger":                              # (Ledger has no lines between its rows)
            a.line(L, y2 - 12, R, y2 - 12, a_line(S))
        S.button(a, R - bw, y3 - 12, R, y3 + 12)
        p.show(a)
        w = p.wide(d["at"], S.BODY, 14) + 10
        p.text(L, y1, d["step"], S.BODY, 14.5, S.TEXT, room=R - L - w)
        p.text(R, y1, d["at"], S.BODY, 14, S.SOFT, "e")
        you = d["you"].replace("Level", "Lvl")
        w = p.text(R - 2, y2, you, S.BODY, 13, S.WARN, "e")
        p.text(L + 2, y2, d["zone"], S.BODY, 13.5, S.TEXT, room=R - L - w - 16)
        w = p.text(L, y3, case(S, "Session"), S.FAM, 11, S.HEAD) + 7
        w += p.text(L + w, y3, d["session"], S.BODY, 17, S.LIT)
        p.text(R - bw - 9, y3, d["got"].replace("Points", "Pts"), S.BODY, 13, S.TEXT, "e", room=R - bw - 9 - (L + w + 10))
        p.text(R - bw / 2, y3, case(S, "Pause"), S.FAM, 12, on_button(style), "center")
        return p
    y1, y2 = 20 + dy, 47 + dy
    n, gap, th = len(TOOLS), 4, 24
    tw = (R - L - gap * (n - 1)) / n
    for i, (name, ic) in enumerate(TOOLS):
        S.tool(a, p, L + i * (tw + gap), y1 - th / 2, tw, th, name, ic, name == d["on"])
    a.gear(R - 26, y2, 13, S.SOFT)
    a.icon("lock", R - 7, y2, 15, S.SOFT)
    size = 11 if style == "gilt" else 12
    bx = L + p.wide(BADGE, name_font(S), size, True) + (20 if style == "gilt" else 0)
    _x0, tx, col = name_plate(S, a, p, style, bx, y2, size)
    p.show(a)
    p.text(tx, y2, BADGE, name_font(S), size, col, "e", bold=True)
    p.text(R - 40, y2, d["clock"], S.BODY, 13, S.TEXT, "e", room=R - 40 - bx - 6)
    return p


def a_line(S):
    return {Bloodsteel: "#560e12", Warplate: "#8a774f", Gilt: "#4a3410", Bastion: "#2c3239"}.get(type(S), "#333333")


def on_button(style):
    return {"muster": "#1c1202", "gilt": Gilt.INK, "bastion": "#10151b", "ledger": Ledger.LIT,
            "warplate": "#ffffff", "bloodsteel": Bloodsteel.TEXT}[style]


def draw_bar(cv, style, k, d=SAMPLE, W=774):
    """The Bar over the game's experience bar. Line 1: the step, the zone, you, the rewards. Line 2: the Session, the
    tools, the clock, the Name badge."""
    S, p = LOOKS[style](), Page(cv, k)
    dy, e = getattr(S, "TOP", 0), SIDE[style]
    H = 66 + dy
    a = Art(W, H, k)
    S.plate(a, W, H)
    L, R, y1, y2 = e, W - e, 18 + dy, 46 + dy
    # line 2, from both ends to the middle
    S.button(a, R - 84, y2 - 12, R, y2 + 12)
    a.gear(L + 7, y2, 14, S.SOFT)
    a.icon("lock", L + 27, y2, 16, S.SOFT)
    n, tw, th, gap = len(TOOLS), 32, 24, 4
    tools_w = n * tw + (n - 1) * gap
    xt = (W - tools_w) / 2
    for i, (name, ic) in enumerate(TOOLS):
        S.tool(a, p, xt + i * (tw + gap), y2 - th / 2, tw, th, name, ic, name == d["on"])
    size = 11 if style == "gilt" else 12
    bx = L + 42 + p.wide(BADGE, name_font(S), size, True) + (20 if style == "gilt" else 0)
    _x0, tx, col = name_plate(S, a, p, style, bx, y2, size)
    # line 1: the values from the right, the step takes what is left
    vals = (("Rewards", d["got"].replace("Points ", ""), S.TEXT), ("You", d["you"].replace("Level", "Lvl"), S.WARN), ("Zone", d["zone"], S.TEXT))
    x, spots = R, []
    for name, v, c in vals:
        x -= pair_w(p, S, name, v)
        spots.append((x, name, v, c))
        x -= 12
        S.rule(a, x + 5, y1 - 9, y1 + 9)
        x -= 6
    if style == "muster":
        for sx, name, v, c in spots:
            lw = p.wide(name, S.FAM, 11) + 6
            S.tag(a, sx + lw, y1 - 11, sx + pair_w(p, S, name, v), y1 + 11)
    S.rule(a, xt - 8, y2 - 12, y2 + 12)
    S.rule(a, xt + tools_w + 8, y2 - 12, y2 + 12)
    p.show(a)
    w = p.wide(d["at"], S.BODY, 13) + 8
    p.text(L, y1, d["step"], S.BODY, 14.5, S.TEXT, room=x - L - w)
    p.text(x, y1, d["at"], S.BODY, 13, S.SOFT, "e")
    for sx, name, v, c in spots:
        pair(p, S, sx, y1, name, v, c)
    p.text(tx, y2, BADGE, name_font(S), size, col, "e", bold=True)
    p.text(xt - 14, y2, d["clock"], S.BODY, 13, S.TEXT, "e", room=xt - 14 - bx - 6)
    sx = xt + tools_w + 15
    w = p.text(sx, y2, case(S, "Session"), S.FAM, 11, S.HEAD) + 7
    p.text(sx + w, y2, d["session"], S.BODY, 17, S.LIT, room=R - 90 - sx - w)
    p.text(R - 42, y2, case(S, "Pause"), S.FAM, 12, on_button(style), "center")
    return p


def pieces(style):
    """The windows of a style's Panel layout: one, or two that are moved on their own."""
    return getattr(LOOKS[style], "PIECES", ("panel",))


def draw_panel(cv, style, k, d=SAMPLE, piece="panel"):
    p = Page(cv, k)
    getattr(LOOKS[style](), piece)(p, d)
    return p


def clashes(p):
    """Words that touch another word or leave the window. Empty when the page is clean."""
    cv, out = p.cv, []
    W, H = int(cv.cget("width")), int(cv.cget("height"))
    boxes = []
    for it, s in p.words:
        x0, y0, x1, y1 = cv.bbox(it)
        fm = tkfont.Font(root=cv, font=cv.itemcget(it, "font"))
        trim = max(0, round(fm.metrics("ascent") * .22))     # (a line's box has empty space over its letters)
        boxes.append((s, x0 + 1, y0 + trim, x1 - 1, y1 - max(0, round(fm.metrics("descent") * .5))))
    for i, (s, x0, y0, x1, y1) in enumerate(boxes):
        if x0 < 2 or y0 < 0 or x1 > W - 2 or y1 > H:
            out.append(f"{s!r} leaves the window")
        for t, a0, b0, a1, b1 in boxes[i + 1:]:
            if x0 < a1 and a0 < x1 and y0 < b1 and b0 < y1:
                out.append(f"{s!r} touches {t!r}")
        if s.endswith("…"):
            out.append(f"{s!r} is cut")
    return out
