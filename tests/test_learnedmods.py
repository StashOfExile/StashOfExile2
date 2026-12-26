"""Mod lines mapped by hand to a trade-site id: only good ones ship, and the app uses an id only while its trade list has
it. A60, owner's A, 12 Dec 2026."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_learnedmods as B  # noqa: E402
from soe2.core import learnedmods as LM  # noqa: E402
from soe2.mods import norm  # noqa: E402


class Filter(unittest.TestCase):
    def test_only_a_mods_shape_ships(self):
        self.assertIsNone(B.why_not("#% chance to Daze on Hit"))
        for bad in ("visit www.example.com for #% more", "<script>alert(1)</script>", "x" * 101, "buy cheap divines discord #1", "ab", "12 34 56"):
            self.assertTrue(B.why_not(bad), bad)
        with mock.patch.object(B, "banned", return_value=True):
            self.assertEqual(B.why_not("#% increased Life"), "a banned word")


class Mapped(unittest.TestCase):
    def test_only_good_ids_ship(self):
        src = {"map": {"#% chance to Daze on Hit": {"id": "explicit.stat_1234567"},
                       "#% increased Life": {"id": "explicit.stat_1; DROP TABLE"},
                       "see https://x.io": {"id": "explicit.stat_99999"}}}
        self.assertEqual(B.learned(src), {"#% chance to Daze on Hit": "explicit.stat_1234567"})

    def test_build_writes_only_mapped_lines(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = (os.path.join(d, n) for n in ("src.json", "out.json"))
            json.dump({"map": {"#% chance to Daze on Hit": {"id": "explicit.stat_1234567"}}}, open(src, "w"))
            with mock.patch("sys.stdout"):
                B.main(["x", "--src", src, "--out", out])
            data = json.load(open(out))
        self.assertEqual(data, {"version": 1, "map": {norm("#% chance to Daze on Hit"): "explicit.stat_1234567"}})


class Lookup(unittest.TestCase):
    def test_an_id_counts_only_in_the_trade_list(self):
        data = {"map": {norm("#% chance to Daze on Hit"): "explicit.stat_1234567"}}
        self.assertEqual(LM.lookup("#% chance to Daze on Hit", data, {"explicit.stat_1234567"}, norm),
                         "explicit.stat_1234567")
        self.assertIsNone(LM.lookup("#% chance to Daze on Hit", data, {"explicit.stat_7"}, norm))
        self.assertIsNone(LM.lookup("#% chance to Daze on Hit", {"map": "x"}, {"explicit.stat_1234567"}, norm))
        self.assertIsNone(LM.lookup("other", data, {"explicit.stat_1234567"}, norm))

    def test_the_engine_reads_the_file(self):
        from soe2 import engine
        table = {norm("+# to maximum Life"): {"explicit": "explicit.stat_1234567"}}
        data = {"map": {norm("#% chance to Daze on Hit"): "explicit.stat_1234567"}}
        with mock.patch.dict(engine._LEARNED, {"data": data}, clear=True):
            self.assertEqual(engine._learned_id("#% chance to Daze on Hit", table), "explicit.stat_1234567")
            self.assertIsNone(engine._learned_id("#% chance to Daze on Hit", {}))

    def test_the_job_runs_it(self):
        import update_game_data as U
        from types import SimpleNamespace
        names = [n for n, _c, _w in U.steps(SimpleNamespace(repoe=None, pob=None, ee2=None))]
        self.assertEqual(names[-1], "learnedmods.json")


if __name__ == "__main__":
    unittest.main()
