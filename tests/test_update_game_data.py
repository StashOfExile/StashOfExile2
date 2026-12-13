"""tools/update_game_data.py: nothing is removed, new items are marked, a big drop stops the run."""
import copy
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import update_game_data as U   # noqa: E402


class KeepAndMark(unittest.TestCase):
    def test_unique_left_out_is_kept_and_marked(self):
        old = {"uniques": {"Headhunter": {"group": "Belts"}, "Kaom's Heart": {"group": "Body Armours"}}}
        new = {"uniques": {"Headhunter": {"group": "Belts"}, "Mageblood": {"group": "Belts"}}}
        self.assertEqual(U.keep_missing("uniquedata.json", old, new, "1.0.0"), 1)
        self.assertEqual(new["uniques"]["Kaom's Heart"]["gone"], "1.0.0")
        self.assertEqual(U.mark_new("uniquedata.json", old, new, "1.0.0"), 1)
        self.assertEqual(new["uniques"]["Mageblood"]["added"], "1.0.0")

    def test_search_rows_keep_their_shape(self):
        old = {"rows": [["A", "Unique Items", "Belt", "", ""], ["B", "Unique Items", "Ring", "", ""]]}
        new = {"rows": [["A", "Unique Items", "Belt", "", ""], ["C", "Unique Items", "Ring", "", ""]]}
        U.keep_missing("searchdata.json", copy.deepcopy(old), new, "1.0.0")
        U.mark_new("searchdata.json", old, new, "1.0.0")
        self.assertTrue(all(len(r) == 5 for r in new["rows"]))
        self.assertEqual(new["gone"], {"B|Unique Items": "1.0.0"})
        self.assertEqual(new["added"], {"C|Unique Items": "1.0.0"})

    def test_game_search_row_says_not_in_files(self):
        old = {"rows": [{"id": "x", "name": "X", "props": []}]}
        new = {"rows": []}
        U.keep_missing("gamedb.json", old, new, "1.0.0")
        self.assertIn(["Not in the files of", "1.0.0"], new["rows"][0]["props"])

    def test_anoint_rows_are_lists_and_keep_their_shape(self):
        """The daily Game data job crashed here (rows are [name, [emotions], text], not dicts)."""
        old = {"emotions": {}, "rows": [["Abasement", ["Fear"], "a"], ["Acceleration", ["Envy"], "b"]]}
        new = {"emotions": {}, "rows": [["Abasement", ["Fear"], "a"], ["Zeal", ["Ire"], "c"]]}
        self.assertEqual(len(U.items("anointdata.json", old)), 2)
        self.assertEqual(U.keep_missing("anointdata.json", copy.deepcopy(old), new, "1.0.0"), 1)
        self.assertEqual(U.mark_new("anointdata.json", old, new, "1.0.0"), 1)
        self.assertTrue(all(isinstance(r, list) and len(r) == 3 for r in new["rows"]))   # the app unpacks 3
        self.assertEqual(new["gone"], {"Acceleration": "1.0.0"})
        self.assertEqual(new["added"], {"Zeal": "1.0.0"})

    def test_rows_of_another_shape_are_skipped_not_a_crash(self):
        self.assertEqual(U.items("gamedb.json", {"rows": [["x"], {"id": "a"}, None, "s"]}), {"a": {"id": "a"}})
        self.assertEqual(U.items("anointdata.json", {"rows": [{"n": 1}, [], ["A", [], "t"]]}), {"A": ["A", [], "t"]})

    def test_an_older_pob_tree_never_replaces_newer_anoints(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            pob = os.path.join(d, "pob")
            for v in ("0_4", "0_5"):
                os.makedirs(os.path.join(pob, "src", "TreeData", v))
                open(os.path.join(pob, "src", "TreeData", v, "tree.json"), "w").write("{}")
            with open(os.path.join(d, "anointdata.json"), "w") as f:
                json.dump({"version": "1.0.0", "rows": []}, f)
            tree = U.newest_tree(pob)
            self.assertTrue(U.tree_older_than_kept(tree, d))
            with open(os.path.join(d, "anointdata.json"), "w") as f:
                json.dump({"version": "0.5.5.10", "rows": []}, f)
            self.assertFalse(U.tree_older_than_kept(tree, d))
            os.makedirs(os.path.join(pob, "src", "TreeData", "1_0"))
            open(os.path.join(pob, "src", "TreeData", "1_0", "tree.json"), "w").write("{}")
            with open(os.path.join(d, "anointdata.json"), "w") as f:
                json.dump({"version": "1.0.0", "rows": []}, f)
            self.assertFalse(U.tree_older_than_kept(U.newest_tree(pob), d))

    def test_dry_run_changes_nothing(self):
        self.assertEqual(U.main(["--dry"]), 0)


class MarksStay(unittest.TestCase):
    """12 Dec 2026, PR #385: a run with nothing new wiped the 1.0 marks, 722 in Game Search and 36 maps."""

    def test_search_marks_carry_over(self):
        old = {"rows": [["A", "G", "c", "", ""], ["B", "G", "c", "", ""]], "added": {"A|G": "1.0.0.2.4"}}
        new = {"rows": [["A", "G", "c", "", ""], ["B", "G", "c", "", ""]]}
        U.mark_new("searchdata.json", old, new, "1.0.0.2.8")
        self.assertEqual(new["added"], {"A|G": "1.0.0.2.4"})

    def test_item_marks_carry_over(self):
        old = {"areas": {"MapA": {"name": "A", "added": "1.0.0.2.4"}, "MapB": {"name": "B"}}}
        new = {"areas": {"MapA": {"name": "A"}, "MapB": {"name": "B"}, "MapC": {"name": "C"}}}
        self.assertEqual(U.mark_new("mapdata.json", old, new, "1.0.0.2.8"), 1)
        self.assertEqual(new["areas"]["MapA"]["added"], "1.0.0.2.4", "the older mark stays")
        self.assertEqual(new["areas"]["MapC"]["added"], "1.0.0.2.8")
        self.assertNotIn("added", new["areas"]["MapB"])

    def test_carried_marks_are_written(self):
        old = {"areas": {"MapA": {"name": "A", "added": "1.0.0.2.4"}}}
        new = {"areas": {"MapA": {"name": "A"}}}
        self.assertEqual(U.mark_new("mapdata.json", old, new, "1.0.0.2.8"), 0)
        self.assertEqual(new["areas"]["MapA"]["added"], "1.0.0.2.4")


if __name__ == "__main__":
    unittest.main()
