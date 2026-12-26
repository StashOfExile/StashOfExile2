"""The card's title band and its fading lines, in the item's own rarity color. Owner, 25 Dec 2026: "Needs at the very
least, to have the headerbar color-matched to the basetype of the item … just close enough that it feels familiar".

Drawn here with Pillow from one color: a dark band with a glow in its middle, in a thin double frame with cut corners.
No game picture and no game file."""
import collections

from ..ovframes import mix, rgb

KEEP = 48
GLOW, DARK = .26, .07                 # how much of the rarity color the middle and the ends take
INK = "#0b0a0c"


def shades(color):
    """(the middle of the band, its ends, its line)"""
    return mix(INK, color, GLOW), mix(INK, color, DARK), mix(INK, color, .62)


def readable(color, least=4.5):
    """The rarity color for words on the band: lighter until it reads there."""
    from ..style import contrast
    under = "#%02x%02x%02x" % shades(color)[0]
    out = color
    for t in (0, .12, .24, .36, .5):
        out = "#%02x%02x%02x" % mix(color, "#ffffff", t)
        if contrast(out, under) >= least:
            break
    return out


def _bump(w, low=0.0):
    """A mask one pixel tall: full in the middle, low at both ends."""
    from PIL import Image
    n = 64
    row = Image.new("L", (n, 1))
    for i in range(n):
        x = abs(2 * i / (n - 1) - 1)
        row.putpixel((i, 0), round(255 * (low + (1 - low) * (1 - x * x) ** 1.5)))
    return row.resize((max(1, w), 1), Image.BICUBIC)


def draw(w, h, color, kind="band"):
    """-> a Pillow picture. kind: "band", the title's, or "line", a rule that fades out at its ends."""
    from PIL import Image
    mid, end, line = shades(color)
    w, h = max(1, int(w)), max(1, int(h))
    if kind == "line":
        from .tokens import BG_PANEL
        im = Image.new("RGB", (w, h), rgb(BG_PANEL))
        im.paste(Image.new("RGB", (w, h), line), (0, 0), _bump(w).resize((w, h)))
        return im
    im = Image.new("RGB", (w, h), rgb(end))
    im.paste(Image.new("RGB", (w, h), mid), (0, 0), _bump(w, .15).resize((w, h)))
    if w < 40 or h < 16:
        return im
    from PIL import ImageDraw
    d, dim, cut = ImageDraw.Draw(im), mix(end, line, .45), 6        # A157: a frame all round, its corners cut, a second
    for i, c in ((0, line), (3, dim)):                              # line inside it and a small stud at each end
        n, x1, y1 = cut if i == 0 else cut - 2, w - 1 - i, h - 1 - i
        d.line([(i + n, i), (x1 - n, i), (x1, i + n), (x1, y1 - n), (x1 - n, y1), (i + n, y1), (i, y1 - n), (i, i + n), (i + n, i)], fill=c)
    for x in (12, w - 13):
        d.polygon([(x - 4, h // 2), (x, h // 2 - 4), (x + 4, h // 2), (x, h // 2 + 4)], fill=mix(end, line, .25), outline=line)
    for x, y in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):       # (outside the cut corners: the card)
        s, t = (1 if x == 0 else -1), (1 if y == 0 else -1)
        from .tokens import BG_PANEL
        d.polygon([(x, y), (x + s * (cut - 1), y), (x, y + t * (cut - 1))], fill=rgb(BG_PANEL))
    return im


def picture(cv, w, h, color, kind="band"):
    """The same, as a Tk picture for this window, kept for the next draw."""
    from PIL import ImageTk
    kept = cv._root().__dict__.setdefault("_band_kept", collections.OrderedDict())       # (a picture lives as long as its app)
    key = (int(w), int(h), color, kind)
    got = kept.pop(key, None)
    if got is None:
        got = ImageTk.PhotoImage(draw(w, h, color, kind), master=cv)
    kept[key] = got
    while len(kept) > KEEP:
        kept.popitem(last=False)
    return got
