"""Per-league data (Finish Line 9): this league first, every old league kept, All leagues one pick away.

Map Profit saves each map's league and drops nothing; Map Library's Your runs, the Dashboard's Map Profit tile and
Farming Strategies' run log follow the League pick; the Boss Ledger's numbers use the same helper."""
import json
import os
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import config                                    # noqa: E402
from soe2.core import leagues as LG                        # noqa: E402

DAY = 86400


def setUpModule():
    global _TMP
    _TMP = (tempfile.TemporaryDirectory(), mock.patch.object(config, "DATA_DIR", None))
    _TMP[1].new = _TMP[0].name
    _TMP[1].start()


def tearDownModule():
    _TMP[1].stop()
    _TMP[0].cleanup()


class Helper(unittest.TestCase):
    def test_choices_this_league_first(self):
        es = [{"league": "Old", "t": 1}, {"league": "Older", "t": 0}, {"league": "", "t": 5}, {"league": "Now", "t": 9}]
        self.assertEqual(LG.choices("Now", es), ["Now", "Old", "Older", LG.ALL_LEAGUES])
        self.assertEqual(LG.choices("", es), ["Now", "Old", "Older", LG.ALL_LEAGUES])

    def test_picked_and_keep(self):
        self.assertEqual(LG.picked(LG.ALL_LEAGUES, "Now"), "")
        self.assertEqual(LG.picked("", "Now"), "Now")
        es = [{"league": "Now"}, {"league": "Old"}, {}]
        self.assertEqual(LG.keep(es, "Now"), [{"league": "Now"}])
        self.assertEqual(LG.keep(es, ""), es, "All leagues keeps everything, old entries with no league too")

    def test_objects_too(self):
        s = [SimpleNamespace(league="Now", started=2), SimpleNamespace(league="Old", started=1)]
        self.assertEqual([x.league for x in LG.keep(s, "Old")], ["Old"])
        self.assertEqual(LG.choices("Now", s, time_key="started"), ["Now", "Old", LG.ALL_LEAGUES])


class MapProfit(unittest.TestCase):
    def setUp(self):
        from soe2 import mapprofit as MP
        self.MP = MP
        try:
            os.remove(config.P(MP.LOG_FILE))
        except OSError:
            pass

    def test_entry_saves_its_league(self):
        e = self.MP.entry("Crypt", 300, {}, {}, lambda n: 0, league="Fate of the Vaal")
        self.assertEqual(e["league"], "Fate of the Vaal")

    def test_nothing_is_dropped(self):
        old = {"t": time.time() - 200 * DAY, "map": "Old map", "div": 1.0, "secs": 60, "rows": []}
        self.MP.log_add(old)
        self.assertFalse(hasattr(self.MP, "log_tidy"))
        self.assertFalse(hasattr(self.MP, "KEEP_DAYS"))
        self.assertEqual([e["map"] for e in self.MP.log_read()], ["Old map"])

    def page(self, pick):
        from soe2.mapprofit_page import MapProfitPage
        p = SimpleNamespace(mp_lg=SimpleNamespace(get=lambda: pick), mp_hidden_before=lambda: 0)
        p.mp_league = lambda: MapProfitPage.mp_league(p)
        return lambda: MapProfitPage.mp_runs(p)

    def test_a_league_switch_is_a_fresh_start(self):
        now = time.time()
        for i, lg in enumerate(("Old", "Old", "", "New")):
            self.MP.log_add({"t": now - 10 + i, "map": f"m{i}", "league": lg, "div": 1.0, "secs": 60, "rows": []})
        with mock.patch.dict(config.SETTINGS, {"league": "New"}):
            self.assertEqual([r["map"] for r in self.page("New")()], ["m3"])
            self.assertEqual([r["map"] for r in self.page("Old")()], ["m1", "m0"])
            self.assertEqual(len(self.page(LG.ALL_LEAGUES)()), 4, "old maps with no league show under All leagues")
        with mock.patch.dict(config.SETTINGS, {"league": "Brand New"}):
            self.assertEqual(self.page("Brand New")(), [], "a new league starts empty")

    def test_dashboard_tile_counts_this_league(self):
        from soe2 import dashboard_page as D
        now = time.time()
        self.MP.log_add({"t": now - 60, "map": "Theirs", "league": "Old", "div": 5.0, "secs": 60, "rows": []})
        self.MP.log_add({"t": now - 30, "map": "Mine", "league": "New", "div": 1.0, "secs": 60, "rows": []})
        with mock.patch.dict(config.SETTINGS, {"league": "New"}):
            t = D.map_numbers(now)
        self.assertEqual((t["name"], t["map"]), ("Mine", 1.0))
        with mock.patch.dict(config.SETTINGS, {"league": "Empty"}):
            self.assertIsNone(D.map_numbers(now))


class RunLog(unittest.TestCase):
    def test_a_log_saves_its_league_and_figures_follow_the_pick(self):
        from soe2 import ledger as L
        d = {"setups": [{"id": "s", "name": "Breach"}], "logs": []}
        d["logs"].append(L.new_log("s", 1, 0, 60, 2, 0.0, [], profit=1.0, league="Old"))
        d["logs"].append(L.new_log("s", 1, 100, 160, 3, 0.0, [], profit=2.0, league="New"))
        d["logs"].append(L.new_log("s", 1, 200, 260, 1, 0.0, [], profit=4.0))          # from before leagues
        self.assertEqual([l["league"] for l in d["logs"]], ["Old", "New", ""])
        self.assertEqual(len(L.logs_of(d, "s", league="New")), 1)
        self.assertEqual(len(L.logs_of(d, "s", league="")), 3)
        self.assertEqual(L.logs_csv(d, league="Old").count("\n"), 2, "head and one row")
        self.assertEqual(L.loot_csv(d, league="New").count("\n"), 1, "head only: no items")

    def test_page_picks(self):
        from soe2.ledger_page import LedgerPage
        d = {"setups": [], "logs": [{"league": "Old", "start": 1}, {"league": "New", "start": 2}]}
        p = SimpleNamespace(fl_league=SimpleNamespace(get=lambda: LG.ALL_LEAGUES), fl_data=lambda: d)
        with mock.patch.dict(config.SETTINGS, {"league": "New"}):
            self.assertEqual(LedgerPage.fl_lg(p), "")
            self.assertEqual(LedgerPage.fl_league_choices(p), ["New", "Old", LG.ALL_LEAGUES])


class MapLibrary(unittest.TestCase):
    def test_your_runs_follow_the_pick(self):
        from soe2.maplib_page import MapLibraryPage
        new, old = SimpleNamespace(league="New", started=2), SimpleNamespace(league="Old", started=1)
        live = SimpleNamespace(league="New", started=3)
        for pick, want, want_live in (("New", [new], live), ("Old", [old], None), (LG.ALL_LEAGUES, [new, old], live)):
            p = SimpleNamespace(ml_league=SimpleNamespace(get=lambda v=pick: v),
                                tk_sessions=SimpleNamespace(items=[new, old]), tk_session=live)
            with mock.patch.dict(config.SETTINGS, {"league": "New"}):
                self.assertEqual(MapLibraryPage.ml_sessions(p), (want, want_live), pick)


class BossLedger(unittest.TestCase):
    def test_boss_ledger_uses_the_same_pick(self):
        from soe2 import bossledger as BL
        es = [{"cat": "boss", "key": "Arena", "secs": 100, "league": "Old", "at": 1},
              {"cat": "boss", "key": "Arena", "secs": 80, "league": "New", "at": 2}]
        with mock.patch.object(BL, "drops", return_value=[]):
            self.assertEqual(BL.stats(es, LG.picked("New", "New"))["Arena"]["runs"], 1)
            self.assertEqual(BL.stats(es, LG.picked(LG.ALL_LEAGUES, "New"))["Arena"]["runs"], 2)
        self.assertEqual(LG.choices("New", es, time_key="at"), ["New", "Old", LG.ALL_LEAGUES])


if __name__ == "__main__":
    unittest.main()
