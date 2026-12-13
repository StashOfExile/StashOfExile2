"""A51 owner: Game Search's "Removed in <patch>" group, first in the list."""
import gzip
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import gamecards, gamesnap  # noqa: E402
from soe2.core import removed as RM  # noqa: E402

OLD = {"game_version": "0.5.5.99",
       "uniques": {"Gone Ring": {"group": "Rings", "implicit": ["+10 to Life"], "explicit": ["Old line"]},
                   "Kept Belt": {"group": "Belts", "explicit": ["Stays"]},
                   "Pob Dropped": {"group": "Amulets", "explicit": ["Still in game"]}},
       "gems": {"Pin I": {"type": "Support", "text": "Pins"}, "Old Bolt": {"type": "Skill", "text": "Zaps"}},
       "mods": {"A1": {"kind": "prefix", "text": "+(5-8) to Strength"},
                "A2": {"kind": "suffix", "text": "Gone (10-20)% thing"},
                "U1": {"kind": "unique", "text": "Unique only line"}}}
NEW = {"game_version": "1.0.0.99",
       "uniques": {"Kept Belt": {"group": "Belts", "explicit": ["Stays"]}},
       "gems": {"Pin": {"type": "Support", "text": "Pins"}},
       "mods": {"B1": {"kind": "prefix", "text": "+(6-9) to Strength"}}}


def write(folder, snap):
    with gzip.open(os.path.join(folder, f"poe2-{snap['game_version']}.json.gz"), "wt", encoding="utf-8") as f:
        json.dump(snap, f)


class Core(unittest.TestCase):
    def test_removed_kept_renamed_and_review(self):
        got = RM.removed(OLD, NEW, "9.9", present={"Pob Dropped"}, renames={"Pin I": "Pin"})
        names = [r[1] for r in got["rows"]]
        self.assertIn("Gone Ring", names)
        self.assertIn("Old Bolt", names)
        self.assertNotIn("Kept Belt", names)
        self.assertEqual(got["renamed"], [("Pin I", "Pin")], "a rename is not removed")
        self.assertEqual([r[1] for r in got["review"]], ["Pob Dropped"], "the game files still have it")

    def test_a_reworded_roll_range_is_not_a_removed_mod_and_unique_mods_stay_out(self):
        mods = [r[1] for r in RM.removed(OLD, NEW, "9.0")["rows"] if r[0] == "mod"]
        self.assertEqual(mods, ["Gone (10-20)% thing"])

    def test_nothing_removed(self):
        self.assertEqual(RM.removed(NEW, NEW, "9.0"), {"rows": [], "review": [], "renamed": []})

    def test_the_1_0_renames_are_ggg_list(self):
        self.assertEqual(len(RM.RENAMES["1.0"]), 54)
        self.assertEqual(RM.RENAMES["1.0"]["Mirage Archer"], "Projected Mirage")


class Rows(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="snaps-")
        write(self.dir, OLD)
        write(self.dir, NEW)

    def test_the_group_and_its_cards(self):
        gone = [{"n": "Odd Base", "g": "Armour", "gone": "1.0.0.99", "t": ""},
                {"n": "Older Base", "g": "Armour", "gone": "0.5.5.99", "t": ""}]
        rows, review, renamed = gamesnap.removed_rows(path=self.dir, present={"Pob Dropped"}, gone_rows=gone)
        self.assertTrue(rows)
        self.assertEqual({r["g"] for r in rows}, {"Removed in 1.0"})
        names = [r["n"] for r in rows]
        self.assertIn("Odd Base", names)
        self.assertNotIn("Older Base", names, "gone at an older patch")
        self.assertNotIn("Pin I", names, "GGG renamed Pin I to Pin")
        ring = next(r for r in rows if r["n"] == "Gone Ring")
        self.assertEqual(ring["of"], "Unique Items", "Compare reads it from its own group")
        c = gamecards.card(ring)
        self.assertIn("Removed", c["kind"])
        self.assertEqual(c["lines"][1:], ["+10 to Life", "Old line"], "its card from the older patch")
        self.assertEqual([r[1] for r in review], ["Pob Dropped"])

    def test_changed_in_no_longer_lists_removed_ones(self):
        rows = gamesnap.change_rows(path=self.dir)
        self.assertNotIn("Removed", {r["chg_status"] for r in rows})

    def test_one_snapshot_means_no_group(self):
        one = tempfile.mkdtemp(prefix="snap1-")
        write(one, NEW)
        self.assertEqual(gamesnap.removed_rows(path=one), ([], [], []))
        self.assertIsNone(gamesnap.removed_group(path=one))


if __name__ == "__main__":
    unittest.main()
