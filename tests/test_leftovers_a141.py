"""A141: a window saved bigger than its monitor (A79, Montgo, 15 Dec), item pictures from the game's server only, and
the speed numbers Debug mode writes."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import app as A, gameart  # noqa: E402
from soe2.core import speed  # noqa: E402

MAIN, RIGHT, LEFT = (0, 0, 2560, 1400), (2560, 357, 4480, 1397), (-1920, 357, 0, 1397)


class OneMonitor(unittest.TestCase):
    def test_across_both_monitors_comes_back_on_one(self):
        self.assertEqual(A.one_monitor((0, 0, 4480, 1400), MAIN), (0, 0, 2560, 1400))
        self.assertEqual(A.one_monitor((-1920, 357, 2560, 1397), LEFT), (-1920, 357, 0, 1397))
        self.assertEqual(A.one_monitor((2560, 357, 4480, 3000), RIGHT), RIGHT)

    def test_a_place_that_fits_stays(self):
        for rect, area in (((100, 50, 1400, 900), MAIN), ((2000, 400, 3300, 1200), MAIN), ((-8, -8, 2568, 1408), MAIN),
                           ((-1900, 400, -100, 1300), LEFT)):
            self.assertEqual(A.one_monitor(rect, area), rect)

    def test_the_saved_place_opens_on_one_monitor(self):
        class Root:
            def winfo_screenwidth(self):
                return 2560

            def winfo_screenheight(self):
                return 1440

        class Me:
            root = Root()

            def desktop_rect(self):
                return -1920, 0, 6400, 1440
        with mock.patch.dict(A.SETTINGS, {"main_window": {"w": 4400, "h": 1300, "x": 20, "y": 30}}), \
                mock.patch.object(A, "on_a_monitor", lambda x, y: True), \
                mock.patch("soe2.style.monitor_rect", lambda *a, **k: MAIN), \
                mock.patch("soe2.gamemon.game_rect", lambda *a, **k: None), \
                mock.patch("soe2.gamemon.log_place", lambda *a, **k: None):
            self.assertEqual(A.App.saved_geometry(Me()), "2560x1300+0+30")


class Pictures(unittest.TestCase):
    def test_only_the_game_s_server(self):
        self.assertEqual(gameart.url("/gen/image/x.png"), "https://web.poecdn.com/gen/image/x.png")
        self.assertEqual(gameart.url("https://web.poecdn.com/gen/image/x.png"), "https://web.poecdn.com/gen/image/x.png")
        for bad in ("https://poe.ninja/x.png", "https://web.poecdn.com.example.com/x.png", "http://web.poecdn.com/x.png",
                    "//example.com/x.png", "", None):
            self.assertIsNone(gameart.url(bad), bad)


class Speed(unittest.TestCase):
    def setUp(self):
        self.said = []
        for p in (mock.patch.object(speed.buglog, "debug", lambda where, detail="": self.said.append((where, detail))),
                  mock.patch.object(speed.buglog, "debug_on", lambda: True)):
            p.start()
            self.addCleanup(p.stop)

    def test_start(self):
        speed.start(0)
        for what in ("imports", "built", "shown", "shown"):
            speed.mark(what)
        self.assertEqual(len(self.said), 1)
        self.assertRegex(self.said[0][1], r"^imports \d+ ms, built \d+ ms, shown \d+ ms$")

    def test_resize(self):
        times = [.01, .02, .03]
        speed.resized(times, "sync30")
        self.assertEqual(self.said, [("speed: resize", "3 steps, middle 20 ms, slowest 5% 30 ms, longest 30 ms, mode sync30")])
        self.assertEqual(times, [])
        speed.resized([.01], "sync30")
        self.assertEqual(len(self.said), 1)

    def test_nothing_without_debug_mode(self):
        with mock.patch.object(speed.buglog, "debug_on", lambda: False):
            speed.card_drawn(None, 0)


if __name__ == "__main__":
    unittest.main()
