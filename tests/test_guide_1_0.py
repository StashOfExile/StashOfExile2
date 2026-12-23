"""A143, owner, 23 Dec 2026: the campaign guide for 1.0, Acts 1 to 6."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools"), os.path.join(ROOT, "tests")]
import build_guide as B  # noqa: E402
from soe2 import campaign as CP  # noqa: E402
from test_campaign import Game  # noqa: E402


class Pack(unittest.TestCase):
    def setUp(self):
        self.g = Game(level=60)
        self.d = CP.pack()

    def test_six_acts_and_no_interlude(self):
        self.assertEqual([a["key"] for a in self.d["acts"]], list("123456"))
        self.assertEqual(self.d["patch"], "1.0")
        self.assertEqual(B.problems(self.d), [])
        ids = [i for a in self.d["acts"] for s in a["steps"] for i in s["ids"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertFalse([i for i in ids if i.startswith("P")])

    def test_an_app_from_before_takes_it(self):
        """The pack is read by 3.4.12 too: the same schema and fields, only a higher revision."""
        self.assertEqual(self.d["schema"], CP.SCHEMA)
        self.assertGreater(self.d["revision"], 4)
        known = {"zone", "ids", "early_ids", "do", "back", "back_after", "tip", "early", "speed", "rush", "side", "optional",
                 "boss", "last", "island", "town"}
        for a in self.d["acts"]:
            for s in a["steps"]:
                self.assertLessEqual(set(s), known, s["zone"])

    def test_the_rewards_add_up(self):
        by = {k: sum(r["amount"] for r in self.d["rewards"] if r["kind"] == k) for k in ("points", "spirit")}
        self.assertEqual(by, {"points": 24, "spirit": 100}, "12 rows of 2 points; the Campaign Bar has room for these")
        self.assertEqual(sum(r["kind"] == "points" for r in self.d["rewards"]), 12)
        zones = {(a["key"], CP.norm(s["zone"])) for a in self.d["acts"] for s in a["steps"]}
        for r in self.d["rewards"]:
            self.assertIn((r["act"], CP.norm(r["zone"])), zones, r["id"])

    def test_every_route_says_what_to_do(self):
        for route in ("full", "speed", "rush"):
            for a in self.d["acts"]:
                for s in CP.steps(a["key"], route=route, optional=True):
                    self.assertRegex(s["do"], r"^[A-Z1]", (route, s["zone"]))
                    self.assertFalse(re.search(r"\binterlude", s["do"], re.I))


class Play(unittest.TestCase):
    def test_the_first_halani_gates_visit(self):
        """Issue 374: run to the gate, talk, and portal to town. The fight comes after Traitor's Passage."""
        g = Game(level=20)
        g.enter("G2_town", "The Ardura Caravan", 32, kind="town")
        self.assertEqual(CP.line()["then"], "The Halani Gates")
        for aid in ("G2_3", "G2_3a", "G2_3s"):
            g.enter(aid, "The Halani Gates", 20)
            self.assertIn("talk to Asala", CP.line()["do"], aid)
        g.enter("G2_2", "Traitor's Passage", 19)
        g.enter("G2_3", "The Halani Gates", 20)
        self.assertIn("beat Jamanra", CP.line()["do"])

    def test_the_dreams_go_in_any_order(self):
        g = Game(level=62)
        g.enter("G6_1", "Corrupted Expanse", 61)
        for aid, zone in (("G6_4", "Tavakai's Dream"), ("G6_2", "Asala's Dream")):
            g.enter(aid, zone, 61)
            g.enter("G6_1", "Corrupted Expanse", 61)
            self.assertIn("find the 3 dreams", CP.line()["do"])
        g.enter("G6_3", "Doryani's Dream", 61)
        g.enter("G6_1", "Corrupted Expanse", 61)
        self.assertEqual(CP.line()["then"], "Oriana's Dream")

    def test_acts_close_in_order_and_ask_in_town(self):
        g = Game(level=60)
        g.enter("G5_6", "The Grand Arena", 56)
        g.say("Thrax, Cyclops of Trarthus", "Ugh... no... Thrax...")
        self.assertTrue(CP.line()["done"])
        g.enter("G5_town", "The Hideaway", 60, kind="town")
        self.assertIn("a5_thrax", g.run["ask"])
        g.enter("G5_4", "Den of Pleasure", 59)
        g.say("Armando, the Showman", "Ughh! I give in... I am yours... Use me...")
        self.assertEqual(g.run["rewards"]["a5_armando"], "got")
        g.enter("G5_16", "Square of the Saviour", 60)
        g.say("Lumerius, the Saviour", "How can this be, mother?")
        self.assertNotIn("5", g.run["closed"], "one form left")
        g.say("Lumerius, the Saviour", "Ugh! I have failed you... mother.")
        self.assertIn("5", g.run["closed"])
        g.enter("G6_6_2", "Nexus of Nightmare", 64)
        g.enter("MapX", "Some Map", 65, kind="map")
        self.assertTrue(g.run["done"])
        self.assertIn("6", g.run["closed"])
        self.assertIn("a6_doryani", g.run["ask"])


if __name__ == "__main__":
    unittest.main()
