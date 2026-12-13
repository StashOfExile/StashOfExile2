"""r191 owner, step 9: typing with a dropdown's list open went nowhere in a box you can type in. Now the letters go
into the box and the list filters as you type, in every such box: the fix is in the shared typeahead.

    python3.12 -m unittest tests.test_dropdown_type_open_r191"""
import os
import sys
import tkinter as tk
import unittest
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.ui import typeahead as TA  # noqa: E402
from soe2.ui.dropdown import dropdown  # noqa: E402

MODS = ["+(10–119) to maximum Life", "+(10–179) to maximum Mana", "(10–45)% to Fire Resistance",
        "(6–69)% increased Mana Regeneration Rate"]


class Gui(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(self.root.destroy)

    def open(self, cb):
        cb.event_generate("<ButtonPress-1>", x=cb.winfo_width() - 6, y=4)
        self.root.update()
        pop = f"{cb}.popdown"
        self.assertTrue(int(cb.tk.call("winfo", "ismapped", pop)), "a click opens the list")
        lb = f"{pop}.f.l"
        cb.tk.call("focus", "-force", lb)
        self.root.update()
        return lb

    def key(self, lb, keysym):
        self.root.tk.call("event", "generate", lb, "<KeyPress>", "-keysym", keysym)
        self.root.update()

    def shown(self, lb):
        return list(self.root.tk.splitlist(self.root.tk.call(lb, "get", 0, "end")))

    def marked(self, lb):
        return [int(x) for x in self.root.tk.splitlist(self.root.tk.call(lb, "curselection"))]


class FreeBox(Gui):
    def make(self):
        var = tk.StringVar(self.root)
        cb = dropdown(self.root, var, MODS, free=True, width=30)
        filtered = []

        def flt(ev):
            if ev.keysym in ("Return", "Up", "Down", "Escape", "Tab"):
                return
            words = cb.get().lower().split()
            cb.configure(values=[m for m in MODS if all(w in m.lower() for w in words)])
            filtered.append(cb.get())
        cb.bind("<KeyRelease>", flt, add="+")
        cb.pack()
        self.root.update()
        return cb, filtered

    def test_typing_with_the_list_open_goes_into_the_box_and_filters_live(self):
        cb, filtered = self.make()
        lb = self.open(cb)
        for k in ("m", "a", "n", "a"):
            self.key(lb, k)
        self.assertEqual(cb.get(), "mana")
        self.assertEqual(filtered[-1], "mana", "the page's own filter ran on each letter")
        self.assertTrue(int(cb.tk.call("winfo", "ismapped", f"{cb}.popdown")), "the list stays open")
        self.assertEqual(self.shown(lb), [MODS[1], MODS[3]], "the open list shows only the matches")
        self.assertEqual(self.marked(lb), [0], "the best match is marked: Enter picks it")

    def test_backspace_and_space(self):
        cb, _ = self.make()
        lb = self.open(cb)
        for k in ("f", "i", "r", "x", "BackSpace", "space"):
            self.key(lb, k)
        self.assertEqual(cb.get(), "fir ")
        self.assertEqual(self.shown(lb), [MODS[2]])

    def test_no_match_marks_nothing_so_enter_keeps_the_typed_words(self):
        cb, _ = self.make()
        lb = self.open(cb)
        for k in ("q", "z"):
            self.key(lb, k)
        self.assertEqual(self.marked(lb), [])
        self.key(lb, "Return")
        self.assertEqual(cb.get(), "qz")

    def test_enter_picks_the_marked_match(self):
        cb, _ = self.make()
        lb = self.open(cb)
        for k in ("l", "i", "f", "e"):
            self.key(lb, k)
        self.key(lb, "Return")
        self.assertEqual(cb.get(), MODS[0])


class PickedList(Gui):
    def test_readonly_box_still_jumps(self):
        var = tk.StringVar(self.root)
        cb = dropdown(self.root, var, ["Divine Orb", "Gold", "Greater Chaos Orb", "Orb of Annulment"])
        cb.pack()
        self.root.update()
        lb = self.open(cb)
        self.key(lb, "o")
        self.assertEqual(self.marked(lb), [3])
        self.assertEqual(cb.get(), "", "a picked-from list takes no free text")

    def test_plain_combobox_typeable_everywhere(self):
        cb = ttk.Combobox(self.root, values=["Divine Orb", "Gold", "Orb of Annulment"])
        cb.pack()
        TA.make_typeable(cb)
        self.root.update()
        lb = self.open(cb)
        self.key(lb, "g")
        self.assertEqual((cb.get(), self.marked(lb)), ("g", [1]))


class Best(unittest.TestCase):
    def test_best(self):
        v = ["Divine Orb", "Gold", "Orb of Annulment"]
        self.assertEqual(TA.best(v, "or"), 2)
        self.assertEqual(TA.best(v, "annul"), 2)
        self.assertEqual(TA.best(v, "ld"), 1)
        self.assertIsNone(TA.best(v, ""))
        self.assertIsNone(TA.best(v, "zz"))


if __name__ == "__main__":
    unittest.main()
