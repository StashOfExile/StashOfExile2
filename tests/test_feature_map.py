"""The Roadmap Map's feature map: tools/build_feature_map.py and tools/check_roadmap_counts.py."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import build_feature_map as B          # noqa: E402
import check_roadmap_counts as C       # noqa: E402


class Build(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = B.build()
        cls.pages = {p["key"]: p for p in cls.m["pages"]}

    def names(self, key):
        return [f["t"] for f in self.pages[key]["features"]]

    def test_every_page_has_features(self):
        self.assertEqual([p["t"] for p in self.m["pages"] if not p["features"]], [])

    def test_boss_ledger_has_its_parts(self):
        for t in ("Boss info", "Chase drops", "Recent runs"):
            self.assertIn(t, self.names("bossledger"))
        self.assertEqual(self.pages["bossledger"]["self"], "ledger")
        for t in ("Map Profit", "Play Time"):                 # r198: My Stats holds Map Profit and Play Time
            self.assertIn(t, self.names("stats"))

    def test_child_pages_tabs_and_settings(self):
        self.assertIn("Craft Cost Tracker", self.names("crafthelper"))
        self.assertIn("Strat Tracker", self.names("money"))
        self.assertIn("Advanced › Settings backup", self.names("settings"))
        self.assertIn("Rank maps one at a time", self.names("maps"))
        self.assertIn("Temple Helper", self.names("tracker"))

    def test_every_roadmap_key_on_the_map_once(self):
        self.assertEqual(C.map_problems(self.m), [])

    def test_sidebar_groups(self):
        self.assertEqual(self.pages["dashboard"]["g"], "Home")
        self.assertEqual(self.pages["bossledger"]["g"], "Codex")
        self.assertEqual(self.pages["settings"]["g"], "Settings")

    def test_old_keys_tie_to_the_place_in_the_code(self):
        a = self.m["aliases"]
        self.assertEqual(a["theme"], "settings.appearance.theme")
        self.assertEqual(a["themes"], "settings.appearance.theme")
        self.assertEqual(a["hotkeys"], "settings.keybinds.hotkeys")
        self.assertEqual(a["keys"], "settings.keybinds.hotkeys")
        self.assertEqual(a["window"], "settings.general.window")
        self.assertEqual(a["updates"], "settings.general.updates")
        self.assertEqual(a["bug"], "settings.advanced.problems")
        self.assertEqual(a["strat"], "money.strat-tracker")
        for gone in ("Themes", "Hotkeys", "App window", "Updates", "Report a bug"):
            self.assertNotIn(gone, self.names("settings"))
        self.assertNotIn("Keybinds", self.names("tracker"))
        self.assertNotIn("Strat Tracker", self.names("tracker"))

    def test_settings_sections_sit_under_their_tab(self):
        feats = {f["key"]: f for f in self.pages["settings"]["features"]}
        for tab in ("General", "Features", "Appearance", "Keybinds", "Price checking", "Advanced"):
            self.assertIn("settings." + B.slug(tab), feats, tab)
        self.assertNotIn("parent", feats["about"])
        self.assertEqual(feats["settings.advanced.game-log"]["parent"], "settings.advanced")
        self.assertEqual(feats["settings.price-checking.search-options"]["parent"], "settings.price-checking")
        self.assertEqual(feats["setup"]["parent"], "settings.features")
        self.assertNotIn("parent", feats["settings.advanced"])

    def test_overlay_parts_sit_under_their_tab(self):
        feats = {f["key"]: f for f in self.pages["tracker"]["features"]}
        self.assertEqual(feats["tracker.temple"]["parent"], "tracker.helper-options")
        self.assertEqual(feats["breaks"]["parent"], "tracker.helper-options")
        self.assertEqual(feats["tracker.leaderboard"]["parent"], "tracker.sessions")
        self.assertEqual(feats["notes"]["parent"], "tracker.quick-settings")

    def test_every_parent_is_a_feature_of_the_same_page(self):
        self.assertEqual(C.map_problems(self.m), [])
        m = B.build()
        m["pages"][0]["features"][0]["parent"] = "nowhere"
        self.assertTrue(any("parent nowhere" in p for p in C.map_problems(m)))

    def test_screen_reader_sits_with_the_other_readers(self):
        self.assertIn("Your screen", self.names("library"))
        self.assertNotIn("Your screen", self.names("settings"))


class Check(unittest.TestCase):
    def test_repo_passes(self):
        self.assertEqual(C.main([]), 0)

    def test_page_with_no_features_fails(self):
        m = B.build()
        m["pages"][0]["features"] = []
        self.assertTrue(any("no features" in p for p in C.map_problems(m)))

    def test_out_of_date_file_fails(self):
        tmp = tempfile.mkdtemp()
        try:
            out = os.path.join(tmp, "feature_map.json")
            shutil.copy(B.OUT, out)
            m = json.load(open(out, encoding="utf-8"))
            m["pages"][0]["features"].pop()
            open(out, "w", encoding="utf-8").write(B.dump(m))
            with mock.patch.object(B, "OUT", out), mock.patch("builtins.print"):
                self.assertEqual(C.main([]), 1)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_item_without_a_home_fails(self):
        m = B.build()
        items = [{"id": "a", "status": "Backlog", "feature": "ledger"}, {"id": "b", "status": "New", "feature": "gone"}]
        self.assertEqual(C.item_problems(items, m), ["item b: feature gone is not on the map"])

    def test_page_keys_and_other_keys_have_a_home(self):
        m = B.build()
        items = [{"id": k, "status": "Backlog", "feature": k} for k in ("settings", "mapprofit", "overlay", "themes", "tos")]
        self.assertEqual(C.item_problems(items, m), [])
        self.assertEqual(m["aliases"]["mapprofit"], "mp")

    def test_unknown_status_is_its_own_branch(self):
        b = C.branches([{"status": "Backlog"}, {"status": "Odd"}, {"status": "Testing"}])
        self.assertEqual(b["Odd"], 1)
        self.assertEqual(sum(b.values()), 3)
        self.assertNotIn("Unsorted", b)
        self.assertEqual(list(b)[:12], C.STATUSES)

    def test_audit_reads_passed_rows_only(self):
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "audit.md")
            open(p, "w", encoding="utf-8").write("id | item | result | new status\n---|---|---|---\n"
                                                  "i1 | x | passed r1 step 2 | Testing\n"
                                                  "i2 | y | failed r1 step 3 | Testing\n")
            self.assertEqual(B.read_audit([p]), {"i1"})
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_page_files_checked(self):
        tmp = tempfile.mkdtemp()
        try:
            open(os.path.join(tmp, "tree.html"), "w").write('<div>Unsorted</div>')
            got = C.page_problems(tmp)
            self.assertIn("tree.html: a catch-all branch", got)
            self.assertIn("counts.js: no places, branches or selfTest", got)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class PlacedByTheApp(unittest.TestCase):
    """A63, owner 13 Dec: the Roadmap Map groups items by the app's sidebar groups and pages, never by hand."""
    PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "roadmap_page")

    def page(self, **change):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        for n in ("counts.js", "index.html", "tree.html"):
            shutil.copy(os.path.join(self.PAGE, n), os.path.join(tmp, n))
        shutil.copy(B.OUT, os.path.join(tmp, "feature_map.json"))     # the copy the artifact must carry
        for n, (old, new) in change.items():
            f = os.path.join(tmp, {"tree_html": "tree.html", "index_html": "index.html",
                                   "feature_map_json": "feature_map.json"}[n])
            open(f, "w", encoding="utf-8").write(open(f, encoding="utf-8").read().replace(old, new))
        return tmp

    def test_the_page_as_published_passes(self):
        self.assertEqual(C.page_problems(self.page()), [])

    def test_a_stale_feature_map_copy_fails(self):
        tmp = self.page()
        m = json.load(open(os.path.join(tmp, "feature_map.json"), encoding="utf-8"))
        m["pages"] = m["pages"][:-1]
        json.dump(m, open(os.path.join(tmp, "feature_map.json"), "w", encoding="utf-8"))
        self.assertIn("feature_map.json: the artifact's copy differs from tools/feature_map.json", C.page_problems(tmp))

    def test_a_map_by_status_fails(self):
        got = C.page_problems(self.page(tree_html=("SOE2C.places(DOCS,FM).order", "SOE2C.branches(DOCS).order")))
        self.assertIn("tree.html: the Map isn't grouped by the app's pages", got)

    def test_items_are_all_placed(self):
        items = [{"id": "a", "status": "Backlog", "feature": "ledger", "text": "x"},
                 {"id": "b", "status": "New", "feature": "", "text": "Game Search: a filter"},
                 {"id": "c", "status": "New", "feature": "", "text": "CI on every PR"}]
        got, counts = C.place_items(items, self.page())
        self.assertEqual(got, [])
        self.assertEqual(counts["Project"], 1)
        self.assertEqual(sum(counts.values()), 3)

    def test_a_renamed_group_in_the_copy_fails(self):
        got = C.page_problems(self.page(feature_map_json=('"g": "Trade"', '"g": "Made Up"')))
        self.assertIn("feature_map.json: the artifact's copy differs from tools/feature_map.json", got)


if __name__ == "__main__":
    unittest.main()
