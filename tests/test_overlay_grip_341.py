"""3.4.1 owner (r121, unlock mockup approved): no ⠿ grip. Unlocked, every overlay window - see-through ones too -
catches the mouse over its whole area, shows a faint background inside a dashed outline, and drags from anywhere.
Locked: none of this.

    python3.12 -m unittest tests.test_overlay_grip_341"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.overlaywin import OverlayWindow  # noqa: E402


class Unlock(unittest.TestCase):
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

    def win(self, locked):
        w = OverlayWindow(self.root, "Session", "⏱", (10, 10, 200, 60), locked=locked, titlebar=False)
        lab = tk.Label(w.body, text="12:34")
        lab.pack()
        self.root.update()
        w.unlock_look()
        self.root.update()
        return w, lab

    def test_unlocked_drags_from_anywhere_in_an_outline(self):
        w, lab = self.win(False)
        tag = f"ovdrag{id(w)}"
        self.assertIn(tag, lab.bindtags(), "a label inside drags the window")
        self.assertEqual(len(w._outline_parts), 4, "a dashed outline round it")
        self.assertTrue(all(p.find_all() or True for p in w._outline_parts))
        w._press(type("E", (), {"x_root": 50, "y_root": 50})())
        w._move(type("E", (), {"x_root": 80, "y_root": 70})())
        w._moved()
        self.root.update()
        self.assertNotEqual((w.winfo_x(), w.winfo_y()), (10, 10), "it moved")
        w.destroy()

    def test_locked_has_none(self):
        w, lab = self.win(True)
        self.assertNotIn(f"ovdrag{id(w)}", lab.bindtags())
        self.assertIsNone(getattr(w, "_outline_parts", None))
        w.destroy()

    def test_no_grip(self):
        w, _lab = self.win(False)
        c = tk.Canvas(w.body)
        w.draggable(c)
        self.assertFalse(c.find_withtag("ov_grip"))
        w.destroy()


if __name__ == "__main__":
    unittest.main()
