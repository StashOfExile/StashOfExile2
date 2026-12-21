"""r191 owner, step 27: the Jade Isles showed as a citadel in Map Library. tools/build_mapdata.py names a citadel
by its name, and mapdata.json is rebuilt from it.

    python3.12 -m unittest tests.test_mapdata_kinds_r191"""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import build_mapdata as B  # noqa: E402


def area(i, name, tags=("map",), level=80):
    return {"id": i, "name": name, "tags": list(tags), "area_level": level}


class Rule(unittest.TestCase):
    def test_jade_isles_is_a_unique_map(self):
        self.assertEqual(B.kind_of(area("MapUberBoss_JadeCitadel", "The Jade Isles", level=65)), "Unique map")

    def test_citadels_stay_citadels(self):
        for i, n in (("MapUberBoss_IronCitadel", "The Iron Citadel"), ("MapUberBoss_CopperCitadel",
                                                                       "The Copper Citadel")):
            self.assertEqual(B.kind_of(area(i, n)), "Citadel")

    def test_pinnacle_unchanged(self):
        self.assertEqual(B.kind_of(area("MapUberBoss_Monolith", "The Burning Monolith", ("map", "pinnacle_boss"), 74)),
                         "Pinnacle")


class Data(unittest.TestCase):
    def test_built_file_agrees(self):
        with open(os.path.join(ROOT, "data", "mapdata.json"), encoding="utf-8") as f:
            areas = json.load(f)["areas"]
        self.assertEqual(areas["MapUberBoss_JadeCitadel"]["kind"], "Unique map")
        cit = sorted({v["name"] for v in areas.values() if v["kind"] == "Citadel"})   # 1.0 adds a quest Copper Citadel
        self.assertEqual(cit, ["The Copper Citadel", "The Iron Citadel", "The Stone Citadel"])

    def test_game_search_keeps_the_jade_isles(self):
        with open(os.path.join(ROOT, "data", "gamedb.json"), encoding="utf-8") as f:
            rows = json.load(f)["rows"]
        jade = [r for r in rows if r["name"] == "The Jade Isles"]
        self.assertEqual([(r["class"], r["group"]) for r in jade], [("Unique map", "Pinnacles & Areas")])


if __name__ == "__main__":
    unittest.main()
