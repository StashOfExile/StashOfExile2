"""3.4.1 owner (r114): overlay placement and look, the same for every overlay.

a. Locking never changes a window's size; windows snap to screen edges and to each other, stay on the screen edge
   they were left on when their content changes size, and never go off the monitor (soe2/ovplace.py, overlaywin).
b. No overlay is see-through enough to read the game's text through it (overlaywin.OPACITY_MIN).
c. The alert card sits at the top center, partly see-through (r120 owner).
d. The Bar has room for the longest map name; the Bar's small icons show their name near them, not only on the glyph.
e. Exchange Rates uses one format.

    python3.12 -m unittest tests.test_overlay_place_341"""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import ovplace as OP            # noqa: E402

BOX = (0, 0, 2560, 1440)


class Snap(unittest.TestCase):
    def test_snaps_to_the_right_edge(self):
        x, y, edges = OP.snap(2560 - 300 - 9, 400, 300, 200, BOX)
        self.assertEqual((x, edges[0]), (2260, "r"))

    def test_snaps_to_the_left_and_top(self):
        x, y, edges = OP.snap(10, 6, 300, 200, BOX)
        self.assertEqual((x, y, edges), (0, 0, ("l", "t")))

    def test_far_from_edges_stays_put(self):
        self.assertEqual(OP.snap(900, 500, 300, 200, BOX), (900, 500, ("", "")))

    def test_never_off_the_monitor(self):
        self.assertEqual(OP.snap(2500, -80, 300, 200, BOX)[:2], (2260, 0))
        self.assertEqual(OP.snap(-400, 1400, 300, 200, BOX)[:2], (0, 1240))

    def test_snaps_beside_another_window(self):
        other = [(1000, 300, 1300, 600)]                  # a window from x 1000 to 1300
        x, _y, edges = OP.snap(1310, 350, 200, 100, BOX, other)
        self.assertEqual((x, edges[0]), (1300, ""))
        x, _y, _e = OP.snap(1000 - 200 - 8, 350, 200, 100, BOX, other)
        self.assertEqual(x, 800)

    def test_settle_keeps_the_right_edge_when_narrower(self):
        self.assertEqual(OP.settle(2260, 400, 260, 200, BOX, ("r", "")), (2300, 400))
        self.assertEqual(OP.settle(900, 400, 260, 200, BOX, ("", "")), (900, 400))
        self.assertEqual(OP.settle(900, 1300, 260, 200, BOX, ("", "b")), (900, 1240))

    def test_edges_kept_per_title(self):
        store = {}
        with mock.patch.dict(OP.SETTINGS, {"overlay_edges": store}), mock.patch.object(OP, "save_json"):
            OP.keep_edges("Exchange Rates", ("r", ""))
            self.assertEqual(OP.edges_of("Exchange Rates"), ("r", ""))
            OP.keep_edges("Exchange Rates", ("", ""))
            self.assertEqual(OP.edges_of("Exchange Rates"), ("", ""))


class Windows(unittest.TestCase):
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

    def make(self, locked, title="Test window"):
        from soe2.overlaywin import OverlayWindow
        with mock.patch.object(OP, "edges_of", return_value=("", "")):
            w = OverlayWindow(self.root, title, "", (500, 300, None, None), locked=locked, resizable=False)
        tk.Frame(w.body, width=240, height=120).pack()
        w.update_idletasks()
        return w

    def test_lock_keeps_the_size(self):
        a, b = self.make(False), self.make(True)
        try:
            self.assertEqual((a.winfo_reqwidth(), a.winfo_reqheight()), (b.winfo_reqwidth(), b.winfo_reqheight()))
        finally:
            a.destroy()
            b.destroy()

    def test_opacity_floor(self):
        from soe2.overlaywin import OPACITY_DEFAULT, OPACITY_MIN, alpha
        self.assertEqual(round(OPACITY_MIN * 100 / 255), 50, "r121 owner: 100% down to 50%")
        self.assertEqual(round(OPACITY_DEFAULT * 100 / 255), 95, "95% by default")
        self.assertEqual(alpha(60), OPACITY_MIN / 255)
        self.assertEqual(alpha(255), 1.0)

    def test_new_size_stays_on_its_edge(self):
        w = self.make(False, "Edge test")
        try:
            w._kept_edges = ("r", "")
            w._last_size = None
            sw = w.winfo_screenwidth()
            with mock.patch.object(OP, "monitor", return_value=(0, 0, sw, 1440)):
                w.geometry(f"300x200+{sw - 300}+100")
                w.update_idletasks()
                w._settle()
                w.geometry(f"220x200+{sw - 300}+100")
                w.update_idletasks()
                w._settle()
            self.assertEqual(w._geo()[0] + 220, sw)
        finally:
            w.destroy()

    def test_tip_shows_near_a_small_icon(self):
        from soe2.merged_page import MergedOverlay
        cv = tk.Canvas(self.root, width=200, height=40)
        cv.create_text(100, 20, text="x", tags=("mg_calc",))
        shown = []
        o = MergedOverlay.__new__(MergedOverlay)
        o.root = self.root
        with mock.patch.object(MergedOverlay, "ov_tip_show", lambda self, t, x, y: shown.append(t)):
            o.ov_tip(cv, "mg_calc", "Calc")
            bb = cv.bbox("mg_calc")
            ev = mock.Mock(x=bb[2] + 4, y=bb[1], x_root=0, y_root=0)
            o._ov_zone_move(cv, ev)
        self.assertEqual(shown, ["Calc"])
        cv.destroy()


class Places(unittest.TestCase):
    def test_alert_card_top_center(self):
        from soe2 import alertcard as A
        for g in ((0, 0, 2560, 1440), (0, 0, 1920, 1080), (100, 50, 3440, 1440)):
            x, y = A.place("top", g, 400, 90)
            self.assertEqual(x, g[0] + (g[2] - 400) // 2, "in the middle")
            self.assertLess(y - g[1], int(g[3] * 0.06), "at the top, not in the middle of the screen")
        self.assertLess(A.FADE[-1], 1.0, "partly see-through")

    def test_rates_one_format(self):
        from soe2.ovrates import rate_text
        self.assertEqual(rate_text(1 / 418), "418 : 1 div")
        self.assertEqual(rate_text(1.98), "1 : 1.98 div")
        self.assertEqual(rate_text(2795), "1 : 2,795 div")
        self.assertEqual(rate_text(1 / 4.66), "4.66 : 1 div")

    def test_bar_fits_the_longest_map_name(self):
        try:
            r = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        try:
            from soe2 import ovframes as F, ovlight as OL
            from soe2.maplib import library
            name = max(list(library()) + ["The Patriarch Halls"], key=len)
            p = F.draw_bar(tk.Canvas(r), "micro", 1.0, dict(F.MAP, step=name, brief=f"{name} · ★ A"),
                           P=dict(OL.palette("micro", OL.DEFAULT_COLORS), font="DejaVu Sans"))
            self.assertIn(f"{name} · ★ A", [s for _it, s in p.words])
        finally:
            r.destroy()


if __name__ == "__main__":
    unittest.main()
