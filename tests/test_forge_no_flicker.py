"""The Forge, r212: a pick, an add, a remove, opening a mod's tiers and swapping a tier change only what changed. The
item card's frame, its other rows and the mod list's rows stay the same widgets, so nothing flickers.

    DISPLAY=:88 python3.12 -m unittest tests.test_forge_no_flicker"""
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-forge-flicker-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk  # noqa: E402


def tree_of(w):
    out = [w]
    for c in w.winfo_children():
        out += tree_of(c)
    return out


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()
        from soe2 import style as S, themes as TH
        S.apply_look(TH.DEFAULT, cls.root)
        S.setup_style(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.root.update()
        cls.root.destroy()

    def setUp(self):
        from soe2.config import SETTINGS
        had = SETTINGS.get("make_item")
        saved = dict(had) if had is not None else None
        SETTINGS.pop("make_item", None)
        self.addCleanup(lambda: SETTINGS.pop("make_item", None) if saved is None else SETTINGS.update(make_item=saved))
        from soe2.makeitem_page import MakeItemView
        frame = tk.Frame(self.root)
        frame.pack()
        self.mv = MakeItemView(types.SimpleNamespace(records={}, add_item_text=lambda t: None, shell=None), frame)
        self.mv.base.set("Warpick")
        self.mv.reload()
        self.root.update_idletasks()

    def opt(self, side, n=0, words=""):
        """A plain mod of this side, with these words, that can still go on the item."""
        from soe2 import makeitem as MI
        return [o for o in self.mv.opts if o["side"] == side and not o["desecrated"] and not o.get("crafted")
                and not o.get("rune") and words in o["text"] and not MI.can_add(self.mv.mods, o)][n]

    def pick(self, o):
        self.mv.tree.selection_set(o["key"])
        self.mv._sel()
        self.mv.add()

    def rows(self):
        return {r.key: r for _s, (_l, _b, _h, _le, _c, have) in self.mv.cardview.sides.items() for r in have}

    def no_tree_delete(self):
        return mock.patch.object(self.mv.tree, "delete", side_effect=AssertionError("the mod list was rebuilt"))

    def test_an_add_keeps_the_card_and_its_rows(self):
        self.pick(self.opt("Prefix"))
        card = tree_of(self.mv.card)
        first = dict(self.rows())
        with self.no_tree_delete():
            self.pick(self.opt("Suffix"))
        after = tree_of(self.mv.card)
        self.assertTrue(all(w in after for w in card), "a card widget was destroyed and made again")
        for k, r in first.items():
            self.assertIs(self.rows()[k], r)
        self.assertEqual(len(self.rows()), 2)

    def test_a_remove_takes_only_that_row(self):
        a, b = self.opt("Prefix"), None
        self.pick(a)
        b = self.opt("Prefix")
        self.pick(b)
        keep, gone = self.rows()[a["key"]], self.rows()[b["key"]]
        card = [w for w in tree_of(self.mv.card) if w not in tree_of(gone.f)]
        with self.no_tree_delete():
            self.mv.remove(b["key"])
        self.assertIs(self.rows()[a["key"]], keep)
        self.assertNotIn(b["key"], self.rows())
        self.assertFalse(gone.f.winfo_exists())
        after = tree_of(self.mv.card)
        self.assertTrue(all(w in after for w in card))

    def test_opening_the_tiers_and_swapping_keep_the_row(self):
        from soe2 import makeitem as MI
        o = next(o for o in self.mv.opts if o["side"] == "Prefix" and not o.get("crafted") and not o["desecrated"]
                 and len(MI.tiers_of(o, self.mv.opts)) > 1)
        self.pick(o)
        row = self.rows()[o["key"]]
        card = tree_of(self.mv.card)
        with self.no_tree_delete():
            self.mv.toggle(o["key"])
        self.root.update_idletasks()
        self.assertTrue(row.strip.winfo_manager())
        self.assertGreater(len(row.buttons), 1)
        buttons = list(row.buttons)
        other = next(b.o for b in row.buttons if b.o["key"] != o["key"])
        with self.no_tree_delete():
            row._swap(other)
        self.assertIs(self.rows()[other["key"]], row)
        self.assertEqual(row.buttons, buttons)
        lit = [b for b in row.buttons if b.cget("text").startswith("✓")]
        self.assertEqual([b.o["key"] for b in lit], [other["key"]])
        after = tree_of(self.mv.card)
        self.assertTrue(all(w in after for w in card))
        self.mv.toggle(other["key"])
        self.assertFalse(row.strip.winfo_manager())

    def test_a_pick_in_the_list_changes_nothing_on_the_card(self):
        card = tree_of(self.mv.card)
        heads = self.mv.tree.get_children()
        o = self.opt("Suffix")
        self.mv.tree.selection_set(o["key"])
        self.mv._sel()
        self.assertEqual(tree_of(self.mv.card), card)
        self.assertEqual(self.mv.tree.get_children(), heads)

    def test_an_add_marks_the_taken_row_in_place(self):
        o = self.opt("Prefix")
        with self.no_tree_delete():
            self.pick(o)
        self.assertIn("✕", self.mv.tree.set(o["key"], "chance"))
        self.assertEqual(self.mv.tree.selection(), (o["key"],))

    def test_the_card_shows_elemental_damage_in_the_games_words(self):
        fire = self.opt("Prefix", words="Fire Damage")
        self.pick(fire)
        cold = self.opt("Prefix", words="Cold Damage")
        self.pick(cold)
        labels = [a.cget("text") for ln, a, _b in self.mv.cardview.stat_rows if ln.winfo_manager()]
        self.assertIn("Elemental Damage", labels)
        self.assertIn("Damage per Second", labels)


if __name__ == "__main__":
    unittest.main()
