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

from soe2 import gear as G  # noqa: E402

RARITY = "stat_3917489142"


class Crafted(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "tests", "fixtures", "b2_crafted_rarity_helmet.txt"), encoding="utf-8") as f:
            self.it = G.parse_gear(f.read())
        self.rar = [m for m in self.it["mods"] if "Rarity" in m["text"]]

    def test_two_rarity_mods_stay_two(self):
        self.assertEqual(len(self.rar), 2)

    def test_crafted_searches_its_own_id(self):
        for search_ids in (False, True):                 # (the engine keeps only ids on the trade site's list)
            for m in self.rar:
                m.pop("search_ids", None)
                if search_ids:
                    m["search_ids"] = [i for i in m["ids"] if RARITY in i]
            vals = {id(m): {"min": m["value"]} for m in self.rar}
            q = G.build_query(self.it, self.rar, [], 0, vals)
            flat = [(f["id"], f["value"]["min"]) for grp in q["stats"] for f in grp["filters"]]
            rar = [f for f in flat if RARITY in f[0]]
            self.assertEqual(rar, [("explicit." + RARITY, 18)], (search_ids, q["stats"]))

if __name__ == "__main__":
    unittest.main()
