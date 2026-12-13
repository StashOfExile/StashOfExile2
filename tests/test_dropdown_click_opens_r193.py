"""r193 owner, step 7: "Clicking anywhere on the dropdown menu should open the dropdown, not just the arrow, the search
works great though, this method should be used globally for dropdown boxes."

A click on the text part of a box you type in opens its list, and typing then still goes into the box and filters.
The fix is in the shared typeahead, so every ttk.Combobox in the app gets it.

    python3.12 -m unittest tests.test_dropdown_click_opens_r193"""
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


class ClickOpens(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(self.root.destroy)

    def box(self, free=True, values=MODS, filt=True):
        var = tk.StringVar(self.root)
        cb = dropdown(self.root, var, values, free=free, width=30)
        if filt:
            def flt(ev):
                if ev.keysym in ("Return", "Up", "Down", "Escape", "Tab"):
                    return
                words = cb.get().lower().split()
                cb.configure(values=[m for m in MODS if all(w in m.lower() for w in words)])
            cb.bind("<KeyRelease>", flt, add="+")
        cb.pack()
        self.root.update()
        return cb

    def posted(self, cb):
        pop = f"{cb}.popdown"
        return bool(int(cb.tk.call("winfo", "exists", pop)) and int(cb.tk.call("winfo", "ismapped", pop)))

    def click_text(self, cb):
        cb.event_generate("<ButtonPress-1>", x=12, y=cb.winfo_height() // 2)
        cb.event_generate("<ButtonRelease-1>", x=12, y=cb.winfo_height() // 2)
        self.root.update()

    def test_the_click_lands_on_the_text_part(self):
        cb = self.box()
        self.assertTrue(str(cb.identify(12, cb.winfo_height() // 2)).endswith("textarea"))

    def test_a_click_on_the_text_of_a_free_box_opens_the_list(self):
        cb = self.box()
        self.click_text(cb)
        self.assertTrue(self.posted(cb), "a click on the text part opens the list")

    def test_typing_after_a_click_on_the_text_goes_into_the_box_and_filters(self):
        cb = self.box()
        self.click_text(cb)
        lb = f"{cb}.popdown.f.l"
        cb.tk.call("focus", "-force", lb)
        self.root.update()
        for k in ("m", "a", "n", "a"):
            self.root.tk.call("event", "generate", lb, "<KeyPress>", "-keysym", k)
            self.root.update()
        self.assertEqual(cb.get(), "mana")
        self.assertEqual(list(self.root.tk.splitlist(self.root.tk.call(lb, "get", 0, "end"))), [MODS[1], MODS[3]])
        self.assertTrue(self.posted(cb), "the list stays open while you type")

    def test_typing_after_a_click_replaces_the_old_text(self):
        cb = self.box()
        cb.set("Fire")
        self.click_text(cb)
        lb = f"{cb}.popdown.f.l"
        cb.tk.call("focus", "-force", lb)
        self.root.update()
        for k in ("l", "i", "f", "e"):
            self.root.tk.call("event", "generate", lb, "<KeyPress>", "-keysym", k)
            self.root.update()
        self.assertEqual(cb.get(), "life", "the click marks the text, so typing starts over")

    def test_a_readonly_box_still_opens_on_a_text_click(self):
        cb = self.box(free=False, filt=False)
        self.click_text(cb)
        self.assertTrue(self.posted(cb))

    def test_a_disabled_box_stays_shut(self):
        cb = self.box()
        cb.state(["disabled"])
        self.click_text(cb)
        self.assertFalse(self.posted(cb))

    def test_a_free_box_with_nothing_to_list_stays_a_text_box(self):
        cb = self.box(values=[], filt=False)
        self.click_text(cb)
        self.assertFalse(self.posted(cb))

    def test_a_raw_combobox_shown_in_the_app_gets_it_too(self):
        TA.everywhere(self.root)
        var = tk.StringVar(self.root)
        cb = ttk.Combobox(self.root, textvariable=var, values=MODS, width=30)
        cb.pack()
        self.root.update()
        self.assertIn(TA.TAG, cb.bindtags(), "every Combobox is made typeable the first time it shows")
        self.click_text(cb)
        self.assertTrue(self.posted(cb))

    def test_click_opens_says_no_for_the_arrow_and_readonly(self):
        cb = self.box(free=False, filt=False)
        self.assertFalse(TA.click_opens(cb, 12, cb.winfo_height() // 2), "readonly: Tk's own press opens it")


if __name__ == "__main__":
    unittest.main()
