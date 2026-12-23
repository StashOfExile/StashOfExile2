"""Owner, 23 Dec 2026: "1.0.1 isn't posted yet, but once it is, we will need to be setup to handle those changes in our
data." A 1.0.1 snapshot gets its own Changed in and Removed in, and Game Search opens on it."""
import gzip
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import gamecards, gamesnap as G  # noqa: E402
from soe2.config import SETTINGS  # noqa: E402

VS = ["0.5.5.10", "1.0.0.2.4", "1.0.0.5.3"]


def snapshot(folder, version, uniques):
    d = {"game_version": version, "gems": {}, "mods": {}, "uniques": {
        n: {"group": "Helmets", "base": "Hat", "implicit": [], "explicit": x} for n, x in uniques.items()}}
    with gzip.open(os.path.join(folder, f"poe2-{version}.json.gz"), "wt", encoding="utf-8") as f:
        json.dump(d, f)


class Names(unittest.TestCase):
    def test_a_patch_is_named_and_a_build_is_not(self):
        for v, want in (("1.0.0.5.3", "1.0"), ("1.0.0", "1.0"), ("1.0.1", "1.0.1"), ("1.0.1.1.2", "1.0.1"), ("0.5.5.10", "0.5.5"),
                        ("0.3.0", "0.3"), ("1.0.0c", "1.0"), ("1.0.1b", "1.0.1"), ("1.0.10.2", "1.0.10"), ("1", "1")):
            self.assertEqual((G.short(v), gamecards.short(v)), (want, want), v)


class Snapshots(unittest.TestCase):
    def test_the_new_patch_has_its_own_changed_and_removed(self):
        with tempfile.TemporaryDirectory() as d:
            snapshot(d, "0.5.5.10", {"Old Hat": ["+1 to Str"], "Kept Hat": ["+1 to Str"]})
            snapshot(d, "1.0.0.5.3", {"Kept Hat": ["+2 to Str"], "Going Hat": ["+1 to Str"]})
            snapshot(d, "1.0.1.1", {"Kept Hat": ["+3 to Str"], "New Hat": ["+1 to Str"]})
            self.assertEqual(G.pick_pair(G.versions(d)), ("1.0.0.5.3", "1.0.1.1"))
            self.assertEqual(G.removed_group(d), "Removed in 1.0.1")
            got = {(r["g"], r["n"], r["chg_status"]) for r in G.change_rows(d)}
            self.assertEqual(got, {("Changed in 1.0.1", "Kept Hat", "Changed"), ("Changed in 1.0.1", "New Hat", "New")})
            gone = [{"n": "Gone Now", "g": "Weapons", "gone": "1.0.1.1"}, {"n": "Gone Before", "g": "Weapons", "gone": "1.0.0"}]
            names = [r["n"] for r in G.removed_rows(d, gone_rows=gone)[0]]
            self.assertIn("Gone Now", names)
            self.assertIn("Going Hat", names)
            self.assertNotIn("Gone Before", names, "1.0 took it, not 1.0.1")
            self.assertNotIn("Old Hat", names)


class ThePick(unittest.TestCase):
    def pick(self, got, newest, vs):
        with mock.patch.dict(SETTINGS, {"gs_compare": got, "gs_newest": newest}):
            return G.saved_pick(vs)

    def test_a_pick_of_the_newest_patch_follows_new_data(self):
        new = VS + ["1.0.1.1"]
        self.assertIsNone(self.pick(["1.0.0.2.4", "1.0.0.5.3"], "1.0.0.5.3", new))
        self.assertEqual(self.pick(["0.5.5.10", "1.0.0.5.3"], "1.0.0.5.3", VS), ["0.5.5.10", "1.0.0.5.3"], "no new data")
        self.assertIsNone(self.pick(["0.5.5.10", "1.0.0.2.4"], None, VS), "kept by an older version of the app")

    def test_a_pick_of_an_older_patch_stays(self):
        self.assertEqual(self.pick(["0.5.5.10", "1.0.0.2.4"], "1.0.0.5.3", VS + ["1.0.1.1"]), ["0.5.5.10", "1.0.0.2.4"])
        self.assertEqual(self.pick(["0.1.0", "0.4.0"], None, VS), ["0.1.0", "0.4.0"], "a patch with no snapshot")
        self.assertIsNone(self.pick(None, None, VS))


if __name__ == "__main__":
    unittest.main()
