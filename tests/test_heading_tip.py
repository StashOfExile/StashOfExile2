"""A tip on one Treeview heading: shown over that heading only, never over another heading or a row."""
import os
import tempfile
import tkinter as tk
import unittest
from tkinter import ttk

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME

from soe2.ui.sortable import heading_tip  # noqa: E402  the test home is set first


class HeadingTip(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.tv = ttk.Treeview(self.root, columns=("a", "b", "c"), show="headings")
        for c in ("a", "b", "c"):
            self.tv.heading(c, text=c.upper())
            self.tv.column(c, width=120)
        self.tv.insert("", "end", values=("1", "2", "3"))
        self.tv.pack()
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    def move(self, x, y):
        self.tv.event_generate("<Motion>", x=x, y=y)
        return self.tv._tip.text

    def test_only_over_its_heading(self):
        heading_tip(self.tv, "b", "Tip for B.")
        self.assertEqual(self.move(180, 8), "Tip for B.")
        self.assertEqual(self.move(60, 8), "", "not over another heading")
        self.assertEqual(self.move(180, 8), "Tip for B.")
        self.assertEqual(self.move(180, 40), "", "not over a row")

    def test_two_headings_share_one_tip(self):
        heading_tip(self.tv, "a", "Tip for A.")
        heading_tip(self.tv, "c", "Tip for C.")
        tip = self.tv._tip
        self.assertEqual(self.move(60, 8), "Tip for A.")
        self.assertEqual(self.move(300, 8), "Tip for C.")
        self.assertIs(self.tv._tip, tip, "one Tooltip per tree")


if __name__ == "__main__":
    unittest.main()
