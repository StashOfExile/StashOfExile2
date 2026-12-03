"""3.4.1 owner (monitors): one answer for the game's monitor - the app window, What's new, overlays and the Drawer.
Every game / monitor read runs in the app window's DPI awareness, from any thread.

    python3.12 -m unittest tests.test_gamemon_341"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import gamemon as G, ovplace  # noqa: E402

LEFT, MID, RIGHT = (0, 0, 2560, 1440), (2560, 0, 4480, 1080), (4480, 0, 6400, 1080)   # three monitors


def mon_at(_root, x, _y, full=False):
    return next(m for m in (LEFT, MID, RIGHT) if m[0] <= x < m[2])


class Monitor(unittest.TestCase):
    def setUp(self):
        G._CACHE.update(at=0.0, key=None, val=None)

    def test_the_game_monitor(self):
        with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: (2560, 0, 1920, 1080)), \
                mock.patch("soe2.style.monitor_rect", mon_at):
            self.assertEqual(G.monitor(None), MID)
            self.assertEqual(G.center(None, 1280, 800), (2560 + 320, 140))
            self.assertEqual(G.center(None, 3000, 2000), (2560, 0), "shrunk to fit it")
            self.assertEqual(G.contain(None, 4400, 900, 400, 300), (4080, 780))

    def test_every_read_in_the_app_window_pixels(self):
        src = open(G.__file__.replace("gamemon.py", "alerts_page.py"), encoding="utf-8").read()
        body = src[src.index("def game_rect("):src.index("def breach_level")]
        self.assertIn("UI_HWND[0]", body, "the game's rect: in the app window's awareness")
        st = open(G.__file__.replace("gamemon.py", "style.py"), encoding="utf-8").read()
        body = st[st.index("def monitor_rect("):st.index("def _monitor_rect_win")]
        self.assertIn("with ui_dpi()", body, "a monitor: in the app window's awareness")

    def test_callers_use_it(self):
        here = os.path.dirname(G.__file__)
        for f, what in (("app.py", "gamemon.center(self.root"), ("app.py", "gamemon.center(root"),
                        ("drawer_page.py", "gamemon.monitor(self.root, full=True, game=g)"),
                        ("overlaywin.py", "to_game_monitor(self)")):
            self.assertIn(what, open(os.path.join(here, f), encoding="utf-8").read(), f)


class Win:
    def __init__(self, x, y, w=400, h=300):
        self.x, self.y, self.w, self.h, self.geo = x, y, w, h, None

    def winfo_exists(self):
        return True

    def _geo(self):
        return self.x, self.y, self.w, self.h

    def geometry(self, g):
        self.geo = g

    def after_idle(self, _f):
        pass


class Overlays(unittest.TestCase):
    def setUp(self):
        G._CACHE.update(at=0.0, key=None, val=None)

    def follow(self, win, game):
        with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: game), \
                mock.patch("soe2.style.monitor_rect", mon_at), \
                mock.patch.object(ovplace, "monitor", lambda w, x, y: mon_at(None, x, y)):
            return ovplace.to_game_monitor(win)

    def test_moves_to_the_same_spot_on_the_game_monitor(self):
        w = Win(2160, 1140)                               # bottom right corner of the left monitor
        self.assertTrue(self.follow(w, (4480, 0, 1920, 1080)))
        self.assertEqual(w.geo, f"+{6400 - 400}+{1080 - 300}")

    def test_stays_on_the_game_monitor(self):
        w = Win(3000, 100)
        self.assertFalse(self.follow(w, (2560, 0, 1920, 1080)))
        self.assertIsNone(w.geo)

    def test_no_game_no_move(self):
        w = Win(100, 100)
        self.assertFalse(self.follow(w, None))


if __name__ == "__main__":
    unittest.main()
