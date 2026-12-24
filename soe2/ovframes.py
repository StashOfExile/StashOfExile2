"""The two framed Overlay styles, drawn whole: their frame, text, tools and button.

  bloodsteel  dark steel posts with a red inlay, tools in square sockets, one steel button
  ledger      flat and purple; its Panel is two windows, Campaign and Tools, each moved on its own

draw_panel, draw_split and draw_bar draw one window's page from a dict of what it says (SAMPLE shows its keys); the
running Overlay (ovframed.py) and Setup's previews call the same three. The frame is a picture made here with Pillow
at 3x and scaled down, kept in _ART, so a page that only changes its words draws words only. No image files. No curls
or ornaments, and no round red or blue gems: nothing may read as a life or mana orb. The Name badge is in every layout.

GGG ToS: looks only - nothing here touches the game."""
import collections
import random
from tkinter import font as tkfont

from .fonts import family

SS = 3
STYLES = {"bloodsteel": "Bloodsteel", "ledger": "Ledger"}
BADGE = "STASH OF EXILE 2"
KEY = "#010101"                    # the window's see-through color, outside a shape that isn't a box
TOOLS = {"notes": ("Notes", "note"), "calc": ("Calc", "calc"), "stopwatch": ("Stopwatch", "clock"), "regex": ("Regex", "regex"),
         "rates": ("Rates", "trend"), "vendor": ("Vendor", "cart"), "linkcatch": ("Links", "link"), "app": ("App", "grid")}
MORE_ICONS = {
    "calc": '<rect x="6" y="4" width="12" height="16"/><path d="M9 8h6M9 12h1M14 12h1M9 16h1M14 16h1"/>',
    "cart": '<path d="M3 5h3l2.5 10h9L20 8H7"/><circle cx="10" cy="19" r="1.3"/><circle cx="16" cy="19" r="1.3"/>',
    "link": '<rect x="3" y="9" width="10" height="6"/><rect x="11" y="9" width="10" height="6"/>',
    "lock": '<rect x="6" y="11" width="12" height="9"/><path d="M8.5 11V8a3.5 3.5 0 0 1 7 0v3"/>',
    "unlock": '<rect x="6" y="11" width="12" height="9"/><path d="M8.5 11V8a3.5 3.5 0 0 1 6.6-1.6"/>',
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


def square(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


_ART = collections.OrderedDict()   # finished pictures: (style, part, scale, what differs) -> picture
ART_KEEP = 48
_WIDE = {}                         # drawn widths of words, by font


class Page:
    """One Overlay window's content: the picture under it, then Tk text. Sizes are 1080p px. Drawn again on the same
    canvas, it keeps its text items and changes only the ones that say something else."""

    def __init__(self, cv, k):
        self.cv, self.k = cv, k
        old = getattr(cv, "_page", None)
        self.old_words, self.old_specs = (old.words, old.specs) if old else ([], [])
        self.was, self.words, self.specs = old, [], []
        self.spots, self.pic, self.photo, self.key = {}, None, None, None
        cv._page = self

    def font(self, fam, size, bold=False):
        return (fam if fam == "Segoe UI" else family(fam), -max(8, round(size * self.k)), "bold" if bold else "normal")

    def face(self, s, fam, size):
        """Marcellus draws 1 as I and 0 as O: a text with digits takes Cinzel's."""
        if fam == "Marcellus" and any(c.isdigit() for c in s):
            return "Cinzel", size * .9
        return fam, size

    def wide(self, s, fam, size, bold=False):
        if self.face(s, fam, size)[0] != fam:
            fam, size, bold = "Cinzel", size * .9, True
        f = self.font(fam, size, bold)
        got = _WIDE.get((s, f))
        if got is None:                                      # as drawn: Font.measure can come out a few px short
            it = self.cv.create_text(0, 0, text=s, font=f, anchor="nw")
            x0, _y0, x1, _y1 = self.cv.bbox(it) or (0, 0, 0, 0)
            self.cv.delete(it)
            if len(_WIDE) > 4000:
                _WIDE.clear()
            got = _WIDE[(s, f)] = x1 - x0 - 1
        return got / self.k

    def prose(self, s, fam, size):
        """The face for a whole sentence: with a number in it, one that draws both, not two faces in one sentence."""
        return ("EB Garamond", size * 1.1) if fam == "Marcellus" and any(c.isdigit() for c in str(s)) else (fam, size)

    def lines(self, s, fam, size, room):
        """A step on one line, or in up to three a little smaller when it is longer. -> (lines, face, size)"""
        fam, size = self.prose(s, fam, size)
        if self.wide(str(s), fam, size) <= room:
            return [str(s)], fam, size
        return self.wrap(s, fam, size * .93, room), fam, size * .93

    def wrap(self, s, fam, size, room, most=3):
        """s in lines no wider than room. Words are never cut in half; past `most` lines the rest stays on the last
        one, and text() shortens it."""
        out, words = [""], str(s).split()
        for w in words:
            t = (out[-1] + " " + w).strip()
            if out[-1] and len(out) < most and self.wide(t, fam, size) > room:
                out.append(w)
            else:
                out[-1] = t
        return out

    def text(self, x, y, s, fam, size, col, anchor="w", bold=False, room=None, low=9):
        """Text that never runs past room: it shrinks to low px, then ends in an ellipsis."""
        s = str(s)
        while room and size > low and self.wide(s, fam, size, bold) > room:
            size -= 0.5
        while room and len(s) > 2 and self.wide(s, fam, size, bold) > room:
            s = s[:-2].rstrip() + "…"
        wide = self.wide(s, fam, size, bold)
        if self.face(s, fam, size)[0] != fam:
            fam, size, bold = "Cinzel", size * .9, True
        c = col if isinstance(col, str) else "#%02x%02x%02x" % tuple(col)
        spec = (round(x * self.k), round(y * self.k), s, c, anchor, self.font(fam, size, bold))
        n = len(self.specs)
        if n < len(self.old_words):
            it = self.old_words[n][0]
            if self.old_specs[n] != spec:
                self.cv.coords(it, spec[0], spec[1])
                self.cv.itemconfigure(it, text=s, fill=c, anchor=anchor, font=spec[5])
        else:
            it = self.cv.create_text(spec[0], spec[1], text=s, fill=c, anchor=anchor, font=spec[5], tags=("word",))
        self.specs.append(spec)
        self.words.append((it, s))
        return wide

    def spot(self, tag, x0, y0, x1, y1):
        """A place to click or hover: the running Overlay binds it by its tag (ovframed.py)."""
        self.spots[tag] = tuple(round(v * self.k) for v in (x0, y0, x1, y1))

    def art(self, W, H, *key):
        """-> an Art to draw on, or None when this picture is kept already."""
        self.size, self.key = (W, H), (W, H, self.k) + key
        self.pic = _ART.get(self.key)
        if self.pic is not None:
            _ART.move_to_end(self.key)
            return None
        return Art(W, H, self.k)

    def show(self, art=None):
        """The picture goes under the words. art: a new one, drawn on art()."""
        from PIL import ImageTk
        if art is not None:
            self.pic = _ART[self.key] = art.shape()
            while len(_ART) > ART_KEEP:
                _ART.popitem(last=False)
        if self.was is not None and self.was.key == self.key and self.was.photo is not None:
            self.photo = self.was.photo                      # (the same picture: nothing to draw)
            return
        self.photo = ImageTk.PhotoImage(self.pic, master=self.cv)
        if self.cv.find_withtag("art"):
            self.cv.itemconfigure("art", image=self.photo)
        else:
            self.cv.create_image(0, 0, image=self.photo, anchor="nw", tags=("art",))
        self.cv.tag_lower("art")
        self.cv.configure(width=self.pic.width, height=self.pic.height)

    def done(self):
        """Words the last drawing had and this one doesn't come off."""
        for it, _s in self.old_words[len(self.words):]:
            self.cv.delete(it)
        self.old_words, self.old_specs, self.was = [], [], None
        return self

    def behind(self, color):
        """In the app's own windows there is no see-through color: color shows outside the shape."""
        from PIL import Image, ImageChops
        diff = ImageChops.difference(self.pic, Image.new("RGB", self.pic.size, rgb(KEY))).split()
        solid = ImageChops.lighter(ImageChops.lighter(diff[0], diff[1]), diff[2]).point(lambda v: 255 if v else 0)
        flat = Image.new("RGB", self.pic.size, rgb(color))
        flat.paste(self.pic, (0, 0), solid)
        self.photo.paste(flat)


def row(name, value, tone="text", bar=None, split=None, tag=None):
    """One line of values: its Panel value, the Bar's and the Split's own shorter ones."""
    return {"name": name, "value": value, "tone": tone, "bar": bar or value, "split": split or value, "tag": tag or name.lower()}


ALL = tuple(TOOLS)


def sample(state, clock, step, nxt, at, zone, you, got, session, button, on):
    """A campaign page's words, as the Overlay's own texts say them."""
    return {"state": state, "clock": clock, "step": step, "next": nxt, "at": at, "session": session, "button": button,
            "rows": (row("Zone", zone), row("You", f"Level {you}", "warn", f"Lvl {you}", f"Lvl {you}"),
                     row("Rewards", f"Points {got}", bar=got, split=f"Pts {got}")),
            "tools": ALL, "on": frozenset((on,)), "locked": True}


SAMPLE = sample("CAMPAIGN", "10:47 AM", "Hand in quests, check boots", "then your waypoint", "2 / 16", "Clearfell Encampment",
                "34 · 3 under", "3 / 24", "6:17:10", "PAUSE SESSION", "rates")
LONGEST = sample("CAMPAIGN", "12:47 AM", "Talk to the Hooded One", "then the Mausoleum", "16 / 16", "Cemetery of the Eternals",
                 "99 · 9 under", "24 / 24", "10:00:00", "RESUME SESSION", "stopwatch")
MAP = dict(SAMPLE, state="IN MAP", step="Bluff", next="★ A", at="3:12", session="1:24:07", tools=("notes", "calc", "stopwatch", "regex", "rates", "app"),
           rows=(row("Maps", "12", split="12 maps"), row("Average", "6:01", split="Avg 6:01"),
                 row("Last map", "+1.2 div", "warn", tag="profit")))


# ------------------------------------------------------------------------------------------------ Bloodsteel
class Bloodsteel:
    IRON = ("#a8a5a0", "#7c7975", "#565451", "#34332f", "#1a1918", "#0c0c0c")
    RED = ("#2e0608", "#560e12", "#7e191d", "#a83034")
    TEXT, SOFT, HEAD, LIT, WARN = "#e6dcc4", "#a89e8a", "#cfa45e", "#ffd9a0", "#efb060"
    FAM, BODY, PRESS = "Cinzel", "Marcellus", "#e6dcc4"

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
        W, L, R = 300, 36, 264
        w = p.wide(d["at"], self.BODY, 13) + 8
        fam, size = p.prose(d["step"], self.BODY, 15)
        step = p.wrap(d["step"], fam, size, R - L)
        then = p.wrap(d["next"], self.BODY, 13, R - L - (w if d["at"] else 0), most=2)
        rows, tools = d["rows"], d["tools"]
        y1 = 120 + (len(step) - 1) * 19 + (len(then) - 1) * 17                       # the line under the step
        y2 = y1 + 11 + 25 * len(rows) if rows else y1                                # under the values
        y3 = y2 + (50 if d["session"] else 0)                                       # under the Session
        nr = -(-len(tools) // 4)
        H = round(y3 + 8 + 58 * nr + 4 + (4 if nr else 0) + 48)
        a = p.art(W, H, "bs-panel", y1, y2, y3, tools, d["on"], d["locked"])
        if a:
            a.box(6, 40, W - 6, H - 50, self.IRON[5])        # (no game showing between the posts and the page)
            self.post(a, 4, 40, 20, H - 50)
            self.post(a, W - 20, 40, W - 4, H - 50)
            self.body(a, 22, 42, W - 22, H - 52)
            self.slab(a, 0, 0, W, 40)
            self.slab(a, 0, H - 52, W, H)
            a.grain((0, 0, W, 40), 9)
            a.grain((0, H - 52, W, H), 9, 5)
            a.box(10, 7, W - 10, 33, self.IRON[5])
            a.gear(W - 42, 20, 13, self.SOFT)
            a.icon("lock" if d["locked"] else "unlock", W - 22, 20, 15, self.SOFT)
            for y in sorted({y1, y2, y3} if nr else {y1, y2} if d["session"] else {y1}):
                a.line(34, y, W - 34, y, self.RED[2])
            for i, n in enumerate(tools):
                x, y = 38 + (i % 4) * 60, y3 + 8 + (i // 4) * 58
                self.socket(a, x, y, 36, n in d["on"])
                a.icon(TOOLS[n][1], x + 18, y + 18, 20, self.LIT if n in d["on"] else self.TEXT)
            self.button(a, 26, H - 42, W - 26, H - 10)
        p.show(a)
        p.spot("mg_cog", W - 51, 10, W - 33, 30)
        p.spot("mg_lock", W - 32, 10, W - 12, 30)
        p.text(20, 20, BADGE, self.FAM, 13, self.HEAD, bold=True, room=214)
        p.text(L, 58, d["state"], self.FAM, 12, self.HEAD, bold=True)
        p.text(R, 58, d["clock"], self.BODY, 13, self.SOFT, "e")
        for i, t in enumerate(step):
            p.text(L, 80 + i * 19, t, fam, size, self.TEXT, room=R - L)
        y = 101 + (len(step) - 1) * 19
        for i, t in enumerate(then):
            p.text(L, y + i * 17, t, self.BODY, 13, self.SOFT, room=R - L - w)
        p.text(R, y, d["at"], self.BODY, 13, self.SOFT, "e")
        p.spot("fr_step", L, 70, R, y1 - 6)
        for i, r in enumerate(rows):
            y = y1 + 17 + i * 25
            w = p.text(L, y, r["name"].upper(), self.FAM, 11, self.SOFT, bold=True)
            p.text(R, y, r["value"], self.BODY, 14, self.tone(r), "e", room=R - L - w - 12)
            p.spot("fr_" + r["tag"], L, y - 11, R, y + 11)
        if d["session"]:
            p.text(L, y2 + 25, "SESSION", self.FAM, 12, self.HEAD, bold=True)
            p.text(R, y2 + 25, d["session"], self.FAM, 27, self.TEXT, "e", bold=True)
            p.spot("fr_session", L, y2 + 6, R, y2 + 44)
        for i, n in enumerate(tools):
            x, y = 56 + (i % 4) * 60, y3 + 8 + (i // 4) * 58
            p.text(x, y + 45, TOOLS[n][0], self.BODY, 12, self.LIT if n in d["on"] else self.SOFT, "center", room=56)
            p.spot("mg_" + n, x - 28, y, x + 28, y + 53)
        p.text(W / 2, H - 26, d["button"], self.FAM, 14, self.TEXT, "center", bold=True, room=W - 70)
        p.spot("fr_play", 26, H - 42, W - 26, H - 10)

    def tone(self, r):
        return self.WARN if r["tone"] == "warn" else self.TEXT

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


# ------------------------------------------------------------------------------------------------ Ledger
class Ledger:
    """Purple, flat, no lines between rows. Its Panel layout is two windows, Campaign and Tools, each moved on its own."""
    TEXT, SOFT, HEAD, LIT, WARN = "#ece6f5", "#a79bb8", "#c9a2ff", "#eadbff", "#f2b866"
    FAM, BODY, PRESS = "Marcellus SC", "Segoe UI", "#eadbff"
    EDGE, BAND, PAGE = "#5d4391", ("#392759", "#21163a"), ("#15101f", "#0f0b17")
    PIECES = ("campaign", "tools")

    def card(self, a, x0, y0, x1, y1, head=28):
        a.box(x0, y0, x1, y1, self.EDGE)
        a.grad(square(x0 + 1, y0 + 1, x1 - 1, y1 - 1), self.PAGE)
        if head:
            a.grad(square(x0 + 1, y0 + 1, x1 - 1, y0 + head), self.BAND)
            a.line(x0 + 1, y0 + head, x1 - 1, y0 + head, self.EDGE)

    def campaign(self, p, d):
        W, L, R = 270, 12, 258
        w = p.wide(d["at"], self.BODY, 13) + 8
        step = p.wrap(d["step"], self.BODY, 15, R - L)
        then = p.wrap(d["next"], self.BODY, 13, R - L - (w if d["at"] else 0), most=2)
        y0 = 66 + (len(step) - 1) * 20
        y1 = y0 + (len(then) - 1) * 17
        rows = [(r["name"], r["value"], self.tone(r), 14, "fr_" + r["tag"]) for r in d["rows"]]
        ys = [y1 + 29 + i * 24 for i in range(len(rows))]
        if d["session"]:
            rows.append(("Session", d["session"], self.LIT, 20, "fr_session"))
            ys.append(y1 + 29 + len(ys) * 24 + 3)
        H = round((ys[-1] if ys else y1 - 8) + 56)
        a = p.art(W, H, "lg-campaign")
        if a:
            self.card(a, 0, 0, W, H)
            a.icon("route", 17, 14.5, 17, self.HEAD)
            self.button(a, 10, H - 37, W - 10, H - 10)
        p.show(a)
        p.text(31, 14.5, d["state"].title(), self.FAM, 16, self.HEAD)
        p.text(R, 14.5, d["clock"], self.BODY, 13, self.SOFT, "e")
        for i, t in enumerate(step):
            p.text(L, 45 + i * 20, t, self.BODY, 15, self.TEXT, room=R - L)
        for i, t in enumerate(then):
            p.text(L, y0 + i * 17, t, self.BODY, 13, self.SOFT, room=R - L - w)
        p.text(R, y0, d["at"], self.BODY, 13, self.SOFT, "e")
        p.spot("fr_step", L, 35, R, y1 + 10)
        for y, (n, v, c, size, tag) in zip(ys, rows):
            w = p.text(L, y, n, self.FAM, 14, self.SOFT)
            p.text(R, y, v, self.BODY, size, c, "e", room=R - L - w - 12)
            p.spot(tag, L, y - 11, R, y + 11)
        p.text(W / 2, H - 23.5, d["button"].title(), self.FAM, 14.5, self.LIT, "center", room=W - 40)
        p.spot("fr_play", 10, H - 37, W - 10, H - 10)

    def tone(self, r):
        return self.WARN if r["tone"] == "warn" else self.TEXT

    def tools(self, p, d):
        tools = d["tools"]
        W, H = 270, 34 + 26 * -(-len(tools) // 2) + 26
        a = p.art(W, H, "lg-tools", tools, d["on"], d["locked"])
        if a:
            self.card(a, 0, 0, W, H)
            a.icon("side", 17, 14.5, 17, self.HEAD)
            a.gear(W - 40, 14.5, 13, self.SOFT)
            a.icon("lock" if d["locked"] else "unlock", W - 18, 14.5, 15, self.SOFT)
            for i, n in enumerate(tools):
                x, y = 6 + (i % 2) * 130, 34 + (i // 2) * 26
                if n in d["on"]:                             # lit: a filled button and a brighter word
                    a.box(x, y, x + 128, y + 25, self.EDGE)
                    a.grad(square(x + 1, y + 1, x + 127, y + 24), ("#4a3375", "#35245a"))
                a.icon(TOOLS[n][1], x + 15, y + 12.5, 17, self.LIT if n in d["on"] else self.HEAD)
        p.show(a)
        p.spot("mg_cog", W - 49, 5, W - 31, 24)
        p.spot("mg_lock", W - 28, 5, W - 8, 24)
        p.text(31, 14.5, "Tools", self.FAM, 16, self.HEAD)
        for i, n in enumerate(tools):
            x, y = 6 + (i % 2) * 130, 34 + (i // 2) * 26
            p.text(x + 30, y + 12.5, TOOLS[n][0], self.BODY, 14, self.LIT if n in d["on"] else self.TEXT, room=92)
            p.spot("mg_" + n, x, y, x + 128, y + 25)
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


# ------------------------------------------------------------------------------------------------ every layout
LOOKS = {"bloodsteel": Bloodsteel, "ledger": Ledger}
SIDE = {"bloodsteel": 18, "ledger": 10}


def case(S, s):
    """Small capitals take title case, all-capital faces take capitals."""
    return s.upper() if S.FAM == "Cinzel" else s.title()


def pair(p, S, x, y, name, value, col, size=13):
    """A small heading and its value on one line. -> the width used"""
    w = p.text(x, y, case(S, name), S.FAM, size - 2, S.SOFT, bold=S.FAM == "Cinzel") + 6
    return w + p.text(x + w, y, value, S.BODY, size, col)


def pair_w(p, S, name, value, size=13):
    return p.wide(case(S, name), S.FAM, size - 2, S.FAM == "Cinzel") + 6 + p.wide(value, S.BODY, size)


def short(d):
    """The button's word where only one fits: Pause, Resume or Start."""
    return d["button"].split()[0]


def draw_split(cv, style, k, half, d=SAMPLE):
    """One half of the Split layout: "run" is the campaign or map and the Session, "tools" the tools, clock and badge."""
    S, p = LOOKS[style](), Page(cv, k)
    e = SIDE[style]
    W, H = (330, 88) if half == "run" else (278, 66)
    L, R, up = e, W - e, 0
    if half == "run":
        w = p.wide(d["at"], S.BODY, 14) + 10 if d["at"] else 0
        step, fam, size = p.lines(d.get("brief") or d["step"], S.BODY, 14.5, R - L - w)
        up = 16 * (len(step) - 1)                            # a long step takes more lines, never fewer words
        H += up
        y1, y2, y3, bw = 18, 42 + up, 68 + up, 74
        a = p.art(W, H, style, "run")
        if a:
            S.plate(a, W, H)
            if style != "ledger":                            # (Ledger has no lines between its rows)
                a.line(L, y2 - 12, R, y2 - 12, S.RED[1])
            S.button(a, R - bw, y3 - 12, R, y3 + 12)
        p.show(a)
        for i, t in enumerate(step):
            p.text(L, y1 + i * 16, t, fam, size, S.TEXT, room=R - L - w)
        p.text(R, y1, d["at"], S.BODY, 14, S.SOFT, "e")
        p.spot("fr_step", L, y1 - 11, R, y1 + up + 11)
        rows = list(d["rows"]) + [None] * 3
        w = 0
        if rows[1]:
            w = p.text(R - 2, y2, rows[1]["split"], S.BODY, 13, S.tone(rows[1]), "e")
            p.spot("fr_" + rows[1]["tag"], R - w - 6, y2 - 11, R, y2 + 11)
        if rows[0]:
            p.text(L + 2, y2, rows[0]["split"], S.BODY, 13.5, S.tone(rows[0]), room=R - L - w - 16)
            p.spot("fr_" + rows[0]["tag"], L, y2 - 11, R - w - 12, y2 + 11)
        w = 0
        if d["session"]:
            w = p.text(L, y3, case(S, "Session"), S.FAM, 11, S.HEAD) + 7
            w += p.text(L + w, y3, d["session"], S.BODY, 17, S.LIT)
            p.spot("fr_session", L, y3 - 12, L + w, y3 + 12)
        if rows[2]:
            x = R - bw - 9
            gw = p.text(x, y3, rows[2]["split"], S.BODY, 13, S.tone(rows[2]), "e", room=x - (L + w + 10))
            p.spot("fr_" + rows[2]["tag"], x - gw, y3 - 11, x, y3 + 11)
        p.text(R - bw / 2, y3, case(S, short(d)), S.FAM, 12, S.PRESS, "center", room=bw - 10)
        p.spot("fr_play", R - bw, y3 - 12, R, y3 + 12)
        return p.done()
    y1, y2, th, gap, tools = 20, 47, 24, 4, d["tools"]
    tw = (R - L - gap * 7) / 8
    a = p.art(W, H, style, "tools", tools, d["on"], d["locked"])
    if a:
        S.plate(a, W, H)
        for i, n in enumerate(tools):
            S.tool(a, p, L + i * (tw + gap), y1 - th / 2, tw, th, n, TOOLS[n][1], n in d["on"])
        a.gear(R - 26, y2, 13, S.SOFT)
        a.icon("lock" if d["locked"] else "unlock", R - 7, y2, 15, S.SOFT)
    p.show(a)
    for i, n in enumerate(tools):
        p.spot("mg_" + n, L + i * (tw + gap), y1 - th / 2, L + i * (tw + gap) + tw, y1 + th / 2)
    p.spot("mg_cog", R - 35, y2 - 10, R - 17, y2 + 10)
    p.spot("mg_lock", R - 16, y2 - 10, R + 3, y2 + 10)
    bx = L + p.wide(BADGE, S.FAM, 12, True)
    p.text(bx, y2, BADGE, S.FAM, 12, S.HEAD, "e", bold=True)
    p.text(R - 40, y2, d["clock"], S.BODY, 13, S.TEXT, "e", room=R - 40 - bx - 6)
    return p.done()


def draw_bar(cv, style, k, d=SAMPLE, W=774):
    """The Bar over the game's experience bar. Line 1: the step, then the values. Line 2: the Name badge, the clock, the
    tools, the Session and the button."""
    S, p = LOOKS[style](), Page(cv, k)
    e, H = SIDE[style], 66
    L, R, y1, y2 = e, W - e, 18, 46
    n, tw, th, gap = len(d["tools"]), 32, 24, 4
    tools_w = n * tw + max(0, n - 1) * gap
    xt = (W - (8 * tw + 7 * gap)) / 2
    x, spots, rules = R, [], []
    for r in reversed(d["rows"]):                            # the values from the right, the step takes what is left
        x -= pair_w(p, S, r["name"], r["bar"])
        spots.append((x, r))
        x -= 12
        rules.append(round(x + 5))
        x -= 6
    w = p.wide(d["at"], S.BODY, 13) + 8 if d["at"] else 0
    step, fam, size = p.lines(d.get("brief") or d["step"], S.BODY, 14.5, x - L - w)
    up = 16 * (len(step) - 1)                                # a long step takes more lines, never fewer words
    H, y2 = H + up, y2 + up
    a = p.art(W, H, style, "bar", tuple(rules), d["tools"], d["on"], d["locked"])
    if a:
        S.plate(a, W, H)
        S.button(a, R - 84, y2 - 12, R, y2 + 12)
        a.gear(L + 7, y2, 14, S.SOFT)
        a.icon("lock" if d["locked"] else "unlock", L + 27, y2, 16, S.SOFT)
        for i, t in enumerate(d["tools"]):
            S.tool(a, p, xt + i * (tw + gap), y2 - th / 2, tw, th, t, TOOLS[t][1], t in d["on"])
        for rx in rules:
            S.rule(a, rx, y1 - 9, y1 + 9)
        S.rule(a, xt - 8, y2 - 12, y2 + 12)
        if n:
            S.rule(a, xt + tools_w + 8, y2 - 12, y2 + 12)
    p.show(a)
    p.spot("mg_cog", L - 2, y2 - 10, L + 16, y2 + 10)
    p.spot("mg_lock", L + 17, y2 - 10, L + 37, y2 + 10)
    for i, t in enumerate(d["tools"]):
        p.spot("mg_" + t, xt + i * (tw + gap), y2 - th / 2, xt + i * (tw + gap) + tw, y2 + th / 2)
    for i, t in enumerate(step):
        p.text(L, y1 + i * 16, t, fam, size, S.TEXT, room=x - L - w)
    p.text(x, y1, d["at"], S.BODY, 13, S.SOFT, "e")
    p.spot("fr_step", L, y1 - 11, x, y1 + up + 11)
    for sx, r in spots:
        w = pair(p, S, sx, y1, r["name"], r["bar"], S.tone(r))
        p.spot("fr_" + r["tag"], sx, y1 - 11, sx + w, y1 + 11)
    bx = L + 42 + p.wide(BADGE, S.FAM, 12, True)
    p.text(bx, y2, BADGE, S.FAM, 12, S.HEAD, "e", bold=True)
    room = xt - 14 - bx - 6
    clock = d["clock"] if p.wide(d["clock"], S.BODY, 11) <= room else d["clock"].split(" ")[0]      # (720p: no AM or PM)
    p.text(xt - 14, y2, clock, S.BODY, 13, S.TEXT, "e", room=room)
    if d["session"]:
        sx = xt + 8 * tw + 7 * gap + 15
        w = p.text(sx, y2, case(S, "Session"), S.FAM, 11, S.HEAD) + 7
        w += p.text(sx + w, y2, d["session"], S.BODY, 17, S.LIT, room=R - 90 - sx - w)
        p.spot("fr_session", sx, y2 - 12, sx + w, y2 + 12)
    p.text(R - 42, y2, case(S, short(d)), S.FAM, 12, S.PRESS, "center", room=74)
    p.spot("fr_play", R - 84, y2 - 12, R, y2 + 12)
    return p.done()


def pieces(style):
    """The windows of a style's Panel layout: one, or two that are moved on their own."""
    return getattr(LOOKS[style], "PIECES", ("panel",))


def draw_panel(cv, style, k, d=SAMPLE, piece="panel"):
    p = Page(cv, k)
    getattr(LOOKS[style](), piece)(p, d)
    return p.done()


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
