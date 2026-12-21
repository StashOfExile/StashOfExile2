"""A109: Palm of the Dreamer couldn't be priced. Its real copy, from the player's report, rolled 7 on a -13 to 13
Skill Effect Duration range: 77% of the range, so it was searched as well rolled, at least 6, and no listing matched.
A range from minus to plus has no better end, so the unique searches by name, like its other mods.

    python3.12 -m unittest tests.test_palm_a109"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-palm-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import gear as G  # noqa: E402


class Palm(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "tests", "fixtures", "palm_of_the_dreamer_real.txt"), encoding="utf-8") as f:
            self.it = G.parse_gear(f.read())

    def test_searched_by_name(self):
        self.assertEqual(self.it["search"]["name"], "Palm of the Dreamer")
        self.assertEqual(self.it["search"]["type"], "Shrine Sceptre")

    def test_the_either_way_roll_is_not_searched(self):
        dur = next(m for m in self.it["mods"] if "Skill Effect Duration" in m["text"])
        self.assertNotEqual(dur.get("auto"), "high")
        self.assertTrue(dur["covered"])
        self.assertFalse(str(dur.get("note") or "").startswith("well rolled"))

    def test_a_well_rolled_plain_range_still_is(self):
        atk = next(m for m in self.it["mods"] if "Allies in your Presence" in m["text"])
        self.assertTrue(atk["covered"])                 # 6% of its range: by name
        self.assertTrue(all(m.get("auto") != "high" or m.get("skill") or "Grants Skill" in m["text"]
                            for m in self.it["mods"]))


if __name__ == "__main__":
    unittest.main()
