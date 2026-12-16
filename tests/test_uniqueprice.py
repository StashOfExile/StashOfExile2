"""A86: a unique's poe.ninja price for a price check. Logic only, no window, no network."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2.core import uniqueprice as U   # noqa: E402 - the repo root first


class Prices:
    def __init__(self, uniques, age=600, ours=True):
        self.uniques, self._age, self._ours = uniques, age, ours

    def age(self):
        return self._age

    def for_league(self):
        return self._ours


ROWS = {"headhunter": [("leather belt", 120.0, 40, False, "poe.ninja UniqueAccessories"),
                       ("leather belt", 90.0, 5, True, "poe.ninja UniqueAccessories")],
        "the taming": [("prismatic ring", 0.4, 200, False, "x"), ("ruby ring", 0.2, 3, False, "x")]}


def fmt(d):
    return f"{d:g} div"


class Lookup(unittest.TestCase):
    def test_found(self):
        r = U.lookup(Prices(ROWS), "Headhunter", "Leather Belt")
        self.assertEqual((r["div"], r["listings"]), (120.0, 40))

    def test_corrupted_row_for_a_corrupted_item(self):
        self.assertEqual(U.lookup(Prices(ROWS), "Headhunter", "Leather Belt", corrupted=True)["div"], 90.0)

    def test_most_listed_base_when_base_unknown(self):
        self.assertEqual(U.lookup(Prices(ROWS), "The Taming", "")["div"], 0.4)

    def test_unknown_unique_has_no_price(self):
        self.assertIsNone(U.lookup(Prices(ROWS), "Not A Unique"))

    def test_another_league_has_no_price(self):
        self.assertIsNone(U.lookup(Prices(ROWS, ours=False), "Headhunter"))

    def test_old_list_has_no_price(self):
        self.assertIsNone(U.lookup(Prices(ROWS, age=U.STALE + 1), "Headhunter"))

    def test_no_list_yet_has_no_price(self):
        self.assertIsNone(U.lookup(Prices(ROWS, age=None), "Headhunter"))


class Line(unittest.TestCase):
    def test_line_says_its_age(self):
        r = U.lookup(Prices(ROWS, age=12 * 60), "Headhunter", "Leather Belt")
        self.assertEqual(U.line(r, fmt), "poe.ninja: 120 div · 40 listings · updated 12 min ago")

    def test_no_price_no_line(self):
        self.assertEqual(U.line(None, fmt), "")

    def test_ages(self):
        self.assertEqual([U.age_words(s) for s in (5, 120, 7200)], ["just now", "2 min ago", "2 h ago"])

    def test_wanted_only_named_uniques(self):
        self.assertTrue(U.wanted({"rarity": "Unique", "name": "Headhunter"}))
        self.assertFalse(U.wanted({"rarity": "Rare", "name": "Doom Loop"}))
        self.assertFalse(U.wanted({"rarity": "Unique"}))


if __name__ == "__main__":
    unittest.main()
