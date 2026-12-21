"""Worm, 21 Dec 2026: any item with an "increased Explicit ... Modifier magnitudes" mod is searched at the values the
item shows. The copy gives the other mods' rolls before the boost; the game and the trade site show them after it.

The belt below is typed from a screenshot of a real item, not copied: the rolls are the ones our card read from the
game's copy, +40 / +33 / +17, and the game showed +51 / +42 / +21."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import gamedata as GD, gear  # noqa: E402

BELT = """Item Class: Belts
Rarity: Rare
Golem Tether
Long Belt
--------
Requires: Level 56
--------
Item Level: 82
--------
{ Implicit Modifier }
20% increased Charm Effect Duration
Has 2 Charm Slots
--------
{ Prefix Modifier "Impregnable" (Tier: 2) — Defences, Armour }
+308(281-320) to Armour
{ Prefix Modifier "Virile" (Tier: 4) — Life }
+107(100-119) to maximum Life
{ Crafted Prefix Modifier — Elemental, Resistance }
29% increased Explicit Resistance Modifier magnitudes
{ Suffix Modifier "of the Ice" (Tier: 1) — Elemental, Cold, Resistance }
+40(36-40)% to Cold Resistance
{ Suffix Modifier "of the Kiln" (Tier: 2) — Elemental, Fire, Resistance }
+33(31-35)% to Fire Resistance
{ Suffix Modifier "of Tacati" (Tier: 1) — Elemental, Fire, Chaos, Resistance }
+17(16-20)% to Fire and Chaos Resistances
"""


def mods(text):
    return {m["text"]: m for m in GD.read_item(text)["mods"]}


class Magnitudes(unittest.TestCase):
    def test_resistances_take_the_boost(self):
        got = mods(BELT)
        self.assertIn("+51(36-40)% to Cold Resistance", got)
        self.assertIn("+42(31-35)% to Fire Resistance", got)
        self.assertIn("+21(16-20)% to Fire and Chaos Resistances", got)
        self.assertEqual(got["+51(36-40)% to Cold Resistance"]["values"], [51.0])

    def test_other_mods_stay(self):
        got = mods(BELT)
        self.assertIn("+308(281-320) to Armour", got)
        self.assertIn("+107(100-119) to maximum Life", got)
        self.assertIn("29% increased Explicit Resistance Modifier magnitudes", got)

    def test_a_copy_already_boosted_stays(self):
        got = mods(BELT.replace("+40(36-40)%", "+51(36-40)%"))
        self.assertIn("+51(36-40)% to Cold Resistance", got)

    def test_no_magnitudes_no_change(self):
        got = mods(BELT.replace("29% increased Explicit Resistance Modifier magnitudes\n", "").replace(
            "{ Crafted Prefix Modifier — Elemental, Resistance }\n", ""))
        self.assertIn("+40(36-40)% to Cold Resistance", got)

    def test_the_search_totals_use_the_shown_values(self):
        it = gear.parse_gear(BELT)
        text = " ".join(str(n) for n in it.get("notes") or [])
        cold = [m for m in it["mods"] if "Cold Resistance" in m.get("text", "")]
        self.assertTrue(cold and cold[0].get("value") in (51, 51.0) or "51" in cold[0].get("text", ""), text)


if __name__ == "__main__":
    unittest.main()
