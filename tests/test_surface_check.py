"""tools/surface_check.py: finds a tick box drawn on the wrong background and a dropdown off the theme, and passes
the app's own shared parts. Owner, 14 Dec 2026.

    python3.12 -m unittest tests.test_surface_check          (or tests/runall.sh)"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import tkinter as tk
from tkinter import ttk

import surface_check as SC

try:
    _r = tk.Tk()
    _r.destroy()
    DISPLAY = True
except tk.TclError:
    DISPLAY = False


@unittest.skipUnless(DISPLAY, "no display")
class Surface(unittest.TestCase):
    def setUp(self):
        from soe2 import style as S, themes as TH
        self.root = tk.Tk()
        self.root.geometry("400x300+0+0")
        S.apply_look(TH.DEFAULT, self.root)
        S.setup_style(self.root)
        from soe2.ui import typeahead
        typeahead.everywhere(self.root)
        self.C = S.C
        self.panel = tk.Frame(self.root, bg=S.C["panel"])
        self.panel.pack(fill="both", expand=True)

    def tearDown(self):
        self.root.destroy()

    def shown(self):
        for _ in range(5):
            self.root.update()
        return SC.faults(self.root, self.C)

    def test_plain_tick_box_on_a_panel_is_found(self):
        ttk.Checkbutton(self.panel, text="Include logs").pack()
        found = self.shown()
        self.assertEqual(len(found), 1, found)
        self.assertIn("tick box Checkbutton 'Include logs'", found[0])

    def test_bar_style_on_a_panel_passes(self):
        ttk.Checkbutton(self.panel, text="Include logs", style="Bar.TCheckbutton").pack()
        self.assertEqual(self.shown(), [])

    def test_shared_dropdown_passes(self):
        from soe2.ui.dropdown import dropdown
        dropdown(self.panel, tk.StringVar(value="Gold"), ["Gold", "Divine Orb"]).pack()
        self.assertEqual(self.shown(), [])

    def test_dropdown_off_the_theme_is_found(self):
        ttk.Style(self.root).configure("Odd.TCombobox", fieldbackground="#ffffff")
        cb = ttk.Combobox(self.panel, values=["a"], style="Odd.TCombobox")
        cb.pack()
        found = self.shown()
        self.assertTrue(any("field #ffffff" in f for f in found), found)

    def test_not_typeable_is_found(self):
        cb = ttk.Combobox(self.panel, values=["a"])
        cb.pack()
        self.root.update()
        cb.bindtags(tuple(t for t in cb.bindtags() if t != SC.TYPEAHEAD_TAG))
        found = SC.faults(self.root, self.C)
        self.assertTrue(any("not typeable" in f for f in found), found)

    def test_toolbutton_chips_are_left_out(self):
        ttk.Radiobutton(self.panel, text="Prefix", value="p", style="Toolbutton").pack()
        self.assertEqual(self.shown(), [])

    def test_corners_drawn_for_another_surface_are_found(self):
        st = ttk.Style(self.root)
        st.layout("Bg000000.TButton", st.layout("TButton"))
        ttk.Button(self.panel, text="Go", style="Bg000000.TButton").pack()
        found = self.shown()
        self.assertTrue(any("corners drawn for #000000" in f for f in found), found)

    def test_hidden_widgets_are_skipped(self):
        ttk.Checkbutton(self.panel, text="Not shown")
        self.assertEqual(self.shown(), [])


if __name__ == "__main__":
    unittest.main()
