"""Leaderboards: an entry dated before its league started is never sent under it (A59 item 1, 12 Dec 2026).

A friend's first 1.0 day sent Act I-III times from July and September under Conquerors of Wraeclast: the game's log
names no league, so runs replayed from older characters took the league he was in."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import leaderboard as LB  # noqa: E402
from soe2.core import leagues as LG  # noqa: E402

COW = "Conquerors of Wraeclast"
SEP = 1789257600          # 2026-09-13, the friend's Act I row
DAY_OF_LAUNCH = 1796947200  # 2026-12-11 00:00 UTC, a time kept by its day on launch day


class InTime(unittest.TestCase):
    def test_before_the_league_is_out(self):
        self.assertFalse(LG.in_time(SEP, COW))

    def test_launch_day_and_after_are_in(self):
        self.assertTrue(LG.in_time(DAY_OF_LAUNCH, COW))
        self.assertTrue(LG.in_time(1797033600, COW))

    def test_a_league_with_no_start_keeps_all(self):
        self.assertTrue(LG.in_time(SEP, "Standard"))

    def test_a_league_the_app_switched_to(self):
        since = {"Next League": 1800000000}
        self.assertFalse(LG.in_time(1799000000, "Next League", since))
        self.assertTrue(LG.in_time(1800000000, "Next League", since))


class Mine(unittest.TestCase):
    def test_old_rows_are_left_out(self):
        old = {"cat": "campaign", "key": "Act II", "league": COW, "secs": 6664.0, "at": SEP}
        new = {"cat": "zone", "key": "Freythorn", "league": COW, "secs": 21.0, "at": 1797033600}
        std = {"cat": "campaign", "key": "Act I", "league": "Standard", "secs": 1401.0, "at": SEP}
        with mock.patch.object(LB, "map_entries", return_value=[]), \
                mock.patch.object(LB, "campaign_entries", return_value=[old, std]), \
                mock.patch.object(LB, "zone_entries", return_value=[new]):
            self.assertEqual(LB.mine([]), [std, new])


if __name__ == "__main__":
    unittest.main()
