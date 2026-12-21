"""A103 item 4, Worm 20 Dec: coins are searched without an item level; the exact level left too few listings and
skewed the price. Other white and magic bases keep their item level."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from soe2 import gear  # noqa: E402
from test_items_1_0 import fixture  # noqa: E402


class CoinNoItemLevel(unittest.TestCase):
    def test_real_coin_has_no_item_level(self):
        s = gear.parse_gear(fixture("prosperos_coin"))["search"]
        self.assertIsNone(s.get("ilvl_min"))
        self.assertIsNone(s.get("ilvl_max"))
        self.assertEqual(s.get("type"), "Prospero's Coin")

    def test_its_note_says_so(self):
        notes = " ".join(gear.parse_gear(fixture("prosperos_coin"))["notes"])
        self.assertNotIn("item level 50", notes)

    def test_other_bases_keep_it(self):
        s = gear.parse_gear(fixture("normal_basket_trap"))["search"]
        self.assertIsNotNone(s.get("ilvl_min"))


if __name__ == "__main__":
    unittest.main()
