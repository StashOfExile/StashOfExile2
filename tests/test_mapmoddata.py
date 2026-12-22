"""Map Modifiers in Game Search: tools/build_mapmoddata.py reads RePoE's mods.json into data/mapmoddata.json, and
tools/gamedb_mapmods.py adds each waystone mod's tiers and what it adds to the waystone to its gamedb.json row.

    python3.12 -m unittest tests.test_mapmoddata

The fixture, tests/fixtures/map_mods_fixture.json, is 10 mods cut from RePoE's mods.json 1.0.0.5.3: the four tiers of
Infernal, the one tier of of Enduring and of Hexwarding, a Fleeting tier that only a unique map rolls and one that
waystones roll, a rare monster mod and an item mod."""
import json
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-mapmoddata-test-")
for _k in ("HOME", "APPDATA", "USERPROFILE"):
    os.environ[_k] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import build_mapmoddata as BM                              # noqa: E402
import gamedb_mapmods as GM                                # noqa: E402
from soe2 import names                                     # noqa: E402
from soe2.core import datafiles                            # noqa: E402

FIXTURE = os.path.join(ROOT, "tests", "fixtures", "map_mods_fixture.json")


def fixture():
    with open(FIXTURE, encoding="utf-8") as f:
        return BM.build(json.load(f), "1.0.0.5.3", source="fixture")


class Families(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = fixture()
        cls.by = {f["type"]: f for f in cls.d["mods"]}

    def test_counts_match_the_source(self):
        self.assertEqual(self.d["counts"], {"mods": 7, "families": 4, "sides": {"prefix": 2, "suffix": 2}})
        self.assertNotIn("MonsterHexproof", self.by)
        self.assertNotIn("IncreasedLife", self.by)
        self.assertEqual([t["id"] for t in self.by["MapMonsterSpeedIncrease"]["tiers"]], ["MapMonsterSpeedIncrease3"])

    def test_sample_family(self):
        f = self.by["MapMonsterDamageAsFire"]
        self.assertEqual((f["side"], f["name"]), ("prefix", "Infernal"))
        self.assertEqual(f["bonus"], ["15% more Waystones found in Area", "Monsters have 16% more Effectiveness"])
        self.assertEqual([t["band"] for t in f["tiers"]], ["map_key_low", "map_key_medium", "map_key_high",
                                                          "map_key_highest"])
        self.assertEqual(f["tiers"][2]["lines"], ["Monsters deal (15-19)% of Damage as Extra Fire"])

    def test_every_family_adds_waystones(self):
        for f in self.d["mods"]:
            self.assertTrue(any("more Waystones found in Area" in b for b in f["bonus"]), f["type"])


class RowParts(unittest.TestCase):
    def test_tiers_and_what_it_adds(self):
        d = {f["type"]: f for f in fixture()["mods"]}
        adds, tiers = GM.parts(d["MapMonsterDamageAsFire"])
        self.assertEqual(adds, ["15% more Waystones found in Area", "Monsters have 16% more Effectiveness"])
        self.assertEqual(tiers, [("Tiers 1-5", "5–9"), ("Tiers 6-10", "10–14"), ("Tiers 11-15", "15–19"),
                                 ("Tier 16", "20–24")])
        self.assertEqual(GM.parts(d["MapMonsterArmoured"])[1], [])      # one tier: the row's own range says it
        self.assertEqual(GM.parts(None), ([], []))


class Shipped(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(datafiles.repo_file(ROOT, "mapmoddata.json"), encoding="utf-8") as f:
            cls.md = json.load(f)
        with open(datafiles.repo_file(ROOT, "gamedb.json"), encoding="utf-8") as f:
            cls.db = [r for r in json.load(f)["rows"] if r["group"] == names.MAP_MODS_GROUP]

    def test_data_only_and_never_packed(self):
        self.assertIn("mapmoddata.json", datafiles.DATA_ONLY)
        self.assertNotIn("mapmoddata.json", datafiles.SHIPPED)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "mapmoddata.json")))

    def test_one_row_per_family(self):
        self.assertEqual(len(self.db), self.md["counts"]["families"])
        self.assertEqual(sum(len(f["tiers"]) for f in self.md["mods"]), self.md["counts"]["mods"])

    def test_sample_row(self):
        r = next(r for r in self.db if r["id"] == "waystone/mod/increased-monster-damage")
        self.assertEqual(r["name"], "(5—24)% increased Monster Damage")
        self.assertEqual(r["class"], "Waystone Prefix")
        self.assertIn("20% more Waystones found in Area", r["lines"])
        p = dict(r["props"])
        self.assertEqual((p["Mod name"], p["Tiers 1-5"], p["Tier 16"]), ("Painful", "5–9", "20–24"))

    def test_every_row_says_what_it_adds(self):
        for r in self.db:
            self.assertTrue(any("more Waystones found in Area" in ln for ln in r["lines"]), r["id"])


if __name__ == "__main__":
    unittest.main()
