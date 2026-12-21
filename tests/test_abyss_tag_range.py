"""A105, Worm 20 Dec, option A: an Abyss tag shows the range only, no percent and no Max."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import wellsouls as WS  # noqa: E402


def abyss(roll, heart=False):
    return {"tier": 1, "tier_hi": 1, "abyss": True, "heart": heart, "range": (10, 14), "roll": roll}


class AbyssTag(unittest.TestCase):
    def test_mid_roll_shows_the_range_only(self):
        self.assertEqual(WS.label(abyss(0.5)), "Abyss  10–14")

    def test_top_roll_shows_the_range_only(self):
        self.assertEqual(WS.label(abyss(1.0)), "Abyss  10–14")

    def test_no_roll_shows_the_range(self):
        self.assertEqual(WS.label(abyss(None)), "Abyss  10–14")

    def test_heart_keeps_its_word(self):
        self.assertEqual(WS.label(abyss(1.0, heart=True)), "Heart  10–14")

    def test_no_percent_left(self):
        self.assertNotIn("%", WS.label(abyss(0.73)))

    def test_tiers_unchanged(self):
        self.assertEqual(WS.label({"tier": 2, "tier_hi": 2}), "T2")


if __name__ == "__main__":
    unittest.main()
