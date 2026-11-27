"""3.3.0: the boss list (soe2/bosses.py, bossdata.json)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Bosses(unittest.TestCase):
    def test_every_map_in_the_list_has_a_name(self):
        from soe2 import bosses as B
        self.assertGreater(len(B.maps()), 100)
        self.assertEqual(B.bosses_for("Sump"), ["Brakka, the Withered Crone"])
        self.assertIn("Spring", B.maps_for("Manassa, the Serpent Queen"))

    def test_read_names_match(self):
        from soe2 import bosses as B
        self.assertEqual(B.match_map("Sinking Spire"), "Sinking Spire")
        self.assertEqual(B.match_map("Sumq"), "Sump")
        self.assertEqual(B.match_map("Map: Burial Bog (Tier 15)"), "Burial Bog")
        self.assertIsNone(B.match_map("Hideout"))

    def test_library_areas_known(self):
        from soe2 import bosses as B, maplib as ML
        lib = ML.library()
        self.assertTrue(all(m in lib for m in ("Sump", "The Burning Monolith", "Caer Tarth")))


if __name__ == "__main__":
    unittest.main()


class MapBossCard(unittest.TestCase):
    def test_card_for_a_map(self):
        from soe2 import mapboss as MB
        name, who, _lines = MB.card_for("MapSump")
        self.assertEqual((name, who), ("Sump", ["Brakka, the Withered Crone"]))
        self.assertIsNone(MB.card_for("MapNoSuchPlace"))
        self.assertIsNone(MB.card_for(None))
