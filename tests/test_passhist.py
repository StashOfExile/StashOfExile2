"""Owner, 22 Dec 2026: passive history, so a notable can be compared between leagues. soe2/core/passhist.py builds
each passive's lines per game version from Path of Building's trees; only nodes that changed are kept."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core import passhist as PH  # noqa: E402


def rec(i, name, kind, *stats):
    return {"id": i, "name": name, "kind": kind, "stats": list(stats)}


T01 = [rec(1, "Heavy Blade", "notable", "20% increased Attack Damage"),
       rec(2, "Old Ways", "notable", "10% increased Mana Regeneration Rate"),
       rec(3, "Iron Will", "keystone", "Strength's Damage bonus applies to Spell Damage"),
       rec(4, "Steady", "notable", "5% increased Armour")]
T05 = [rec(1, "Heavy Blade", "notable", "25% increased Attack Damage"),
       rec(2, "Old Ways", "notable", "10% increased Mana Regeneration Rate"),
       rec(3, "Iron Will", "keystone", "Strength's Damage bonus applies to Spell Damage"),
       rec(4, "Steady", "notable", "5% increased Armour"),
       rec(7, "Tide", "asc_notable", "Gain 10 Rage on Hit")]
T10 = [rec(1, "Heavy Blade", "notable", "30% increased Attack Damage", "5% increased Attack Speed"),
       rec(3, "Iron Will", "keystone", "Strength's Damage bonus applies to Spell Damage at 50% of its value"),
       rec(4, "Steady", "notable", "5% increased Armour"),
       rec(7, "Tide", "asc_notable", "Gain 12 Rage on Hit"),
       rec(9, "Fresh Start", "notable", "10% increased Life Regeneration rate"),
       rec(11, "Moved Along", "notable", "5% increased Armour"),
       rec(2, "New Name", "notable", "8% increased Evasion")]
TREES = [("0_1", T01), ("0_5", T05), ("1_0", T10)]
NEWEST = "1.0.0.2.4"


class Build(unittest.TestCase):
    def setUp(self):
        self.h = PH.build(TREES, group_of=lambda k: k, class_of=lambda k: k)

    def at(self, key, patch, now=None):
        return PH.lines_at(self.h, key, now, patch, NEWEST)

    def test_tree_folder_is_its_patch(self):
        self.assertEqual(PH.tree_patch("0_1"), "0.1.0")
        self.assertEqual(PH.tree_patch("1_0"), "1.0.0")
        self.assertEqual(self.h["trees"], {"0_1": "0.1.0", "0_5": "0.5.0", "1_0": "1.0.0"})

    def test_a_changed_notable_has_each_patch_lines(self):
        self.assertEqual(self.at("passive/1", "0.1.0"), ["20% increased Attack Damage"])
        self.assertEqual(self.at("passive/1", "0.5.5.10"), ["25% increased Attack Damage"])
        self.assertEqual(self.at("passive/1", NEWEST), ["30% increased Attack Damage", "5% increased Attack Speed"])

    def test_only_changed_nodes_are_kept(self):
        self.assertNotIn("passive/4", self.h["nodes"])
        self.assertEqual(self.at("passive/4", "0.1.0", ["5% increased Armour"]), ["5% increased Armour"])

    def test_a_new_notable_has_no_lines_before(self):
        e = self.h["nodes"]["passive/9"]
        self.assertEqual(e["new"], "1.0.0")
        self.assertEqual(self.at("passive/9", "0.5.5.10"), [])
        self.assertEqual(self.at("passive/9", NEWEST), ["10% increased Life Regeneration rate"])

    def test_an_ascendancy_notable_new_in_0_5(self):
        self.assertEqual(self.at("passive/7", "0.1.0"), [])
        self.assertEqual(self.at("passive/7", "0.5.5.10"), ["Gain 10 Rage on Hit"])
        self.assertEqual(self.at("passive/7", NEWEST), ["Gain 12 Rage on Hit"])

    def test_a_keystone_compares(self):
        self.assertEqual(self.at("passive/3", "0.5.5.10"), ["Strength's Damage bonus applies to Spell Damage"])

    def test_a_renamed_node_is_a_gone_one_and_a_new_one(self):
        gone = [k for k, e in self.h["nodes"].items() if e.get("gone")]
        self.assertEqual([self.h["nodes"][k]["name"] for k in gone], ["Old Ways"])
        self.assertEqual(self.h["nodes"][gone[0]]["gone"], "1.0.0")
        self.assertEqual(self.at(gone[0], "0.5.5.10"), ["10% increased Mana Regeneration Rate"])
        self.assertEqual(self.at(gone[0], NEWEST), [])
        self.assertEqual(self.h["nodes"]["passive/2"]["name"], "New Name")
        self.assertEqual(self.h["nodes"]["passive/2"]["new"], "1.0.0")

    def test_a_node_that_moved_keeps_its_history(self):
        h = PH.build([("0_5", [rec(5, "Wanderer", "notable", "4% increased Speed")]),
                      ("1_0", [rec(6, "Wanderer", "notable", "5% increased Speed")])])
        self.assertEqual(list(h["nodes"]), ["passive/6"])
        self.assertEqual(PH.lines_at(h, "passive/6", None, "0.5.0", NEWEST), ["4% increased Speed"])

    def test_untracked_rows_have_no_history(self):
        self.assertIsNone(self.at("passive/1/witch", "0.1.0", ["x"]))
        self.assertIsNone(PH.lines_at({}, "passive/1", ["x"], "0.1.0", NEWEST))

    def test_changes_between_two_patches(self):
        got = {c["key"]: c["status"] for c in PH.changes(self.h, "0.5.5.10", NEWEST, NEWEST)}
        self.assertEqual(got, {"passive/1": "Changed", "passive/3": "Changed", "passive/7": "Changed",
                               "passive/9": "New", "passive/11": "New", "passive/2": "New"})
        gone = PH.gone(self.h, "0.5.5.10", NEWEST, NEWEST)
        self.assertEqual([g["name"] for g in gone], ["Old Ways"])
        self.assertEqual(gone[0]["lines"], ["10% increased Mana Regeneration Rate"])

    def test_small_passive_rows_follow_their_nodes(self):
        small = [rec(20, "Strength", "passive", "+8 to Strength"), rec(21, "Strength", "passive", "+8 to Strength")]
        now = [rec(20, "Strength", "passive", "+10 to Strength"), rec(21, "Strength", "passive", "+10 to Strength")]
        h = PH.build([("0_5", small), ("1_0", now)], folds={"passive/small/strength/ab": [20, 21]})
        self.assertEqual(PH.lines_at(h, "passive/small/strength/ab", None, "0.5.0", NEWEST), ["+8 to Strength"])
        self.assertNotIn("passive/20", h["nodes"])

    def test_gone_small_passives_of_one_name_are_one_entry(self):
        old = [rec(30, "Blind Chance", "passive", "5% chance to Blind"),
               rec(31, "Blind Chance", "passive", "5% chance to Blind"),
               rec(32, "Blind Chance", "passive", "8% chance to Blind"), rec(1, "Heavy Blade", "notable", "x")]
        h = PH.build([("0_5", old), ("1_0", [rec(1, "Heavy Blade", "notable", "x")])])
        (e,) = h["nodes"].values()
        self.assertEqual((e["name"], e["versions"]["Pre 1.0.0"]), ("Blind Chance", ["5% chance to Blind"]))

    def test_same_input_same_output(self):
        self.assertEqual(PH.build(TREES), PH.build(TREES))


GROUP = {"notable": "Notable Passives", "keystone": "Keystones", "asc_notable": "Ascendancy Passives"}
WORD = {"notable": "Notable", "keystone": "Keystone", "asc_notable": "Ascendancy Notable"}


class GameSearch(unittest.TestCase):
    """gamesnap reads the history from the newest snapshot, for Compare, Changed in and Removed in."""

    def setUp(self):
        import gzip
        import json
        import shutil
        import tempfile
        from soe2 import gamesnap
        self.dir = tempfile.mkdtemp(prefix="passhist-")
        self.addCleanup(shutil.rmtree, self.dir)
        self.gs = gamesnap
        gamesnap.reset()
        self.addCleanup(gamesnap.reset)
        old = {"game_version": "0.5.5.10", "uniques": {}, "gems": {}, "mods": {}}
        new = dict(old, game_version=NEWEST, passives=PH.build(TREES, group_of=GROUP.get, class_of=WORD.get))
        for snap in (old, new):
            with gzip.open(os.path.join(self.dir, f"poe2-{snap['game_version']}.json.gz"), "wt") as f:
                json.dump(snap, f)

    def row(self, i, name, group, lines):
        return {"n": name, "g": group, "id": f"passive/{i}", "db": True, "lines": lines}

    def test_compare_lines_on_each_side(self):
        r = self.row(1, "Heavy Blade", "Notable Passives", ["30% increased Attack Damage", "5% increased Attack Speed"])
        self.assertEqual(self.gs.lines_at(r, "0.5.5.10", self.dir), ["25% increased Attack Damage"])
        self.assertEqual(self.gs.lines_at(r, NEWEST, self.dir), r["lines"])

    def test_a_keystone_and_an_ascendancy_notable(self):
        k = self.row(3, "Iron Will", "Keystones", ["x"])
        a = self.row(7, "Tide", "Ascendancy Passives", ["Gain 12 Rage on Hit"])
        self.assertEqual(self.gs.lines_at(k, "0.5.5.10", self.dir), ["Strength's Damage bonus applies to Spell Damage"])
        self.assertEqual(self.gs.lines_at(a, "0.5.5.10", self.dir), ["Gain 10 Rage on Hit"])

    def test_an_unchanged_notable_is_the_same_on_both_sides(self):
        r = self.row(4, "Steady", "Notable Passives", ["5% increased Armour"])
        self.assertEqual(self.gs.lines_at(r, "0.1.0", self.dir), ["5% increased Armour"])

    def test_changed_in_holds_changed_and_new_passives(self):
        rows = {r["n"]: r for r in self.gs.change_rows(path=self.dir) if r.get("of") in GROUP.values()}
        self.assertEqual(rows["Heavy Blade"]["chg_status"], "Changed")
        self.assertEqual(rows["Heavy Blade"]["id"], "passive/1")
        self.assertIn(("changed", "30% increased Attack Damage", "25% increased Attack Damage"),
                      rows["Heavy Blade"]["chg"])
        self.assertEqual(rows["Fresh Start"]["chg_status"], "New")
        self.assertEqual(rows["Fresh Start"]["chg"], [("new", "10% increased Life Regeneration rate", "")])
        self.assertEqual(rows["Tide"]["c"], "Ascendancy Notable")

    def test_a_gone_notable_is_in_removed_in_with_its_old_lines(self):
        rows, _review, _renamed = self.gs.removed_rows(path=self.dir)
        (r,) = [r for r in rows if r["n"] == "Old Ways"]
        self.assertEqual((r["g"], r["of"], r["k"]), ("Removed in 1.0", "Notable Passives", "removed"))
        self.assertIn("mana regeneration", r["lt"])
        self.assertEqual(self.gs.lines_at(r, "0.5.5.10", self.dir), ["10% increased Mana Regeneration Rate"])
        self.assertEqual(self.gs.lines_at(r, NEWEST, self.dir), [])

    def test_changes_view_chips_name_new_and_gone_passives(self):
        from soe2.core import patchcards
        pair = ("0.5.5.10", NEWEST)
        new, gone = patchcards.chips(pair, path=self.dir)
        self.assertIn("Fresh Start", new)
        self.assertIn("Old Ways", gone)
        self.assertEqual(patchcards.chip_kinds(pair, path=self.dir)["Old Ways"], "passive")
        cards = patchcards.cards(self.gs.change_rows(path=self.dir))
        self.assertIn("Heavy Blade", [c["n"] for c in cards])

    def test_a_change_row_finds_its_own_node_by_id(self):
        from soe2.core import gs_merge
        a = {"n": "Careful Planning", "g": "Notable Passives", "id": "passive/5", "db": True, "t": "a"}
        b = {"n": "Careful Planning", "g": "Notable Passives", "id": "passive/6", "db": True, "t": "b"}
        chg = {"n": "Careful Planning", "g": "Changed in 1.0", "of": "Notable Passives", "id": "passive/6", "t": "",
               "chg": [], "labels": ("x", "y")}
        rows, _changes = gs_merge.merge([chg, a, b])
        self.assertEqual([r["id"] for r in rows if "Changed in 1.0" in (r.get("also") or ())], ["passive/6"])

    def compare(self, row, on=True, a=NEWEST, b="0.5.5.10"):
        from unittest import mock
        from soe2.pages import gs_tabs as GT
        page = GT.GameSearchTabs.__new__(GT.GameSearchTabs)
        page.gs_patches = [NEWEST, "0.5.5.10"]
        real = self.gs.lines_at
        with mock.patch.object(self.gs, "lines_at", lambda r, v: real(r, v, self.dir)), \
                mock.patch.object(self.gs, "label", lambda v: f"L {v}"):
            return page._gs_pv_make(row, a, b, on)

    def test_side_by_side_marks_each_line(self):
        r = self.row(1, "Heavy Blade", "Notable Passives", ["30% increased Attack Damage", "5% increased Attack Speed"])
        view = self.compare(r)
        self.assertEqual(view["heads"], ("L 0.5.5.10", "L " + NEWEST))
        self.assertEqual(view["rows"], [("changed", "25% increased Attack Damage", "30% increased Attack Damage"),
                                        ("added", "", "5% increased Attack Speed")])
        fresh = self.compare(self.row(9, "Fresh Start", "Notable Passives", ["10% increased Life Regeneration rate"]))
        self.assertEqual([k for k, _a, _b in fresh["rows"]], ["added"])

    def test_a_class_variant_row_says_there_is_no_data(self):
        from soe2.pages.gs_tabs import NO_DATA
        r = dict(self.row(1, "Heavy Blade", "Notable Passives", ["x"]), id="passive/1/witch")
        self.assertEqual(self.compare(r), {"note": NO_DATA.format(patch="L 0.5.5.10")})

    def test_one_patch_shows_the_old_lines_and_a_new_node_as_it_is(self):
        r = self.row(1, "Heavy Blade", "Notable Passives", ["30% increased Attack Damage"])
        self.assertEqual(self.compare(r, on=False, a="0.5.5.10", b=NEWEST), {"lines": ["25% increased Attack Damage"]})
        fresh = self.row(9, "Fresh Start", "Notable Passives", ["10% increased Life Regeneration rate"])
        self.assertIsNone(self.compare(fresh, on=False, a="0.5.5.10", b=NEWEST))


class Shipped(unittest.TestCase):
    """The newest snapshot's history, built from Path of Building's trees 0_1 to 1_0."""

    @classmethod
    def setUpClass(cls):
        import json
        from soe2 import gamesnap
        cls.gs, cls.snaps = gamesnap, os.path.join(ROOT, "snapshots")
        gamesnap.reset()
        with open(os.path.join(ROOT, "data", "gamedb.json"), encoding="utf-8") as f:
            cls.db = {r["id"]: r for r in json.load(f)["rows"]}

    @classmethod
    def tearDownClass(cls):
        cls.gs.reset()

    def row(self, name, group):
        (r,) = [r for r in self.db.values() if r["name"] == name and r["group"] == group]
        return {"n": r["name"], "g": r["group"], "id": r["id"], "lines": r["lines"]}

    def sides(self, row):
        return self.gs.lines_at(row, "0.5.5.10", self.snaps), self.gs.lines_at(row, NEWEST, self.snaps)

    def test_a_notable_changed_in_1_0(self):
        old, new = self.sides(self.row("Acceleration", "Notable Passives"))
        self.assertEqual(old, ["3% increased Movement Speed", "10% increased Skill Speed"])
        self.assertEqual(new, ["3% increased Movement Speed", "6% increased Skill Speed"])

    def test_a_new_notable_is_added(self):
        old, new = self.sides(self.row("A Debt to Darkness", "Notable Passives"))
        self.assertEqual(old, [])
        self.assertEqual(new, ["+5 to Maximum Darkness", "20% increased Shade duration"])

    def test_a_keystone_and_an_ascendancy_notable(self):
        old, new = self.sides(self.row("Pain Attunement", "Keystones"))
        self.assertEqual(old, ["30% less Critical Damage Bonus when on Full Life",
                               "30% more Critical Damage Bonus when on Low Life"])
        self.assertNotEqual(old, new)
        old, new = self.sides(self.row("...and Protect me from Harm", "Ascendancy Passives"))
        self.assertIn("35% less Evasion Rating", old)
        self.assertIn("25% less Evasion Rating", new)

    def test_a_gone_notable_is_removed_and_findable(self):
        from soe2 import gamesearch
        gamesearch.forget()
        self.addCleanup(gamesearch.forget)
        hits = [r for r in gamesearch.search("ancestral conduits") if r["n"] == "Ancestral Conduits"]
        self.assertTrue(hits, "a gone notable stays findable")
        (r,) = [r for r in hits if str(r["g"]).startswith("Removed in ")]
        self.assertEqual(r["of"], "Notable Passives")
        self.assertEqual(self.gs.lines_at(r, "0.5.5.10", self.snaps),
                         ["12% increased Attack and Cast Speed if you've summoned a Totem Recently"])
        self.assertEqual(self.gs.lines_at(r, NEWEST, self.snaps), [])

    def test_counts_from_0_5_to_1_0(self):
        h = self.gs.passive_history(self.snaps)
        got = {}
        for c in PH.changes(h, "0.5.5.10", NEWEST, NEWEST) + PH.gone(h, "0.5.5.10", NEWEST, NEWEST):
            got[(c["kind"], c["status"])] = got.get((c["kind"], c["status"]), 0) + 1
        for word, about in (("Changed", 243), ("New", 156), ("Removed", 74)):                # (a patch changes a few)
            self.assertAlmostEqual(got[("notable", word)], about, delta=30)
        self.assertEqual((got[("keystone", "Changed")], got[("keystone", "New")], got[("keystone", "Removed")]),
                         (3, 6, 1))


if __name__ == "__main__":
    unittest.main()
