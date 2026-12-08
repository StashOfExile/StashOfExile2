"""Jewel mods 1.0 removed (owner, 8 Dec 2026). Standard: they price as before, no label. Any other league: the
single check leaves them unticked and says "Unknown mod"; Bulk Pricing doesn't search and says so."""
import os
import unittest

from soe2 import trade
from soe2.core import legacy_mods as L
from soe2.mods import parse_item

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JEWEL = ("Item Class: Jewels\nRarity: Rare\nGrim Eye\nEmerald\n--------\nItem Level: 80\n--------\n"
         "{ Prefix Modifier \"X\" (Tier: 1) }\n12(5-15)% increased Critical Hit Chance\n"
         "{ Suffix Modifier \"Y\" (Tier: 1) }\n3(2-4)% increased Attack Speed with Bows\n"
         "{ Suffix Modifier \"Z\" }\n8% increased Projectile Speed\n")


class Leagues(unittest.TestCase):
    def test_old_leagues(self):
        for lg in ("Standard", "Hardcore", "SSF Standard", "HC SSF Standard", "Standard (PL12345)", "Hardcore SSF"):
            self.assertTrue(L.old_league(lg), lg)
        for lg in ("Conquerors of Wraeclast", "HC Conquerors of Wraeclast", "SSF Conquerors of Wraeclast", ""):
            self.assertFalse(L.old_league(lg), lg)


class Marks(unittest.TestCase):
    def test_new_league_marks_only_the_removed_mods(self):
        it = parse_item(JEWEL)
        self.assertEqual(L.mark(it, "Conquerors of Wraeclast"), 2)
        self.assertEqual([bool(m.get("unknown")) for m in it["mods"]], [True, True, False])
        rec = {"item": it, "src": "pc", "ov": {}}
        self.assertEqual(trade.mod_impact(rec, it["mods"][0]), "ignore", "left out of the search")
        rec["ov"] = {trade.ov_key(it["mods"][0]): "normal"}
        self.assertEqual(trade.mod_impact(rec, it["mods"][0]), "normal", "your own tick still wins")

    def test_standard_prices_as_before_with_no_label(self):
        it = parse_item(JEWEL)
        before = [dict(m) for m in it["mods"]]
        self.assertEqual(L.mark(it, "Standard"), 0)
        self.assertEqual(it["mods"], before, "nothing about the item changes")
        L.mark(it, "Conquerors of Wraeclast")
        self.assertEqual(L.mark(it, "Hardcore"), 0, "back in an old league: the flags clear")
        self.assertFalse(any("unknown" in m for m in it["mods"]))

    def test_only_jewels(self):
        self.assertTrue(L.removed("Jewel", "10% increased Critical Hit Chance"))
        self.assertFalse(L.removed("Rings", "10% increased Critical Hit Chance"), "rings still roll it")
        self.assertFalse(L.removed("Jewel", "10% increased Bleeding Duration"), "the notes don't remove it")
        self.assertFalse(L.removed("Jewel", "Minions have 12% increased Critical Hit Chance"))
        self.assertTrue(L.removed("Jewel", "Small Passive Skills in Radius also grant 1% chance to inflict Bleeding on Hit"))
        self.assertEqual(len(L.REMOVED_JEWEL), 14)
        for line in ("12(5-15)% increased Critical Hit Chance", "+3(2—4)% increased Attack Speed with Bows",
                     "7% chance to Daze on Hit (augmented)", "5% chance to [Poison|Poison] on Hit"):
            self.assertTrue(L.removed("Jewel", line), line)

    def test_the_words(self):
        self.assertEqual((L.UNKNOWN, L.UNKNOWN_BULK), ("Unknown mod", "Unknown mod: price it with a single check"))
        self.assertNotIn("Legacy mod", open(L.__file__, encoding="utf-8").read().replace('"Legacy mod"', ""))


class Engine(unittest.TestCase):
    def test_bulk_does_not_search_and_single_does(self):
        with open(os.path.join(ROOT, "soe2", "engine.py"), encoding="utf-8") as f:
            src = f.read()
        at = src.index("legacy_mods.mark(item, league) and rec.get(\"src\") not in SINGLE_SRC")
        self.assertLess(at, src.index('rec["state"] = "pricing"', at), "before any search starts")
        self.assertIn("label=legacy_mods.UNKNOWN_BULK", src[at:at + 500])
        self.assertIn("legacy_mods.mark(item, SETTINGS.get(\"league\"))", src, "marked when the item is read")

    def test_the_card_says_unknown_mod(self):
        with open(os.path.join(ROOT, "soe2", "app.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn('elif m.get("unknown"):', src)


if __name__ == "__main__":
    unittest.main()
