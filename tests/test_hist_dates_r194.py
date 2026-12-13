"""Price Checks › History dates, r194 owner: "more organized date logging so a person can see their price checks
history from something like league start vs 3 months later, 10hrs ago, 1 day ago, 1 week ago, Month name, prior month
name, prior month name, etc with dates logged on every item"."""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.core import histdates as HD                      # noqa: E402

NOW = dt.datetime(2026, 12, 10, 15, 0).timestamp()


def at(*a):
    return dt.datetime(*a).timestamp()


class Dates(unittest.TestCase):
    def test_headings(self):
        self.assertEqual(HD.heading(at(2026, 12, 10, 1, 0), NOW), "Today")
        self.assertEqual(HD.heading(at(2026, 12, 9, 23, 0), NOW), "Yesterday")
        self.assertEqual(HD.heading(at(2026, 12, 5, 12, 0), NOW), "This week")
        self.assertEqual(HD.heading(at(2026, 12, 1, 12, 0), NOW), "December")
        self.assertEqual(HD.heading(at(2026, 11, 20, 12, 0), NOW), "November")
        self.assertEqual(HD.heading(at(2026, 9, 2, 12, 0), NOW), "September")
        self.assertEqual(HD.heading(at(2025, 12, 2, 12, 0), NOW), "December 2025")

    def test_ago(self):
        self.assertEqual(HD.ago(NOW - 20, NOW), "just now")
        self.assertEqual(HD.ago(NOW - 300, NOW), "5 min ago")
        self.assertEqual(HD.ago(NOW - 10 * 3600, NOW), "10 hrs ago")
        self.assertEqual(HD.ago(NOW - 3600, NOW), "1 hr ago")
        self.assertEqual(HD.ago(NOW - 86400, NOW), "1 day ago")
        self.assertEqual(HD.ago(NOW - 7 * 86400, NOW), "1 week ago")
        self.assertEqual(HD.ago(NOW - 95 * 86400, NOW), "3 months ago")

    def test_every_item_has_its_date_and_time(self):
        self.assertEqual(HD.stamp(at(2026, 12, 9, 23, 41), NOW, h24=True), "Dec 9, 23:41")
        self.assertEqual(HD.stamp(at(2026, 12, 9, 23, 41), NOW, h24=False), "Dec 9, 11:41 PM")
        self.assertEqual(HD.stamp(at(2025, 3, 1, 8, 5), NOW, h24=True), "Mar 1, 2025, 08:05")

    def test_list_newest_first_with_one_heading_each_and_the_league_start(self):
        recs = [{"id": i, "time": t} for i, t in enumerate((
            at(2026, 9, 2, 12), at(2026, 12, 10, 9), at(2026, 12, 10, 8), at(2026, 11, 20, 12),
            at(2026, 12, 9, 20), at(2026, 12, 5, 12), at(2026, 11, 2, 12)))]
        start = at(2026, 11, 10, 20)
        out = HD.entries(recs, NOW, [start, at(2020, 1, 1)])
        shape = [x[1] if x[0] != "rec" else x[1]["id"] for x in out]
        self.assertEqual(shape, ["Today", 1, 2, "Yesterday", 4, "This week", 5, "November", 3, start, 6,
                                 "September", 0])

    def test_league_starts_from_the_calendar(self):
        evs = [{"kind": "league", "start": at(2026, 11, 10, 20)}, {"kind": "race", "start": at(2026, 11, 1)},
               {"kind": "league", "start": at(2027, 3, 1)}, {"kind": "league", "start": at(2026, 4, 4)}]
        self.assertEqual(HD.league_starts(evs, NOW), [at(2026, 11, 10, 20), at(2026, 4, 4)])


if __name__ == "__main__":
    unittest.main()
