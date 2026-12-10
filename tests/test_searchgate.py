"""One Search press, one search: the shared rule every Search button and key follows (soe2/online/searchgate.py).

    python3.12 -m unittest tests.test_searchgate"""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2.online import searchgate as G          # noqa: E402
from soe2 import engine as E                     # noqa: E402

IDLE = {"blocked": 0, "wait": 0}


class Look(unittest.TestCase):
    def test_long_wait_shows_minutes_and_seconds(self):
        """d66 A: past a minute the wait reads like 9:52."""
        self.assertEqual(G.wait_line(592), "Please wait 9:52: the trade site allows only so many searches a minute.")
        self.assertEqual(G.wait_line(61), "Please wait 1:01: the trade site allows only so many searches a minute.")
        self.assertEqual(G.wait_line(60), "Please wait 60 s: the trade site allows only so many searches a minute.")
        self.assertEqual(G.wait_line(0), "")

    def test_ready(self):
        self.assertEqual(G.look(False, IDLE, "Search again"), ("Search again", True, ""))

    def test_running_is_gray_and_says_searching(self):
        self.assertEqual(G.look(True, IDLE, "Search again"), (G.SEARCHING, False, ""))

    def test_held_back_by_pacing_counts_down(self):
        text, on, line = G.look(True, {"blocked": 0, "wait": 3.2}, "Search again")
        self.assertEqual((text, on), (G.SEARCHING, False))
        self.assertEqual(line, "Please wait 4 s: the trade site allows only so many searches a minute.")

    def test_pacing_for_another_search_leaves_an_idle_button_alone(self):
        self.assertEqual(G.look(False, {"blocked": 0, "wait": 3}, "Search"), ("Search", True, ""))

    def test_blocked_is_gray_with_the_countdown(self):
        text, on, line = G.look(False, {"blocked": 59.1, "wait": 0}, "Search again")
        self.assertEqual((text, on), ("Search again", False))
        self.assertTrue(line.startswith("Please wait 60 s:"), line)

    def test_keep_word_for_a_second_button(self):
        self.assertEqual(G.look(True, IDLE, "Broaden Search", busy_word=False), ("Broaden Search", False, ""))

    def test_countdown_ticks_down(self):
        lines = [G.look(True, {"blocked": 0, "wait": w}, "S")[2] for w in (3.0, 2.4, 1.1, 0.2, 0)]
        self.assertEqual([ln.split(":")[0] for ln in lines],
                         ["Please wait 3 s", "Please wait 3 s", "Please wait 2 s", "Please wait 1 s", ""])


class Engine(unittest.TestCase):
    def test_a_waiting_job_is_busy(self):
        eng = E.Engine({}, mock.Mock())
        self.assertFalse(eng.busy(5))
        eng.add(0, "price", 5)
        self.assertTrue(eng.busy(5))
        self.assertFalse(eng.busy(6))

    def test_a_running_job_is_busy_until_it_ends(self):
        eng = E.Engine({}, mock.Mock())
        seen = []
        eng.do_price = lambda rid: seen.append(eng.busy(rid))
        eng.add(0, "price", 5)
        job = eng.take(timeout=0.1)
        eng.run_one(job)
        self.assertEqual(seen, [True], "busy while it runs")
        self.assertFalse(eng.busy(5), "free after")

    def test_drain_frees_it(self):
        eng = E.Engine({}, mock.Mock())
        eng.add(0, "resolve", 5)
        eng.drain()
        self.assertFalse(eng.busy(5))


if __name__ == "__main__":
    unittest.main()
