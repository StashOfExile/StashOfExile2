"""The framed Overlay styles: no words touch or leave the window at any size, the Name badge is in every layout."""
import os
import sys
import tkinter as tk
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import fonts, ovframes as F  # noqa: E402



def panels(cv, style, k, d):
    """The Panel layout: one window, or a style's two one after the other on their own canvas."""
    return [F.draw_panel(tk.Canvas(cv), style, k, d, piece) for piece in F.pieces(style)]


LAYOUTS = {"panel": panels, "bar": F.draw_bar,
           "split, session half": lambda cv, st, k, d: F.draw_split(cv, st, k, "run", d),
           "split, tools half": lambda cv, st, k, d: F.draw_split(cv, st, k, "tools", d)}


class Frames(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        self.addCleanup(self.root.destroy)
        fonts.load()

    def each(self, scales, data):
        for style in F.STYLES:
            for k in scales:
                for name, draw in LAYOUTS.items():
                    for d in data:
                        with self.subTest(style=style, scale=k, layout=name, zone=d["rows"][0]["value"]):
                            cv = tk.Canvas(self.root)
                            for p in (lambda r: r if isinstance(r, list) else [r])(draw(cv, style, k, d)):
                                yield name, p
                            cv.destroy()

    def test_no_words_touch_or_leave_the_window(self):
        for _name, p in self.each((1.0, 1.25, 1.5), (F.SAMPLE, F.LONGEST, F.MAP)):
            self.assertEqual(F.clashes(p), [])

    def test_the_check_sees_a_clash(self):
        p = F.Page(tk.Canvas(self.root, width=200, height=40), 1.0)
        p.text(10, 20, "Stopwatch", "Marcellus", 14, "#ffffff")
        p.text(30, 24, "Campaign", "Marcellus", 14, "#ffffff")
        self.assertEqual(F.clashes(p), ["'Stopwatch' touches 'Campaign'"])

    def test_the_name_badge_is_in_every_layout_once(self):
        seen = {}
        for name, p in self.each((1.0,), (F.SAMPLE,)):
            seen.setdefault(name.split(",")[0], []).append([s for _it, s in p.words].count(F.BADGE))
        for name, counts in seen.items():
            self.assertEqual(sum(counts), len(F.STYLES), name)

    def test_no_holes_in_a_frame(self):
        """A pixel in the see-through color inside the outline would let the game show through."""
        a = F.Art(20, 20, 1.0)
        a.box(0, 0, 20, 20, F.KEY)
        self.assertNotIn(F.rgb(F.KEY), {c for _n, c in a.shape().getcolors()})


if __name__ == "__main__":
    unittest.main()
