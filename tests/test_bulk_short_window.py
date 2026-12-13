"""bl-s: the rule for where Bulk Pricing puts the picked item. At 1280x720 it went under the list, where it had
no room and did not show."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.core.bulk_layout import layout_for

WIDE = 1100


class BulkLayout(unittest.TestCase):
    def test_a_wide_page_has_the_item_beside_the_list(self):
        self.assertEqual(layout_for(1300, 900, WIDE), "side")
        self.assertEqual(layout_for(1300, 500, WIDE), "side")

    def test_the_drawer_has_the_item_under_the_list(self):
        self.assertEqual(layout_for(800, 880, WIDE), "stack")

    def test_a_short_window_has_the_item_beside_the_list(self):
        self.assertEqual(layout_for(1040, 545, WIDE), "side")

    def test_a_short_and_narrow_page_keeps_it_under_the_list(self):
        self.assertEqual(layout_for(600, 545, WIDE), "stack")

    def test_a_page_not_laid_out_yet_goes_by_width(self):
        self.assertEqual(layout_for(1040, 1, WIDE), "stack")


if __name__ == "__main__":
    unittest.main()
