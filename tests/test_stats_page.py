"""Stats page: the Overview refreshes in place (no list or tile rebuilt), the old page keys open Stats tabs, and
Play Time is no longer a Wealth tab."""
import os
import sys
import time
import tkinter as tk
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _run(t, name, div, secs=240):
    return {"t": t, "map": name, "div": div, "secs": secs, "league": ""}


class Overview(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()

    def tearDown(self):
        self.root.destroy()

    def _view(self, runs):
        from soe2.pages import stats_page as SP
        app = types.SimpleNamespace(shell=None, tk_sessions=types.SimpleNamespace(items=[]), tk_session=None,
                                    build_map_profit=lambda body: None, mp_list_refresh=lambda: None)
        body = tk.Frame(self.root)
        with mock.patch("soe2.pages.stats_page.StatsView._build_tab", lambda self, name: None), \
                mock.patch.dict("soe2.config.SETTINGS", {"league": ""}), \
                mock.patch("soe2.mapprofit.log_read", lambda since=0: list(runs)):
            v = SP.StatsView(app, body)
        return v

    def test_refresh_keeps_its_widgets_and_rows(self):
        now = time.time()
        runs = [_run(now - 3600, "Savannah", 2.0), _run(now, "Augury", 1.0)]
        v = self._view(runs)
        with mock.patch("soe2.mapprofit.log_read", lambda since=0: list(runs)), \
                mock.patch.dict("soe2.config.SETTINGS", {"league": ""}):
            v.refresh_overview()
            tiles, days, maps = v.tiles, v.days, v.maps
            rows_before = set(maps.get_children())
            v.refresh_overview()
        self.assertIs(v.tiles, tiles)
        self.assertIs(v.days, days)
        self.assertIs(v.maps, maps)
        self.assertEqual(set(maps.get_children()), rows_before)
        self.assertEqual(rows_before, {"Savannah", "Augury"})

    def test_empty_state_when_nothing_yet(self):
        v = self._view([])
        with mock.patch("soe2.mapprofit.log_read", lambda since=0: []), \
                mock.patch.dict("soe2.config.SETTINGS", {"league": ""}):
            v.refresh_overview()
        self.assertFalse(v.grid.winfo_manager())
        self.assertEqual(v.empty.winfo_manager(), "place")

    def test_undo_keys_follow_the_open_tab(self):
        v = self._view([])
        v.bar.pick("Map Profit", notify=False)
        self.assertEqual(v.list_key(), "mapprofit")
        v.bar.pick("Play Time", notify=False)
        self.assertEqual(v.list_key(), "stats")

    def test_league_pick_filters_the_numbers(self):
        now = time.time()
        runs = [dict(_run(now, "Savannah", 2.0), league="Dawn"), dict(_run(now, "Augury", 1.0), league="Standard")]
        v = self._view(runs)
        with mock.patch("soe2.mapprofit.log_read", lambda since=0: list(runs)), \
                mock.patch.dict("soe2.config.SETTINGS", {"league": "Dawn"}):
            v.lg.set("Dawn")
            v.refresh_overview()
            self.assertEqual(set(v.maps.get_children()), {"Savannah"})
            v.lg.set("All leagues")
            v.refresh_overview()
            self.assertEqual(set(v.maps.get_children()), {"Savannah", "Augury"})


class Wiring(unittest.TestCase):
    def test_old_page_keys_open_stats_tabs(self):
        from soe2 import shell
        self.assertEqual(shell.OLD_TABS, {"mapprofit": "Map Profit", "playtime": "Play Time"})

    def test_my_stats_sits_under_map_library_and_the_boss_ledger_is_its_own_page(self):
        from soe2 import names, sidebar
        codex = dict(sidebar.GROUPS)[sidebar.LAST]
        self.assertEqual(codex.index("stats"), codex.index("maps") + 1)
        self.assertIn("bossledger", codex)
        self.assertEqual(names.PAGES["stats"], "My Stats")
        self.assertFalse(any("mapprofit" in keys for _g, keys in sidebar.GROUPS))
        self.assertFalse(os.path.exists(os.path.join(ROOT, "soe2", "modules", "mapprofit.py")))
        self.assertTrue(os.path.exists(os.path.join(ROOT, "soe2", "modules", "bossledger.py")))

    def test_play_time_left_wealth(self):
        from soe2.wealth_page import WealthPage
        self.assertNotIn("Play Time", WealthPage.W_PAGES)


if __name__ == "__main__":
    unittest.main()
