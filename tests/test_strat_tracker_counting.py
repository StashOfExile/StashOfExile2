"""Strat Tracker, "Counting runs by itself": Client.txt counts the runs and opens the loot box after N of them.

GGG rule: a run count only shows the box. It never reads the screen, never reads the clipboard and never sends a key.
Profit math: the loot of one log is split over that log's runs; cost is cost per run times runs. Profit is never
multiplied by the run count."""
import inspect
import os
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import ledger as L                               # noqa: E402
from soe2.ledger_page import LedgerPage                    # noqa: E402


def _host(every=5):
    s = L.new_setup("Test")
    s["every"] = every
    d = L.empty()
    d["setups"].append(s)
    d["current"] = s["id"]
    d["pending"] = {"setup": s["id"], "v": 1, "start": 0, "runs": 0, "map_secs": 0.0, "where": None,
                    "entered": None, "asked": False}
    boxes = []
    h = SimpleNamespace(fl_data=lambda: d, fl_save=lambda: None, fl_prompt=lambda *a, **k: boxes.append(1))
    h.fl_due = LedgerPage.fl_due
    return h, d, boxes


def _no_reads():
    """Every read and every key send fails the test if a run count reaches it."""
    boom = mock.Mock(side_effect=AssertionError("a run count reached a read or a key send"))
    return [mock.patch("soe2.clipread.take", boom), mock.patch("soe2.clipread.take_now", boom),
            mock.patch("soe2.screenread.capture", boom), mock.patch("soe2.overlay.send_copy", boom),
            mock.patch("soe2.overlay.paste_text", boom), mock.patch("soe2.overlay.type_chat", boom)]


class Counting(unittest.TestCase):
    def test_five_maps_open_the_box_once_and_read_nothing(self):
        h, d, boxes = _host()
        ps = _no_reads()
        for p in ps:
            p.start()
        try:
            for i in range(5):
                LedgerPage.fl_area(h, "map", f"map{i}", "hideout")
                LedgerPage.fl_area(h, "hideout", "hideout", "map")
                self.assertEqual(len(boxes), 1 if i == 4 else 0)
        finally:
            for p in ps:
                p.stop()
        self.assertEqual(d["pending"]["runs"], 5)

    def test_back_through_the_portal_is_the_same_run(self):
        h, d, _boxes = _host()
        LedgerPage.fl_area(h, "map", "mapA", "hideout")
        LedgerPage.fl_area(h, "hideout", "hideout", "map")
        LedgerPage.fl_area(h, "map", "mapA", "hideout")
        self.assertEqual(d["pending"]["runs"], 1)

    def test_the_box_code_reads_nothing_and_sends_nothing(self):
        bad = ("clipboard_get", "clipread", "screenread", "send_copy", "paste_text", "type_chat", "_send_keys")
        for fn in (LedgerPage.fl_area, LedgerPage.fl_due, LedgerPage.fl_prompt, LedgerPage.ev_ledger_key):
            src = inspect.getsource(fn)
            for b in bad:
                self.assertNotIn(b, src, f"{fn.__name__} uses {b}")


class ProfitMath(unittest.TestCase):
    def test_profit_per_run_splits_the_log_never_multiplies_it(self):
        # 5 runs, 10 div of loot copied for those 5 runs, 0.2 div cost a run
        log = L.new_log("s", 1, 0, 3600, 5, 0.2 * 5, [{"name": "Divine Orb", "qty": 10, "each": 1.0, "total": 10.0}])
        self.assertAlmostEqual(log["loot"], 10.0)
        self.assertAlmostEqual(log["cost"], 1.0)
        self.assertAlmostEqual(log["profit"], 9.0)
        f = L.figures([log])
        self.assertAlmostEqual(f["profit_run"], 1.8)
        self.assertAlmostEqual(f["loot_run"], 2.0)
        self.assertAlmostEqual(f["per_hour"], 9.0)

    def test_two_logs_weigh_by_their_runs(self):
        a = L.new_log("s", 1, 0, 1800, 5, 1.0, [], loot=6.0)
        b = L.new_log("s", 1, 1800, 3600, 1, 0.2, [], loot=0.2)
        f = L.figures([a, b])
        self.assertAlmostEqual(f["profit_run"], 5.0 / 6)


if __name__ == "__main__":
    unittest.main()
