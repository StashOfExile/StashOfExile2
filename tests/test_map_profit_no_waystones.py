"""A101, Worm 20 Dec: Map Profit never reads or counts waystones as loot. A tablet was shown as a Tier 10 waystone,
and a Tier 10 row came with no waystone in the inventory. Top Up and every other waystone reading stay as they are."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from soe2 import mapprofit as MP  # noqa: E402
from soe2 import topup as TU  # noqa: E402
from soe2.mapprofit_page import MapProfitPage  # noqa: E402
import test_map_profit_noread as NR  # noqa: E402

setUpModule, tearDownModule = NR.setUpModule, NR.tearDownModule
App = NR.App


def run_map(a, reads):
    seq = [dict(r) for r in reads]
    with mock.patch.object(MP, "identify", lambda *x, **k: (seq.pop(0), 0)), \
            mock.patch.object(MP, "log_add", lambda e: None), \
            mock.patch.object(TU, "learned", lambda: {}), \
            mock.patch.object(TU, "cfg", lambda: {"items": []}), \
            mock.patch.object(MapProfitPage, "mp_review", lambda *x: None):
        a.mp_seen({"cells": [1]})
        a.mp_area("map", "hideout", ("MapSunTemple", 1), False)
        a.mp_area("hideout", "map", None, True)
        a.mp_seen({"cells": [1]})
        return a.mp_done()


class NoWaystones(unittest.TestCase):
    def test_a_read_waystone_is_not_loot(self):
        a = App()
        e = run_map(a, [{"Divine Orb": 1}, {"Divine Orb": 2, "Waystone (Tier 10)": 3}])
        self.assertEqual([(r[0], r[2] - r[1]) for r in e["rows"]], [("Divine Orb", 1)])

    def test_the_read_keeps_no_waystone(self):
        a = App()
        with mock.patch.object(MP, "identify", lambda *x, **k: ({"Waystone (Tier 10)": 2, "Divine Orb": 1}, 0)), \
                mock.patch.object(TU, "learned", lambda: {}), mock.patch.object(TU, "cfg", lambda: {"items": []}):
            snap = a.mp_seen({"cells": [1]})
        self.assertEqual(snap["counts"], {"Divine Orb": 1})

    def test_a_saved_map_with_a_waystone_hides_it(self):
        # A map in progress saved by an older version can still hold a waystone row
        self.assertEqual(MapProfitPage._mp_gain({"gain": {"Waystone (Tier 10)": 2, "Divine Orb": 1}}),
                         {"Divine Orb": 1})

    def test_top_up_still_names_a_waystone(self):
        from PIL import Image
        cell = {"sig": None, "count": 1, "shown": False, "img": Image.open(NR.artfixture.screen(NR.WAYSTONE))}
        self.assertEqual(MP.identify([cell], {}, refs=None)[0], {"Waystone (Tier 15)": 1})


if __name__ == "__main__":
    unittest.main()
