"""i0543 Under the Hood pass: Mod Book's Rate selected letters and Clear are grayed until rows are picked."""
import tkinter as tk
import types
import unittest
from tkinter import ttk


class RateSelected(unittest.TestCase):
    def test_grayed_until_rows_are_picked(self):
        from soe2.gearbook_page import rate_btns_state
        try:
            root = tk.Tk()
        except tk.TclError as e:
            self.skipTest(f"no display: {e}")
        try:
            root.withdraw()
            tv = ttk.Treeview(root, columns=("a",))
            tv.insert("", "end", iid="r1", values=("x",))
            btns = [ttk.Button(root, text=t, state="disabled") for t in ("S", "Clear")]
            ns = types.SimpleNamespace(tv=tv, rate_btns=btns)
            rate_btns_state(ns)
            self.assertTrue(all(b.instate(["disabled"]) for b in btns))
            tv.selection_set("r1")
            rate_btns_state(ns)
            self.assertFalse(any(b.instate(["disabled"]) for b in btns))
        finally:
            root.destroy()

    def test_both_rule_pages_wire_it(self):
        import inspect
        from soe2 import app, gearbook_page
        for mod in (app, gearbook_page):
            src = inspect.getsource(mod)
            self.assertIn('bind("<<TreeviewSelect>>", lambda e, n=ns: rate_btns_state(n)', src, mod.__name__)


if __name__ == "__main__":
    unittest.main()
