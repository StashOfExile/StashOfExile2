"""Worm, 20 Dec 2026: "at the very least, rare belts should default to any for basetype". A rare belt searches every
belt base, by the trade site's Belts category; a magic or white belt keeps its own base."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import gear  # noqa: E402

BELT = """Item Class: Belts
Rarity: {rarity}
{name}Long Belt
--------
Requires: Level 56
--------
Item Level: 82
--------
{{ Implicit Modifier }}
20% increased Charm Effect Duration
Has 2 Charm Slots
--------
{{ Prefix Modifier "Impregnable" (Tier: 2) — Defences, Armour }}
+308(281-320) to Armour
{{ Prefix Modifier "Virile" (Tier: 4) — Life }}
+107(100-119) to maximum Life
{{ Suffix Modifier "of the Kiln" (Tier: 3) — Elemental, Fire, Resistance }}
+42(26-30)% to Fire Resistance
"""


class RareBeltAnyBase(unittest.TestCase):
    def test_rare_belt_searches_every_belt(self):
        s = gear.parse_gear(BELT.format(rarity="Rare", name="Golem Tether\n"))["search"]
        self.assertIsNone(s.get("type"))
        self.assertEqual(s.get("category"), "accessory.belt")

    def test_magic_belt_keeps_its_base(self):
        s = gear.parse_gear(BELT.format(rarity="Magic", name=""))["search"]
        self.assertEqual(s.get("type"), "Long Belt")


if __name__ == "__main__":
    unittest.main()
