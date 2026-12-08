"""Odd prices (owner, 8 Dec 2026): a price far off its usual range is flagged and not counted; no new request."""
import unittest

from soe2 import wealth
from soe2.core import oddprice as O

PRICES = {"artificer's orb": 0.009, "regal orb": 0.0032, "orb of chance": 0.06, "orb of transmutation": 0.000013}


def price_of(name):
    return PRICES.get(str(name).lower())


class Rules(unittest.TestCase):
    def test_the_owners_case_a_shard_above_its_orb(self):
        self.assertEqual(O.check("Artificer's Shard", 3088.0, price_of, [0.0] * 7), (True, None))

    def test_orb_names(self):
        self.assertEqual(O.orb_names("Regal Shard"), ["Regal Orb", "Orb of Regal"])
        self.assertEqual(O.orb_names("Chance Shard"), ["Chance Orb", "Orb of Chance"])
        self.assertEqual(O.orb_names("Divine Orb"), [])
        self.assertTrue(O.shard_over_orb("Chance Shard", 0.2, price_of))
        self.assertFalse(O.shard_over_orb("Chance Shard", 0.002, price_of))

    def test_a_normal_price(self):
        self.assertEqual(O.check("Chaos Orb", 0.25, price_of, [0, 2, -1, 3, 1, 0, 2]), (False, None))
        self.assertEqual(O.check("Chance Shard", 0.002, price_of, [0, 1, 2, 1, 0, 1, 2]), (False, None))

    def test_far_off_its_week(self):
        odd, fair = O.check("Vaal Orb", 1.0, price_of, [0, 0, 0, 0, 0, 0, 1900])       # 20 times its week
        self.assertTrue(odd)
        self.assertAlmostEqual(fair, 0.05)
        odd, fair = O.check("Vaal Orb", 0.001, price_of, [0, 0, 0, 0, 0, 0, -95])      # a twentieth of its week
        self.assertTrue(odd)
        self.assertAlmostEqual(fair, 0.02)
        self.assertFalse(O.check("Vaal Orb", 1.0, price_of, [0, 50, 100, 200, 300, 500, 800])[0], "a real climb")

    def test_no_saved_values_cannot_be_judged(self):
        self.assertEqual(O.check("New Thing", 500.0, price_of, None), (False, None))
        self.assertEqual(O.check("New Thing", 0, price_of, None), (False, None))

    def test_the_words(self):
        self.assertEqual(O.ODD, "! Odd price")


class Wealth(unittest.TestCase):
    """The price list: an odd price is out of every total, and the row says why."""
    def prices(self):
        p = wealth.Prices.__new__(wealth.Prices) if hasattr(wealth, "Prices") else type(wealth.WPRICES).__new__(type(wealth.WPRICES))
        p.parts = {"Currency": {"primary": "divine", "names": {}, "lines": [
            ("divine", "Divine Orb", 1.0, 100.0), ("artificers", "Artificer's Orb", 0.009, 2.0),
            ("artificers-shard", "Artificer's Shard", 3088.0, 514.7), ("chaos", "Chaos Orb", 0.25, 900.0)], "spark": {}}}
        p._learn_icons = lambda: None
        p._index()
        return p

    def test_left_out_and_flagged(self):
        p = self.prices()
        self.assertEqual(p.odd, {"artificer's shard": 3088.0})
        self.assertNotIn("artificer's shard", p.by_name)
        self.assertNotIn("artificers-shard", p.by_slug)
        self.assertAlmostEqual(p.by_name["chaos orb"][0], 0.25)
        self.assertAlmostEqual(p.by_name["artificer's orb"][0], 0.009)
        self.assertEqual(p.why_unpriced({"type": "Artificer's Shard", "base": ""}), "! Odd price")
        self.assertEqual(p.why_unpriced({"type": "Unknown Thing", "base": ""}), "not found on poe.ninja")

    def test_the_weeks_middle_takes_its_place(self):
        p = self.prices()
        p.by_name["chaos orb"] = p.by_slug["chaos"] = (5.0, "poe.ninja Currency")      # 20 times its week
        p.trend_by_slug = {"chaos": (1900.0, [0, 0, 0, 0, 0, 0, 1900])}
        p._index_odd()
        self.assertAlmostEqual(p.by_name["chaos orb"][0], 0.25)
        self.assertAlmostEqual(p.by_slug["chaos"][0], 0.25)
        self.assertEqual(p.odd["chaos orb"], 5.0)

    def test_no_request_is_made(self):
        import inspect
        src = inspect.getsource(O)
        for word in ("requests", "ninja.get", "call(", "search"):
            self.assertNotIn(word, src.replace("never adds a request", "").replace("No new request", ""))


if __name__ == "__main__":
    unittest.main()
