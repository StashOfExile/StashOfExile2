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


class LogOffset(unittest.TestCase):
    def test_finds_the_league_start_in_a_big_log(self):
        import tempfile
        import time as T
        with tempfile.NamedTemporaryFile("wb", suffix=".txt", delete=False) as f:
            for i in range(20000):                              # about 1.2 MB, one line a minute
                t = 1796900000 + 60 * i
                f.write(T.strftime("%Y/%m/%d %H:%M:%S", T.gmtime(t)).encode() + b" 1 abc [INFO Client 1] line\n")
            path = f.name
        try:
            start = 1796900000 + 60 * 15000
            off = LG.log_offset(path, start, lambda t: T.strftime("%Y/%m/%d %H:%M:%S", T.gmtime(t)))
            with open(path, "rb") as f:
                f.seek(off)
                f.readline()
                first = f.readline()[:19].decode()
                size = os.path.getsize(path)
            self.assertLessEqual(first, T.strftime("%Y/%m/%d %H:%M:%S", T.gmtime(start)))
            self.assertGreater(off, size // 2, "reads only the league's part")
        finally:
            os.unlink(path)


class RecountOnOpen(unittest.TestCase):
    def test_at_most_every_ten_minutes(self):
        from soe2.leaderboard_page import LeaderboardPage
        calls = []

        class P(LeaderboardPage):
            def __init__(self):
                pass

            def tracker_cfg(self):
                return {"log_path": "x"}

            def lb_rebuild(self):
                calls.append(1)
                return True
        p = P()
        with mock.patch("soe2.gamelog.find_log", return_value="Client.txt"):
            p.lb_recount_on_open()
            p.lb_recount_on_open()
        self.assertEqual(calls, [1])

    def test_no_log_no_message(self):
        from soe2.leaderboard_page import LeaderboardPage

        class P(LeaderboardPage):
            def __init__(self):
                pass

            def tracker_cfg(self):
                return {}

            def lb_rebuild(self):
                raise AssertionError("no recount without a log")
        with mock.patch("soe2.gamelog.find_log", return_value=None):
            self.assertIsNone(P().lb_recount_on_open())


if __name__ == "__main__":
    unittest.main()
