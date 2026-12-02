"""3.4.1 owner (r105): the Price check overlay's Compact layout (pccard.CardView), the default; Full is the card as
it was, picked in the card's ⚙. The card is built once per item and state; a tick changes it in place.

    python3.12 -m unittest tests.test_pcpop_compact_341"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_pcpop_typing as TY                          # noqa: E402  (its harness: a fixture item, no network)
from soe2 import pccard_feed as F                       # noqa: E402
from soe2 import pcpop                                  # noqa: E402
from soe2.config import SETTINGS                        # noqa: E402

BOW = """Item Class: Bows
Rarity: Rare
Storm Song
Warmonger Bow
--------
Quality: +20% (augmented)
Physical Damage: 34-58 (augmented)
Lightning Damage: 41-132 (augmented)
Critical Hit Chance: 5.00%
Attacks per Second: 1.32
--------
Requires: Level 78, 163 Dex
--------
Item Level: 82
"""
BOOTS = """Item Class: Boots
Rarity: Rare
Dusk Track
Dragonscale Boots
--------
Evasion Rating: 254 (augmented)
Energy Shield: 40
--------
Item Level: 83
"""


class Feed(unittest.TestCase):
    def test_weapon_dps(self):
        self.assertEqual(F.head(BOW, {}), [("175", "Total DPS"), ("61", "Physical DPS"), ("114", "Elemental DPS")])

    def test_armour_first_properties(self):
        self.assertEqual(F.head(BOOTS, {}), [("254", "Evasion"), ("40", "Energy Shield")])

    def test_no_properties_falls_back_to_item_level(self):
        self.assertEqual(F.head("Item Class: Rings\nRarity: Rare\nX\n", {"ilvl": 80}), [("80", "Item Level")])

    def test_listing_row(self):
        f = {"mods": [("T1", "+95 to maximum Life", "explicit"), ("", "+18% to Cold Resistance", "implicit"),
                      ("", "+7% to Chaos Resistance", "rune")],
             "parts": [("Evasion Rating", "254", True), ("Corrupted", "", False)], "flags": ["corrupted"]}
        row = F.listing(f, None, 0, "2 divine", "4 h ago")
        self.assertEqual(row["stats"], "Evasion Rating 254")
        self.assertEqual([m[0] for m in row["mods"]], ["+95 to maximum Life", "+18% to Cold Resistance"])
        self.assertEqual(row["mods"][1][2], "implicit")
        self.assertEqual((row["price"], row["when"], row["flags"]), ("2 divine", "4 h ago", ("corrupted",)))

    def test_tier_word(self):
        self.assertEqual((F.tier(3), F.tier("C"), F.tier(None)), ("T3", "C", ""))

    def test_default_is_compact(self):
        old = SETTINGS.pop("pc_card_layout", None)
        try:
            self.assertEqual(pcpop.card_layout(), "compact")
            SETTINGS["pc_card_layout"] = "nonsense"
            self.assertEqual(pcpop.card_layout(), "compact")
        finally:
            SETTINGS.pop("pc_card_layout", None)
            if old is not None:
                SETTINGS["pc_card_layout"] = old


class Card(TY.Typing):
    """The overlay card in the Compact layout, on the typing test's fixture items."""
    test_every_box_takes_the_keyboard = None
    for _n in [n for n in dir(TY.Typing) if n.startswith("test_")]:
        locals()[_n] = None

    def setUp(self):
        self._old = SETTINGS.get("pc_card_layout")
        SETTINGS["pc_card_layout"] = "compact"
        self.addCleanup(lambda: SETTINGS.__setitem__("pc_card_layout", self._old or "full"))

    def test_compact_card_and_a_tick_in_place(self):
        p, rec, _t = self.card("rare_ring")
        cv = p.pp_card
        self.assertIsNotNone(cv)
        frame = cv.frame
        t = next(t for t in p.pp_ticks if "mod" in t)
        before = t["on"]
        p._pcpop_drag_start(t)
        p._pcpop_drag_end(rec)
        self.root.update()
        self.assertIs(p.pp_card.frame, frame, "a tick keeps the card: no rebuild")
        self.assertEqual(id(t["mod"]) in {id(m) for m in p.pc_ticked(rec)}, not before)
        self.assertTrue(p.pp_foot.winfo_children(), "Search, Trade Site and Open in app stay")

    def test_switch_to_full_and_back(self):
        p, rec, _t = self.card("rare_ring")
        p._pcpop_layout_pick("full")
        self.root.update()
        self.assertIsNone(p.pp_card)
        self.assertTrue(p.pp_boxes, "Full has the Min / Max boxes")
        p._pcpop_layout_pick("compact")
        self.root.update()
        self.assertIsNotNone(p.pp_card)


if __name__ == "__main__":
    unittest.main()
