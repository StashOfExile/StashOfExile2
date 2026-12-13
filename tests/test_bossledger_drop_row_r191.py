"""d65 item 5, owner: "Make sure one layout at every width is matched across drawer and full screen view". In the
Drawer, Boss Ledger's drop list was squeezed to a few letters beside Log a drop. In a narrow pane the list takes the
full row and the button goes under it; in a wide one they share the row, as before.

    DISPLAY=:88 python3.12 -m unittest tests.test_bossledger_drop_row_r191"""
import os
import sys
import tkinter as tk
import types
import unittest
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.pages import bossledger_page as P  # noqa: E402


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class DropRow(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)

    def row(self, width):
        outer = tk.Frame(self.root, width=width, height=120)
        outer.pack_propagate(False)
        outer.pack(anchor="nw")
        add = tk.Frame(outer)
        add.pack(fill="x")
        v = types.SimpleNamespace(d_add=add, _drop_narrow=False)
        v.d_log = ttk.Button(add, text="Log a drop")
        v.d_log.pack(side="right", padx=(8, 0))
        v.d_pick = ttk.Combobox(add, width=20)
        v.d_pick.pack(side="left", fill="x", expand=True)
        self.root.update()
        self.fit(v)
        self.root.update()
        return v

    @staticmethod
    def fit(v):
        cls = next(c for c in vars(P).values() if isinstance(c, type) and hasattr(c, "_drop_row_fit"))
        cls._drop_row_fit(v)

    def test_narrow_puts_the_button_under_the_list(self):
        v = self.row(220)
        self.assertTrue(v._drop_narrow)
        self.assertGreater(v.d_log.winfo_y(), v.d_pick.winfo_y())
        self.assertGreaterEqual(v.d_pick.winfo_width(), 200)

    def test_wide_keeps_one_row(self):
        v = self.row(600)
        self.assertFalse(v._drop_narrow)
        self.assertGreater(v.d_log.winfo_x(), v.d_pick.winfo_x())


if __name__ == "__main__":
    unittest.main()
