"""The framed Overlay styles: no words touch or leave the window at any size, the Name badge is in every layout, and a
long text takes two lines, then ends in "…" with the whole text on its hover."""
import json
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import campaign as CP, fonts, hudart, ovframes as F, ovlight as OL  # noqa: E402


def longest():
    """A page with the longest zone name, step and next line in the campaign guide, and the longest rewards line."""
    with open(os.path.join(ROOT, "data", "campaign.json"), encoding="utf-8") as f:
        acts = json.load(f)["acts"]
    steps = [s for a in (acts if isinstance(acts, list) else acts.values()) for s in a["steps"]]
    said = [t for s in steps for r in (s, s.get("speed") or {}, s.get("rush") or {})
            for t in (r.get("do"), r.get("back")) if t]
    said = [CP._split_to(t) for t in said]
    got = CP.got_text({"points": (24, 24), "spirit": (100, 100), "res": (30, 30)})
    return dict(F.LONGEST, step=max((a for a, _b in said), key=len), next="then " + max((b for _a, b in said), key=len),
                rows=(F.row("Zone", max((s["zone"] for s in steps), key=len)),
                      F.row("You", "Level 99 · 9 under", "warn", "Lvl 99 · 9 under", "Lvl 99 · 9 under"),
                      F.row("Rewards", got)))



def panels(cv, style, k, d):
    """The Panel layout: one window, or a style's two one after the other on their own canvas."""
    return [F.draw_panel(tk.Canvas(cv), style, k, d, piece, P=skin(style)) for piece in F.pieces(style)]


def skin(style):
    """An older style's colors, Hairline's as on Windows: no box (None: Bloodsteel and Ledger have their own)."""
    if style in F.STYLES:
        return None
    if style == "classic":
        return hudart.palette({})
    with mock.patch.object(OL, "can_see_through", lambda: True):
        return OL.palette(style, OL.DEFAULT_COLORS)


LAYOUTS = {"panel": panels, "bar": lambda cv, st, k, d: F.draw_bar(cv, st, k, d, P=skin(st)),
           "split, session half": lambda cv, st, k, d: F.draw_split(cv, st, k, "run", d, P=skin(st)),
           "split, tools half": lambda cv, st, k, d: F.draw_split(cv, st, k, "tools", d, P=skin(st))}


class Frames(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        self.addCleanup(self.root.destroy)
        fonts.load()

    def each(self, scales, data):
        for style in OL.STYLES:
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

    def test_the_longest_real_texts_fit(self):
        for _name, p in self.each((1.0, 1.25, 1.5), (longest(),)):
            self.assertEqual(F.clashes(p), [])

    def test_two_lines_then_the_whole_text_on_hover(self):
        long = "Talk to the Hooded One and everyone else in the town, then go back to " * 4
        d = dict(longest(), step=long, rows=tuple(dict(r, value=long, bar=long, split=long) for r in F.LONGEST["rows"]))
        for name, p in self.each((1.0, 1.5), (d,)):
            self.assertEqual(F.clashes(p), [])
            cut = [s for _it, s in p.words if s and s.endswith("…")]
            self.assertEqual(len(cut), len(p.cuts), name)
            for tag, whole in p.cuts.items():
                self.assertIn(tag, p.spots)
                self.assertEqual(whole.split(), long.split())
            if name in ("bar", "split, session half"):
                self.assertEqual(set(p.cuts), {"fr_step", "fr_zone", "fr_you", "fr_rewards"})

    def test_a_long_text_takes_two_lines_at_its_own_size(self):
        p = F.Page(tk.Canvas(self.root), 1.0)
        got, _fam, size = p.lines("Kill Napuatzi, then the Goliaths", "Segoe UI", 15, 150, "fr_step", 1)
        self.assertEqual((len(got), size, p.cuts), (2, 15, {}))
        self.assertEqual(" ".join(got), "Kill Napuatzi, then the Goliaths")

    def test_a_line_never_breaks_inside_a_count(self):
        p = F.Page(tk.Canvas(self.root), 1.0)
        got = p.lines("Points 24 / 24 · Spirit 100 / 100", "Segoe UI", 14, 160)[0]
        self.assertEqual(got, ["Points 24 / 24 · Spirit", "100 / 100"])
        got = p.lines("Points 24 / 24 · Spirit 100 / 100 · Res 30 / 30%", "Segoe UI", 14, 130, "fr_rewards")[0]
        self.assertRegex(got[-1], r"\D…$", "no part of a count")
        self.assertIn("fr_rewards", p.cuts)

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
            self.assertEqual(sum(counts), len(OL.STYLES), name)

    def test_no_holes_in_a_frame(self):
        """A pixel in the see-through color inside the outline would let the game show through."""
        a = F.Art(20, 20, 1.0)
        a.box(0, 0, 20, 20, F.KEY)
        self.assertNotIn(F.rgb(F.KEY), {c for _n, c in a.shape().getcolors()})


if __name__ == "__main__":
    unittest.main()
