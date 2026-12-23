"""r225, Game Search kind tags: every row shows its kind as a boxed tag on its first line, the way the Atlas Tree
tag shows, and typing a kind finds the rows of that kind.

  * an Atlas passive: [Atlas Tree] [Keystone]; its Kind leaves the details grid
  * a rune: [Rune] once, not again in the details
  * an item: its kind is the tag, its attribute in words beside it
  * a small passive's tag says Small Passive, the tree's own word
  * typing a kind, like "skill gem" or "small passive", finds every row of it

    python3.12 -m unittest tests.test_r225_gs_kinds"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-r225kinds-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import gamecards, gamesearch                     # noqa: E402
from soe2.core import gs_rowhead as RH                     # noqa: E402


class KindTags(unittest.TestCase):
    def test_an_atlas_keystone_has_both_tags(self):
        row = {"n": "Blood on the Stones", "g": "Atlas Passives", "c": "Atlas Tree", "db": True,
               "props": [["Kind", "Keystone"]]}
        pills, who, details = RH.head(row, "Atlas Tree", [("Kind", "Keystone")])
        self.assertEqual(pills, ("Atlas Tree", "Keystone"))
        self.assertEqual((who, details), ("", []))

    def test_an_atlas_small_passive_says_small_passive(self):
        pills, _who, _d = RH.head({"g": "Atlas Passives", "db": True}, "Atlas Tree", [("Kind", "Passive")])
        self.assertEqual(pills, ("Atlas Tree", "Small Passive"))
        pills, _who, _d = RH.head({"g": "Passives", "db": True}, "Passive", [("Kind", "Passive"), ("On the tree", "3")])
        self.assertEqual(pills, ("Small Passive",))

    def test_a_rune_says_rune_once(self):
        props = [("Gloves", "Gain 3 Life"), ("Kind", "Rune"), ("Limit", "1")]
        pills, _who, details = RH.head({"g": "Soul Cores & Runes", "db": True}, "Rune", props)
        self.assertEqual(pills, ("Rune",))
        self.assertNotIn("Kind", [a for a, _b in details])

    def test_an_item_kind_is_the_tag_and_its_attribute_is_words(self):
        pills, who, details = RH.head({"g": "Armour"}, "Body Armour · Strength", [("Armour", "45")])
        self.assertEqual((pills, who, details), (("Body Armour",), "Strength", [("Armour", "45")]))

    def test_a_passive_keeps_class_and_ascendancy(self):
        props = [("Kind", "Notable"), ("Class", "Druid"), ("Ascendancy", "Oracle"), ("Hidden", "Yes")]
        pills, who, details = RH.head({"g": "Notable Passives", "db": True}, "Notable", props)
        self.assertEqual((pills, who, details), (("Notable",), "Druid › Oracle", [("Hidden", "Yes")]))

    def test_kind_words_of_a_row(self):
        self.assertEqual(gamecards.kind_words({"g": "Skill Gems", "c": "Skill Gem", "k": ""}), ["Skill Gem"])
        self.assertEqual(gamecards.kind_words({"g": "Atlas Passives", "c": "Atlas Tree", "db": True,
                                               "props": [["Kind", "Passive"]]}), ["Atlas Tree", "Small Passive"])
        self.assertEqual(gamecards.kind_words({"g": "Unique Items", "c": "Ring", "k": ""}), ["Unique Ring"])


class TypingAKind(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = gamesearch.load()
        if not d["rows"]:
            raise unittest.SkipTest("no searchdata.json")
        cls.rows = d["rows"]

    def test_skill_gem_finds_every_skill_gem(self):
        gems = {r["n"] for r in self.rows if r["g"] == "Skill Gems"}
        found = {r["n"] for r in gamesearch.search("skill gem")}
        self.assertTrue(gems <= found, f"{len(gems - found)} skill gems not found")

    def test_small_passive_finds_atlas_small_passives(self):
        small = {r["n"] for r in self.rows if r["g"] == "Atlas Passives" and dict(r.get("props") or []).get("Kind") == "Passive"}
        self.assertTrue(small)
        found = {r["n"] for r in gamesearch.search('"small passive"')}
        self.assertTrue(small <= found)

    def test_keystone_finds_atlas_and_tree_keystones(self):
        found = {r["g"] for r in gamesearch.search("keystone")}
        self.assertTrue({"Atlas Passives", "Keystones"} <= found)


if __name__ == "__main__":
    unittest.main()
