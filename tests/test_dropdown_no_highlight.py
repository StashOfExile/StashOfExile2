"""Owner, 12 Dec 2026: after a pick, a dropdown's text is not highlighted. Keyboard focus stays on the box and shows
as its border, so the app stays usable by keyboard."""
import os
import sys
import tkinter as tk
import unittest
from tkinter import ttk

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from soe2 import style            # noqa: E402
from soe2 import themes as TH     # noqa: E402
from soe2.ui import typeahead     # noqa: E402
from soe2.ui.dropdown import dropdown  # noqa: E402


class NoHighlight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        cls.root.withdraw()
        style.apply_look(TH.DEFAULT, cls.root)
        style.setup_style(cls.root)
        typeahead.everywhere(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def pick(self, cb, value):
        cb.set(value)
        cb.focus_force()
        cb.selection_range(0, "end")              # what Tk does on a pick: the whole text marked
        cb.event_generate("<<ComboboxSelected>>")
        self.root.update()

    def test_shared_dropdown_clears_the_mark(self):
        var = tk.StringVar(self.root)
        cb = dropdown(self.root, var, ["Gold", "Divine Orb"])
        cb.pack()
        self.root.update()
        self.pick(cb, "Divine Orb")
        self.assertFalse(cb.selection_present())

    def test_a_plain_combobox_clears_too(self):
        win = tk.Toplevel(self.root)                # shown, so its box maps and everywhere() hooks it
        self.addCleanup(win.destroy)
        cb = ttk.Combobox(win, values=["A", "B"], state="readonly")
        cb.pack()
        win.update()
        self.assertTrue(getattr(cb, "_typeahead", False))
        self.pick(cb, "B")
        self.assertFalse(cb.selection_present())

    def test_free_box_keeps_its_text(self):
        var = tk.StringVar(self.root)
        cb = dropdown(self.root, var, ["Gold"], free=True)
        cb.pack()
        self.root.update()
        self.pick(cb, "Gold")
        self.assertEqual(cb.get(), "Gold")
        self.assertFalse(cb.selection_present())

    def test_style_marks_readonly_text_with_the_field_colors(self):
        s = ttk.Style(self.root)
        bg = s.map("TCombobox", "selectbackground")
        self.assertTrue(any("readonly" in str(st[:-1]) for st in bg), bg)


if __name__ == "__main__":
    unittest.main()
