"""r123 owner, from window_place_log.txt in r122: the app window opened at Windows' own spot and What's new at 0,0.
The Full window is placed again as the start-up screen closes; first_center never runs with the Drawer's size.

    python3.12 -m unittest tests.test_start_place_r123"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import app as A  # noqa: E402


class Root:
    def __init__(self, w=1280, h=800, state="normal"):
        self.w, self.h, self._state, self.geos = w, h, state, []

    def update_idletasks(self):
        pass

    def winfo_width(self):
        return self.w

    def winfo_height(self):
        return self.h

    def state(self):
        return self._state

    def geometry(self, g=None):
        self.geos.append(g)


def me(root, geo, eff="full", first=False):
    m = type("Me", (), {})()
    m.root, m._start_geo, m._first_placed = root, geo, first
    m.drawer_eff = lambda: eff
    m._outer_size = lambda: (root.w + 16, root.h + 39)
    m._move_outer = lambda x, y: setattr(m, "moved", (x, y))
    return m


class StartPlace(unittest.TestCase):
    def run_place(self, m):
        with mock.patch("soe2.gamemon.log_place") as log, \
                mock.patch("soe2.gamemon.center", lambda win, w, h, full=False: ((2560 - w) // 2, (1400 - h) // 2)):
            A.App.start_place(m)
        return log

    def test_last_place_put_back_as_it_shows(self):
        r = Root()
        m = me(r, "1280x800+2752+396")
        log = self.run_place(m)
        self.assertEqual(r.geos[-1], "+2752+396")
        self.assertEqual(m.moved, (2752, 396))
        self.assertIn("last place, shown", log.call_args[0][0])

    def test_first_start_centered_with_its_frame(self):
        r = Root()
        m = me(r, "1280x800+640+300", first=True)
        self.run_place(m)
        self.assertEqual(m.moved, ((2560 - 1296) // 2, (1400 - 839) // 2))
        self.assertTrue(m._first_centered)

    def test_not_in_the_drawer_shape_or_maximized(self):
        for m in (me(Root(), "1280x800+1+1", eff="drawer"), me(Root(state="zoomed"), "1280x800+1+1")):
            self.run_place(m)
            self.assertFalse(hasattr(m, "moved"))

    def test_first_center_skips_the_drawer(self):
        m = me(Root(1205, 1401), "x", eff="drawer", first=True)
        with mock.patch("soe2.gamemon.log_place") as log:
            A.App.first_center(m)
        log.assert_not_called()

    def test_show_ready_places_first(self):
        calls = []
        r = type("R", (), {"_on_ready": lambda self=None: calls.append("place"),
                           "attributes": lambda self, *a: calls.append("shown")})()
        A.HIDDEN[0] = True
        A._show_ready(r)
        self.assertEqual(calls, ["place", "shown"])


if __name__ == "__main__":
    unittest.main()
