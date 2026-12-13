"""r191 owner, item 8: a copied item's mods that the base's own pool doesn't roll, a fractured mod from another pool
and an essence's crafted mod, are still found in The Forge. The lookup goes over the whole game data, the same
tierdata.json every page reads, and the trade site's crafted stats.

    python3.12 -m unittest tests.test_forge_any_mod"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import makeitem as MI  # noqa: E402
from soe2.core import itemfill as IF  # noqa: E402
from tests.test_forge_copy import fixture  # noqa: E402

OWNER = "rare_ring_fractured_essence_owner_r191"


def owner_opts():
    opts = MI.options("Mnemonic Ring", 79)
    return opts + MI.crafted_options(opts)


class OwnersRing(unittest.TestCase):
    def setUp(self):
        self.got = IF.read_copy(fixture(OWNER), MI.bases())
        self.mods, self.missed = IF.match_mods(self.got["mods"], owner_opts())

    def test_every_mod_found(self):
        self.assertEqual(self.got["base"], "Mnemonic Ring")
        self.assertEqual(self.missed, [])
        self.assertEqual(len(self.mods), 6)
        self.assertEqual(sum(1 for m in self.mods if m["side"] == "Prefix"), 3)
        self.assertEqual(sum(1 for m in self.mods if m["side"] == "Suffix"), 3)

    def test_fractured_mod_from_another_pool_keeps_its_tier(self):
        m = next(m for m in self.mods if "Mana Cost Efficiency of Spells" in m["tpl"])
        self.assertEqual((m["side"], m["tier"], m["r"]), ("Prefix", 1, [[23.0, 26.0]]))
        self.assertTrue(m.get("outside"), "marked as outside the base's pool")
        self.assertIsNone(m["weight"], "no chance to roll is claimed")
        self.assertEqual(m["copied"], "26% increased Mana Cost Efficiency of Spells")

    def test_essence_mod_is_crafted(self):
        m = next(m for m in self.mods if m.get("crafted"))
        self.assertEqual((m["side"], m["tpl"]), ("Prefix", "#% increased maximum Mana"))
        self.assertEqual(m["copied"], "6% increased maximum Mana")

    def test_base_pool_mods_unchanged(self):
        life = next(m for m in self.mods if m["tpl"] == "+# to maximum Mana")
        self.assertEqual((life["tier"], life.get("outside")), (1, None))

    def test_unknown_wording_still_missed(self):
        text = fixture(OWNER).replace("23(22-24)% increased Cast Speed", "Grants a Wish")
        mods, missed = IF.match_mods(IF.read_copy(text)["mods"], owner_opts())
        self.assertEqual(missed, ["Grants a Wish"])
        self.assertEqual(len(mods), 5)


class Pages(unittest.TestCase):
    """Make an Item and Craft Cost Tracker read the owner's ring the same way."""

    def setUp(self):
        try:
            import tkinter as tk
            self.root = tk.Tk()
        except Exception:
            raise unittest.SkipTest("no display")
        self.addCleanup(self.root.destroy)
        from soe2 import style as S, themes as TH
        S.apply_look(TH.DEFAULT, self.root)
        S.setup_style(self.root)

    def test_make_an_item(self):
        import tkinter as tk
        import types
        from soe2.makeitem_page import MakeItemView
        app = types.SimpleNamespace(records={}, add_item_text=lambda t: None, shell=None)
        mv = MakeItemView(app, tk.Frame(self.root))
        self.assertEqual(mv.take_copy(fixture(OWNER)), "Make an Item")
        self.assertEqual(len(mv.mods), 6)
        self.assertEqual(mv.paste.status_text(), "✓ Mnemonic Ring · 6 mods")
        mv.ilvl.set("82")
        mv.reload()
        self.assertEqual(len(mv.mods), 6, "a new item level keeps the copied mods")
        self.assertIn("26% increased Mana Cost Efficiency of Spells".replace("26", "23"),
                      MI.item_text("Mnemonic Ring", 82, mv.mods))

    def test_craft_cost_tracker(self):
        import tkinter as tk
        import types
        from soe2.craftcost_page import CraftCostView
        app = types.SimpleNamespace(records={}, shell=None)
        cv = CraftCostView(app, tk.Frame(self.root))
        took, line = cv._fill_from(fixture(OWNER))
        self.assertTrue(took)
        self.assertEqual(line, "✓ Mnemonic Ring · 6 mods")
        self.assertEqual(sum(1 for m in cv.craft["mods"] if m["side"] == "Prefix"), 3)


if __name__ == "__main__":
    unittest.main()
