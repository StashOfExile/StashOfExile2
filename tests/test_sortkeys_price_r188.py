"""n20261209h, left from A30: price cells in mixed currencies sort by their worth in divines.

    python3.12 -m unittest tests.test_sortkeys_price_r188"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.core import sortkeys as S  # noqa: E402


class Price(unittest.TestCase):
    def setUp(self):
        self.was = S.RATE[0]
        S.RATE[0] = {"exalted": 0.01, "chaos": 0.002}.get

    def tearDown(self):
        S.RATE[0] = self.was

    def test_mixed_currencies(self):
        rows = [("a", "40 exalted"), ("b", "2 div"), ("c", "5 chaos"), ("d", "-"), ("e", "1.5 divine")]
        self.assertEqual(S.order(rows, "price", True), ["b", "e", "a", "c", "d"])
        self.assertEqual(S.order(rows, "price", False), ["c", "a", "e", "b", "d"])

    def test_negative_change(self):
        self.assertLess(S.key("price", "−3 ex")[1], S.key("price", "+1 ex")[1])

    def test_unknown_currency_last(self):
        self.assertEqual(S.key("price", "3 Vaal Orb")[0], 1)

    def test_no_rates_yet(self):
        S.RATE[0] = None
        self.assertEqual(S.key("price", "2 div"), (0, 2.0))
        self.assertEqual(S.key("price", "40 ex")[0], 1)


if __name__ == "__main__":
    unittest.main()
