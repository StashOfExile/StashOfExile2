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


class NoNameClash(unittest.TestCase):
    """3.3.0 r73: App kept a dict in self.mb_show, which hid Map Boss's mb_show method - the card never showed."""

    def test_mapboss_methods_are_not_attributes(self):
        import re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = open(os.path.join(root, "soe2", "mapboss_page.py"), encoding="utf-8").read()
        meths = set(re.findall(r"^    def (\w+)\(", src, re.M))
        app = ""
        for name in os.listdir(os.path.join(root, "soe2")):
            if name.endswith(".py"):
                app += open(os.path.join(root, "soe2", name), encoding="utf-8").read()
        attrs = set(re.findall(r"self\.(\w+)\s*=(?!=)", app))
        self.assertFalse(meths & attrs, f"methods set as attributes elsewhere: {meths & attrs}")


class BreakCustom(unittest.TestCase):
    """3.3.0 owner: your own break reminders, each with its own minutes."""

    def test_add_due_remove(self):
        from soe2 import breaks as BR
        from soe2.config import SETTINGS
        SETTINGS["breaks"] = {"on": True, "every": 60, "custom": []}
        self.assertIsNone(BR.add_custom("", 30))
        self.assertIsNone(BR.add_custom("Feed the cat", "soon"))
        BR.add_custom("Feed the cat", 20)
        BR.add_custom("Check the oven", 45)
        self.assertIsNone(BR.custom_due(10 * 60, {}))
        self.assertEqual(BR.custom_due(21 * 60, {}), 0)
        self.assertEqual(BR.custom_due(46 * 60, {0: 40 * 60}), 1)
        BR.remove_custom(0)
        self.assertEqual([r["text"] for r in BR.custom()], ["Check the oven"])
