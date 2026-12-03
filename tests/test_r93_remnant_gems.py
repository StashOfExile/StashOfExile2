"""3.4.1 owner (compliance): the Expedition helper never prices a skill or support gem - no trade search from a
Read Key press. Each gem shows "No price - check manually". (r93 had searched up to 3 gems a press.)"""
import os
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("HOME", tempfile.mkdtemp(prefix="soe2-r93g-"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import gear as G  # noqa: E402
from soe2 import remnant as RM  # noqa: E402
from soe2 import remnant_page as RP  # noqa: E402

HOST = next(v for v in vars(RP).values() if isinstance(v, type) and hasattr(v, "remnant_gem_value"))


class Gems(unittest.TestCase):
    def test_no_gem_is_searched(self):
        with mock.patch.object(G, "run_search", side_effect=AssertionError("searched")):
            for i in range(8):
                self.assertEqual(HOST.remnant_gem_value("skill", 20, f"Gem {i}", "L"), (None, False))

    def test_the_gem_line_says_check_manually(self):
        rows = RM.price_lines([("Skill Level 20: Repulsion", (0, 0, 10, 10))], {}, lambda n: None,
                              lambda k, lv, n: HOST.remnant_gem_value(k, lv, n, "L"))
        gems = [r for r in rows if r.get("gem")]
        self.assertTrue(gems and gems[0]["total"] is None and not gems[0].get("pending"))
        self.assertEqual(HOST.GEM_MANUAL, "No price - check manually")

    def test_the_search_code_is_gone(self):
        for name in ("_remnant_gem_fetch", "_gem_turn", "GEM_BUDGET", "remnant_reprice"):
            self.assertFalse(hasattr(HOST, name), name)


if __name__ == "__main__":
    unittest.main()
