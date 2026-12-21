"""Owner, 20 Dec 2026: a searchable dropdown narrows to the entries holding every typed word, their group's name too,
and with groups lists them by group under header rows that can't be picked. The Forge's Base box uses base types."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2.ui import dropdown as DD  # noqa: E402

BASES = ["Engraved Knife", "Simple Dagger", "Engraved Crossbow", "Sapphire Ring"]
GROUPS = {"Engraved Knife": "Daggers", "Simple Dagger": "Daggers", "Engraved Crossbow": "Crossbows",
          "Sapphire Ring": "Rings"}


class Narrow(unittest.TestCase):
    def test_group_name_matches(self):
        self.assertEqual(DD.narrowed(BASES, "dagger", GROUPS), ["── Daggers ──", "Engraved Knife", "Simple Dagger"])

    def test_everything_else_goes(self):
        self.assertEqual(DD.narrowed(BASES, "crossbow", GROUPS), ["── Crossbows ──", "Engraved Crossbow"])

    def test_every_word_must_hold(self):
        self.assertEqual(DD.narrowed(BASES, "engraved knife", GROUPS), ["── Daggers ──", "Engraved Knife"])

    def test_no_groups_plain_list(self):
        self.assertEqual(DD.narrowed(BASES, "engraved"), ["Engraved Knife", "Engraved Crossbow"])

    def test_empty_text_shows_all_grouped(self):
        got = DD.narrowed(BASES, "", GROUPS)
        self.assertEqual(got[0], "── Crossbows ──")
        self.assertEqual(len(got), 7)

    def test_header_is_known(self):
        self.assertTrue(DD.is_head("── Daggers ──"))
        self.assertFalse(DD.is_head("Simple Dagger"))


class Box(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()

    def tearDown(self):
        self.root.destroy()

    def test_typing_narrows_and_a_pick_restores(self):
        import tkinter as tk
        var = tk.StringVar(value="Sapphire Ring")
        got = []
        cb = DD.dropdown(self.root, var, BASES, on_pick=got.append, free=True, groups=GROUPS)
        self.root.deiconify()
        cb.pack()
        self.root.update()
        cb.focus_force()
        self.root.update()
        cb.set("dagger")
        cb.event_generate("<KeyRelease>", keysym="r")
        self.assertEqual(list(cb.tk.splitlist(cb.cget("values"))), ["── Daggers ──", "Engraved Knife", "Simple Dagger"])
        cb.set("Simple Dagger")
        cb.event_generate("<<ComboboxSelected>>")
        self.assertEqual(got, ["Simple Dagger"])
        self.assertEqual(len(cb.tk.splitlist(cb.cget("values"))), 7, "the whole list again")

    def test_a_header_cant_be_picked(self):
        import tkinter as tk
        var = tk.StringVar(value="Sapphire Ring")
        got = []
        cb = DD.dropdown(self.root, var, BASES, on_pick=got.append, free=True, groups=GROUPS)
        cb.set("── Daggers ──")
        cb.event_generate("<<ComboboxSelected>>")
        self.assertEqual((cb.get(), got), ("Sapphire Ring", []))

    def test_an_empty_box_keeps_its_page_filter(self):
        import tkinter as tk
        cb = DD.dropdown(self.root, tk.StringVar(), [], free=True)
        DD.set_values(cb, ["A", "B"])
        self.root.deiconify()
        cb.pack()
        self.root.update()
        cb.focus_force()
        self.root.update()
        cb.set("A")
        cb.event_generate("<KeyRelease>", keysym="a")
        self.assertEqual(list(cb.tk.splitlist(cb.cget("values"))), ["A", "B"])


class EveryBaseList(unittest.TestCase):
    def test_base_lists_pass_their_types(self):
        import inspect
        from soe2 import craftcost_page, makeitem_page
        for mod in (makeitem_page, craftcost_page):
            self.assertIn("groups=MI.base_groups()", inspect.getsource(mod), mod.__name__)

    def test_base_groups_name_the_type(self):
        from soe2 import makeitem as MI
        g = MI.base_groups()
        self.assertEqual(g.get("Ornate Knife"), "Daggers")


if __name__ == "__main__":
    unittest.main()
