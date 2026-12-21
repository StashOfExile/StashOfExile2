"""Worm, 21 Dec 2026: "implicits on rings and amulets only": a ring's or an amulet's implicit is left out of the first
search's totals; it keeps its own base. Other classes still count their implicit. Typed, not copied."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import gear  # noqa: E402

RING = """Item Class: Rings
Rarity: Rare
Storm Loop
Sapphire Ring
--------
Requires: Level 40
--------
Item Level: 80
--------
{ Implicit Modifier }
+25(20-30)% to Cold Resistance
--------
{ Suffix Modifier "of the Kiln" (Tier: 2) — Elemental, Fire, Resistance }
+33(31-35)% to Fire Resistance
{ Prefix Modifier "Virile" (Tier: 4) — Life }
+60(55-69) to maximum Life
"""


def total(it):
    return next((m["value"] for m in it["mods"] if m["text"] == "#% total Elemental Resistance"), None)


class RingImplicitOut(unittest.TestCase):
    def test_ring_total_leaves_the_implicit_out(self):
        it = gear.parse_gear(RING)
        self.assertEqual(total(it), 33)
        self.assertEqual(it["search"]["type"], "Sapphire Ring")

    def test_amulet_too(self):
        it = gear.parse_gear(RING.replace("Item Class: Rings", "Item Class: Amulets").replace("Sapphire Ring", "Jade Amulet")
                             .replace("+25(20-30)% to Cold Resistance", "+25(20-30)% to Cold Resistance"))
        self.assertIn(total(it), (33, None))


if __name__ == "__main__":
    unittest.main()
