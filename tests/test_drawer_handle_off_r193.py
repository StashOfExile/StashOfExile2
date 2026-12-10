"""r193 owner, 10 Dec: "Handle stays in middle of screen ... Maybe handle needs removed for now". 3.4.6 has no
handle: no handle window is built and no handle work runs on the watcher's tick; the Drawer key still shows and puts
away the Drawer. A saved setting from a newer test build does not turn it back on.

    python3.12 -m unittest tests.test_drawer_handle_off_r193"""
import inspect
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import drawer as D  # noqa: E402
from tests.test_drawer_tab_341 import App as TabApp, GAME, PAGE, St  # noqa: E402


class App(TabApp):
    drawer_handle_on = PAGE.drawer_handle_on              # the page's own answer, not the tab tests' always-on one


class NoHandle(unittest.TestCase):
    def test_off(self):
        self.assertFalse(D.HANDLE)
        app = App(St())
        app.drawer_cfg = lambda: {"shape": "drawer", "handle": True}     # a newer test build's saved on
        self.assertFalse(app.drawer_handle_on())

    def test_no_place_away_or_shown(self):
        for st in (St(), St(visible=D.SHOWN)):
            app = App(st)
            app.drawer_cfg = lambda: {"shape": "drawer", "side": "right"}
            with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: GAME), \
                    mock.patch.object(D, "GAME_CLOSED", [False]), \
                    mock.patch("soe2.gamemon.monitor", lambda *a, **k: (0, 0, 2560, 1440)):
                self.assertIsNone(app.drawer_tab_where())

    def test_never_builds_the_handle_window(self):
        app = App(St())
        app._drawer_inner_tab_hide = lambda: None
        app._drawer_tab_build = mock.Mock(side_effect=AssertionError("built a handle"))
        app.drawer_tab_where = mock.Mock(side_effect=AssertionError("looked for the game window"))
        app.drawer_tab_place()
        self.assertIsNone(getattr(app, "drawer_tab", None))

    def test_a_shown_handle_hides(self):
        app = App(St())
        hidden = []
        app.drawer_tab = mock.Mock(hide=lambda: hidden.append(1))
        app.drawer_tab_place()
        self.assertEqual(hidden, [1])

    def test_the_drawer_key_does_not_ask_for_the_handle(self):
        self.assertNotIn("drawer_handle_on", inspect.getsource(PAGE.ev_drawer))
        self.assertNotIn("drawer_handle_on", inspect.getsource(PAGE.drawer_hotkey))


if __name__ == "__main__":
    unittest.main()
