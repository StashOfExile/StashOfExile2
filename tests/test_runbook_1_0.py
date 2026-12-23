"""Launch-day runbook (relay RUNBOOK_1_0.md): the cases that can be tried with fixtures before 1.0 lands.

  * a big drop stops the data run and puts every file back
  * a builder that fails keeps its old file, and the report says so
  * a rollback must raise the file's number: an app skips a lower one
  * a new challenge league on the trade site asks to switch once"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import update_game_data as U  # noqa: E402
from soe2.core.datafiles import repo_path  # noqa: E402 - after the path setup above


def _writer(name, data):
    """A builder: writes data as the file name, in the run's data folder."""
    return ["-c", f"import json;json.dump({data!r}, open({repo_path(name)!r}, 'w'))"]


class DataRun(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="soe2-runbook-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        os.makedirs(os.path.join(self.dir, "data"))

    def _file(self, name, data):
        with open(os.path.join(self.dir, repo_path(name)), "w", encoding="utf-8") as f:
            json.dump(data, f)

    def _read(self, name, folder=True):
        with open(os.path.join(self.dir, repo_path(name) if folder else name), encoding="utf-8") as f:
            return json.load(f)

    def _run(self, plan):
        with mock.patch.object(U, "ROOT", self.dir), mock.patch.object(U, "steps", lambda a: plan), \
                mock.patch.object(U, "game_version", lambda r: "1.0.0"), mock.patch.object(U, "bump", lambda n: None):
            code = U.main([])
        with open(os.path.join(self.dir, "_update_report.md"), encoding="utf-8") as f:
            return code, f.read()

    def test_big_drop_stops_and_puts_every_file_back(self):
        old = {"uniques": {f"U{i}": {"group": "Belts"} for i in range(20)}}
        self._file("uniquedata.json", old)
        self._file("mapdata.json", {"maps": ["A"]})
        plan = [("mapdata.json", _writer("mapdata.json", {"maps": ["A", "B"]}), "repoe"),
                ("uniquedata.json", _writer("uniquedata.json", {"uniques": {"U0": {"group": "Belts"}}}), "pob")]
        code, report = self._run(plan)
        self.assertEqual(code, 1)
        self.assertIn("STOPPED", report)
        self.assertEqual(self._read("uniquedata.json"), old)
        self.assertEqual(self._read("mapdata.json"), {"maps": ["A"]}, "a half update is worse: every file goes back")
        self.assertEqual(self._read("mapdata.json", folder=False), {"maps": ["A"]}, "the top folder copy too")

    def test_failed_builder_keeps_its_old_file_and_says_so(self):
        old = {"maps": ["A"]}
        self._file("mapdata.json", old)
        plan = [("mapdata.json", ["-c", "import sys; sys.exit('shape changed')"], "repoe")]
        code, report = self._run(plan)
        self.assertEqual(code, 0)
        self.assertIn("mapdata.json: the builder failed, old file kept", report)
        self.assertEqual(self._read("mapdata.json"), old)


class Rollback(unittest.TestCase):
    SHA = "a" * 64

    def test_a_plain_revert_is_skipped_by_apps_that_took_the_bad_file(self):
        from soe2 import datasync
        seen = {"searchdata.json": 5}                     # this PC took the bad file, version 5
        reverted = {"files": {"searchdata.json": {"version": 4, "sha256": self.SHA}}}
        files, _snaps = datasync.plan(reverted, seen, set())
        self.assertEqual(files, [], "a lower number is never taken")

    def test_the_old_file_with_a_higher_number_is_taken(self):
        from soe2 import datasync
        seen = {"searchdata.json": 5}
        fixed = {"files": {"searchdata.json": {"version": 6, "sha256": self.SHA}}}
        files, _snaps = datasync.plan(fixed, seen, set())
        self.assertEqual(files, [("searchdata.json", 6, self.SHA)])


class NewLeague(unittest.TestCase):
    def test_asks_once_for_a_new_challenge_league(self):
        from soe2.core import leagues as LG
        lists = ["Dawn of the Hunt", "Standard", "Hardcore"]
        self.assertTrue(LG.ask_switch("Standard", lists, "Dawn of the Hunt", "Rise of the Abyssal"))
        self.assertFalse(LG.ask_switch("Standard", lists, "Dawn of the Hunt", "Dawn of the Hunt"), "asked already")
        self.assertFalse(LG.ask_switch("Dawn of the Hunt", lists, "Dawn of the Hunt", "Rise"), "already set")
        self.assertFalse(LG.ask_switch("Standard", lists, "Dawn of the Hunt", ""), "never on a new install")
        self.assertFalse(LG.ask_switch("Standard", lists, "HC Dawn of the Hunt", "Rise"), "not a hardcore copy")


if __name__ == "__main__":
    unittest.main()
