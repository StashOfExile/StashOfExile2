"""r93 (owner, 2026-11-30): a Remnant read searches at most GEM_BUDGET gems on the trade site, never waits for room
and stops at the first 429 - one press, one action, no repeated requests."""
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

os.environ.setdefault("HOME", tempfile.mkdtemp(prefix="soe2-r93g-"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import communitymods as CM
from soe2 import gear as G
from soe2 import net
from soe2 import remnant_page as RP
from soe2 import trade as T


def host():
    cls = next(v for v in vars(RP).values() if isinstance(v, type) and hasattr(v, "remnant_gem_value"))
    h = cls.__new__(cls)
    h.on_ui = lambda fn: None
    h._gem_save = lambda: None
    h.rm_gem_prices = {}
    return h


class GemSearches(unittest.TestCase):
    def setUp(self):
        self.searches = []
        for p in (mock.patch.object(CM, "community_gem", lambda *a: None),
                  mock.patch.object(G, "gem_type", lambda n: n), mock.patch.object(G, "gem_search", lambda *a: {}),
                  mock.patch.object(G, "build_query", lambda *a: {}),
                  mock.patch.object(T, "fetch_prices", lambda q, i: [1.0]), mock.patch.object(T, "estimate", lambda p, l: 1.0),
                  mock.patch.object(RP.threading, "Thread", lambda target, daemon: types.SimpleNamespace(start=lambda: None))):
            p.start()
            self.addCleanup(p.stop)

    def run_search(self, league, q):
        self.searches.append(q)
        return 1, ["x"], "q"

    def test_one_read_searches_at_most_the_budget(self):
        h = host()
        got = [h.remnant_gem_value("skill", 20, f"Gem {i}", "L") for i in range(8)]
        self.assertEqual(sum(1 for v in got if v == (None, True)), h.GEM_BUDGET, "the first ones are looked up")
        self.assertTrue(all(v == (None, False) for v in got[h.GEM_BUDGET:]), "the rest: no price immediately")
        with mock.patch.object(G, "run_search", self.run_search):
            h._remnant_gem_fetch()
        self.assertEqual(len(self.searches), h.GEM_BUDGET)
        self.assertEqual(h.rm_gem_wait, [])
        again = [h.remnant_gem_value("skill", 20, f"Gem {i}", "L") for i in range(8)]
        self.assertFalse(any(v[1] for v in again), "nothing is queued again by the re-price")

    def test_no_room_means_no_search_and_no_wait(self):
        h = host()
        h.rm_gem_sent = [__import__("time").time()] * h.GEM_BUDGET
        h.remnant_gem_value("skill", 20, "Gem A", "L")
        with mock.patch.object(G, "run_search", self.run_search):
            h._remnant_gem_fetch()
        self.assertEqual(self.searches, [])

    def test_a_429_stops_the_rest(self):
        h = host()
        for i in range(3):
            h.remnant_gem_value("skill", 20, f"Gem {i}", "L")

        def limited(league, q):
            self.searches.append(q)
            raise net.RateLimited("429")
        with mock.patch.object(G, "run_search", limited):
            h._remnant_gem_fetch()
        self.assertEqual(len(self.searches), 1, "one try, then stop")


if __name__ == "__main__":
    unittest.main()
