"""r130 owner: Compare a currency showed 2.77e-05, and its list took no typing. Small amounts read in full, and
letters jump in an open dropdown list.

    python3.12 -m unittest tests.test_typeahead_r130"""
import os
import sys
import tkinter as tk
import unittest
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.exchange_page import _n  # noqa: E402
from soe2.ui import typeahead as TA  # noqa: E402


class Amounts(unittest.TestCase):
    def test_no_e_notation(self):
        self.assertEqual(_n(2.77e-05), "0.0000277")
        self.assertEqual(_n(0.000103), "0.000103")
        self.assertEqual(_n(0.5), "0.5")
        self.assertEqual(_n(1.5), "1.5")
        self.assertEqual(_n(250), "250")
        self.assertNotIn("e", _n(3.61e-05))


class TypeAhead(unittest.TestCase):
    def test_match(self):
        v = ["Divine Orb", "Gold", "Greater Chaos Orb", "Greater Exalted Orb", "Orb of Annulment"]
        self.assertEqual(TA.match(v, "gr"), 2)
        self.assertEqual(TA.match(v, "g", 2), 2)
        self.assertEqual(TA.match(v, "g", 4), 1)
        self.assertEqual(TA.match(v, "o"), 4)
        self.assertIsNone(TA.match(v, "z"))

    def test_open_list_jumps(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(root.destroy)
        cb = ttk.Combobox(root, values=["Divine Orb", "Gold", "Greater Chaos Orb", "Orb of Annulment"])
        cb.pack()
        TA.make_typeable(cb)
        root.update()
        self.assertFalse(int(cb.tk.call("winfo", "exists", f"{cb}.popdown")), "the list isn't made before it opens")
        cb.event_generate("<ButtonPress-1>", x=cb.winfo_width() - 6, y=4)    # opened as a click opens it
        root.update()
        pop = f"{cb}.popdown"
        self.assertTrue(int(cb.tk.call("winfo", "ismapped", pop)), "a click opens the list")
        lb = f"{pop}.f.l"
        cb.tk.call("focus", "-force", lb)
        root.update()
        cb.tk.call("event", "generate", lb, "<KeyPress>", "-keysym", "o")
        root.update()
        self.assertEqual([int(x) for x in cb.tk.splitlist(cb.tk.call(lb, "curselection"))], [3])


if __name__ == "__main__":
    unittest.main()
