"""Scan stash, any tab: what is in the grid that shows, from one Read Key press's picture.

Owner, 25 Dec 2026, canvas "Scan stash, any tab": open any tab, press the Read Key, each item gets its price. A normal tab
(12 x 12 cells), a quad tab (24 x 24), the inventory (12 x 5) and the extra inventory the Titan's Hulking Form brings
(4 x 5, between the stash and the inventory). The tabs with fixed slots (Currency, Essence ...) stay with stashread.

An item is named by its picture. The pictures are the ones already downloaded from the game's image server for the prices
(gameart.cache_file); nothing is downloaded or saved here. An item it isn't sure of is None, never a guess.
GGG ToS: reads one picture taken by the player's own key press; sends nothing."""
from collections import namedtuple

Grid = namedtuple("Grid", "kind x y cell cols rows")      # x, y: its top left in the picture; cell: px
Found = namedtuple("Found", "grid col row w h name count unique box")
MAYBE = .62                                               # looks like a known item, not sure which: shown as "?"
STASH = (22.5, 168.5, 841.2)                              # at 1440 px high: the open tab's left, top and side
BAG = (22.5, 787.0, 70.2)                                 # the inventory: from the picture's right edge, top, cell
CHEST = (1184.0, 787.0, 70.2, 4, 5)                       # the Titan's extra one: from the right edge too
PX = 16                                                   # a cell is compared at PX x PX
ONE = (.87, .82, .16)                                     # one-cell items: the same, stricter
MARKED = (.55, .08)                                       # one with the II or III of a Greater or Perfect Orb
SURE, CLEAR, LEAD = .80, .70, .04                         # named at SURE, or at CLEAR when LEAD ahead of the next
# A158, his uniques tab (7 of 89 not named) and gear tab (rares named as uniques, or cut into several "?"): a bigger item
# that isn't clear is looked at again, moved a pixel or two and a little smaller, as the game centers it. The right
# unique then leads the next one by .26 and more, a rare by .23 at most. (at least this alike, this far ahead)
NUDGES = [(a, x, y) for a in (.94, 1.0) for x in (0, -1, -2) for y in (0, 2)]          # size, and px in a quad tab
AGAIN, NARROW = ((.74, .2), (.68, .24), (.645, .33)), (.78, .22)   # NARROW: one cell wide needs more, two items above each other look like one
HINT = (.62, .2)                                          # less than that and at least this: "?"
LINE = 2.0                                                # how much brighter a grid line is than the cells beside it
# how far (x, y) in px a one-cell item is looked for round its place, by whether the cells are small
MOVES = {False: [(x, y) for x in (0, -1, -2, -3, 1) for y in (0, -1, -2, 1)], True: [(x, y) for x in (0, -1, 1) for y in (0, -1, 1)]}
SCALES_SMALL, SCALES = (1.5, 1.55, 1.6, 1.65, 1.7), (.86, .9, .94, 1.0)     # the stack number's size, by cell size


def _np():
    import cv2
    import numpy as np
    return cv2, np


# ---------------------------------------------------------------- where the grids are
def _lines(gray, x0, y0, cell, cols, rows, exact=False):
    """Per grid line and row: how much brighter the line is than the cells on both sides. exact: the line must be right
    on its place, not a pixel beside it."""
    _cv2, np = _np()
    out = np.zeros((rows, cols - 1), np.float32)
    for i in range(1, cols):
        x = int(round(x0 + i * cell))
        for r in range(rows):
            s = gray[int(y0 + (r + .25) * cell):int(y0 + (r + .8) * cell), max(0, x - 5):x + 6]
            if s.shape[1] < 11 or not s.shape[0]:
                return out * 0
            s = s.mean(axis=0)
            out[r, i - 1] = (s[5] if exact else s[4:7].max()) - max(s[1:3].mean(), s[8:10].mean())
    return out


def _share(lines):
    return float((lines > LINE).mean()) if lines.size else 0.0


def _settle(gray, x0, y0, cell, cols, rows):
    """The grid's place to the pixel: a window's border moves it a little. -> (share of lines seen, x, y)"""
    med = _np()[1].median

    def nearest(img, a0, b0, n, m):
        return max((0, -1, 1, -2, 2), key=lambda d: float(med(_lines(img, a0 + d, b0, cell, n, m, True))))
    x = x0 + nearest(gray, x0, y0, cols, rows)
    y = y0 + nearest(gray.T, y0, x, rows, cols)
    return _share(_lines(gray, x, y0, cell, cols, rows)), x + 1, y + 1             # (an item starts inside its line)


def grids(bgr):
    """The grids that show in a picture of the whole game -> [Grid]: the open tab's first, if it is a grid."""
    cv2, np = _np()
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    h, w = gray.shape
    k, out = h / 1440.0, []
    x, y, side = (v * k for v in STASH)
    quad = _lines(gray, x, y, side / 24, 24, 24)
    if _share(quad[:, 0::2]) >= .5 and _share(quad[:, 1::2]) >= .5:
        _s, gx, gy = _settle(gray, x, y, side / 24, 24, 24)
        out.append(Grid("quad", gx, gy, side / 24, 24, 24))
    else:
        share, gx, gy = _settle(gray, x, y, side / 12, 12, 12)
        if share >= .5 and _share(quad[:, 0::2]) < .35:
            out.append(Grid("tab", gx, gy, side / 12, 12, 12))
    left, y, c = (v * k for v in BAG)
    for kind, x0, cols, rows in (("bag", w - left - 12 * c, 12, 5), ("chest", w - CHEST[0] * k, CHEST[3], CHEST[4])):
        share, gx, gy = _settle(gray, x0, y, c, cols, rows)
        if share >= .7:
            out.append(Grid(kind, gx, gy, c, cols, rows))
    return out


# ---------------------------------------------------------------- what an item is
class Pictures:
    """The pictures items are compared with, by size in cells. add() then names()."""

    def __init__(self):
        self._raw, self._made, self._names = {}, {}, None

    def __len__(self):
        return sum(len(v) for v in self._raw.values())

    def add(self, names, pic, w=1, h=1, unique=False):
        """names: every item this one picture stands for. pic: a file or BGRA pixels."""
        from .gameart import load
        cv2, np = _np()
        im = load(pic)
        if im is None:
            return False
        if (w, h) == (1, 1):                      # (drawn a little smaller than its cell: gameart.SCALE)
            from .gameart import SCALE
            big = cv2.resize(im, (int(round(PX * 8 * SCALE)),) * 2, interpolation=cv2.INTER_AREA if len(im) > PX * 8 else cv2.INTER_LINEAR)
            edge = PX * 8 - len(big)
            im = cv2.copyMakeBorder(big, edge // 2, edge - edge // 2, edge // 2, edge - edge // 2, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
        t = cv2.resize(im, (w * PX, h * PX), interpolation=cv2.INTER_AREA).astype(np.float32)
        self._raw.setdefault((w, h), []).append((tuple(names), bool(unique), t[..., :3], t[..., 3] / 255))
        self._made.pop((w, h), None)
        self._names = None
        return True

    def sizes(self):
        return sorted(self._raw)

    def entry(self, size, i):
        return self._raw[size][i][:2]

    def where(self, name):
        """The one-cell picture this item has -> its number, or None."""
        if self._names is None:
            self._names = {n: i for i, r in enumerate(self._raw.get((1, 1), ())) if not r[1] for n in r[0]}
        return self._names.get(name)

    def _stack(self, size):
        """This size's pictures as matrices, once per way sockets can cover them -> [(weights, colors, worth)]"""
        if size in self._made:
            return self._made[size]
        _cv2, np = _np()
        w, h = size
        rows = self._raw[size]
        art = np.stack([r[2] for r in rows]).reshape(len(rows), -1, 3)
        alpha = np.stack([r[3] for r in rows]).reshape(len(rows), -1)
        out = []
        for hole, less in _covers(w, h):
            a = alpha * hole.reshape(1, -1)
            total = a.sum(1) + 1e-6
            seen = a.sum(1) >= .42 * alpha.sum(1)
            mean = (a[..., None] * art).sum(1) / total[:, None]
            var = ((a[..., None] * art * art).sum(1) / total[:, None] - mean ** 2).sum(1)
            out.append((a.T, [(a * art[..., c]).T for c in range(3)], total, mean, var, seen, less))
        self._made[size] = out
        return out

    def scores(self, cells, size):
        """cells: (n, h*PX, w*PX, 3) float32 -> (n, pictures): 1.0 is the same picture. Each color is compared round
        its own middle, so a cell of one plain color looks like nothing."""
        _cv2, np = _np()
        x = cells.reshape(len(cells), -1, 3)
        best = None
        for a, colors, total, mean, var, seen, less in self._stack(size):
            cov = np.zeros((len(x), len(total)), np.float32)
            vx = np.zeros_like(cov)
            for c in range(3):
                xc = x[..., c]
                m = xc @ a / total
                cov += xc @ colors[c] / total - m * mean[:, c]
                vx += (xc * xc) @ a / total - m * m
            q = cov / np.sqrt(np.maximum(vx * var, 1e-3))
            q[vx < .08 * var] = 0
            q[:, ~seen] = 0
            q -= less
            best = q if best is None else np.maximum(best, q)
        return best


    def under_ink(self, cells, free):
        """One-cell items again, with the pixels under the cell's white letters left out (free: 0 there): in a quad
        tab the stack number and a Greater Orb's II cover half the item. -> (n, pictures)"""
        _cv2, np = _np()
        a, colors, _t, _m, _v, _s, _l = self._stack((1, 1))[0]
        rows = self._raw[(1, 1)]
        alpha = np.stack([r[3] for r in rows]).reshape(len(rows), -1)
        art = np.stack([r[2] for r in rows]).reshape(len(rows), -1, 3)
        x, f = cells.reshape(len(cells), -1, 3), free.reshape(len(free), -1)
        total = f @ alpha.T + 1e-6
        cov, vx, vr = (np.zeros_like(total) for _ in range(3))
        for c in range(3):
            xc, ac = x[..., c] * f, (alpha * art[..., c]).T
            m, r = xc @ alpha.T / total, f @ ac / total
            cov += xc @ ac / total - m * r
            vx += (xc * x[..., c]) @ alpha.T / total - m * m
            vr += f @ (alpha * art[..., c] ** 2).T / total - r * r
        q = cov / np.sqrt(np.maximum(vx * vr, 1e-3))
        q[(vx < .08 * vr) | (total < .35 * alpha.sum(1))] = 0
        return q - .02


def _free(cell):
    """Where a cell's picture shows between its white letters and their black edge -> PX x PX of 0 and 1."""
    cv2, np = _np()
    g = cell.astype(np.int16)
    ink = (((g.min(axis=2) > 140) & (g.max(axis=2) - g.min(axis=2) < 25)) | (g.max(axis=2) < 24)).astype(np.float32)
    n = len(ink)
    ink[:int(.08 * n)] = ink[int(.82 * n):] = 0
    return (cv2.resize(ink, (PX, PX), interpolation=cv2.INTER_AREA) < .35).astype(np.float32)


def small_mark(cell):
    """A quad tab's cell -> "II" or "III" for a Greater or Perfect one, else "". The bars reach lower than any stack
    number, so only their feet are counted."""
    _cv2, np = _np()
    g = cell.astype(np.int16)
    n = len(g)
    white = (g.min(axis=2) > 170) & (g.max(axis=2) - g.min(axis=2) < 40)
    foot = white[int(.57 * n):int(.69 * n), int(.35 * n):int(.95 * n)]
    if not foot.size:
        return ""
    bars = np.diff(np.concatenate([[0], foot.all(axis=0).astype(np.int8), [0]]))
    wide = np.flatnonzero(bars == -1) - np.flatnonzero(bars == 1)
    return "I" * len(wide) if len(wide) in (2, 3) and wide.max() <= .12 * n else ""


def _hidden(cell, n):
    """Is a digit of the stack number behind the II or III of a quad tab's cell? The tops of the digits show above the
    bars: more tops than digits read."""
    _cv2, np = _np()
    g = cell.astype(np.int16)
    k = len(g)
    white = (g.min(axis=2) > 170) & (g.max(axis=2) - g.min(axis=2) < 40)
    tops = white[int(.16 * k):int(.3 * k), :int(.9 * k)].any(axis=0).astype(np.int8)
    return int((np.diff(np.concatenate([[0], tops])) == 1).sum()) > len(str(n or ""))


def numbered(cell):
    """Is a stack number drawn in this cell's corner? White strokes the height of a digit, on a digit's line."""
    cv2, np = _np()
    g = cell.astype(np.int16)
    k = len(g)
    white = ((g.min(axis=2) > 185) & (g.max(axis=2) - g.min(axis=2) < 40)).astype(np.uint8)
    lo, hi = (.26, .42) if k < 45 else (.17, .32)          # (a quad tab draws them bigger for its cells)
    n, _lab, st, _c = cv2.connectedComponentsWithStats(white[:int(.62 * k) if k < 45 else int(.4 * k), :int(.9 * k)], 8)
    return any(lo * k <= st[i][3] <= hi * k and st[i][2] <= .34 * k and st[i][0] <= (.55 if k < 45 else .25) * k and st[i][1] >= .04 * k
               and st[i][4] <= .75 * st[i][2] * st[i][3] + 6 for i in range(1, n))


def _covers(w, h):
    """The parts of an item's picture that may not show: the stack number's corner on one cell, sockets on gear."""
    _cv2, np = _np()
    whole = np.ones((h * PX, w * PX), np.float32)
    if (w, h) == (1, 1):
        whole[:PX // 2, :int(PX * .75)] = 0
        return [(whole, 0.0)]
    ys, xs = np.mgrid[:h * PX, :w * PX]
    cy, cx = h * PX / 2, w * PX / 2
    ways = [[(cx, cy)]]
    if w == 2:
        ways.append([(cx - PX / 2, cy), (cx + PX / 2, cy)])
        if h >= 3:
            ways.append([(cx, cy - PX / 2), (cx, cy + PX / 2)])
    out = [(whole, 0.0)]
    for way in ways:
        m = whole.copy()
        for px, py in way:
            m[(xs - px) ** 2 + (ys - py) ** 2 < (PX * .55) ** 2] = 0
        out.append((m, .03))
    return out


def holds(cell):
    """Does this cell hold something? (its picture, or the dark blue or red the game draws behind an item)"""
    _cv2, np = _np()
    g = cell[2:-2, 2:-2].astype(np.int16)
    if not g.size:
        return False
    return bool((np.abs(g - g.mean(axis=(0, 1))).mean() > 9 and g.max() > 110)
                or (g[..., 0] - g[..., 1] > 25).mean() > .25 or (g[..., 2] - g[..., 1] > 25).mean() > .4)


def slots(bgr):
    """The filled one-cell slots of an open tab that is no grid, found by the dark blue behind each item -> [(x, y, side)].
    For a tab the app has no layout of, and for slots the game added or moved."""
    cv2, np = _np()
    k = bgr.shape[0] / 1440.0
    x0, y0, side = (int(v * k) for v in STASH)
    p = bgr[y0:y0 + side + int(8 * k), max(0, x0 - 4):x0 + side + 4].astype(np.int16)
    b, g, r = p[..., 0], p[..., 1], p[..., 2]
    navy = ((b > r + 12) & (b > g + 8) & (b < 140) & (r < 70)).astype(np.uint8)
    navy = cv2.morphologyEx(navy, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    navy = cv2.morphologyEx(navy, cv2.MORPH_CLOSE, np.ones((max(3, int(9 * k)),) * 2, np.uint8))
    n, _l, st, _c = cv2.connectedComponentsWithStats(navy)
    return [(int(x) + max(0, x0 - 4), int(y) + y0, max(int(w), int(h))) for x, y, w, h, _a in st[1:n]
            if 64 * k <= w <= 76 * k and 64 * k <= h <= 76 * k]


def count(bgr, x, y, cell):
    """The stack number at this cell -> int, or None. The picture is evened out first: a dim screen reads the same."""
    from . import stashread as R
    cv2, np = _np()
    x, y, c, p = int(round(x)), int(round(y)), int(round(cell)), 3
    a = bgr[max(0, y - p):y + c + p, max(0, x - p):x + c + p].astype(np.float32)
    if not a.size:
        return None
    top = np.percentile(a[:int(.62 * c)].max(axis=2), 99.3)
    a = np.clip(a * (255 / max(top, 60)), 0, 255).astype(np.uint8)
    small, best = cell < 45, (0.0, "")
    for f in SCALES_SMALL if small else SCALES:
        k = cell / 70.1 * f
        for up in (1, 2) if small else (1,):
            b = a if up == 1 else cv2.resize(a, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
            s = R._read_run(b, (p * up, p * up, c * up, c * up), k * up)
            if s[1] and (s[0], len(s[1])) > (best[0], len(best[1])):
                best = s
    return R._value(best[1])


def read(bgr, grid, pics, which=None):
    """One grid -> [Found], left to right in rows. name is None for one that looks like a known item, not sure
    which; an item like none of the pictures (a rare, a base) isn't in the list;
    count is None with no number drawn, 0 with one that can't be read.
    which(names, cell picture): the one item of several that share a picture, or None."""
    cv2, np = _np()
    full = np.zeros((grid.rows, grid.cols), bool)

    def crop(c, r, w=1, h=1, dx=0, dy=0):
        return bgr[int(round(grid.y + r * grid.cell)) + dy:int(round(grid.y + (r + h) * grid.cell)) + dy,
                   int(round(grid.x + c * grid.cell)) + dx:int(round(grid.x + (c + w) * grid.cell)) + dx]
    for r in range(grid.rows):
        for c in range(grid.cols):
            full[r, c] = holds(crop(c, r))
    cand, maybe = [], []
    for size in pics.sizes():
        w, h = size
        at = [(c, r) for r in range(grid.rows - h + 1) for c in range(grid.cols - w + 1) if full[r:r + h, c:c + w].all()]
        if not at:
            continue
        q = None
        for dx, dy in MOVES[grid.cell < 45] if w * h == 1 else ((0, 0),):                          # (a cell is rarely
            x = np.stack([cv2.resize(crop(c, r, w, h, dx, dy), (w * PX, h * PX), interpolation=cv2.INTER_AREA)   # on
                          for c, r in at])                                                   # whole pixels)
            got = pics.scores(x.astype(np.float32), size)
            q = got if q is None else np.maximum(q, got)
            if w * h == 1 and grid.cell < 45:
                q = np.maximum(q, pics.under_ink(x.astype(np.float32), np.stack([_free(crop(c, r, 1, 1, dx, dy))
                                                                                 for c, r in at])))
        near = {}
        if w * h > 1:
            again = [int(j) for j in np.flatnonzero((q.max(axis=1) >= .45) & (q.max(axis=1) < SURE + .1))]
            near = dict(zip(again, _again(bgr, grid, pics, size, [at[j] for j in again])))
        shared = np.array([any(n.startswith(("Greater ", "Perfect ")) for n in names) and len(names) > 1
                           for names in (pics.entry(size, i)[0] for i in range(q.shape[1]))])
        for j, ((c, r), s) in enumerate(zip(at, q)):
            marked = w * h == 1 and grid.cell < 45 and s.max() < ONE[0] and bool(small_mark(crop(c, r)))
            if marked:                                   # only an orb with Greater and Perfect kinds carries the mark
                s = np.where(shared, s, 0)
            o = np.argsort(-s)[:2]
            top = float(s[o[0]])
            lead = top - (float(s[o[1]]) if len(o) > 1 else 0.0)
            one = w * h == 1                              # (a corner of a bigger item can look like a small one)
            if top >= MARKED[0] and lead >= MARKED[1] if marked else top >= ONE[0] or top >= ONE[1] and lead >= ONE[2] if one \
                    else top >= SURE or top >= CLEAR and lead >= LEAD and (w > 1 or top >= NARROW[0] or lead >= NARROW[1]):
                # a bigger item wins over a small one that looks like a part of it
                cand.append((top + .12 * (w * h > 1) + .04 * min(w * h, 6), c, r, w, h, int(o[0]), lead))
            elif one:
                if top >= MAYBE:
                    maybe.append((top + .04, c, r, w, h))
            elif j in near:
                top, lead, i = near[j]
                if any(top >= t and lead >= n for t, n in AGAIN):
                    cand.append((top + .12 + .04 * min(w * h, 6), c, r, w, h, i, lead))
                elif top >= HINT[0] and lead >= HINT[1]:
                    maybe.append((top + .04 * min(w * h, 6), c, r, w, h))
    cand.sort(reverse=True)
    used, out = np.zeros_like(full), []
    for _v, c, r, w, h, i, lead in cand:
        if used[r:r + h, c:c + w].any():
            continue
        used[r:r + h, c:c + w] = True
        names, unique = pics.entry((w, h), i)
        name = None
        if lead >= .01:
            name = which(names, crop(c, r, w, h)) if which and not unique else names[0] if len(names) == 1 else None
        n = count(bgr, grid.x + c * grid.cell, grid.y + r * grid.cell, grid.cell) if w * h == 1 and not unique else None
        if n is None and w * h == 1 and not unique and numbered(crop(c, r)):
            n = 0
        if n is None and w * h == 1 and not unique and _v < ONE[0] + .04:
            continue                                      # (a stack always shows its number: a piece of a bigger item)
        if n and w * h == 1 and _v < ONE[0] + .05 and not numbered(crop(c, r)):
            continue                                      # (A158: his gear tabs held "Lesser Charging Runes")
        if n and grid.cell < 45 and small_mark(crop(c, r)) and _hidden(crop(c, r), n):
            n = 0                                         # (0: a number is there and can't be read)
        if n and n > (300 if name and "Splinter" in name else 100):
            n = 0                                         # (no stack in a grid is that big: a digit too many)
        out.append(_found(grid, c, r, w, h, name, n, unique))
    for _v, c, r, w, h in sorted(maybe, reverse=True):
        if not used[r:r + h, c:c + w].any() and (w * h > 1 or numbered(crop(c, r)) and count(      # (one cell: only a
                bgr, grid.x + c * grid.cell, grid.y + r * grid.cell, grid.cell)):   # stack, never a piece of a bigger item)
            used[r:r + h, c:c + w] = True
            out.append(_found(grid, c, r, w, h, None, None, False))
    return sorted(out, key=lambda f: (f.row, f.col))


def _again(bgr, grid, pics, size, places):
    """Bigger items at NUDGES round their places -> for each (how alike at its best, how far ahead of the next, which
    picture). Compared 20 places at a time: one by one took most of a tab's read."""
    cv2, np = _np()
    (w, h), cell, out = size, grid.cell, []
    k = cell / 35.0
    for i in range(0, len(places), 20):
        cut = []
        for c, r in places[i:i + 20]:
            x0, y0 = grid.x + (c + w / 2) * cell, grid.y + (r + h / 2) * cell
            for a, dx, dy in NUDGES:
                x, y, hw, hh = x0 + dx * k, y0 + dy * k, w * cell * a / 2, h * cell * a / 2
                p = bgr[max(0, int(round(y - hh))):int(round(y + hh)), max(0, int(round(x - hw))):int(round(x + hw))]
                cut.append(cv2.resize(p, (w * PX, h * PX), interpolation=cv2.INTER_AREA))
        got = pics.scores(np.stack(cut).astype(np.float32), size)
        for n in range(0, len(got), len(NUDGES)):
            q = got[n:n + len(NUDGES)]
            s = q[int(q.max(axis=1).argmax())]
            o = np.argsort(-s)[:2]
            out.append((float(s[o[0]]), float(s[o[0]] - (s[o[1]] if len(o) > 1 else 0)), int(o[0])))
    return out


def agrees(bgr, slots, pics):
    """Do these slots hold the items this kind of tab keeps there? slots: [(name, (x, y, w, h))], only filled ones.
    -> (how many do, how many could be checked)"""
    cv2, np = _np()
    known = [(pics.where(n), r) for n, r in slots if pics.where(n) is not None and r[2] >= 16 and r[2] == r[3]]
    known = [(i, bgr[y:y + h, x:x + w]) for i, (x, y, w, h) in known]
    known = [(i, c) for i, c in known if c.size and holds(c)]
    if not known:
        return 0, 0
    q = pics.scores(np.stack([cv2.resize(c, (PX, PX), interpolation=cv2.INTER_AREA) for _i, c in known])
                    .astype(np.float32), (1, 1))
    return sum(1 for (i, _c), s in zip(known, q) if s[i] >= CLEAR and s[i] >= s.max() - .02), len(known)


def _found(g, c, r, w, h, name, n, unique):
    box = (int(round(g.x + c * g.cell)), int(round(g.y + r * g.cell)), int(round(w * g.cell)), int(round(h * g.cell)))
    return Found(g.kind, c, r, w, h, name, n, unique, box)
