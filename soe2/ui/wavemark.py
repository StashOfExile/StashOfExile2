"""Search matches as a wavy underline in the theme's accent, A134, Worm, 22 Dec 2026: "Instead of the colored
highlighting on text (makes it difficult to read, it should switch to wavy lines)". The words keep their own color.

Tk has no wavy underline: a text tag's underline is always straight, and a canvas text has none at all. So the wave is
a line drawn under the letters.

    points(x1, x2, y, amp, step)       -> the wave's points, flat list, no tkinter
    under(cv, x1, x2, y, font, color)  -> draws it on a canvas under text whose top is y
    word(text, s, font, fg, bg, color) -> puts s at the end of a Text widget with the wave under it"""
import tkinter as tk


def points(x1, x2, y, amp, step):
    out, x, up = [], x1, False
    while x < x2:
        out += [x, y - amp if up else y + amp]
        x, up = x + step, not up
    return out + [x2, y - amp if up else y + amp]


def size(font):
    """(half height, half wave length, line width) for a font: bigger text gets a bigger wave."""
    lh = font.metrics("linespace")
    return max(1.5, lh / 14), max(4, round(lh / 5)), 2 if lh >= 26 else 1


def under(cv, x1, x2, y, font, color):
    amp, step, width = size(font)
    base = y + font.metrics("ascent") + amp + 1
    return cv.create_line(*points(x1, max(x2, x1 + 2 * step), base, amp, step), fill=color, width=width, tags="wave")


def word(text, s, font, fg, bg, color):
    """The matched letters as a small canvas in the text, made when they scroll into view."""
    def make():
        w, h = font.measure(s), font.metrics("linespace")
        cv = tk.Canvas(text, width=w, height=h, bg=bg, highlightthickness=0, bd=0, cursor="arrow")
        cv.create_text(0, 0, text=s, font=font, fill=fg, anchor="nw")
        under(cv, 0, w, 0, font, color)
        cv.bind("<MouseWheel>", lambda e: text.yview_scroll(-3 if e.delta > 0 else 3, "units"))
        cv.bind("<Button-4>", lambda e: text.yview_scroll(-3, "units"))
        cv.bind("<Button-5>", lambda e: text.yview_scroll(3, "units"))
        return cv
    text.window_create("end", create=make, align="top")
