"""3.4.0 owner: on the overlay Bar in a map, no text runs past a divider. The map part keeps room for its label with
the map's rating and for the map's timer, in every style, at 1920 x 1080 and 2560 x 1440.

    DISPLAY=:99 python3.12 -m unittest tests.test_overlay_bar_dividers"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk  # noqa: E402

import test_split_layout as T  # noqa: E402  (its FakeApp: the overlay's drawing parts with the rest stubbed)
from soe2 import hudart, merged_page as MP, ovlight as OL, themes as TH  # noqa: E402
from soe2.overlaywin import OverlayFrame, _seed, pal  # noqa: E402

SCREENS = ((1920, 1080), (2560, 1440))
NAME = "Cemetery of the Eternals"
WANT = {"bar": True, "timer": True, "helpers": False, "notes": False}
VALUES = {"session": "14:47:43", "profit": "+12.5 chaos"}


class _Session:
    ended = paused_at = None
    where = {"kind": "map"}
    maps = []


def bar(root, style, gw, gh, rank, timer):
    """Build the Bar of `style` for a gw x gh game, in a map, filled the way the app fills it.
    -> (app, canvas, [divider x], right edge of the left side or None)."""
    a = T.FakeApp(root, style, layout="xpbar")
    a._hud_k = MP.hud_k(gh)
    a.tk_session, a._mr_in = _Session(), NAME
    a.rank_text = lambda where: rank
    seen = {"seps": [], "right": None}
    draw = a.a8_bar

    def a8_bar(w, cv, P, want, x0, right, mid, sep, **kw):
        seen["right"] = right

        def mark(x, *r):
            seen["seps"].append(x)
            return sep(x, *r)
        return draw(w, cv, P, want, x0, right, mid, mark, **kw)
    a.a8_bar = a8_bar
    W = int(gw - 2 * MP.HUD_SPOTS["xpbar"][0][0] * gh)      # (the Bar is as wide as the game's XP bar)
    H = max(26, int(MP.HUD_SPOTS["xpbar"][0][3] * gh)) - 2
    P = hudart.palette(pal()) if style == "classic" else OL.palette(style, OL.DEFAULT_COLORS)
    _seed(TH, P)
    a.mg_P = P
    f = OverlayFrame(root, P)
    cv = f.canvas_body()
    if style == "classic":
        a._hud_ends = ("gold", "gold")
        a._hud_row(f, cv, P, WANT, W - 2, H)
    else:
        kind = "ornate" if style in OL.ORNATE else style
        getattr(a, f"_lt_{kind}_bar")(f, cv, P, WANT, (0, 0, W, H), "all")
    texts = a.a8_texts({"map": timer, "where": NAME}, True)
    for k, lab in a.tk_ov_lbls.items():
        lab.config(text=texts.get(k, VALUES.get(k, "")))
    cv.update_idletasks()
    return a, f, cv, seen["seps"], seen["right"]


class BarDividers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        T._fresh_caches()
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        T._fresh_caches()

    def each(self):
        for style in OL.STYLES:
            for gw, gh in SCREENS:
                for rank, timer in (("★ Avoid", "12:34"), ("★ (B)", "1:02:03")):
                    with self.subTest(style=style, screen=gw, rank=rank, timer=timer):
                        a, f, cv, seps, right = bar(self.root, style, gw, gh, rank, timer)
                        try:
                            yield style, a, cv, seps, right
                        finally:
                            f.destroy()

    def test_no_text_crosses_a_divider(self):
        for style, a, cv, seps, right in self.each():
            for i in cv.find_all():
                text = cv.itemcget(i, "text").strip() if cv.type(i) == "text" else ""
                if text in ("", "·"):                       # (Hairline's divider is a "·")
                    continue
                b = cv.bbox(i)
                for sx in seps:
                    self.assertFalse(b[0] + 1 < sx < b[2] - 1, (style, text, b, sx))

    def test_the_left_side_ends_before_the_tools(self):
        for style, a, cv, seps, right in self.each():
            if right is None:                               # (Micro is as wide as it needs)
                continue
            for key, lab in a.tk_ov_lbls.items():
                if key.startswith("a8_") or key in VALUES:
                    b = cv.bbox(lab.item)
                    if b:
                        self.assertLessEqual(b[2], right + 1, (style, key, b, right))

    def test_the_rating_and_the_timer_are_shown(self):
        for style, a, cv, seps, right in self.each():
            label = cv.itemcget(a.tk_ov_lbls["a8_label"].item, "text")
            timer = cv.itemcget(a.tk_ov_lbls["a8_timer"].item, "text")
            self.assertIn(a.rank_text(None), label, style)
            self.assertIn(timer, ("12:34", "1:02:03"), style)
            self.assertTrue(cv.itemcget(a.tk_ov_lbls["a8_place"].item, "text"), style)


if __name__ == "__main__":
    unittest.main()
