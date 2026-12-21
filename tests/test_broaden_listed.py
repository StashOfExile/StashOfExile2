"""A109: a unique with nothing ticked that finds no listings, like a rare Palm of the Dreamer, had no Broaden
Search: the card said not priced and stopped there. Now Broaden Search looks further back, one search per click.

    python3.12 -m unittest tests.test_broaden_listed"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-listed-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import engine  # noqa: E402
from soe2.config import SETTINGS  # noqa: E402


class Listed(unittest.TestCase):
    def setUp(self):
        old = SETTINGS.get("age")
        SETTINGS["age"] = "2 days"
        self.addCleanup(lambda: SETTINGS.__setitem__("age", old) if old is not None else SETTINGS.pop("age", None))

    def test_next_window(self):
        self.assertEqual(engine.listed_offer({})["listed"], "1week")
        self.assertEqual(engine.listed_offer({"opts": {"listed": "1week"}})["listed"], "2weeks")
        self.assertEqual(engine.listed_offer({"opts": {"listed": "1month"}})["listed"], "2months")

    def test_none_past_the_longest(self):
        self.assertIsNone(engine.listed_offer({"opts": {"listed": "2months"}}))
        self.assertIsNone(engine.listed_offer({"opts": {"listed": "any"}}))

    def test_words(self):
        self.assertEqual(engine.listed_offer({})["next"], "listings up to a week ago")

    def test_a_unique_with_nothing_ticked_gets_it(self):
        self.assertIsNone(engine.broaden_step({}, []))
        self.assertEqual(engine.broaden_any({}, [])["listed"], "1week")


class Press(unittest.TestCase):
    def test_the_button_sets_listed_and_searches_once(self):
        from unittest import mock
        from soe2 import pricecheck_page as PP
        rec = {"id": 7, "state": "done", "item": {"rarity": "Unique"}, "broaden": {"next": "listings up to a week ago",
                                                                                   "listed": "1week"}}
        calls = []
        me = mock.Mock(search_busy=lambda _i: False,
                       search_opt_set=lambda r, k, v, redraw=True: calls.append((k, v)),
                       reprice=lambda ids: calls.append(("reprice", ids)))
        with mock.patch.object(PP, "rate_blocked_text", return_value=""):
            PP.PriceCheckPage.pc_search_go(me, rec)
        self.assertEqual(calls, [("listed", "1week"), ("reprice", [7])])
        self.assertIsNone(rec["broaden"])


if __name__ == "__main__":
    unittest.main()
