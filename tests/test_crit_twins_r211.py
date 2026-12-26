"""r211, the owner's Charged Dirk: "#% increased Critical Hit Chance" is listed twice on the trade site, the global
stat and the weapon's local one. The price check searched only the global id, so no dagger matched; the owner's
working search has both ids as a count of 1.

    python3.12 -m unittest tests.test_crit_twins_r211"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-crit-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import gear as G  # noqa: E402
from soe2 import mods as M  # noqa: E402

GLOBAL, LOCAL = "explicit.stat_587431675", "explicit.stat_2375316951"


class Twins(unittest.TestCase):
    def setUp(self):
        old = dict(M.DUPS)
        self.addCleanup(lambda: (M.DUPS.clear(), M.DUPS.update(old)))
        M.DUPS.update({GLOBAL: [GLOBAL, LOCAL], LOCAL: [GLOBAL, LOCAL]})

    def test_crit_is_a_count_of_one_over_both(self):
        crit = {"sid": GLOBAL, "ids": [GLOBAL], "flags": set(), "kind": "Suffix", "value": 55}
        life = {"sid": "explicit.stat_3299347043", "ids": ["explicit.stat_3299347043"], "flags": set(),
                "kind": "Prefix", "value": 60}
        q = G.build_query({"search": {}}, [crit, life], [], 0, {id(crit): {"min": 49}, id(life): {"min": 55}})
        count = [g for g in q["stats"] if g["type"] == "count"]
        self.assertEqual(len(count), 1)
        self.assertEqual(sorted(f["id"] for f in count[0]["filters"]), sorted([GLOBAL, LOCAL]))
        self.assertEqual(count[0]["value"], {"min": 1})
        ands = [f["id"] for g in q["stats"] if g["type"] == "and" for f in g["filters"]]
        self.assertEqual(ands, ["explicit.stat_3299347043"])


    def test_optional_mods_take_their_twins_too(self):
        crit = {"sid": GLOBAL, "ids": [GLOBAL], "flags": set(), "kind": "Suffix", "value": 55}
        q = G.build_query({"search": {}}, [], [crit, dict(crit, sid="explicit.stat_1", ids=["explicit.stat_1"])], 1,
                          {})
        count = [g for g in q["stats"] if g["type"] == "count"][0]
        self.assertEqual(sorted(f["id"] for f in count["filters"]), sorted([GLOBAL, LOCAL, "explicit.stat_1"]))
        self.assertEqual(count["value"], {"min": 1})

    def test_every_twin_in_the_list_not_only_crit(self):
        a, b = "explicit.stat_3981240776", "explicit.stat_2704225257"
        M.DUPS.update({a: [a, b], b: [a, b]})
        spirit = {"sid": a, "ids": [a], "flags": set(), "kind": "Prefix", "value": 50}
        q = G.build_query({"search": {}}, [spirit], [], 0, {id(spirit): {"min": 45}})
        count = [g for g in q["stats"] if g["type"] == "count"]
        self.assertEqual(sorted(f["id"] for f in count[0]["filters"]), sorted([a, b]))

    def test_a_skills_level_is_its_own_count_search(self):
        """Owner, 24 Dec 2026: "+# to Level of all <skill> Skills" as the Charged Dirk's crit is."""
        one, a, b = (f"explicit.stat_448592698|{n}" for n in (7001, 7002, 7003))
        M.DUPS.update({a: [a, b], b: [a, b]})
        for sid, want in ((one, [one]), (a, [a, b])):
            m = {"sid": sid, "ids": [sid], "flags": set(), "kind": "Suffix", "value": 3}
            life = {"sid": "explicit.stat_3299347043", "ids": ["explicit.stat_3299347043"], "flags": set(),
                    "kind": "Prefix", "value": 60}
            q = G.build_query({"search": {}}, [m, life], [], 0, {id(m): {"min": 3}, id(life): {"min": 55}})
            count = [g for g in q["stats"] if g["type"] == "count"]
            self.assertEqual([(sorted(f["id"] for f in g["filters"]), g["value"]) for g in count], [(want, {"min": 1})])
            self.assertTrue(all(f["value"] == {"min": 3} for f in count[0]["filters"]))
            ands = [f["id"] for g in q["stats"] if g["type"] == "and" for f in g["filters"]]
            self.assertEqual(ands, ["explicit.stat_3299347043"])


if __name__ == "__main__":
    unittest.main()
