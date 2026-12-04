"""r128 owner, option A: a 5-mod rare came back "Query is too complex" because each mod was searched under all of
its ids. Each mod is now searched by its main id only, so one press is one search the trade site takes.

    python3.12 -m unittest tests.test_one_id_r128"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import gear as G  # noqa: E402


def mod(n):
    sid = f"explicit.stat_{n}"
    return {"sid": sid, "ids": [sid, f"fractured.stat_{n}", f"desecrated.stat_{n}"]}


class OneId(unittest.TestCase):
    def test_five_mods_five_filters(self):
        mods = [mod(n) for n in range(1, 6)]
        item = {"search": {"category": "accessory.amulet", "rarity": "nonunique"}}
        q = G.build_query(item, mods, [], 0, {id(m): {"min": 10} for m in mods})
        groups = q["query"]["stats"] if "query" in q else q["stats"]
        ids = [f["id"] for g in groups for f in g["filters"]]
        self.assertEqual(len(ids), 5)
        self.assertTrue(all(i.startswith("explicit.") for i in ids))
        self.assertFalse(any(g["type"] == "count" for g in groups))

    def test_own_fractured_mod_one_id(self):
        m = mod(7)
        m["flags"] = {"fractured"}
        q = G.build_query({"search": {}}, [m], [], 0, {id(m): {"min": 10}})
        groups = q["query"]["stats"] if "query" in q else q["stats"]
        ids = sorted(f["id"] for g in groups for f in g["filters"])
        self.assertEqual(ids, ["explicit.stat_7"])

    def test_r131_gloves_five_mods_no_count_groups(self):
        flags = [set(), set(), {"fractured"}, {"desecrated"}, {"crafted"}]
        mods = []
        for n, f in enumerate(flags):
            m = mod(n)
            m["ids"].append(f"crafted.stat_{n}")
            m["flags"] = f
            mods.append(m)
        q = G.build_query({"search": {}}, mods, [], 0, {id(m): {"min": 10} for m in mods})
        groups = q["query"]["stats"] if "query" in q else q["stats"]
        self.assertEqual([g["type"] for g in groups], ["and"])
        self.assertEqual(len(groups[0]["filters"]), 5)

    def test_fractured_only_tick_keeps_its_id(self):
        m = {"sid": "fractured.stat_8", "ids": ["fractured.stat_8"], "flags": {"fractured"}}
        self.assertEqual(G._ids(m, True)[0].split(".")[0], "fractured")


if __name__ == "__main__":
    unittest.main()
