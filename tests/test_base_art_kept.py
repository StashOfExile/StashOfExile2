"""Owner, 20 Dec 2026: every base shows its own picture. Ornate Knife had none and showed another dagger's; the
pictures now come from a newer RePoE export, and a base the export no longer names keeps the picture it had."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import class_icons as CI  # noqa: E402


class BaseArt(unittest.TestCase):
    def test_ornate_knife_has_its_own_picture(self):
        self.assertEqual(CI.BASE_ART.get("Ornate Knife"), "Weapons/OneHandWeapons/Daggers/Basetypes/Dagger06")

    def test_older_bases_kept(self):
        for b in ("Ancient Greatblade", "Arcane Dirk", "Simple Dagger", "Engraved Knife"):
            self.assertIn(b, CI.BASE_ART)

    def test_links_only(self):
        self.assertTrue(CI.ART_ROOT.startswith("https://raw.githubusercontent.com/repoe-fork/poe2/"))
        self.assertTrue(all(not p.endswith(".png") for p in CI.BASE_ART.values()))


if __name__ == "__main__":
    unittest.main()
