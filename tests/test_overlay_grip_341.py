"""3.4.1 owner: the overlay shows a ⠿ grip while it's unlocked, in every style, on both halves of a split. Locked: none.

    python3.12 -m unittest tests.test_overlay_grip_341"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.overlaywin import OverlayWindow  # noqa: E402


class Grip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def win(self, locked):
        w = OverlayWindow(self.root, "Session", "⏱", (10, 10, 200, 40), locked=locked, titlebar=False,
                          resizable=False, no_activate=True)
        cv = w.canvas_body()
        if not locked:
            w.draggable(cv)
        self.root.update()
        return w, cv

    def test_unlocked_has_a_grip(self):
        w, cv = self.win(False)
        try:
            self.assertTrue(cv.find_withtag("ov_grip"))
            self.assertEqual(cv.itemcget("ov_grip", "text"), "⠿")
        finally:
            w.destroy()

    def test_locked_has_none(self):
        w, cv = self.win(True)
        try:
            self.assertFalse(cv.find_withtag("ov_grip"))
        finally:
            w.destroy()

    def test_only_one_grip(self):
        w, cv = self.win(False)
        try:
            w.draggable(cv)
            self.assertEqual(len(cv.find_withtag("ov_grip")), 1)
        finally:
            w.destroy()


if __name__ == "__main__":
    unittest.main()
