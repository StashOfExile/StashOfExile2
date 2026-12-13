"""Stats page logic: the Overview's numbers, play time by day and best maps, from sessions and the Map Profit log."""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2.core import stats as ST  # noqa: E402

DAY1 = time.mktime((2026, 12, 12, 10, 0, 0, 0, 0, -1))
DAY2 = time.mktime((2026, 12, 13, 10, 0, 0, 0, 0, -1))


class S:
    """A session the way the tracker keeps one."""
    def __init__(self, started, secs, league="Dawn", maps=()):
        self.started, self._secs, self.league = started, secs, league
        self.maps = [{"time": t} for t in maps]
        self.hideout_time = self.other_time = self.deaths = 0

    def elapsed(self, now=None):
        return self._secs

    def afk_secs(self, now=None):
        return 0


def run(t, name, div, secs, league="Dawn"):
    return {"t": t, "map": name, "div": div, "secs": secs, "league": league}


SESSIONS = [S(DAY1, 3600, maps=(240, 240)), S(DAY2, 7200, maps=(300,)), S(DAY2, 1800, league="Standard")]
RUNS = [run(DAY1, "Savannah", 2.0, 240), run(DAY1 + 600, "Augury", 1.0, 240),
        run(DAY2, "Savannah", 4.0, 300), run(DAY2, "Grotto", 9.0, 300, league="Standard")]


class Overview(unittest.TestCase):
    def test_one_league(self):
        o = ST.overview(SESSIONS, RUNS, "Dawn")
        self.assertEqual(o["played"], 3600 + 7200)
        self.assertEqual(o["maps"], 3)
        self.assertAlmostEqual(o["profit"], 7.0)
        self.assertEqual(o["avg_secs"], (240 + 240 + 300) / 3)
        self.assertAlmostEqual(o["per_hour"], 7.0 / ((240 + 240 + 300) / 3600))

    def test_all_leagues(self):
        o = ST.overview(SESSIONS, RUNS, "")
        self.assertEqual(o["played"], 3600 + 7200 + 1800)
        self.assertEqual(o["maps"], 4)

    def test_nothing_yet(self):
        o = ST.overview([], [], "Dawn")
        self.assertEqual((o["played"], o["maps"], o["profit"]), (0, 0, 0))
        self.assertIsNone(o["per_hour"])
        self.assertIsNone(o["avg_secs"])

    def test_per_hour_needs_a_minute_of_maps(self):
        self.assertIsNone(ST.overview([], [run(DAY1, "A", 5.0, 20)], "Dawn")["per_hour"])


class Tables(unittest.TestCase):
    def test_by_day_newest_first(self):
        rows = ST.by_day(SESSIONS, RUNS, "Dawn")
        self.assertEqual([r["day"] for r in rows], ["2026-12-13", "2026-12-12"])
        self.assertEqual(rows[0]["played"], 7200)
        self.assertEqual(rows[0]["maps"], 1)
        self.assertAlmostEqual(rows[1]["profit"], 3.0)

    def test_a_day_with_maps_but_no_session_still_shows(self):
        rows = ST.by_day([], RUNS, "Dawn")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["played"], 0)

    def test_best_maps_by_average(self):
        best = ST.best_maps(RUNS, "Dawn")
        self.assertEqual(best[0]["map"], "Savannah")
        self.assertEqual(best[0]["runs"], 2)
        self.assertAlmostEqual(best[0]["avg"], 3.0)
        self.assertEqual([b["map"] for b in best], ["Savannah", "Augury"])

    def test_blank_map_names_are_left_out(self):
        self.assertEqual(ST.best_maps([run(DAY1, "", 3.0, 200)], ""), [])

    def test_day_words(self):
        self.assertEqual(ST.day_words("2026-12-12"), "Sat 12 Dec")
        self.assertEqual(ST.day_words("not a day"), "not a day")

    def test_duration_words(self):
        self.assertEqual(ST.duration(31 * 3600 + 12 * 60), "31 h 12 m")
        self.assertEqual(ST.duration(250), "4 m 10 s")
        self.assertEqual(ST.duration(0), "0 m")


if __name__ == "__main__":
    unittest.main()
