"""Owner, 8 Dec 2026: a pick list stayed open after clicking somewhere else. It closes when the field loses focus or the
window moves, and closing it leaves the window's other bindings alone.

    DISPLAY=:88 python3.12 -m unittest tests.test_imagepick_close"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class Close(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        from tkinter import ttk
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(self.root.destroy)
        from soe2.imagepick import ImagePick
        self.var = tk.StringVar()
        self.pick = ImagePick(self.root, ["Voices", "Temporalis"], None, textvariable=self.var)
        self.pick.pack()
        self.other = ttk.Entry(self.root)
        self.other.pack()
        self.root.update()

    def test_focus_elsewhere_closes_it(self):
        self.pick.entry.focus_force()
        self.pick.open(everything=True)
        self.root.update()
        self.assertIsNotNone(self.pick.pop)
        self.other.focus_force()
        self.root.update()
        self.root.after(20)
        self.root.update()
        self.assertIsNone(self.pick.pop)

    def test_window_move_closes_it(self):
        self.pick.open(everything=True)
        self.root.update()
        self.root.geometry("+40+40")
        self.root.update()
        self.assertIsNone(self.pick.pop)

    def test_other_bindings_survive(self):
        hits = []
        self.root.bind("<Button-1>", lambda e: hits.append(1), add="+")
        self.pick.open(everything=True)
        self.pick.close()
        script = str(self.root.tk.call("bind", self.root._w, "<Button-1>"))
        self.assertTrue(script.strip(), "the window's own click binding is still there")
        self.assertNotIn("_outside", script)


if __name__ == "__main__":
    unittest.main()


class Pick(Close):
    def test_a_pick_leaves_no_old_selection(self):
        self.var.set("Vo")
        self.pick.entry.selection_range(0, "end")
        self.pick._pick("Temporalis")
        self.assertFalse(self.pick.entry.selection_present())
