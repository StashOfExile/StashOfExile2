"""r227, Game Search operators after the owner's r226 test, each with a test.

  kind:keystone or kind:rune   or in any case is OR; "or" in quotes is the word
  level>60=unique              a broken compare keeps its good part, level>60, and the rest is a word
  name:word                    the name only
  mod:word                     the stat and mod lines only
  fire*                        * stands for any letters inside a word
  (fire OR cold) kind:notable  brackets group OR parts
  level:60..70                 a number from 60 to 70

    python3.12 -m unittest tests.test_r227_gs_operators"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-r227ops-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from soe2 import gamesearch                                # noqa: E402
from soe2.core import gs_query as Q                        # noqa: E402
from test_r225_gs_operators import row, ROWS                # noqa: E402

FIREWALL = row("Firewall", t="Adds cold damage", props=[("Kind", "Notable")])
FLAME = row("Flame Ward", g="Keystones", c="Keystone", t="Fire resistance", props=[("Kind", "Keystone")])
UNIQ = row("Sun Crown", g="Unique Items", c="Helmet", t="Unique Helmet", db=False)
UNIQ["ul"] = ["+20 to Fire Resistance", "Grants Skill: Level 10 Burning Aura"]
UNIQ["lt"] += " " + " ".join(UNIQ["ul"]).lower()
MID = row("Rune of Mid", g="Soul Cores & Runes", c="Rune", props=[("Kind", "Rune"), ("Requires level", "65")])
MORE = ROWS + [FIREWALL, FLAME, UNIQ, MID]


def find(text):
    return sorted(r["n"] for r in gamesearch.search_rows(text, MORE))


class OrInAnyCase(unittest.TestCase):
    def test_lowercase_or_between_kinds(self):
        self.assertEqual(find("kind:keystone or kind:rune"), find("kind:keystone OR kind:rune"))
        self.assertEqual(find("kind:keystone or kind:rune"),
                         ["Blood on the Stones", "Flame Ward", "Iron Will", "Rune of Less", "Rune of Mid",
                          "Rune of Power"])

    def test_fire_or_cold(self):
        self.assertEqual(find("fire or cold"), find("fire OR cold"))
        self.assertIn("Cold Thing", find("fire or cold"))
        self.assertIn("Fire Thing", find("fire or cold"))

    def test_or_in_quotes_is_the_word(self):
        self.assertEqual(Q.parse('"or"').words, ["or"])
        self.assertEqual(find('"or"'), sorted(r["n"] for r in MORE if "or" in gamesearch._Facts(r).hay()))

    def test_a_lone_or_is_nothing(self):
        self.assertFalse(Q.parse("or").any())
        self.assertEqual(find("or fire"), find("fire"))


class BrokenCompare(unittest.TestCase):
    def test_the_good_part_and_a_word(self):
        self.assertEqual(Q.parse("level>60=unique").words, ["unique"])
        self.assertEqual(find("level>60=unique"), find("level>60 unique"))

    def test_both_forms(self):
        self.assertEqual(find("level>=60 kind:rune"), ["Rune of Mid", "Rune of Power"])
        self.assertEqual(find("level>60 kind:rune"), ["Rune of Mid"])


class NameAndMod(unittest.TestCase):
    def test_name_only(self):
        self.assertEqual(find("name:fire"), ["Fire Thing", "Firewall"])
        self.assertEqual(find('name:"flame ward"'), ["Flame Ward"])

    def test_mod_only(self):
        got = find("mod:fire")
        self.assertIn("Sun Crown", got, "a unique's mod line")
        self.assertIn("Fire Thing", got)
        self.assertNotIn("Firewall", got, "its name has fire, its stat does not")

    def test_leave_out_by_name(self):
        self.assertNotIn("Firewall", find("adds -name:firewall"))


class Wildcard(unittest.TestCase):
    def test_star_at_the_end(self):
        self.assertEqual(find("name:fire*"), ["Fire Thing", "Firewall"])

    def test_star_inside_a_word(self):
        self.assertEqual(find("name:fi*l"), ["Firewall"])
        self.assertEqual(find("res*ance"), find("resistance"))

    def test_star_stays_in_one_word(self):
        self.assertEqual(find("name:iron*will"), [])

    def test_highlight_word_has_no_star(self):
        self.assertEqual(Q.parse("fire*").words, ["fire"])


class Groups(unittest.TestCase):
    def test_brackets_group_or(self):
        self.assertEqual(find("(fire OR cold) kind:notable"), ["Cold Thing", "Fire Thing", "Firewall"])
        self.assertEqual(find("(fire or cold) kind:keystone"), ["Flame Ward"])

    def test_leave_out_a_group(self):
        self.assertEqual(find("kind:notable -(fire OR cold)"), [])

    def test_unclosed_bracket_still_searches(self):
        self.assertEqual(find("kind:notable (fire OR cold"), find("(fire OR cold) kind:notable"))
        self.assertEqual(find("fire) kind:keystone"), ["Flame Ward"])


class Range(unittest.TestCase):
    def test_level_range(self):
        self.assertEqual(find("level:60..70"), ["Iron Plate", "Rune of Mid", "Rune of Power"])
        self.assertEqual(find("level:61..65 kind:rune"), ["Rune of Mid"])

    def test_a_half_typed_range_is_a_word(self):
        self.assertEqual(Q.parse("level:60..").words, ["level:60.."])


class OnTheRealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not gamesearch.load()["rows"]:
            raise unittest.SkipTest("no searchdata.json")

    def test_keystones_plus_runes(self):
        ks, ru = gamesearch.search("kind:keystone"), gamesearch.search("kind:rune")
        both = gamesearch.search("kind:keystone or kind:rune")
        self.assertTrue(ks and ru)
        self.assertEqual({id(r) for r in both}, {id(r) for r in ks} | {id(r) for r in ru})

    def test_level_compare_and_range(self):
        got = gamesearch.search("level:60..70 kind:rune")
        self.assertTrue(got)
        self.assertEqual(len(gamesearch.search("level>60=rune")), len(gamesearch.search("level>60 rune")))


if __name__ == "__main__":
    unittest.main()
