"""Owner, 21 Dec, Map count new: yes. The next map counts only what's new since your last Read Key press, so loot
you kept is never counted twice, and stashing changes nothing. A lower count is never a loss: it counts 0."""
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


def run(reads, steps, items=()):
    """Runs steps on a fresh App, each Read Key press seeing the next of reads. -> (app, mp_done's entry, logged)"""
    a = App()
    logged = []
    seq = [dict(r) for r in reads]
    with mock.patch.object(MP, "identify", lambda *x, **k: (seq.pop(0), 0)), \
            mock.patch.object(MP, "log_add", logged.append), \
            mock.patch.object(TU, "learned", lambda: {}), \
            mock.patch.object(TU, "cfg", lambda: {"items": list(items)}), \
            mock.patch.object(MapProfitPage, "mp_review", lambda *x: None), \
            mock.patch.object(MapProfitPage, "mp_note", lambda *x, **k: None):
        e = steps(a)
    return a, e, logged


def two_maps(stash_read=False):
    def steps(a):
        a.mp_seen({"cells": [1]})                                        # before map A
        a.mp_area("map", "hideout", ("A", 1), False)
        a.mp_area("hideout", "map", None, True)
        a.mp_seen({"cells": [1]})                                        # map A's read
        if stash_read:
            a.mp_seen({"cells": [1]})                                    # a read after stashing
        a.mp_area("map", "hideout", ("B", 2), False)                     # map B, map A done
        a.mp_area("hideout", "map", None, True)
        a.mp_seen({"cells": [1]})                                        # map B's read
        return a.mp_done()
    return steps


def gained(e):
    return sorted((r[0], r[2] - r[1]) for r in e["rows"])


class CountsSinceLastRead(unittest.TestCase):
    def test_kept_loot_is_not_counted_again(self):
        _a, e, _l = run([{}, {"Exalted Orb": 1}, {"Exalted Orb": 2}], two_maps())
        self.assertEqual(gained(e), [("Exalted Orb", 1)], "the kept orb is map A's, only the new one is map B's")

    def test_stashed_before_the_next_map(self):
        _a, e, _l = run([{}, {"Exalted Orb": 1}, {}, {"Exalted Orb": 1}], two_maps(stash_read=True))
        self.assertEqual(gained(e), [("Exalted Orb", 1)])

    def test_map_a_keeps_its_count_after_stashing(self):
        _a, _e, logged = run([{}, {"Exalted Orb": 1}, {}, {"Exalted Orb": 1}], two_maps(stash_read=True))
        self.assertEqual(gained(logged[0]), [("Exalted Orb", 1)], "stashing changes nothing")

    def test_a_lower_count_counts_zero(self):
        _a, e, _l = run([{}, {"Exalted Orb": 3, "Divine Orb": 1}, {"Exalted Orb": 1, "Divine Orb": 2}],
                        two_maps())
        self.assertEqual(gained(e), [("Divine Orb", 1)], "fewer Exalted Orbs is never negative loot")

    def test_top_up_supplies_never_count(self):
        _a, e, _l = run([{"Vaal Orb": 20}, {"Vaal Orb": 20, "Exalted Orb": 1}, {"Vaal Orb": 20, "Exalted Orb": 2}],
                        two_maps(), items=[{"name": "Vaal Orb", "keep": 20}])
        self.assertEqual(gained(e), [("Exalted Orb", 1)])

    def test_waystones_never_count(self):
        _a, e, _l = run([{}, {"Waystone (Tier 10)": 1}, {"Waystone (Tier 10)": 3, "Exalted Orb": 1}], two_maps())
        self.assertEqual(gained(e), [("Exalted Orb", 1)])

    def test_no_read_before_a_map_still_claims_no_loot(self):
        def steps(a):
            a.mp_area("map", "hideout", ("A", 1), False)
            a.mp_area("hideout", "map", None, True)
            a.mp_seen({"cells": [1]})
            return a.mp_done()
        a, e, logged = run([{"Exalted Orb": 1}], steps)
        self.assertIsNone(e)
        self.assertEqual(logged, [])
        self.assertEqual(a.mp_home["counts"], {"Exalted Orb": 1})


if __name__ == "__main__":
    unittest.main()
