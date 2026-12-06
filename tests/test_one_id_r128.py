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

    def test_r138_twice_listed_wording_is_a_count_of_one(self):
        """r138 owner: "# to Spirit" is on the trade site under two explicit ids; one alone found nothing. Both go
        in as a count of 1, the way the owner's working search on the site has it; its fractured id stays out."""
        sp = {"sid": "explicit.stat_3981240776", "ids": ["explicit.stat_3981240776", "explicit.stat_2704225257",
                                                         "fractured.stat_3981240776"]}
        other = mod(4)
        q = G.build_query({"search": {}}, [sp, other], [], 0, {id(sp): {"min": 50}, id(other): {"min": 3}})
        groups = q["query"]["stats"] if "query" in q else q["stats"]
        count = [g for g in groups if g["type"] == "count"]
        self.assertEqual(len(count), 1)
        self.assertEqual(sorted(f["id"] for f in count[0]["filters"]),
                         ["explicit.stat_2704225257", "explicit.stat_3981240776"])
        self.assertEqual(count[0]["value"], {"min": 1})
        ands = [f["id"] for g in groups if g["type"] == "and" for f in g["filters"]]
        self.assertEqual(ands, ["explicit.stat_4"])

    def test_r139_number_in_the_wording_is_not_the_roll(self):
        """r139 owner (Rathpith Globe): "3% ... per 100 maximum Mana" was read as 51.5, the average of 3 and 100."""
        ref = "Non-Channelling Skills have #% increased Spell Critical Hit Chance per 100 maximum Mana"
        self.assertEqual(G.template_value(ref, "Non-Channelling Skills have 3% increased Spell Critical Hit Chance "
                                               "per 100 maximum Mana"), 3.0)
        self.assertIsNone(G.template_value("+# to maximum Life", "+67(60-100) to maximum Life"), "one number: as is")
        self.assertEqual(G.template_value("Adds # to # Lightning Damage", "Adds 1 to 20 Lightning Damage"), None)
        self.assertIsNone(G.template_value("#% increased Damage per 100 maximum Mana", "something else 3 100"))

    def test_fractured_only_tick_keeps_its_id(self):
        m = {"sid": "fractured.stat_8", "ids": ["fractured.stat_8"], "flags": {"fractured"}}
        self.assertEqual(G._ids(m, True)[0].split(".")[0], "fractured")


if __name__ == "__main__":
    unittest.main()
