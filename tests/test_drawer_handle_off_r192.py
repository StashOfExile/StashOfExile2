"""Owner, 9 Dec: "Drawer handle should have an option for users to disable it if they don't want it, find where it
belongs in settings and place a toggle."

Settings › General › Window: Show the Drawer handle. r193 owner, 10 Dec: "Maybe handle needs removed for now", so it
is off by default, a saved on from before goes off once, and the switch stays. Off: no handle window, no handle work
on the watcher's tick; the Drawer key still shows and puts away the Drawer."""
import inspect
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import drawer as D, drawer_page as DP, migrations as M  # noqa: E402
from tests.test_drawer_tab_341 import App as TabApp, GAME, PAGE, St  # noqa: E402


class App(TabApp):
    drawer_handle_on = PAGE.drawer_handle_on              # the page's own switch, not the tab tests' always-on one


class Handle(unittest.TestCase):
    def at(self, st, handle):
        app = App(st)
        cfg = {"shape": "drawer", "side": "right", "handle": handle}
        app.drawer_cfg = lambda: cfg
        with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: GAME), \
                mock.patch.object(D, "GAME_CLOSED", [False]), \
                mock.patch("soe2.gamemon.monitor", lambda *a, **k: (0, 0, 2560, 1440)):
            return app.drawer_tab_where()

    def test_off_by_default(self):
        self.assertFalse(D.cfg({})["handle"])
        self.assertFalse(D.cfg({"drawer": {"handle": False}})["handle"], "a saved off stays off")
        self.assertTrue(D.cfg({"drawer": {"handle": True}})["handle"], "a player's on stays on")

    def test_page_default_is_off(self):
        app = App(St())
        app.drawer_cfg = lambda: {"shape": "drawer"}
        self.assertFalse(app.drawer_handle_on())

    def test_a_saved_on_goes_off_once(self):
        S = {"drawer": {"shape": "drawer", "handle": True}, "theme": "x"}
        M._drawer_handle_off_r193(S)
        self.assertEqual(S, {"drawer": {"shape": "drawer", "handle": False}, "theme": "x"})
        self.assertIn("drawer_handle_off_r193", [s[0] for s in M.STEPS])
        S = {"drawer": {"handle": True}}
        M.run(S, "settings")
        self.assertFalse(S["drawer"]["handle"])
        S["drawer"]["handle"] = True                          # the player turns it back on
        M.run(S, "settings")
        self.assertTrue(S["drawer"]["handle"], "the step runs once")

    def test_migration_leaves_odd_settings_alone(self):
        for S in ({}, {"drawer": "bad"}, {"drawer": {"shape": "full"}}):
            before = repr(S)
            M._drawer_handle_off_r193(S)
            self.assertEqual(repr(S), before)

    def test_off_never_builds_the_handle_window(self):
        app = App(St())
        app.drawer_cfg = lambda: {"shape": "drawer", "handle": False}
        app._drawer_inner_tab_hide = lambda: None
        app._drawer_tab_build = mock.Mock(side_effect=AssertionError("built a handle"))
        app.drawer_tab_where = mock.Mock(side_effect=AssertionError("looked for the game window"))
        app.drawer_tab_place()
        self.assertIsNone(getattr(app, "drawer_tab", None))

    def test_off_means_no_handle_away_or_shown(self):
        self.assertIsNone(self.at(St(), False))
        self.assertIsNone(self.at(St(visible=D.SHOWN), False))
        self.assertIsNotNone(self.at(St(), True))

    def test_off_hides_a_handle_already_on_screen(self):
        app = App(St())
        app.drawer_cfg = lambda: {"handle": False}
        hidden = []
        app.drawer_tab = mock.Mock(hide=lambda: hidden.append(1))
        app._drawer_inner_tab_hide = lambda: None
        with mock.patch.object(D, "GAME_CLOSED", [False]):
            app.drawer_tab_place()
        self.assertEqual(hidden, [1])

    def test_the_drawer_key_does_not_ask_for_the_handle(self):
        page = next(c for c in vars(DP).values() if isinstance(c, type) and hasattr(c, "drawer_tab_where"))
        for name in ("ev_drawer",):
            fn = getattr(page, name, None)
            if fn is not None:
                self.assertNotIn("drawer_handle_on", inspect.getsource(fn))

    def test_the_switch_sits_with_the_drawer_settings(self):
        src = inspect.getsource(DP)
        self.assertIn('ttk.Checkbutton(r4, text="Show the Drawer handle"', src)
        self.assertIn('Tooltip(hb, "The small tab on the screen edge that opens the Drawer.")', src)


if __name__ == "__main__":
    unittest.main()
