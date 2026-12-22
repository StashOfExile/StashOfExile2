"""The Forge's sockets: which runes fit which gear, and a rune's line counts in the item's numbers."""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core import socketables as S  # noqa: E402
from soe2.core import weaponstats as WS  # noqa: E402

IRON = ["Iron Rune", S.GROUP, "SoulCore", "", "Armour: 16% increased Armour, Evasion and Energy Shield | "
        "Martial Weapon: 16% increased Physical Damage | Wand or Staff: 40% increased Spell Damage"]
ROBUST = ["Robust Rune", S.GROUP, "SoulCore", "", "All: +9 to Strength | Armour:  | Martial Weapon:  | Wand or Staff: "]
UNUSED = ["[DNT-Unused] Rune of Partnership", S.GROUP, "SoulCore", "", " Limit: 1 Requires level 15"]


class Fits(unittest.TestCase):
    def test_slot_words(self):
        self.assertTrue(S.fits("Martial Weapon", "one_hand_mace", "weapon"))
        self.assertFalse(S.fits("Martial Weapon", "wand", "weapon"))
        self.assertTrue(S.fits("Wand or Staff", "staff", "weapon"))
        self.assertTrue(S.fits("Armour", "boots", "armour"))
        self.assertFalse(S.fits("Armour", "bow", "weapon"))
        self.assertTrue(S.fits("Buckler or Targe", "buckler", "armour"))
        self.assertTrue(S.fits("Maces or Talisman", "talisman", "weapon"))
        self.assertTrue(S.fits("All", "ring", "armour"))
        self.assertFalse(S.fits("All", "ring", "jewellery"))

    def test_table(self):
        tab = S.table([IRON, ROBUST, UNUSED])
        self.assertEqual(set(tab), {"Iron Rune", "Robust Rune"})
        self.assertEqual(S.lines_for(tab, "Iron Rune", "two_hand_mace", "weapon"), ["16% increased Physical Damage"])
        self.assertEqual(S.lines_for(tab, "Robust Rune", "helmet", "armour"), ["+9 to Strength"])
        self.assertEqual(S.choices(tab, "wand", "weapon"), ["Iron Rune", "Robust Rune"])

    def test_dict_rows(self):
        tab = S.table([{"n": IRON[0], "g": IRON[1], "t": IRON[4]}])
        self.assertEqual(S.lines_for(tab, "Iron Rune", "gloves", "armour"),
                         ["16% increased Armour, Evasion and Energy Shield"])

    def test_bundled_data(self):
        with open(os.path.join(ROOT, "data", "gamedb.json"), encoding="utf-8") as f:     # socketables live there
            tab = S.table([{"n": r["name"], "g": r["group"], "t": r["text"]} for r in json.load(f)["rows"]])
        self.assertGreater(len(S.choices(tab, "body_armour", "armour")), 20)
        self.assertGreater(len(S.choices(tab, "crossbow", "weapon")), 20)


class Counts(unittest.TestCase):
    def test_a_rune_line_counts_in_the_numbers(self):
        base = {"phys": [10, 20], "aps": 1.5, "crit": 5.0}
        tab = S.table([IRON])
        lines = S.lines_for(tab, "Iron Rune", "one_hand_mace", "weapon") * 2
        self.assertEqual(WS.stats(base, lines)["phys"], (13, 26))

    def test_armour_rune(self):
        tab = S.table([IRON])
        d = WS.defences({"ar": 100}, S.lines_for(tab, "Iron Rune", "helmet", "armour"))
        self.assertEqual(d["ar"], 116)


if __name__ == "__main__":
    unittest.main()
