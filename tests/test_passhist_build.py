"""Owner, 22 Dec 2026: tools/build_passhist.py puts each passive's history in the newest snapshot, from every tree
the Path of Building checkout keeps, and the daily data run calls it with the checkout it already has."""
import gzip
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_passhist as BH  # noqa: E402
import build_passivedata as BP  # noqa: E402
import gamedb_passives as GP  # noqa: E402
import update_game_data as U  # noqa: E402


def node(name, *stats, **kw):
    return dict({"name": name, "stats": list(stats)}, **kw)


TREES = {
    "0_5": {"1": node("Heavy Blade", "25% increased Attack Damage", isNotable=True),
            "2": node("Old Ways", "10% increased Mana Regeneration Rate", isNotable=True),
            "3": node("Iron Will", "Strength's Damage bonus applies to Spell Damage", isKeystone=True),
            "20": node("Strength", "+8 to Strength"), "21": node("Strength", "+8 to Strength")},
    "1_0": {"1": node("Heavy Blade", "30% increased Attack Damage", isNotable=True),
            "3": node("Iron Will", "Strength's Damage bonus applies to Spell Damage at 50% of its value",
                      isKeystone=True),
            "9": node("Fresh Start", "10% increased Life Regeneration rate", isNotable=True),
            "20": node("Strength", "+10 to Strength"), "21": node("Strength", "+10 to Strength")},
}


class Tool(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = self.tmp.name
        self.pob = os.path.join(d, "pob")
        for f, nodes in TREES.items():
            os.makedirs(os.path.join(self.pob, "src", "TreeData", f))
            with open(os.path.join(self.pob, "src", "TreeData", f, "tree.json"), "w", encoding="utf-8") as fh:
                json.dump({"nodes": nodes, "classes": []}, fh)
        self.pd = os.path.join(d, "passivedata.json")
        with open(self.pd, "w", encoding="utf-8") as fh:
            json.dump(BP.build({"nodes": TREES["1_0"], "classes": []}, "1_0"), fh)
        self.snap = os.path.join(d, "poe2-1.0.0.2.4.json.gz")
        with gzip.open(self.snap, "wt", encoding="utf-8") as fh:
            json.dump({"game_version": "1.0.0.2.4", "uniques": {}, "gems": {}, "mods": {}}, fh)

    def saved(self):
        with gzip.open(self.snap, "rt", encoding="utf-8") as fh:
            return json.load(fh)

    def test_history_goes_in_the_snapshot(self):
        said = BH.refresh(self.snap, self.pob, self.pd)
        h = self.saved()["passives"]
        self.assertEqual(h["trees"], {"0_5": "0.5.0", "1_0": "1.0.0"})
        blade = h["nodes"]["passive/1"]
        self.assertEqual(blade["versions"]["Pre 1.0.0"], ["25% increased Attack Damage"])
        self.assertEqual((blade["group"], blade["class"]), ("Notable Passives", "Notable"))
        self.assertEqual(h["nodes"]["passive/3"]["group"], "Keystones")
        self.assertEqual(h["nodes"]["passive/9"]["new"], "1.0.0")
        self.assertEqual([e["name"] for e in h["nodes"].values() if e.get("gone")], ["Old Ways"])
        self.assertIn("notables", said)

    def test_small_passives_follow_their_game_search_row(self):
        BH.refresh(self.snap, self.pob, self.pd)
        with open(self.pd, encoding="utf-8") as fh:
            ids = GP.fold_ids(json.load(fh))
        (row,) = [k for k in ids if "strength" in k]
        self.assertEqual(sorted(ids[row]), [20, 21])
        self.assertEqual(self.saved()["passives"]["nodes"][row]["versions"]["Pre 1.0.0"], ["+8 to Strength"])

    def test_a_second_run_changes_no_file(self):
        BH.refresh(self.snap, self.pob, self.pd)
        os.utime(self.snap, (1, 1))
        before = (U.md5(self.snap), os.stat(self.snap).st_mtime_ns)
        said = BH.refresh(self.snap, self.pob, self.pd)
        self.assertEqual((U.md5(self.snap), os.stat(self.snap).st_mtime_ns), before)
        self.assertIn("no change", said)

    def test_a_tree_newer_than_the_game_search_passives_is_left_out(self):
        os.makedirs(os.path.join(self.pob, "src", "TreeData", "1_1"))
        with open(os.path.join(self.pob, "src", "TreeData", "1_1", "tree.json"), "w", encoding="utf-8") as fh:
            json.dump({"nodes": {}, "classes": []}, fh)
        BH.refresh(self.snap, self.pob, self.pd)
        self.assertEqual(list(self.saved()["passives"]["trees"]), ["0_5", "1_0"])

    def test_the_command_line(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build_passhist.py"), self.snap, self.pob,
                            self.pd], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("passives", self.saved())


class DailyRun(unittest.TestCase):
    def test_the_run_refreshes_passive_history_with_its_checkout(self):
        with mock.patch.object(U, "refresh_unique_history", return_value="- unique history: x"), \
                mock.patch.object(U, "refresh_passive_history", return_value="- passive history: x") as r, \
                mock.patch.object(U, "steps", lambda a: []), \
                tempfile.TemporaryDirectory() as d, mock.patch.object(U, "ROOT", d):
            self.assertEqual(U.main(["--pob", "/nowhere/pob"]), 0)
            with open(os.path.join(d, "_update_report.md"), encoding="utf-8") as fh:
                report = fh.read()
        r.assert_called_once_with("/nowhere/pob")
        self.assertIn("passive history", report)

    def test_no_snapshot_is_a_report_line(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("passive history", U.refresh_passive_history("/nowhere/pob", d))


if __name__ == "__main__":
    unittest.main()
