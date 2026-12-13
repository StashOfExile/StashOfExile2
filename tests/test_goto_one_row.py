"""i0502 first-time-user pass, item 14: Go to anything shows each place once. Exchange Helper was there as a
Feature, a Tab and a Part of Exchange Rates."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import goto as G  # noqa: E402


def row(kind, title, key):
    return (kind, title, "Trade › Exchange Rates", title, G._at(key, lambda: None) if key else (lambda: None))


class OnePerPlace(unittest.TestCase):
    def test_feature_tab_and_part_of_one_page_are_one_row(self):
        rows = [row("Page", "Exchange Rates", "rates"), row("Tab", "Exchange Helper", "rates"),
                row("Tab", "Stockpile", "rates"), row("Feature", "Exchange Helper", "rates"),
                row("Part", "Exchange Helper", "rates"), row("Part", "Stockpile", "rates")]
        out = G.one_per_place(rows)
        self.assertEqual([(r[0], r[1]) for r in out],
                         [("Page", "Exchange Rates"), ("Tab", "Stockpile"), ("Feature", "Exchange Helper")])

    def test_the_same_name_on_two_pages_stays_twice(self):
        out = G.one_per_place([row("Part", "Options", "tracker"), row("Part", "Options", "wealth")])
        self.assertEqual(len(out), 2)

    def test_settings_rows_are_left_alone(self):
        out = G.one_per_place([row("Setting", "Theme", None), row("Setting", "Theme", None)])
        self.assertEqual(len(out), 2)


class Ranked(unittest.TestCase):
    """r191 step 44, the owner's screenshot: "exchange helper" also listed Credits - thank you! and What's new in
    3.4.5, found only in the words behind them."""

    def entries(self):
        about = ("Setting", "Credits - thank you!", "Settings › About", "Credits Exchange Helper idea poe.ninja",
                 lambda: None)
        news = ("Setting", "What's new in 3.4.5", "Settings › About", "What's new Added odd price flag to Exchange "
                "Rates Exchange Helper", lambda: None)
        return [row("Page", "Exchange Rates", "rates"), row("Tab", "Exchange Helper", "rates"),
                row("Feature", "Exchange Helper", "rates"), row("Part", "Exchange Helper", "rates"), about, news,
                ("Setting", "Exchange Helper", "Settings › Overlay", "Exchange Helper on the Overlay", lambda: None),
                ("Feature", "Exchange Helper", "Settings › Overlay", "Exchange Helper", lambda: None)]

    def test_exchange_helper_has_no_weak_rows(self):
        out = G.ranked("exchange helper", G.one_per_place(self.entries()))
        titles = [r[1] for r in out]
        self.assertNotIn("Credits - thank you!", titles)
        self.assertNotIn("What's new in 3.4.5", titles)
        self.assertEqual(out[0][1], "Exchange Helper")
        self.assertEqual(out[0][0], "Feature")

    def test_every_place_once(self):
        out = G.ranked("exchange helper", G.one_per_place(self.entries()))
        places = [(r[1], getattr(r[4], "key", None) or r[2]) for r in out]
        self.assertEqual(len(places), len(set(places)), places)
        self.assertEqual(places, [("Exchange Helper", "rates"), ("Exchange Helper", "Settings › Overlay")])

    def test_words_behind_a_row_still_find_it_when_nothing_else_does(self):
        out = G.ranked("poe.ninja", self.entries())
        self.assertEqual([r[1] for r in out], ["Credits - thank you!"])

    def test_an_empty_box_lists_pages(self):
        self.assertEqual([r[0] for r in G.ranked("", self.entries())], ["Page"])


if __name__ == "__main__":
    unittest.main()
