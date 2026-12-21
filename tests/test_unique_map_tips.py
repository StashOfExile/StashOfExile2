"""n20261206h: one approved tip per unique map, shown on the Map Boss card."""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core import unique_map_tips as UT  # noqa: E402


def map_names():
    with open(os.path.join(ROOT, "data", "mapdata.json"), encoding="utf-8") as f:
        d = json.load(f)
    out = set()

    def walk(x):
        if isinstance(x, dict):
            if isinstance(x.get("name"), str):
                out.add(x["name"])
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(d)
    return out


class Tips(unittest.TestCase):
    def test_every_tip_short_plain_and_a_real_map(self):
        tips = UT.load((ROOT,))
        self.assertGreaterEqual(len(tips), 20)
        names = map_names()
        for name, tip in tips.items():
            self.assertIn(name, names, name)
            self.assertLessEqual(len(tip.split()), 15, name)
            self.assertNotRegex(tip, r"[()]", name)
        self.assertNotIn("Freight", tips)
        self.assertNotIn("The Voyage", tips)

    def test_tip_for_and_missing_file(self):
        self.assertTrue(UT.tip_for("castaway").startswith("Dig up buried treasure"))
        self.assertEqual(UT.tip_for("Sump"), "")
        self.assertEqual(UT.tip_for(""), "")
        self.assertEqual(UT.load(("/nonexistent",)), {})

    def test_on_the_map_boss_card(self):
        from soe2 import mapboss as MB
        name, who, lines = MB.card_for_name("Castaway")
        self.assertEqual(who, ["Torrek of the Drowned Fleet"])
        self.assertTrue(lines[0].startswith("Dig up buried treasure"), "the tip first")
        name, who, lines = MB.card_for_name("Moment of Zen")
        self.assertEqual((who, lines[0][:4]), ([], "The "), "a unique map with no boss still gets its tip")
        self.assertIsNone(MB.card_for_name("Freight"))
        name, who, lines = MB.card_for_name("The Jade Isles")
        self.assertTrue(lines[0].startswith("Three fights"))
        self.assertEqual(sum(1 for x in lines if "Three fights" in x), 1, "the tip once, not per boss")

    def test_credited(self):
        with open(os.path.join(ROOT, "CREDITS.md"), encoding="utf-8") as f:
            self.assertIn("unique_map_tips.json", f.read())


if __name__ == "__main__":
    unittest.main()
