"""3.4.1 owner (Finish Line 7): one opacity and one lock for every overlay window (Regex, Calculator, Notes, Exchange
Rates, Music, the rest) but the price check card; with click-through on, the ⚙ still takes a click.

    python3.12 -m unittest tests.test_every_overlay_341"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import overlaywin as OW, merged_page as MP  # noqa: E402


class Every(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        OW.CURRENT_OPACITY[0], OW.UNLOCKED[0] = 200, False
        self.wins = [OW.OverlayWindow(self.root, t, "x", (10, 10, 200, 60), locked=True, lockable=lk)
                     for t, lk in (("Regex favorites", True), ("Calculator", True), ("Music", True),
                                   ("Exchange Rates", True), ("Rank this map", False))]
        self.card = OW.OverlayWindow(self.root, "Price check", "x", (10, 10, 200, 60), opacity=255, lockable=False)
        self.root.update()

    def tearDown(self):
        for w in self.wins + [self.card]:
            w.destroy()

    def alpha(self, w):                                  # (what the window was given: Xvfb has no see-through)
        return round(w.opacity_value / 255, 2)

    def test_opacity_reaches_every_window_but_the_card(self):
        for w in self.wins:
            self.assertEqual(self.alpha(w), round(200 / 255, 2), w._title)
        OW.set_all_opacity(140)
        for w in self.wins:
            self.assertEqual(self.alpha(w), round(140 / 255, 2), w._title)
        self.assertEqual(self.alpha(self.card), 1.0, "the price check card keeps its own")

    def test_one_lock_for_all(self):
        OW.set_all_unlocked(True)
        self.root.update()
        for w in self.wins:
            self.assertEqual(len(w._outline_parts or ()), 4, w._title)
        self.assertIsNone(getattr(self.card, "_outline_parts", None))
        OW.set_all_unlocked(False)
        for w in self.wins:
            self.assertIsNone(w._outline_parts, w._title)

    def test_cog_takes_a_click_with_click_through_on(self):
        w = self.wins[0]
        cv = tk.Canvas(w.body, width=100, height=20)
        cv.pack()
        cv.create_text(80, 10, text="⚙", tags=("mg", "mg_cog"))
        self.root.update()
        host = type("H", (), {"ov_quick_toggle": lambda s, e: None, "cog_hole": MP.MergedOverlay.cog_hole})()
        hole = host.cog_hole(w, True)
        self.assertIsNotNone(hole)
        self.assertTrue(hole.bind("<Button-1>"), "a click on the ⚙ opens Quick settings")
        host.cog_hole(w, False)
        self.assertIsNone(w._cog_hole)


if __name__ == "__main__":
    unittest.main()
