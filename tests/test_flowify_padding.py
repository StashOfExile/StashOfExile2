"""A wrapping row keeps its own padding: place already counts a frame's padx and pady, so flowify added them twice
and the right-hand buttons ran past the row's edge, as Leaderboards' Refresh and Community name did.

    python3.12 -m unittest tests.test_flowify_padding          or tests/runall.sh"""
import os
import sys
import tempfile
import tkinter as tk
import unittest
from tkinter import ttk

HOME = tempfile.mkdtemp(prefix="soe2-flowpad-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import style as S                                # noqa: E402


class FlowPadding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def _row(self, flow, width=600):
        win = tk.Toplevel(self.root)
        win.geometry(f"{width}x200+0+0")
        row = tk.Frame(win, padx=8, pady=8)
        row.pack(fill="x")
        left = tk.Label(row, text="Left")
        left.pack(side="left")
        btn = ttk.Button(row, text="Refresh")
        btn.pack(side="right")
        if flow:
            S.flowify(row)
        for _ in range(3):
            win.update()
        return win, row, left, btn

    def test_same_place_as_plain_pack(self):
        win, row, left, btn = self._row(False)
        want = (left.winfo_x(), left.winfo_y(), btn.winfo_x() + btn.winfo_width(), row.winfo_height())
        win.destroy()
        win, row, left, btn = self._row(True)
        try:
            got = (left.winfo_x(), left.winfo_y(), btn.winfo_x() + btn.winfo_width(), row.winfo_height())
            self.assertEqual(got, want)
        finally:
            win.destroy()

    def test_wrapped_line_stays_inside(self):
        win, row, left, btn = self._row(True, width=90)
        try:
            self.assertGreater(btn.winfo_y(), left.winfo_y(), "the button wraps to a line of its own")
            self.assertLessEqual(btn.winfo_y() + btn.winfo_height(), row.winfo_height() - 8)
        finally:
            win.destroy()


if __name__ == "__main__":
    unittest.main()
