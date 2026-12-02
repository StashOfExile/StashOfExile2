"""3.4.1 owner: a small tab on the Drawer's screen edge, with the app icon and an arrow; a click is the Drawer key.

Away: on the game's edge, on the Drawer's side, arrow pointing in. Shown: on the Drawer's inner edge, arrow pointing
out. Full window or no game: no tab.

    python3.12 -m unittest tests.test_drawer_tab_341"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import drawer as D, drawer_page as DP  # noqa: E402

PAGE = next(c for c in vars(DP).values() if isinstance(c, type) and hasattr(c, "drawer_tab_where"))
GAME = (0, 0, 2560, 1440)


class St:
    def __init__(self, drawer=True, side="right", visible=D.AWAY):
        self.side, self.visible, self._d = side, visible, drawer

    def as_drawer(self):
        return self._d


class Root:
    def winfo_x(self):
        return 1800

    def winfo_width(self):
        return 760


class App(PAGE):
    def __init__(self, st):
        self.drawer_st, self.root = st, Root()

    def drawer_is_away(self):
        return self.drawer_st.visible != D.SHOWN


class Where(unittest.TestCase):
    def at(self, st, game=GAME):
        with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: game), mock.patch.object(D, "GAME_CLOSED", [False]):
            return App(st).drawer_tab_where()

    def test_away_on_the_right_edge(self):
        x, _y, arrow = self.at(St())
        self.assertEqual(x, 2560 - PAGE.TAB_W)
        self.assertEqual(arrow, "‹")

    def test_away_on_the_left_edge(self):
        x, _y, arrow = self.at(St(side="left"))
        self.assertEqual((x, arrow), (0, "›"))

    def test_shown_sits_on_the_inner_edge(self):
        x, _y, arrow = self.at(St(visible=D.SHOWN))
        self.assertEqual((x, arrow), (1800 - PAGE.TAB_W, "›"))

    def test_full_window_or_no_game_has_no_tab(self):
        self.assertIsNone(self.at(St(drawer=False)))
        self.assertIsNone(self.at(St(), game=None))


if __name__ == "__main__":
    unittest.main()
