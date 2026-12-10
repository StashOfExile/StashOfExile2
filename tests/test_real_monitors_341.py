"""3.4.1 owner: the app window, What's new, the overlays and the Drawer checked against the owner's real monitors,
as monitors.txt read them on 3 Dec 2026: a 2560 x 1440 main monitor, and a 1920 x 1080 monitor on each side, both
357 px lower; all at 100% scaling.

    python3.12 -m unittest tests.test_real_monitors_341"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import app as A, drawer as D, drawer_page as DP, gamemon as G, ovplace  # noqa: E402

MAIN = {"rect": (0, 0, 2560, 1440), "work": (0, 0, 2560, 1400)}
RIGHT = {"rect": (2560, 357, 4480, 1437), "work": (2560, 357, 4480, 1397)}
LEFT = {"rect": (-1920, 357, 0, 1437), "work": (-1920, 357, 0, 1397)}
MONS = (MAIN, RIGHT, LEFT)
GAME_ON = {"main": (0, 0, 2560, 1440), "right": (2560, 357, 1920, 1080), "left": (-1920, 357, 1920, 1080)}


def mon_at(_root, x, y, full=False):
    """Windows' MonitorFromPoint, nearest monitor."""
    def dist(m):
        l, t, r, b = m["rect"]
        dx = max(l - x, 0, x - (r - 1))
        dy = max(t - y, 0, y - (b - 1))
        return dx * dx + dy * dy
    m = min(MONS, key=dist)
    return m["rect"] if full else m["work"]


def inside(rect, box):
    x, y, w, h = rect
    return box[0] <= x and box[1] <= y and x + w <= box[2] and y + h <= box[3]


class Layout(unittest.TestCase):
    def run_on(self, where, fn):
        with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: GAME_ON[where]), \
                mock.patch("soe2.style.monitor_rect", mon_at):
            return fn()

    def test_app_window_and_whats_new_on_the_game_monitor(self):
        for where, m in (("main", MAIN), ("right", RIGHT), ("left", LEFT)):
            x, y = self.run_on(where, lambda: G.center(None, 1280, 800))
            self.assertTrue(inside((x, y, 1280, 800), m["work"]), where)
            ww, hh, wx, wy = self.run_on(where, lambda: A.whatsnew_rect(_Unmapped()))
            self.assertTrue(inside((wx, wy, ww, hh), m["work"]), f"What's new, {where}")

    def test_overlays_follow_the_game(self):
        class Win:
            def __init__(self, x, y):
                self.x, self.y, self.geo = x, y, None

            def winfo_exists(self):
                return True

            def _geo(self):
                return self.x, self.y, 300, 200

            def geometry(self, g):
                self.geo = g

            def after_idle(self, _f):
                pass
        for start, where, m in (((3000, 900), "main", MAIN), ((100, 1200), "left", LEFT),
                                ((-1800, 1300), "right", RIGHT)):
            w = Win(*start)
            with mock.patch.object(ovplace, "monitor", lambda _w, x, y: mon_at(None, x, y, True)):
                moved = self.run_on(where, lambda: ovplace.to_game_monitor(w))
            self.assertTrue(moved, where)
            nx, ny = (int(v) for v in w.geo.lstrip("+").split("+"))
            self.assertTrue(inside((nx, ny, 300, 200), m["rect"]), (where, w.geo))

    def test_drawer_never_leaves_the_game_monitor(self):
        for where, m in (("main", MAIN), ("right", RIGHT), ("left", LEFT)):
            for side in ("right", "left"):
                g = GAME_ON[where]
                r = D.drawer_rect(g, None, side, 0.42, cap=True)
                r = D.on_monitor(r, m["rect"], side)
                self.assertTrue(inside(r, m["rect"]), (where, side, r))

    def test_tab_on_the_game_monitor_when_closed(self):
        page = next(c for c in vars(DP).values() if isinstance(c, type) and hasattr(c, "drawer_tab_where"))

        class St:
            side, visible, eff = "right", D.AWAY, "drawer"

            def as_drawer(self):
                return True

        class App(page):
            def __init__(self, side):
                self.drawer_st, self.root = St(), None
                self.drawer_st.side = side

            def drawer_handle_on(self):            # r193: off by default; this places a switched-on handle
                return True

            def drawer_is_away(self):
                return True
        for where, m in (("main", MAIN), ("right", RIGHT), ("left", LEFT)):
            for side in ("right", "left"):
                with mock.patch.object(D, "GAME_CLOSED", [False]):
                    x, y, _a = self.run_on(where, lambda: App(side).drawer_tab_where())
                self.assertTrue(inside((x, y, page.TAB_W, page.TAB_H), m["rect"]), (where, side, x, y))


class _Unmapped:
    def update_idletasks(self):
        pass

    def winfo_ismapped(self):
        return False

    def winfo_width(self):
        return 1

    winfo_height = winfo_width


if __name__ == "__main__":
    unittest.main()


class FollowTheGame(unittest.TestCase):
    """3.4.1 owner: the game moved to another monitor - the overlays and the Full window follow, and it is logged."""
    def test_overlays_follow_when_the_game_moves(self):
        moved, logged = [], []

        class W:
            _title = "Notes"

            def winfo_exists(self):
                return True

            def winfo_ismapped(self):
                return True

            def geometry(self, *a):
                return "300x200+100+100"

        class App:
            root = None

            def drawer_eff(self):
                return "drawer"
        w = W()
        G._LAST["mon"] = None
        with mock.patch("soe2.style.monitor_rect", mon_at), mock.patch.object(G, "log_place", lambda *a, **k: logged.append(a[0])), \
                mock.patch.object(ovplace, "_WINS", {w}), \
                mock.patch.object(ovplace, "to_game_monitor", lambda x: moved.append(x) or True):
            with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: GAME_ON["main"]):
                self.assertFalse(G.watch_game(App()), "the first look only notes the monitor")
            with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: GAME_ON["right"]):
                self.assertTrue(G.watch_game(App()))
        self.assertEqual(moved, [w])
        self.assertIn("the game moved monitor", logged)
