"""3.3.0 owner: Without runes - a listing's defence / DPS as if its sockets were empty (soe2/augments.py)."""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-aug-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.augments import defence_without, rail_without   # noqa: E402

ES = ["+73 to maximum Energy Shield", "97% increased Energy Shield", "42% increased Energy Shield"]
IRON = "40% increased Armour, Evasion and Energy Shield"


class Defence(unittest.TestCase):
    def test_iron_rune_taken_out(self):
        self.assertAlmostEqual(defence_without(614, 25, ES + [IRON], [IRON], "es"), 614 / 2.79 * 2.39, places=3)

    def test_rune_that_adds_nothing_here(self):
        self.assertEqual(defence_without(614, 25, ES + ["Bonded: +40 to maximum Life"],
                                         ["Bonded: +40 to maximum Life"], "es"), 614)

    def test_rail(self):
        f = {"parts": [("Quality", "+25%", True)], "defenses": [("Energy Shield", "614")],
             "mods": [("P1", t, "explicit") for t in ES] + [("", IRON, "rune")]}
        val, lab, sub_ = rail_without(f)
        self.assertEqual((val, lab), ("526", "Energy Shield"))
        self.assertEqual(sub_[0][0], "614 with augments")
        f["mods"] = f["mods"][:-1]
        self.assertIsNone(rail_without(f), "no runes: nothing to show")


class Weapon(unittest.TestCase):
    def test_added_fire_taken_out(self):
        f = {"parts": [("Physical Damage", "100-100", True), ("Elemental Damage", "50-70", True),
                       ("Attacks per Second", "1.50", True)], "defenses": [],
             "mods": [("", "Adds 10 to 20 Fire Damage", "rune")]}
        val, lab, _sub = rail_without(f)
        self.assertEqual(lab, "DPS")
        self.assertAlmostEqual(float(val), (100 + 60 - 15) * 1.5, places=1)


if __name__ == "__main__":
    unittest.main()
