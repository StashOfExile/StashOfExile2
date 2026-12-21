"""Worm, 20 Dec 2026: "for ritual we might as well show prices on all uniques and just start highlight items over 5
div". Every unique with a poe.ninja price is looked for in the Favours window and shows its price; only one worth
RITUAL_MIN_DIV or more gets the warm ★."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_ritual_expensive as RE  # noqa: E402
from soe2 import favours as FV  # noqa: E402


class AllUniques(unittest.TestCase):
    def test_every_priced_unique_is_looked_for(self):
        got = set(FV.priced_uniques(RE.Prices()))
        self.assertTrue({"Mageblood", "Kaom's Heart", "Rite of Passage", "Bluetongue", "Lone Seller",
                         "Bitterbind Point"} <= got)

    def test_star_only_from_five_divines(self):
        self.assertTrue(FV.starred(9.5))
        self.assertTrue(FV.starred(FV.RITUAL_MIN_DIV))
        self.assertFalse(FV.starred(0.4))
        self.assertFalse(FV.starred(None))

    def test_the_expensive_list_is_unchanged(self):
        self.assertNotIn("Bluetongue", FV.expensive(RE.Prices()))


if __name__ == "__main__":
    unittest.main()
