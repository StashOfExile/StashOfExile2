"""r225, every Game Search row has the same sections, the passive layout from r223 for every category:

  1. the name with its kind tags          4. the stats in their inset block
  2. the item's properties, label | value  5. the details, label | value
  3. Requires Level N, muted               6. the tag chips
Item card order: properties, then requirements, then mods. A rune's or idol's slot effects are its stats, "Gloves:
Gain 3 Life", never a label in the details grid.

    python3.12 -m unittest tests.test_r225_gs_sections"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-r225sec-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import gamecards, gamesearch                     # noqa: E402
from soe2.core import gs_sections as S                     # noqa: E402

RUNE = {"n": "Rune of Accumulation", "g": "Soul Cores & Runes", "c": "Rune", "k": "", "db": True,
        "t": "x", "lines": [], "props": [["Crossbow Bow or Spear", "On Hitting an enemy, gains maximum added"],
                                         ["Gloves", "Gain 3 Life per Enemy Hit"], ["Kind", "Rune"], ["Limit", "1"],
                                         ["Requires level", "15"]]}
BASE = {"n": "Rusted Cuirass", "g": "Armour", "c": "Body Armour", "k": "str_armour",
        "t": "Armour 45 Movement Speed -500 Requires level 1"}
MOD = {"n": "of the Goliath", "g": "Modifiers", "c": "Suffix", "k": "Strength",
       "t": "+(25-27) to Strength | ilvl 55 | can roll on: ring, amulet"}
PASSIVE = {"n": "Iron Will", "g": "Keystones", "c": "Keystone", "k": "", "db": True, "t": "x",
           "lines": ["Strength's damage bonus applies to Spell Damage"], "props": [["Kind", "Keystone"], ["Flavor", "Hm."]]}


def secs(row):
    return S.sections(row, gamecards.card(dict(row)))


class Sections(unittest.TestCase):
    def test_a_rune_slots_are_its_stats(self):
        s = secs(RUNE)
        self.assertEqual(s["pills"], ("Rune",))
        self.assertEqual(s["stats"][:2], ["Crossbow Bow or Spear: On Hitting an enemy, gains maximum added",
                                          "Gloves: Gain 3 Life per Enemy Hit"])
        self.assertEqual(s["req"], "Requires Level 15")
        self.assertEqual(s["details"], [("Limit", "1")])
        self.assertEqual(s["base"], [])

    def test_a_base_keeps_the_item_card_order(self):
        s = secs(BASE)
        self.assertEqual((s["pills"], s["who"]), (("Body Armour",), "Strength"))
        self.assertEqual([a for a, _b in s["base"]], ["Armour", "Movement Speed"])
        self.assertEqual(s["req"], "Requires Level 1")
        self.assertEqual(S.ORDER, ("head", "base", "req", "stats", "details", "chips"))

    def test_a_mod_text_is_its_stats_and_its_level_a_detail(self):
        s = secs(MOD)
        self.assertEqual(s["stats"], ["+(25-27) to Strength"])
        self.assertEqual([a for a, _b in s["details"]], ["Item Level", "Rolls on"])
        self.assertEqual(s["base"], [])

    def test_a_passive_as_before(self):
        s = secs(PASSIVE)
        self.assertEqual(s["pills"], ("Keystone",))
        self.assertEqual(s["stats"], ["Strength's damage bonus applies to Spell Damage"])
        self.assertEqual(s["details"], [("Flavor", "Hm.")])


class EveryCategory(unittest.TestCase):
    """On the real data: every category's rows have a tag, and nothing is lost between the sections."""

    @classmethod
    def setUpClass(cls):
        d = gamesearch.load()
        if not d["rows"]:
            raise unittest.SkipTest("no searchdata.json")
        cls.rows = d["rows"]

    def test_every_row_has_a_kind_tag_and_keeps_its_words(self):
        for r in self.rows:
            c = gamecards.card(r)
            s = S.sections(r, c)
            with self.subTest(g=r["g"], n=r["n"]):
                self.assertTrue(s["pills"], "a kind tag")
                shown = len(s["base"]) + len(s["details"]) + len(s["stats"]) + bool(s["req"])
                self.assertGreaterEqual(shown + len(s["muted"]) + len(s["marks"]), len(c["lines"]) + len(c["muted"]))

    def test_no_socketable_slot_in_the_details(self):
        for r in self.rows:
            if r["g"] != "Soul Cores & Runes":
                continue
            labels = [a for a, _b in S.sections(r, gamecards.card(r))["details"]]
            self.assertTrue(set(labels) <= set(S.SOCKET_DETAILS), (r["n"], labels))


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Drawn(unittest.TestCase):
    """The card list draws the sections: the rune's tag boxed, its slot muted, no Kind line, Limit in the details."""

    def test_a_rune_card(self):
        import tkinter as tk
        from soe2 import style as St, themes as TH
        from soe2.cardlist import CardList
        root = tk.Tk()
        self.addCleanup(root.destroy)
        St.apply_look(TH.DEFAULT, root)
        cl = CardList(root, bg="#101010")
        cl.pack(fill="both", expand=True)
        root.geometry("1200x600")
        root.update()
        cl.set_rows([dict(RUNE)], set())
        root.update()
        ops = cl._layout(cl.rows[0])["ops"]
        texts = [(o[3], o[5]) for o in ops if o and o[0] == "text"]
        frames = [o for o in ops if o and o[0] == "frame" and o[5] == "strip"]
        self.assertEqual(len(frames), 1, "one boxed kind tag")
        self.assertIn(("Rune", "text"), texts)
        self.assertIn(("Gloves:", "muted"), texts)
        self.assertNotIn("Kind", [t for t, _c in texts])
        words = [t for t, _c in texts]
        self.assertLess(words.index("Requires Level 15"), words.index("Gloves:"), "requirements before the stats")
        self.assertLess(words.index("Gloves:"), words.index("Limit"), "the stats before the details")
        kids = list(cl.winfo_children())
        cl.set_rows([dict(RUNE), dict(PASSIVE)], set())
        self.assertEqual(list(cl.winfo_children()), kids, "new rows keep the list's widgets")


if __name__ == "__main__":
    unittest.main()
