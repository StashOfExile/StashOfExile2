"""r225, Game Search operators: what the search box understands, each with a test.

  fire cold          every word must match
  -cold              leaves out what has the word
  "cast speed"       a phrase
  fire OR cold       either side; or in any case, or |
  kind:keystone      the kind tag; kind:"small passive" in quotes
  tag:atlas          the row's tags
  level>=60          a number the result lists: level, limit, tier and the like; >= <= > < =
  -kind:notable      any filter can be left out

    python3.12 -m unittest tests.test_r225_gs_operators"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-r225ops-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import gamecards, gamesearch                     # noqa: E402
from soe2.core import gs_query as Q                        # noqa: E402


def row(n, g="Notable Passives", c="Notable", k="", t="", db=True, props=()):
    r = {"n": n, "g": g, "c": c, "k": k, "t": t, "ln": n.lower(), "lk": k.lower(), "lt": t.lower(), "db": db,
         "props": [list(p) for p in props], "lines": [t] if db else []}
    return r


FIRE = row("Fire Thing", t="Adds fire damage", props=[("Kind", "Notable")])
COLD = row("Cold Thing", t="Adds cold damage", props=[("Kind", "Notable")])
KEY = row("Iron Will", g="Keystones", c="Keystone", t="Strength's damage bonus", props=[("Kind", "Keystone")])
ATLAS = row("Blood on the Stones", g="Atlas Passives", c="Atlas Tree", k="atlas, atlas passive, keystone",
            t="Summoning Circles", props=[("Kind", "Keystone")])
SMALL = row("Atlas Small", g="Atlas Passives", c="Atlas Tree", k="atlas, atlas passive", props=[("Kind", "Passive")])
RUNE = row("Rune of Power", g="Soul Cores & Runes", c="Rune", t="Gloves: fire",
           props=[("Gloves", "fire"), ("Kind", "Rune"), ("Limit", "1"), ("Requires level", "60")])
LOW = row("Rune of Less", g="Soul Cores & Runes", c="Rune", props=[("Kind", "Rune"), ("Requires level", "15")])
BASE = row("Iron Plate", g="Armour", c="Body Armour", k="str_armour", t="Armour 45 Requires level 61", db=False)
ROWS = [FIRE, COLD, KEY, ATLAS, SMALL, RUNE, LOW, BASE]


def find(text):
    return [r["n"] for r in gamesearch.search_rows(text, ROWS)]


class Parse(unittest.TestCase):
    def test_words_for_the_highlight_leave_out_the_operators(self):
        self.assertEqual(Q.parse('fire OR cold kind:notable level>=6 -x "a b"').words, ["fire", "cold", "a b"])

    def test_a_lowercase_or_is_or_too(self):
        """r227 owner: kind:keystone or kind:rune found nothing. Any case of or is OR; "or" in quotes is the word."""
        self.assertEqual(Q.parse("fire or cold").words, ["fire", "cold"])
        self.assertEqual(Q.parse('fire "or" cold').words, ["fire", "or", "cold"])

    def test_only_filters_is_still_a_search(self):
        self.assertTrue(Q.parse("kind:keystone").any())
        self.assertFalse(Q.parse("   ").any())
        self.assertFalse(Q.parse("OR").any())

    def test_a_half_typed_compare_is_a_word(self):
        self.assertEqual(Q.parse("level>=").words, ["level>="])


class Operators(unittest.TestCase):
    def test_every_word_must_match(self):
        self.assertEqual(find("adds fire"), ["Fire Thing"])

    def test_minus_leaves_it_out(self):
        self.assertNotIn("Cold Thing", find("adds -cold"))
        self.assertIn("Fire Thing", find("adds -cold"))

    def test_quotes_for_a_phrase(self):
        self.assertEqual(find('"fire damage"'), ["Fire Thing"])

    def test_or_finds_either(self):
        self.assertEqual(sorted(find("fire OR cold")), ["Cold Thing", "Fire Thing", "Rune of Power"])
        self.assertEqual(sorted(find("(adds fire) | (adds cold)")), ["Cold Thing", "Fire Thing"])

    def test_kind(self):
        self.assertEqual(sorted(find("kind:keystone")), ["Blood on the Stones", "Iron Will"])
        self.assertEqual(find('kind:"small passive"'), ["Atlas Small"])
        self.assertEqual(sorted(find("kind:rune")), ["Rune of Less", "Rune of Power"])
        self.assertEqual(find("kind:body"), ["Iron Plate"])

    def test_tag(self):
        self.assertEqual(sorted(find("tag:atlas")), ["Atlas Small", "Blood on the Stones"])
        self.assertEqual(find("tag:atlas kind:keystone"), ["Blood on the Stones"])
        self.assertEqual(find("tag:strength"), ["Iron Plate"], "a tag in words, as its chip shows it")

    def test_leave_out_a_kind(self):
        self.assertEqual(find("tag:atlas -kind:keystone"), ["Atlas Small"])

    def test_number_compare(self):
        self.assertEqual(sorted(find("level>=60")), ["Iron Plate", "Rune of Power"])
        self.assertEqual(find("level<20"), ["Rune of Less"])
        self.assertEqual(find("level=15"), ["Rune of Less"])
        self.assertEqual(find("limit<=1"), ["Rune of Power"])
        self.assertEqual(find("kind:rune level>15"), ["Rune of Power"])

    def test_a_number_the_row_lacks_never_matches(self):
        self.assertNotIn("Iron Will", find("level<100"))

    def test_or_with_filters(self):
        """Worm, 22 Dec 2026, "like Google": OR joins only the parts beside it, so level>=60 is needed of both."""
        self.assertEqual(sorted(find("kind:keystone OR kind:rune level>=60")), ["Rune of Power"])
        self.assertEqual(find("fire OR cold kind:notable"), find("(fire OR cold) kind:notable"))
        self.assertEqual(find("kind:notable fire OR cold"), find("(fire OR cold) kind:notable"))
        self.assertEqual(sorted(find("kind:keystone OR (kind:rune level>=60)")),
                         ["Blood on the Stones", "Iron Will", "Rune of Power"], "brackets group")
        self.assertEqual(find("OR fire OR OR cold OR"), find("fire OR cold"), "one with nothing beside it is skipped")


class OnTheRealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not gamesearch.load()["rows"]:
            raise unittest.SkipTest("no searchdata.json")

    def test_kind_keystone(self):
        got = gamesearch.search("kind:keystone")
        self.assertTrue(got)
        self.assertTrue(all("keystone" in gamesearch.kinds(r) for r in got))

    def test_level_on_bases(self):
        got = [r for r in gamesearch.search("level>=80") if r["g"] == "Armour"]
        self.assertTrue(got)
        for r in got:
            self.assertGreaterEqual(int(gamecards.card(r)["req"].split()[-1]), 80)


if __name__ == "__main__":
    unittest.main()
