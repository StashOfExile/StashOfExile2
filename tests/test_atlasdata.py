"""Atlas Passives in Game Search: tools/build_atlasdata.py reads RePoE's Atlas.json into data/atlasdata.json, and
tools/gamedb_atlas.py turns it into gamedb.json rows in one category.

    python3.12 -m unittest tests.test_atlasdata

The fixture, tests/fixtures/atlas_tree_fixture.json, is 9 nodes cut from RePoE's Atlas.json 1.0.0.5.3: two start
nodes, a keystone, a notable and a small node of the Atlas tree, an Expedition keystone and three copies of a Ritual
small node."""
import json
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-atlasdata-test-")
for _k in ("HOME", "APPDATA", "USERPROFILE"):
    os.environ[_k] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import build_atlasdata as BA                               # noqa: E402
import gamedb_atlas as GA                                  # noqa: E402
from soe2 import names                                     # noqa: E402
from soe2.core import datafiles                            # noqa: E402

FIXTURE = os.path.join(ROOT, "tests", "fixtures", "atlas_tree_fixture.json")


def fixture():
    with open(FIXTURE, encoding="utf-8") as f:
        return BA.build(json.load(f), "1.0.0.5.3", source="fixture")


class Nodes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = fixture()
        cls.by = {n["id"]: n for n in cls.d["nodes"]}

    def test_counts_match_the_source(self):
        self.assertEqual(self.d["counts"]["source_nodes"], 9)
        self.assertEqual(self.d["counts"]["starts"], 2)
        self.assertEqual(len(self.d["nodes"]), 9 - 2)                # every node but the starts
        self.assertEqual(self.d["counts"]["kinds"], {"passive": 4, "notable": 1, "keystone": 2})

    def test_kind_tree_and_clean_text(self):
        n = self.by[717]
        self.assertEqual((n["name"], n["kind"], n["tree"]), ("Grass Mastery", "keystone", "Atlas"))
        self.assertEqual(n["stats"], ["Select a bonus within Grass Areas"])
        self.assertEqual(self.by[182]["tree"], "Expedition")
        self.assertTrue(all("[" not in s for r in self.d["nodes"] for s in r["stats"]))

    def test_a_wrapped_stat_is_one_line(self):
        eons = next(n for n in self.d["nodes"] if n["name"] == "Eons of Domination")
        self.assertTrue(all("\n" not in s for s in eons["stats"]))


class Rows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = GA.rows(fixture())

    def test_small_nodes_of_one_name_and_stats_fold(self):
        tribute = [r for r in self.rows if r["name"] == "Increased Tribute"]
        self.assertEqual(len(tribute), 1)
        self.assertEqual(dict(tribute[0]["props"])["On the tree"], "3")
        self.assertEqual(tribute[0]["class"], "Ritual Tree")
        self.assertEqual(len(self.rows), 7 - 2)

    def test_sample_row(self):
        r = next(r for r in self.rows if r["name"] == "Grass Mastery")
        self.assertEqual(r["id"], "atlas/717")
        self.assertEqual(r["group"], names.ATLAS_GROUP)
        self.assertEqual(r["class"], "Atlas Tree")
        self.assertEqual(r["lines"], ["Select a bonus within Grass Areas"])
        self.assertEqual(dict(r["props"]), {"Kind": "Keystone"})
        self.assertEqual(r["text"], "Select a bonus within Grass Areas | Kind: Keystone")

    def test_the_atlas_tree_comes_first(self):
        self.assertEqual(self.rows[0]["class"], "Atlas Tree")
        self.assertEqual(self.rows[-1]["class"], "Expedition Tree")


class Shipped(unittest.TestCase):
    """The file in data/ and the rows in gamedb.json agree, node for node."""

    @classmethod
    def setUpClass(cls):
        with open(datafiles.repo_file(ROOT, "atlasdata.json"), encoding="utf-8") as f:
            cls.ad = json.load(f)
        with open(datafiles.repo_file(ROOT, "gamedb.json"), encoding="utf-8") as f:
            cls.db = [r for r in json.load(f)["rows"] if r["group"] == names.ATLAS_GROUP]

    def test_data_only_and_never_packed(self):
        self.assertIn("atlasdata.json", datafiles.DATA_ONLY)
        self.assertNotIn("atlasdata.json", datafiles.SHIPPED)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "atlasdata.json")))

    def test_every_node_has_a_row(self):
        c = self.ad["counts"]
        self.assertEqual(len(self.ad["nodes"]), c["source_nodes"] - c["starts"])
        self.assertEqual(sum(c["trees"].values()), len(self.ad["nodes"]))
        on_tree = sum(int(dict(r["props"]).get("On the tree", "1")) for r in self.db if not r.get("gone"))
        self.assertEqual(on_tree, len(self.ad["nodes"]))

    def test_every_tree_is_there(self):
        got = {r["class"] for r in self.db}
        self.assertEqual(got, {f"{t} Tree" for t in self.ad["trees"]})

    def test_rows_are_current(self):
        self.assertEqual([r for r in self.db if not r.get("gone")], GA.rows(self.ad))


if __name__ == "__main__":
    unittest.main()
