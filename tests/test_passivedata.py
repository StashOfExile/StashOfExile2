"""Passives in Game Search, A125: tools/build_passivedata.py reads Path of Building's passive tree into
data/passivedata.json, and tools/gamedb_passives.py turns it into gamedb.json rows in five categories.

    python3.12 -m unittest tests.test_passivedata

The fixture, tests/fixtures/passive_tree_fixture.json, is 41 nodes cut from PoB's tree 1_0: every kind, the Oracle
lock, a class option, a campaign node, a choice node and the small passive fold."""
import json
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-passives-test-")
for _k in ("HOME", "APPDATA", "USERPROFILE"):
    os.environ[_k] = HOME
os.environ["SOE2_GAMEDB_KEEP_HOME"] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import build_passivedata as BP                             # noqa: E402
import gamedb_passives as GP                               # noqa: E402
from soe2 import names                                     # noqa: E402
from soe2.core import datafiles                            # noqa: E402

FIXTURE = os.path.join(ROOT, "tests", "fixtures", "passive_tree_fixture.json")


def fixture():
    with open(FIXTURE, encoding="utf-8") as f:
        return BP.build(json.load(f), "1_0", source="fixture")


def by_name(rows, name):
    return [r for r in rows if r["name"] == name]


def props(row):
    return dict(row["props"])


class Nodes(unittest.TestCase):
    """build_passivedata: one record per node with stats, the picture-only ones left out."""

    @classmethod
    def setUpClass(cls):
        cls.d = fixture()
        cls.nodes = {n["id"]: n for n in cls.d["nodes"]}

    def test_masteries_sockets_and_class_starts_are_left_out(self):
        for skip in (2733, 240, 344, 50459):
            self.assertNotIn(skip, self.nodes)

    def test_kinds(self):
        self.assertEqual(self.nodes[52]["kind"], "keystone")
        self.assertEqual(self.nodes[10048]["kind"], "notable")
        self.assertEqual(self.nodes[7753]["kind"], "campaign")
        self.assertEqual(self.nodes[42761]["kind"], "asc_start")
        self.assertEqual(self.nodes[38813]["kind"], "asc_notable")
        self.assertEqual(self.nodes[97]["kind"], "passive")

    def test_devotion_to_the_king_is_a_ritualist_notable(self):
        n = self.nodes[38813]
        self.assertEqual((n["name"], n["class"], n["asc"]), ("Devotion to the King", "Huntress", "Ritualist"))
        self.assertEqual(n["stats"], ["Grants Skill: Queen's Procession"])

    def test_the_unseen_path_locks_its_nodes(self):
        hid = [n for n in self.d["nodes"] if n.get("hidden")]
        self.assertEqual({n["id"] for n in hid} >= {479, 483}, True)
        for n in hid:
            self.assertEqual(n["hidden"], {"node": "The Unseen Path", "class": "Druid", "asc": "Oracle"})
        self.assertEqual(self.d["counts"]["hidden"], 5, "Hidden Forms, 483, 2 Life Costs and a mastery")
        self.assertEqual(self.d["counts"]["hidden_mastery"], 1)

    def test_the_unseen_path_says_how_many_it_reveals(self):
        self.assertEqual(self.nodes[5571]["reveals"], 5)
        self.assertEqual(self.nodes[16433]["choices"], ["Path of the Sorceress"])

    def test_counts_are_the_trees_own(self):
        c = self.d["counts"]
        kept = {k: sum(1 for n in self.d["nodes"] if n["kind"] == k) for k in BP.KINDS}
        self.assertEqual(c["kinds"], kept)
        self.assertEqual(c["mastery"], 2)

    def test_lich_nodes_carry_abyssal_lich(self):
        n = next(n for n in self.d["nodes"] if n["name"] == "Incessant Cacophony")
        self.assertEqual(n["asc_also"], ["Abyssal Lich"])


class Rows(unittest.TestCase):
    """gamedb_passives: the rows Game Search shows."""

    @classmethod
    def setUpClass(cls):
        cls.rows = GP.rows(fixture())

    def test_five_categories_from_the_one_name_list(self):
        self.assertEqual(GP.GROUPS, names.PASSIVE_GROUPS)
        self.assertEqual(names.PASSIVE_GROUPS, ("Passives", "Notable Passives", "Keystones", "Ascendancy Passives",
                                                "Campaign Passives"))
        self.assertTrue(set(names.PASSIVE_GROUPS) <= set(names.GAME_SEARCH_GROUPS))
        self.assertEqual({r["group"] for r in self.rows}, set(names.PASSIVE_GROUPS))

    def test_ids_are_unique(self):
        ids = [r["id"] for r in self.rows]
        self.assertEqual(len(ids), len(set(ids)))

    def test_small_passives_fold_to_distinct_rows(self):
        mana = by_name(self.rows, "Mana Regeneration")
        self.assertEqual(len(mana), 1)
        self.assertEqual(props(mana[0])["On the tree"], "3")

    def test_hidden_small_passives_fold_apart_from_the_rest(self):
        life = by_name(self.rows, "Life Costs and Chaos Damage")
        self.assertEqual(len(life), 1)
        p = props(life[0])
        self.assertEqual((p["Hidden"], p["On the tree"], p["Class"], p["Ascendancy"]), ("Yes", "2", "Druid", "Oracle"))
        self.assertEqual(p["Reached by"], "Allocate The Unseen Path as Oracle")
        self.assertIn("hidden", life[0]["tags"])
        self.assertIn("the unseen path", life[0]["tags"])

    def test_devotion_to_the_king_row(self):
        r = by_name(self.rows, "Devotion to the King")[0]
        self.assertEqual((r["group"], r["class"]), ("Ascendancy Passives", "Huntress | Ritualist"))
        self.assertEqual(r["id"], "passive/38813")
        self.assertIn("ritualist", r["tags"])
        self.assertIn("Grants Skill: Queen's Procession", r["lines"])

    def test_notables_keep_their_recipe(self):
        r = by_name(self.rows, "Greatsword")[0]
        self.assertEqual(r["group"], "Notable Passives")
        self.assertTrue(props(r)["Anoint recipe"])

    def test_class_variant_is_its_own_row(self):
        r = by_name(self.rows, "Attack Damage")
        self.assertEqual(len(r), 1)
        p = props(r[0])
        self.assertEqual((r[0]["class"], p["Class"]), ("Duelist", "Duelist"))
        self.assertEqual(p["Reached by"], "Replaces Projectile Damage for Duelist")
        self.assertEqual(len(by_name(self.rows, "Attack Speed")), 1, "a variant that changes nothing adds no row")

    def test_choices(self):
        self.assertEqual(props(by_name(self.rows, "Strength")[0])["Reached by"], "One choice of: Attribute")
        self.assertEqual(props(by_name(self.rows, "Redblade")[0])["Reached by"], "One choice of: Lessons in War")
        self.assertEqual(props(by_name(self.rows, "Path of the Sorceress")[0])["Reached by"],
                         "One choice of: Path Seeker")
        picks = [r for r in self.rows if props(r).get("Reached by") == "Pick Redblade at Lessons in War"]
        self.assertEqual(len(picks), 1)

    def test_campaign_and_locked_nodes(self):
        u = by_name(self.rows, "Uhtred's Boon")[0]
        self.assertEqual((u["group"], props(u)["Reached by"]), ("Campaign Passives", "Campaign reward"))
        self.assertTrue(by_name(self.rows, "Strength Tattoo of Ngamahu"))
        a = by_name(self.rows, "Ambush Damage")[0]
        self.assertTrue(props(a)["Reached by"].startswith("Needs one of: "))

    def test_ascendancy_rows_sorted_class_ascendancy_start_notables_small(self):
        asc = [r for r in self.rows if r["group"] == "Ascendancy Passives"]
        order = [GP.asc_sort_key(r) for r in asc]
        self.assertEqual(order, sorted(order))
        rit = [r["name"] for r in asc if r["class"] == "Huntress | Ritualist"]
        self.assertEqual(rit[0], "Ritualist")

    def test_abyssal_lich_is_named_on_lich_rows(self):
        r = by_name(self.rows, "Incessant Cacophony")[0]
        self.assertEqual(props(r)["Ascendancy"], "Lich, Abyssal Lich")


class RealData(unittest.TestCase):
    """data/passivedata.json, built from PoB, and the rows it puts in gamedb.json."""

    @classmethod
    def setUpClass(cls):
        with open(datafiles.repo_file(ROOT, "passivedata.json"), encoding="utf-8") as f:
            cls.d = json.load(f)
        with open(datafiles.repo_file(ROOT, "gamedb.json"), encoding="utf-8") as f:
            cls.db = [r for r in json.load(f)["rows"] if r["group"] in names.PASSIVE_GROUPS]

    def test_it_lives_in_data_and_is_not_packed(self):
        self.assertEqual(datafiles.repo_path("passivedata.json"), "data/passivedata.json")
        self.assertNotIn("passivedata.json", datafiles.PACKED)
        self.assertNotIn("passivedata.json", datafiles.GAME_DATA)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "passivedata.json")), "no new file in the top folder")

    def test_counts_match_pob(self):
        c = self.d["counts"]
        kept = {k: sum(1 for n in self.d["nodes"] if n["kind"] == k) for k in BP.KINDS}
        self.assertEqual(c["kinds"], kept)
        self.assertEqual(c["kinds"]["keystone"], 38)
        self.assertAlmostEqual(c["kinds"]["notable"], 1066, delta=40)            # (a patch adds a few)
        self.assertAlmostEqual(sum(v for k, v in c["kinds"].items() if k.startswith("asc_")), 509, delta=6)
        on_tree = sum(int(props(r).get("On the tree", "1")) for r in self.db if r["group"] == "Passives"
                      and not props(r).get("Reached by", "").startswith(("One choice of", "Replaces")))
        self.assertEqual(on_tree, c["kinds"]["passive"])
        self.assertEqual(sum(1 for r in self.db if r["group"] == "Keystones"), 38)

    def test_the_unseen_path_reveals_197(self):
        self.assertEqual(self.d["counts"]["hidden"], 197)
        hid = [n for n in self.d["nodes"] if n.get("hidden")]
        self.assertEqual(len(hid) + self.d["counts"]["hidden_mastery"], 197)
        rows = [r for r in self.db if props(r).get("Hidden") == "Yes"]
        own = [r for r in rows if props(r)["Reached by"] == "Allocate The Unseen Path as Oracle"]
        self.assertEqual(sum(int(props(r).get("On the tree", "1")) for r in own), len(hid))
        self.assertTrue(all(props(r)["Reached by"].startswith(("Allocate The Unseen", "Replaces", "One choice"))
                            for r in rows))

    def test_the_unseen_path_card_says_197(self):
        r = next(r for r in self.db if r["id"] == "passive/5571")
        self.assertEqual(props(r)["Reveals"], "197 nodes")

    def test_devotion_to_the_king(self):
        r = [r for r in self.db if r["id"] == "passive/38813"]
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0]["name"], r[0]["class"]), ("Devotion to the King", "Huntress | Ritualist"))


if __name__ == "__main__":
    unittest.main()
