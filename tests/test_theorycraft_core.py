"""Theorycraft, Phase 1: the builds list, the five steps, statuses, the Validated order and the Markdown export."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2.core import theorycraft as TC  # noqa: E402

CALTROPS = {"n": "Trail of Caltrops", "c": "Skill Gem",
            "k": "dexterity, attack, buff, persistent, area, projectile, trigger, physical, duration, hazard"}
DEADLY = {"n": "Deadly Poison I", "c": "Support Gem", "k": "support, chaos"}
POISON = {"n": "Poison", "c": "Keyword", "k": ""}


class Builds(unittest.TestCase):
    def setUp(self):
        self.s = TC.empty()

    def test_new_rename_duplicate_delete_and_undo(self):
        a = TC.new_build(self.s, "Caltrop Poison", now=1)
        TC.add_core(a, CALTROPS)
        b = TC.duplicate(self.s, a["id"], now=2)
        self.assertEqual(b["name"], "Caltrop Poison 2")
        self.assertEqual(b["core"], a["core"])
        self.assertIsNot(b["core"], a["core"], "a copy, not the same list")
        TC.rename(self.s, b["id"], "Caltrop Poison")
        self.assertEqual(b["name"], "Caltrop Poison 2", "two builds never share a name")
        gone = TC.delete(self.s, a["id"])
        self.assertEqual([x["name"] for x in self.s["builds"]], ["Caltrop Poison 2"])
        TC.restore(self.s, gone)
        self.assertEqual(self.s["builds"][0]["id"], a["id"])

    def test_search_finds_by_name_pick_or_keyword(self):
        a = TC.new_build(self.s, "Caltrop Poison")
        TC.add_core(a, CALTROPS)
        TC.new_build(self.s, "Spark")
        self.assertEqual([b["name"] for b in TC.search_builds(self.s, "trail")], ["Caltrop Poison"])
        self.assertEqual(len(TC.search_builds(self.s, "")), 2)

    def test_a_damaged_file_is_cleaned_not_a_crash(self):
        st = TC.clean({"builds": [None, {"id": "x", "name": "A", "vectors": [{"id": "v", "n": "B", "status": "??"}]},
                                  {"name": "no id"}]})
        self.assertEqual(len(st["builds"]), 1)
        self.assertEqual(st["builds"][0]["vectors"][0]["status"], "idea")
        self.assertEqual(TC.clean("garbage"), TC.empty())


class Steps(unittest.TestCase):
    def setUp(self):
        self.b = TC.new_build(TC.empty(), "B")

    def test_keywords_come_from_the_core_tags(self):
        TC.add_core(self.b, CALTROPS)
        TC.add_core(self.b, POISON)
        kws = TC.keywords_from_core(self.b)
        self.assertEqual(kws, ["Area", "Projectile", "Physical", "Duration", "Hazard", "Poison"])
        self.assertEqual(TC.add_keywords(self.b, kws + ["poison"]), 6, "the same keyword twice is one")

    def test_statuses_validated_order_and_dropped(self):
        TC.add_keywords(self.b, ["Poison", "Hazard"])
        v1 = TC.add_vector(self.b, "Poison", DEADLY)
        v2 = TC.add_vector(self.b, "Hazard", {"n": "Controlled Hazard", "c": "Support Gem"})
        v3 = TC.add_vector(self.b, "Hazard", {"n": "Caltrops", "c": "Support Gem"})
        self.assertIsNone(TC.add_vector(self.b, "poison", DEADLY), "one row per name and keyword")
        TC.set_status(self.b, v1["id"], "works")
        TC.set_status(self.b, v2["id"], "works")
        TC.set_status(self.b, v3["id"], "dropped")
        self.assertEqual([v["n"] for v in TC.validated(self.b)], ["Deadly Poison I", "Controlled Hazard"])
        self.assertTrue(TC.move_validated(self.b, v2["id"], -1))
        self.assertEqual([v["n"] for v in TC.validated(self.b)], ["Controlled Hazard", "Deadly Poison I"])
        self.assertFalse(TC.move_validated(self.b, v2["id"], -1), "already first")
        self.assertEqual([v["n"] for v in TC.dropped(self.b)], ["Caltrops"])
        shown = [v["n"] for _k, vs in TC.by_keyword(self.b) for v in vs]
        self.assertNotIn("Caltrops", shown, "tried and dropped sits in its own fold")

    def test_removing_a_keyword_keeps_its_vectors_under_other(self):
        TC.add_keywords(self.b, ["Poison"])
        TC.add_vector(self.b, "Poison", DEADLY)
        TC.remove_keyword(self.b, "Poison")
        self.assertEqual([(k, [v["n"] for v in vs]) for k, vs in TC.by_keyword(self.b)],
                         [("Other", ["Deadly Poison I"])])

    def test_status_cycles(self):
        self.assertEqual(TC.next_status("idea"), "testing")
        self.assertEqual(TC.next_status("dropped"), "idea")

    def test_picks_only_from_the_pick_groups(self):
        rows = [{"n": "Trail of Caltrops", "g": "Skill Gems", "c": "Skill Gem", "k": "x"},
                {"n": "Caltrops", "g": "Support Gems", "c": "Support Gem", "k": ""},
                {"n": "Caltrop Ring", "g": "Modifiers", "c": "Mod", "k": ""},
                {"n": "Old Gem", "g": "Skill Gems", "c": "Skill Gem", "k": "", "gone": "1.0.0"}]
        self.assertEqual([p["n"] for p in TC.picks(rows, "caltrop")], ["Trail of Caltrops", "Caltrops"])


class Export(unittest.TestCase):
    def test_markdown_has_each_step_and_the_credit(self):
        b = TC.new_build(TC.empty(), "Caltrop | Poison")
        TC.add_core(b, CALTROPS)
        TC.add_keywords(b, ["Poison"])
        v = TC.add_vector(b, "Poison", DEADLY)
        v["note"] = "big | hits"
        TC.set_status(b, v["id"], "works")
        v["reason"] = "doubles poison"
        md = TC.markdown(b)
        for part in ("# Caltrop | Poison", "## 1. Core interaction", "Trail of Caltrops · Skill Gem", "## 2. Keywords",
                     "| Deadly Poison I | Support Gem | ✓ Works | big / hits |", "1. Deadly Poison I: doubles poison",
                     "## 5. Defense and other", TC.CREDIT):
            self.assertIn(part, md)


if __name__ == "__main__":
    unittest.main()
