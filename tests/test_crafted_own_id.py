"""B-2, a player's bug: a helmet with a Rarity prefix and a crafted Rarity suffix searched one explicit Rarity filter
at the two mods' sum, so listings with the same two mods never matched. The trade site lists a crafted mod under its
own crafted id, so the crafted mod searches that id and the prefix its explicit one.
The fixture is typed from the player's description, not a real copy.

    python3.12 -m unittest tests.test_crafted_own_id"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-b2-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import engine as E, gear as G  # noqa: E402

RARITY = "stat_3917489142"


class Crafted(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "tests", "fixtures", "b2_crafted_rarity_helmet.txt"), encoding="utf-8") as f:
            self.it = G.parse_gear(f.read())
        self.rar = [m for m in self.it["mods"] if "Rarity" in m["text"] and m["kind"] != "Total"]
        self.total = [m for m in self.it["mods"] if "Rarity" in m["text"] and m["kind"] == "Total"]

    def test_two_rarity_mods_stay_two(self):
        self.assertEqual([m["value"] for m in self.rar], [18, 10])
        self.assertEqual([m["value"] for m in self.total], [28])

    def test_the_total_is_one_search_on_the_normal_id(self):
        """24 Dec 2026, the trade site's own replies: the normal id counts the crafted roll too."""
        must = self.total + self.rar[:1]
        E.one_stat_once(must, [])
        vals = {id(m): {"min": m["value"]} for m in must}
        q = G.build_query(self.it, must, [], 0, vals)
        rar = {(f["id"], f["value"]["min"]) for grp in q["stats"] for f in grp["filters"] if RARITY in f["id"]}
        self.assertEqual(rar, {("explicit." + RARITY, 28)}, q["stats"])


if __name__ == "__main__":
    unittest.main()
