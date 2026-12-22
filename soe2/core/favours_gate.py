"""R-A122 step 3: the Ritual Favours window's gate. favours.find_window looks for the learned title, then, before a
title is learned or at most once a minute, for the grid and the title word. When it finds nothing, this looks again
on the same press's picture: the grid's cell borders at the window's place are a hint, scored on the picture as it
is and on its normalized copy; under favours.GRID_MIN, the title word with the grid at the word's place decides.
Nothing is learned here and nothing takes a picture. No tkinter."""
from .. import favours as FV
from . import readgate

NAME = "Favours"


def _gray(pic):
    import numpy as np
    return np.ascontiguousarray(np.asarray(pic.convert("L")))


def grid_at(pic, x, y, s, reach, norm=False):
    """-> (the lattice score, gx, gy) of the grid best placed within reach px of x, y in pic. Only the grid's own
    part of the picture is cut, and normalized when norm is set, so a miss stays quick at 4K."""
    m = int(reach * s) + 4
    cs = FV.CELL * s
    box = (max(0, int(x) - m), max(0, int(y) - m), min(pic.width, int(x + FV.COLS * cs) + m),
           min(pic.height, int(y + FV.ROWS * cs) + m))
    cut = pic.crop(box)
    g = _gray(readgate.normalize(cut) if norm else cut)
    gx, gy = FV.place_grid(g, x - box[0], y - box[1], s, reach=reach)
    return FV._lattice(g, gx, gy, cs), gx + box[0], gy + box[1]


def _best(pic, x, y, s, reach):
    return max(grid_at(pic, x, y, s, reach, norm) for norm in (False, True))


def _window(gx, gy, s, score):
    """A grid's top-left -> find_window's (x, y, scale, score)."""
    return gx - FV.GRID_DX * s, gy - FV.GRID_DY * s, s, score


def rescue(pic, game_h, game_w):
    """The press's picture of the window's part, after find_window found nothing -> (window or None, why). window:
    find_window's (x, y, scale, score). The anchor: the title word read in the title's search area, and the grid
    at the word's place scoring GRID_MIN. The word alone, as on a chat line, is not the window."""
    from PIL import Image
    from .. import gameart as GA
    s = game_h / float(FV.BASE_H)
    score, gx, gy = _best(pic, FV.GRID_AT[0] * s, FV.GRID_AT[1] * s, s, FV.GRID_NEAR)
    found = {}

    def anchor():
        x1 = min(int(game_w * FV.TITLE_SEARCH[2]), int(game_h * 16 / 9 * FV.TITLE_SEARCH[2]), pic.width)
        area = pic.crop((0, 0, x1, min(pic.height, int(game_h * FV.TITLE_SEARCH[3]))))
        box = GA.find_word(Image.fromarray(_gray(area)), FV.TITLE_WORDS)
        if box is None:
            return ""
        sc, wx, wy = _best(pic, box[0] + FV.OCR_GRID[0] * s, box[1] + FV.OCR_GRID[1] * s, s, FV.GRID_REACH)
        if sc < FV.GRID_MIN:
            return ""
        found["win"] = _window(wx, wy, s, sc)
        return f"title read, grid {sc:.0f}"
    verdict, why = readgate.decide(NAME, score, FV.GRID_MIN, anchor)
    why = f"{why}; light {readgate.light(pic)}"
    if verdict != "read":
        return None, why
    return found.get("win") or _window(gx, gy, s, score), why
