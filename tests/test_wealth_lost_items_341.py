"""3.4.1 owner (r106): after losing everything, items that were gone stayed on Wealth's list, so net worth didn't go down.

A tab the stash scan reads that no longer holds an item Wealth counts shows it as 0 in the check window, and Save takes
it off Wealth. Tabs not read, slots whose number couldn't be read and items found on another tab stay as they are.

    python3.12 -m unittest tests.test_wealth_lost_items_341"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import stashscan_page as SP, stashlayouts as SL  # noqa: E402
from soe2.wealth import WEALTH  # noqa: E402


def slot(tab, i=0):
    return SL.TABS[tab]["slots"][i][0]


class Gone(unittest.TestCase):
    def setUp(self):
        self.saved = dict(WEALTH.holdings)
        self.p = mock.patch.object(WEALTH, "save", lambda: None)
        self.p.start()
        WEALTH.holdings.clear()

    def tearDown(self):
        WEALTH.holdings.clear()
        WEALTH.holdings.update(self.saved)
        self.p.stop()

    def test_an_empty_slot_on_a_read_tab_is_zero(self):
        a, b = slot("currency", 0), slot("currency", 1)
        WEALTH.holdings.update({a: {"qty": 10}, b: {"qty": 5}})
        ss = {"got": {"currency": [(b, 3)]}, "unread": {"currency": []}}
        self.assertEqual(SP.gone_rows(ss), [("currency", a, 0)])

    def test_unread_slots_and_unread_tabs_stay(self):
        a, e = slot("currency", 0), slot("essence", 0)
        WEALTH.holdings.update({a: {"qty": 10}, e: {"qty": 2}})
        ss = {"got": {"currency": []}, "unread": {"currency": [a]}}
        self.assertEqual(SP.gone_rows(ss), [])

    def test_found_on_another_tab_stays(self):
        a = slot("currency", 0)
        WEALTH.holdings[a] = {"qty": 10}
        ss = {"got": {"currency": [], "fragments": [(a, 4)]}, "unread": {}}
        self.assertEqual(SP.gone_rows(ss), [])

    def test_saving_zero_takes_it_off_wealth(self):
        a = slot("currency", 0)
        WEALTH.holdings[a] = {"qty": 10}
        WEALTH.set_holding(a, 0)
        self.assertEqual(WEALTH.holding(a), 0)


if __name__ == "__main__":
    unittest.main()
