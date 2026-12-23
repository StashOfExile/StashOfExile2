"""B-4, a player's Ritual window, 23 Dec 2026: a reward you already deferred is drawn gray, with a badge at its foot.
Its colors are gone, so the color compare in soe2/gameart.py scored the right omen 0.77, under the 0.80 it needs, and
the reward got no tag. A gray cell is compared by shape instead: its light and dark detail against the same detail of
poe.ninja's pictures. Works only on the press's one picture. No tkinter."""
CELL = 70
PART = (10, 44, 17, 64)            # the part compared, y0, y1, x0, x1 of a 70 px cell, over the badge
COUNT = (26, 36)                   # and not above and left of here: the stack number is there
REACH = 3                          # px the cell may sit off, each way
MIN, BY = 0.70, 0.05               # the player's omen: 0.86. Real slot pictures made gray: none under 0.70 or wrong
GRAY = 16.0                        # the art's color strength: his deferred omen 3, lit rewards 24 and up


def _np():
    import cv2
    import numpy as np
    return cv2, np


def _detail(bgr):
    cv2, np = _np()
    g = bgr.astype(np.float32).mean(-1)
    return cv2.GaussianBlur(g, (0, 0), 1) - cv2.GaussianBlur(g, (0, 0), 5)


def _unit(a):
    """The part's pixels but for the stack number's, mean 0 and length 1."""
    _cv2, np = _np()
    keep = np.ones(a.shape, bool)
    keep[:COUNT[0] - PART[0], :COUNT[1] - PART[2]] = False
    a = a[keep]
    a = a - a.mean()
    n = float(np.linalg.norm(a))
    return a / n if n else a


def sized(cell):
    cv2, _n = _np()
    return cell if cell.shape[:2] == (CELL, CELL) else cv2.resize(cell, (CELL, CELL), interpolation=cv2.INTER_AREA)


def strength(cell):
    """How much color the art has: over the pixels brighter than the dark backing. None: nothing bright enough."""
    _cv2, np = _np()
    y0, y1, x0, x1 = PART
    a = sized(cell)[y0:y1, x0:x1].astype(np.float32)
    lit = a.mean(-1) > 55
    if lit.sum() < 40:
        return None
    return float((a.max(-1) - a.min(-1))[lit].mean())


def is_gray(cell):
    s = strength(cell)
    return s is not None and s < GRAY


def rank(cell, looks, n=4):
    """[(score, name)] best first. looks: gameart.Looks."""
    _cv2, np = _np()
    got = getattr(looks, "_gray", None)
    if got is None or len(got) != len(looks.keys):
        y0, y1, x0, x1 = PART
        got = looks._gray = np.stack([_unit(_detail(looks.pictures[k])[y0:y1, x0:x1]) for k in looks.keys])
    d, best = _detail(sized(cell)), None
    y0, y1, x0, x1 = PART
    for dy in range(-REACH, REACH + 1):
        for dx in range(-REACH, REACH + 1):
            s = got @ _unit(d[y0 + dy:y1 + dy, x0 + dx:x1 + dx])
            best = s if best is None else np.maximum(best, s)
    return [(float(best[i]), looks.keys[i]) for i in np.argsort(-best)[:n]]


def names(cell, looks):
    """-> (the reward's name or None, its score, the names it could be). Only for a gray cell."""
    if looks is None or not len(looks) or not cell.size or min(cell.shape[:2]) < 20 or not is_gray(cell):
        return None, 0.0, []
    top = rank(cell, looks)
    if not top or top[0][0] < MIN:
        return None, top[0][0] if top else 0.0, []
    near = [n for s, k in top if s > top[0][0] - BY for n in (looks.names.get(k) or [k])]
    return (near[0] if len(near) == 1 else None), top[0][0], near
