"""3.3.0 owner: the trade filters' Listed choice (the site's own list) and One per seller (Collapse by Account)."""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import trade as T  # noqa: E402


class Listed(unittest.TestCase):
    def tearDown(self):
        T.use_opts(None)

    def test_item_choice_wins_both_ways(self):
        T.use_opts({"listed": "2weeks"})
        self.assertEqual(T.listing_rules()[1:], ("2weeks", 336))
        T.use_opts({"listed": "1hour"})
        self.assertEqual(T.listing_rules()[1:], ("1hour", 1))
        T.use_opts({"listed": "any"})
        self.assertEqual(T.listing_rules()[1:], (None, None))

    def test_collapse(self):
        T.use_opts({"collapse": "true"})
        self.assertEqual(T.trade_filters("3days"), {"filters": {"indexed": {"option": "3days"}, "collapse": {"option": "true"}}})
        T.use_opts(None)
        self.assertEqual(T.trade_filters(None), None)

    def test_the_sites_words(self):
        names = [n for n, _v in T.LISTED_CHOICES]
        self.assertIn("Up to 3 Days Ago", names)
        self.assertIn("Up to 2 Months Ago", names)
        self.assertTrue(all(v in T.LISTED_HOURS for _n, v in T.LISTED_CHOICES if v))


if __name__ == "__main__":
    unittest.main()


class TierTags(unittest.TestCase):
    """r75 owner: the plain tier; crafted has none (the [ Crafted ] box beside the mod says it)."""

    def test_tags(self):
        from soe2.listingcard import tier_tag
        self.assertEqual(tier_tag("S0", "crafted"), "C")
        self.assertEqual(tier_tag("S0", "explicit"), "C")
        self.assertEqual(tier_tag("", "crafted"), "C")
        self.assertEqual(tier_tag("S1", "fractured"), "S1")
        self.assertEqual(tier_tag("S1", "desecrated"), "S1")
        self.assertEqual(tier_tag("P1", "explicit"), "P1")
        self.assertEqual(tier_tag("P10", "explicit"), "P10")
