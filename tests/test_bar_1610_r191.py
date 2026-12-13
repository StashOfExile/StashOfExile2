"""d65 item 8, owner: "Overlay Bar on 16:10 screens: I don't have that resolution, you gotta sort that out yourself."
On a 16:10 screen the Micro Bar was up to a third wider than the game's XP bar; the other styles are drawn at the XP
bar's width already. Micro now stays within it, give or take a little, and keeps the map part's room rules.

    DISPLAY=:88 python3.12 -m unittest tests.test_bar_1610_r191"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk  # noqa: E402

import test_overlay_bar_dividers as B  # noqa: E402
from soe2 import merged_page as MP  # noqa: E402

SCREENS = ((1920, 1200), (2560, 1600), (1680, 1050), (1920, 1080), (2560, 1440))


class Bar1610(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        B.T._fresh_caches()
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        B.T._fresh_caches()

    def test_micro_stays_on_the_xp_bar(self):
        for gw, gh in SCREENS:
            for icons in (True, False):
                with self.subTest(screen=(gw, gh), icons=icons):
                    a, f, cv, seps, right = B.bar(self.root, "micro", gw, gh, "★ (B)", "12:34", icons)
                    try:
                        W = int(gw - 2 * MP.HUD_SPOTS["xpbar"][0][0] * gh)
                        x0, _y0, x1, _y1 = cv.bbox("all")
                        self.assertLessEqual(x1 - x0, W + a._u(40), (gw, gh, x1 - x0, W))
                        on_bar = "session" in a.tk_ov_lbls
                        self.assertNotEqual(on_bar, a._a8_ses_away)      # on the Bar, or in its own window
                    finally:
                        f.destroy()

    def test_micro_on_16_9_with_icons_keeps_everything(self):
        """Windows, 16:9: Micro shows the map part, SESSION and LAST MAP'S PROFIT, as before."""
        for gw, gh in ((1920, 1080), (2560, 1440)):
            with self.subTest(screen=(gw, gh)):
                a, f, cv, seps, right = B.bar(self.root, "micro", gw, gh, "★ (B)", "12:34", True)
                try:
                    for key in ("a8_place", "a8_timer", "session", "profit"):
                        self.assertIn(key, a.tk_ov_lbls, key)
                finally:
                    f.destroy()


if __name__ == "__main__":
    unittest.main()
