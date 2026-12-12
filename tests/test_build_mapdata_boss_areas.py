"""The map list holds every area the boss data names, so Map Library never lists one of them as learned."""
import importlib.util
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("build_mapdata", os.path.join(ROOT, "tools", "build_mapdata.py"))
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)

# Shapes from RePoE 1.0.0.2.4 world_areas.json and tools/bossdata_src.json.
AREAS = {
    "MapCrypt": {"id": "MapCrypt", "name": "Crypt", "area_level": 65, "tags": ["map"]},
    "IncursionTemple": {"id": "IncursionTemple", "name": "Atziri's Temple", "area_level": 46, "tags": []},
    "MapUberBoss_IronCitadel_Quest": {"id": "MapUberBoss_IronCitadel_Quest", "name": "Western Enigma Chamber",
                                      "area_level": 75, "tags": ["map"]},
    "MapHideoutFelled": {"id": "MapHideoutFelled", "name": "Felled Hideout", "area_level": 65, "tags": []},
}
BOSS_MAPS = {
    "Crypt": {"kind": "Map", "ids": ["MapCrypt"]},
    "Atziri's Temple": {"kind": "Pinnacle", "ids": ["IncursionTemple"]},
    "Western Enigma Chamber": {"kind": "Map", "ids": ["MapUberBoss_IronCitadel_Quest"]},
    "Trial of Chaos": {"kind": "Pinnacle"},
    "Lost Map": {"kind": "Anomaly map", "ids": ["MapNotInTheData"]},
}


class BossAreas(unittest.TestCase):
    def build(self):
        out = {}
        for a in AREAS.values():
            k = B.kind_of(a)
            if k:
                out[a["id"]] = {"name": a["name"], "kind": k, "level": a["area_level"]}
        return out, B.boss_areas(AREAS, BOSS_MAPS, out)

    def test_areas_the_rules_leave_out_are_added_with_the_boss_data_kind(self):
        out, (added, no_id) = self.build()
        self.assertEqual(out["IncursionTemple"], {"name": "Atziri's Temple", "kind": "Pinnacle", "level": 46})
        self.assertEqual(out["MapUberBoss_IronCitadel_Quest"]["kind"], "Map")
        self.assertEqual(sorted(added), ["Atziri's Temple", "Western Enigma Chamber"])

    def test_an_area_already_listed_keeps_its_entry(self):
        out, _ = self.build()
        self.assertEqual(out["MapCrypt"], {"name": "Crypt", "kind": "Map", "level": 65})

    def test_a_name_with_no_area_in_the_game_data_is_reported(self):
        out, (_added, no_id) = self.build()
        self.assertEqual(sorted(no_id), ["Lost Map", "Trial of Chaos"])
        self.assertNotIn("MapNotInTheData", out)
        self.assertNotIn("MapHideoutFelled", out)

    def test_the_builder_reads_the_shipped_boss_data(self):
        maps = B.load_boss_maps()
        self.assertIn("Atziri's Temple", maps)
        self.assertEqual(maps["Atziri's Temple"]["ids"], ["IncursionTemple"])


if __name__ == "__main__":
    unittest.main()
