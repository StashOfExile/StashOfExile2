"""How a found word looks in Game Search, A137, Worm, 22 Dec 2026, "B and C together": bold, in the theme's accent,
with a thin box in the same color. The accent moves toward the text color where it would not read on what is under it.

    color(ground)                         -> the accent, readable on ground
    width(s, hits, font, bold)            -> how wide s draws with its hits marked
    draw(cv, x, y, s, hits, font, bold, fill, hit) -> draws s on a canvas, top left at x, y
    word(text, s, bold, bg)               -> puts a found word at the end of a Text widget
hits: soe2/gamecards.py's matches(), [(start, end)]. A box takes room, so nothing beside it is touched."""
import tkinter as tk

from ..core.changemark import legible

PAD = 3                                                # px between the word and its box


def color(ground):
    from ..style import C
    return legible(C["accent"], ground, C["text"])


def _parts(s, hits):
    pos = 0
    for a, b in hits:
        yield s[pos:a], False
        yield s[a:b], True
        pos = b
    yield s[pos:], False


def width(s, hits, font, bold):
    return sum(bold.measure(t) + 2 * PAD if hit else font.measure(t) for t, hit in _parts(s, hits))


def _boxed(cv, x, y, s, bold, hit):
    w = bold.measure(s) + 2 * PAD
    cv.create_rectangle(x, y, x + w - 1, y + bold.metrics("linespace") - 1, outline=hit, fill="", tags="hit")
    cv.create_text(x + PAD, y, text=s, font=bold, fill=hit, anchor="nw", tags="hit")
    return w


def draw(cv, x, y, s, hits, font, bold, fill, hit):
    for t, found in _parts(s, hits):
        if found:
            x += _boxed(cv, x, y, t, bold, hit)
        elif t:
            cv.create_text(x, y, text=t, font=font, fill=fill, anchor="nw")
            x += font.measure(t)


def word(text, s, bold, bg):
    """The found word as a small canvas in the text, made when it scrolls into view."""
    def make():
        cv = tk.Canvas(text, width=bold.measure(s) + 2 * PAD, height=bold.metrics("linespace"), bg=bg,
                       highlightthickness=0, bd=0, cursor="arrow")
        _boxed(cv, 0, 0, s, bold, color(bg))
        cv.bind("<MouseWheel>", lambda e: text.yview_scroll(-3 if e.delta > 0 else 3, "units"))
        cv.bind("<Button-4>", lambda e: text.yview_scroll(-3, "units"))
        cv.bind("<Button-5>", lambda e: text.yview_scroll(3, "units"))
        return cv
    text.window_create("end", create=make, align="top")
