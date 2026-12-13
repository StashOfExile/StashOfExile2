"""Roadmap i0560: on Linux, with Click-through on, clicks go through the Overlay's bar to the game. X11 and
XWayland: the window's input area is made empty with the X Shape extension, and given back when it goes off."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import linsys as L  # noqa: E402


@unittest.skipUnless(sys.platform.startswith("linux") and os.environ.get("DISPLAY"), "X11 only")
class InputShape(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.w = tk.Toplevel(self.root)
        self.w.overrideredirect(True)
        self.w.geometry("200x40+10+10")
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    def test_on_makes_no_input_area_off_gives_it_back(self):
        wid = int(self.w.wm_frame(), 0)
        if L.x_input_rects(wid) is None:
            self.skipTest("no X Shape extension")
        self.assertTrue(L.x_click_through(wid, True))
        self.assertEqual(L.x_input_rects(wid), 0)
        self.assertTrue(L.x_click_through(wid, False))
        self.assertGreaterEqual(L.x_input_rects(wid), 1)

    def test_the_overlay_switch_sets_it(self):
        from soe2.merged_page import set_click_through
        wid = int(self.w.wm_frame(), 0)
        if L.x_input_rects(wid) is None:
            self.skipTest("no X Shape extension")
        self.assertTrue(set_click_through(self.w, True))
        self.assertEqual(L.x_input_rects(wid), 0)
        self.assertTrue(set_click_through(self.w, False))
        self.assertGreaterEqual(L.x_input_rects(wid), 1)


class NoX(unittest.TestCase):
    def test_without_x_it_says_no(self):
        old = L._XS["lib"], L._XS["tried"]
        try:
            L._XS["lib"], L._XS["tried"] = None, True
            self.assertFalse(L.x_click_through(1234, True))
        finally:
            L._XS["lib"], L._XS["tried"] = old


if __name__ == "__main__":
    unittest.main()
