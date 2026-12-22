"""tools/update_game_data.py: nothing is removed, new items are marked, a big drop stops the run."""
import copy
import json
import os
import sys
import unittest
from unittest import mock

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
            os.makedirs(os.path.join(d, "data"))
            for v in ("0_4", "0_5"):
                os.makedirs(os.path.join(pob, "src", "TreeData", v))
                open(os.path.join(pob, "src", "TreeData", v, "tree.json"), "w").write("{}")
            with open(os.path.join(d, "data", "anointdata.json"), "w") as f:
                json.dump({"version": "1.0.0", "rows": []}, f)
            tree = U.newest_tree(pob)
            self.assertTrue(U.tree_older_than_kept(tree, d))
            with open(os.path.join(d, "data", "anointdata.json"), "w") as f:
                json.dump({"version": "0.5.5.10", "rows": []}, f)
            self.assertFalse(U.tree_older_than_kept(tree, d))
            os.makedirs(os.path.join(pob, "src", "TreeData", "1_0"))
            open(os.path.join(pob, "src", "TreeData", "1_0", "tree.json"), "w").write("{}")
            with open(os.path.join(d, "data", "anointdata.json"), "w") as f:
                json.dump({"version": "1.0.0", "rows": []}, f)
            self.assertFalse(U.tree_older_than_kept(U.newest_tree(pob), d))

    def test_dry_run_changes_nothing(self):
        self.assertEqual(U.main(["--dry"]), 0)


class OwnerTwelveDec(unittest.TestCase):
    """Owner, 12 Dec 2026: the base list, cxnames and the Atlas trees are built in the job from RePoE."""

    def plan(self, d, with_atlas=True, pob=None):
        os.makedirs(os.path.join(d, "passive_skill_trees"), exist_ok=True)
        if with_atlas:
            open(os.path.join(d, "passive_skill_trees", "Atlas.json"), "w").write("{}")
        a = type("A", (), {"repoe": d, "pob": pob, "ee2": None})()
        return {n: (c, need) for n, c, need in U.steps(a)}

    def test_job_builds_bases_cxnames_and_atlas_trees(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = self.plan(d)
            self.assertEqual(p["gamedata.json"][0][0], "tools/build_gamebases.py")
            self.assertEqual(p["cxnames.json"][0][0], "tools/build_cxnames.py")
            self.assertEqual(p["data/atlas_trees"][0][0], "tools/build_atlastrees.py")

    def test_atlas_passives_are_built_from_repoe_before_gamedb(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = self.plan(d)
            self.assertEqual(p["atlasdata.json"][0][:2], ["tools/build_atlasdata.py", d])
            names = list(p)
            self.assertLess(names.index("atlasdata.json"), names.index("gamedb.json"))
            self.assertEqual(U.items("atlasdata.json", {"nodes": [{"id": 717}, {"id": 1}]}).keys(), {"717", "1"})
        with tempfile.TemporaryDirectory() as d:
            self.assertNotIn("atlasdata.json", self.plan(d, with_atlas=False))

    def test_map_modifiers_are_built_from_repoe_before_gamedb(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = self.plan(d)
            self.assertEqual(p["mapmoddata.json"][0][:2], ["tools/build_mapmoddata.py", d])
            self.assertLess(list(p).index("mapmoddata.json"), list(p).index("gamedb.json"))
            got = U.items("mapmoddata.json", {"mods": [{"tiers": [{"id": "MapA1"}, {"id": "MapA2"}]}]})
            self.assertEqual(got.keys(), {"MapA1", "MapA2"})

    def test_socketables_are_built_from_repoe_before_gamedb(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = self.plan(d)
            self.assertEqual(p["socketdata.json"][0][:2], ["tools/build_socketdata.py", d])
            self.assertLess(list(p).index("socketdata.json"), list(p).index("gamedb.json"))
            got = U.items("socketdata.json", {"items": [{"id": "Metadata/Items/SoulCores/RuneFire"}]})
            self.assertEqual(got.keys(), {"Metadata/Items/SoulCores/RuneFire"})

    def test_bases_take_pob_as_the_fallback(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            cmd = self.plan(d, pob="/pob")["gamedata.json"][0]
            self.assertEqual(cmd[-2:], ["--pob", "/pob"])

    def test_passives_are_built_from_pobs_tree_before_gamedb(self):
        """A125: the passive tree, then gamedb.json reads it; an older tree than the kept anoints is skipped."""
        import tempfile
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as pob:
            tree = os.path.join(pob, "src", "TreeData", "9_9", "tree.json")
            os.makedirs(os.path.dirname(tree))
            open(tree, "w").write("{}")
            a = type("A", (), {"repoe": d, "pob": pob, "ee2": None})()
            names = [n for n, _c, _need in U.steps(a)]
            self.assertLess(names.index("passivedata.json"), names.index("gamedb.json"))
            cmd = dict((n, c) for n, c, _need in U.steps(a))["passivedata.json"]
            self.assertEqual(cmd[:2], ["tools/build_passivedata.py", tree])
            self.assertEqual(U.items("passivedata.json", {"nodes": [{"id": 5571}, {"id": 1}]}).keys(), {"5571", "1"})
            with mock.patch.object(U, "tree_older_than_kept", lambda t: True):
                self.assertNotIn("passivedata.json", [n for n, _c, _need in U.steps(a)])

    def test_ee2_and_repoe_build_gamedata_in_one_step(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "passive_skill_trees"), exist_ok=True)
            a = type("A", (), {"repoe": d, "pob": None, "ee2": "/ee2"})()
            steps = [c for n, c, _need in U.steps(a) if n == "gamedata.json"]
            self.assertEqual(len(steps), 1, "one step, so the count check sees the bases added too")
            self.assertEqual(steps[0][0], "tools/build_gamebases.py")
            self.assertEqual(steps[0][-2:], ["--ee2", "/ee2"])

    def test_a_folder_put_back_drops_files_a_failed_build_wrote(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            src, dst = os.path.join(d, "backup"), os.path.join(d, "trees")
            os.makedirs(src)
            os.makedirs(dst)
            open(os.path.join(src, "a.json"), "w").write("{}")
            open(os.path.join(dst, "stray.json"), "w").write("{}")
            U.copy_any(src, dst)
            self.assertEqual(os.listdir(dst), ["a.json"])

    def test_a_dropped_exchange_name_is_kept(self):
        old, new = {"a": "Old Orb", "b": "Raw Bloodstone"}, {"b": "Raw Bloodstone", "c": "Auric Gold"}
        self.assertEqual(U.keep_missing("cxnames.json", old, new, "1.0"), 1)
        self.assertEqual(new["a"], "Old Orb")

    def test_a_folder_is_hashed_and_copied(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "trees")
            os.makedirs(src)
            open(os.path.join(src, "a.json"), "w").write("{}")
            first = U.md5(src)
            U.copy_any(src, os.path.join(d, "backup", "data", "trees"))
            self.assertEqual(U.md5(os.path.join(d, "backup", "data", "trees")), first)
            open(os.path.join(src, "a.json"), "w").write("{ }")
            self.assertNotEqual(U.md5(src), first)
            self.assertIsNone(U.read(src))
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


class HotfixValues(unittest.TestCase):
    """Owner, 13 Dec 2026: a hotfix nerfs items without adding any, so the report counts changed values too."""

    def test_a_nerf_counts_and_marks_dont(self):
        old = {"mods": {"a": {"min": 10, "max": 20}, "b": {"min": 1, "max": 2}}}
        new = {"mods": {"a": {"min": 5, "max": 10}, "b": {"min": 1, "max": 2, "added": "1.0.0"}}}
        self.assertEqual(U.changed_values("tierdata.json", old, new), 1)

    def test_a_gone_row_keeps_the_patch_it_went_missing_in(self):
        old = {"rows": [{"id": "x", "name": "X", "gone": "1.0.0.2.4",
                         "props": [["Not in the files of", "1.0.0.2.4"]]}]}
        new = {"rows": []}
        U.keep_missing("gamedb.json", old, new, "1.0.0.2.8")
        self.assertEqual(new["rows"][0]["props"], [["Not in the files of", "1.0.0.2.4"]])
        self.assertEqual(U.changed_values("gamedb.json", old, new), 0)

    def test_snapshot_compare(self):
        import gzip
        import tempfile
        d = tempfile.mkdtemp()
        for v, n in (("1.0.0.2.4", 10), ("1.0.0.2.8", 5)):
            with gzip.open(os.path.join(d, f"poe2-{v}.json.gz"), "wt") as f:
                json.dump({"game_version": v, "uniques": {"R": {"explicit": [f"+{n} to Life"]}}, "gems": {},
                           "mods": {"m": {"min": n}}}, f)
        self.assertEqual(U.snapshot_changes(d), ("1.0.0.2.4", "1.0.0.2.8", 1, 0, 1))

    def test_schedule_daily(self):
        """Worm, 19 Dec 2026: daily again, no weekly gate; the league list check runs every day too."""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        text = open(os.path.join(root, ".github", "workflows", "game-data.yml"), encoding="utf-8").read()
        self.assertIn('cron: "23 6 * * *"', text)
        self.assertNotIn("date -u +%u", text)
        self.assertIn("python tools/league_watch.py", text)
        self.assertIn("DISCORD_WEBHOOK: ${{ secrets.DISCORD_WEBHOOK }}", text)


if __name__ == "__main__":
    unittest.main()
