"""Owner, 9 Dec: "The strat trackers loot box, how does it count loot, from profit tracker, inventory screen read? If
so, it needs to be every map logged out of X user defined runs up to a max of idk like 250."

The loot comes from Ctrl+Alt+C copies, a paste or typed lines, never a screen read. How many runs before the loot
box opens is the player's pick per setup: 1 to 250, 5 by default, and every map in between counts toward that log."""
import inspect
import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import ledger as L                               # noqa: E402
from soe2.ledger_page import LedgerPage                    # noqa: E402


def _host(every):
    s = L.new_setup("Test")
    s["every"] = every
    d = L.empty()
    d["setups"].append(s)
    d["pending"] = {"setup": s["id"], "v": 1, "start": 0, "runs": 0, "map_secs": 0.0, "where": None,
                    "entered": None, "asked": False}
    boxes = []
    h = SimpleNamespace(fl_data=lambda: d, fl_save=lambda: None, fl_prompt=lambda *a, **k: boxes.append(1))
    h.fl_due = LedgerPage.fl_due
    return h, d, boxes


class Every(unittest.TestCase):
    def test_range_and_default(self):
        self.assertEqual(L.EVERY, 5)
        self.assertEqual(L.EVERY_MAX, 250)
        self.assertEqual(L.every_of({}), 5)
        self.assertEqual(L.every_of({"every": 0}), 1)
        self.assertEqual(L.every_of({"every": 999}), 250)
        self.assertEqual(L.every_of({"every": "12"}), 12)
        self.assertEqual(L.every_of({"every": "x"}), 5)
        self.assertEqual(L.every_of(None), 5)
        self.assertEqual(L.every_of({"every": ""}, 40), 40, "a cleared box keeps the old number")

    def test_250_maps_all_count_and_open_the_box_once(self):
        h, d, boxes = _host(250)
        for i in range(250):
            LedgerPage.fl_area(h, "map", f"map{i}", "hideout")
            LedgerPage.fl_area(h, "hideout", "hideout", "map")
            self.assertEqual(len(boxes), 1 if i == 249 else 0, i)
        self.assertEqual(d["pending"]["runs"], 250, "every map in between is in the log")

    def test_a_saved_number_past_the_cap_opens_at_250(self):
        h, d, boxes = _host(5000)
        for i in range(250):
            LedgerPage.fl_area(h, "map", f"map{i}", "hideout")
            LedgerPage.fl_area(h, "hideout", "hideout", "map")
        self.assertEqual(len(boxes), 1)

    def test_editor_box_goes_to_250(self):
        src = inspect.getsource(LedgerPage)
        self.assertIn("to=L.EVERY_MAX", src)
        self.assertIn('s["every"] = L.every_of({"every": self.fl_ed_every.get()}, L.every_of(s))', src)

    def test_loot_comes_from_copies_not_a_screen_read(self):
        src = inspect.getsource(LedgerPage.fl_take_clip) + inspect.getsource(LedgerPage.fl_box_price)
        self.assertIn("parse_drops", src)
        for word in ("screenread", "capture", "ocr"):
            self.assertNotIn(word, src.lower())


if __name__ == "__main__":
    unittest.main()
