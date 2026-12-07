"""Owner, 7 Dec 2026: dragging a column's edge works like a spreadsheet in every list: only that column changes, and
it stays that wide when the window changes size.

    DISPLAY=:88 python3.12 -m unittest tests.test_excel_columns"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class Excel(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        from tkinter import ttk
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        from soe2 import listkit
        listkit.excel_columns(self.root)
        self.addCleanup(self.root.destroy)
        self.root.geometry("400x200+0+0")
        self.t = ttk.Treeview(self.root, columns=("a", "b", "c"), show="headings")
        for c in ("a", "b", "c"):
            self.t.heading(c, text=c)
            self.t.column(c, width=100, minwidth=30, stretch=True)
        self.t.pack(fill="both", expand=True)
        self.root.update()

    def widths(self):
        return [int(self.t.column(c, "width")) for c in ("a", "b", "c")]

    def drag(self, x0, x1):
        t = self.t
        y = 8
        self.assertEqual(t.identify_region(x0, y), "separator")
        t.event_generate("<ButtonPress-1>", x=x0, y=y)
        t.event_generate("<B1-Motion>", x=(x0 + x1) // 2, y=y)
        t.event_generate("<B1-Motion>", x=x1, y=y)
        t.event_generate("<ButtonRelease-1>", x=x1, y=y)
        self.root.update()

    def test_only_the_dragged_column_changes_and_stays(self):
        before = self.widths()
        edge = before[0]
        self.drag(edge, edge + 50)
        w = self.widths()
        self.assertEqual(w[0], before[0] + 50)
        self.assertEqual(w[1], before[1], "the next column keeps its width")
        self.root.geometry("600x200")
        self.root.update()
        self.root.geometry("380x200")
        self.root.update()
        self.assertEqual(self.widths()[:2], w[:2], "a window resize doesn't undo the drag")

    def test_not_below_its_smallest(self):
        edge = self.widths()[0]
        self.drag(edge, 2)
        self.assertEqual(self.widths()[0], 30)


if __name__ == "__main__":
    unittest.main()
