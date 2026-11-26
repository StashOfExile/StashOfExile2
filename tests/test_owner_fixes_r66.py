"""Owner's checklist r66: Your Item and Compare, junk mods out of Craft Helper pairs, abyss mods marked Desecrated,
today's leagues in Farming Strategies, an open strat as a sidebar row."""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-r66-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Compare(unittest.TestCase):
    def test_marks(self):
        from soe2.youritem import mark_mods, _shape
        mine = [(_shape("+72 to maximum Energy Shield"), "P1", "+72 to maximum Energy Shield", "explicit"),
                (_shape("+41% to Cold Resistance"), "S1", "+41% to Cold Resistance", "fractured")]
        out, missing, shared = mark_mods([("P1", "+73(70-80) to maximum Energy Shield", "explicit"),
                                          ("P2", "+141 to maximum Mana", "explicit")], mine)
        self.assertEqual(shared, 1)
        self.assertTrue(out[0][1].startswith("✓ "))
        self.assertTrue(out[0][1].endswith("▲ 1"), "how far its roll is from yours")
        self.assertFalse(out[1][1].startswith("✓"))
        self.assertEqual([m[1] for m in missing], ["+41% to Cold Resistance"])


class JunkPairs(unittest.TestCase):
    def test_gold_found_is_no_pair(self):
        from soe2 import crafthelper as CH
        gold = "explicit.stat_1276056105"
        self.assertIn(gold, CH.junk_sids("tablet"))
        rows = [("Breach Precursor Tablet", 10, ["a", gold])] * 12 + [("Breach Precursor Tablet", 1, ["a"])] * 12
        self.assertFalse([p for p in CH.pairs("tablet", rows) if gold in (p["a"], p["b"])])


class Desecrated(unittest.TestCase):
    def test_abyss_lines(self):
        from soe2 import gearbook as G
        rows = {r["text"]: r for r in G.class_mods("helmet", "Ancestral Tiara")}
        self.assertTrue(rows["# to dexterity and intelligence"]["desecrated"])
        self.assertFalse(rows["# to intelligence"]["desecrated"])


class LeaguesAndSidebar(unittest.TestCase):
    def test_live_leagues(self):
        from soe2 import moneymakers as MM
        live = [lg[0] for lg in MM.LEAGUE_HISTORY if not lg[4]]
        self.assertIn("Standard", live)
        self.assertGreater(len(live), 1)

    def test_shell_open_item(self):
        import types
        from soe2.shell import Shell
        sh = Shell.__new__(Shell)
        sh.tabs = {"money": types.SimpleNamespace(value="All Strats", btns=["All Strats", "Strat Tracker"])}
        sh.tab_homes = {}
        sh._tabs_changed = lambda: None
        self.assertEqual(sh.tab_titles("money"), ["All Strats", "Strat Tracker"])
        sh.set_open_item("money", "Breach farm", under="All Strats")
        self.assertEqual(sh.tab_titles("money"), ["All Strats", "Breach farm", "Strat Tracker"], "under All Strats")
        self.assertEqual(sh.tab_current("money"), "Breach farm", "the open strat is the row that shows selected")
        sh.tabs["money"].value = "Strat Tracker"
        self.assertEqual(sh.tab_current("money"), "Strat Tracker")
        sh.set_open_item("money", None)
        self.assertEqual(sh.tab_titles("money"), ["All Strats", "Strat Tracker"])

class CompareTwoAlike(unittest.TestCase):
    def test_closer_roll_matches(self):
        from soe2.youritem import mark_mods, _shape
        t1, t2 = "41% increased Energy Shield", "100% increased Energy Shield"
        mine = [(_shape(t1), "P1", t1, "explicit"), (_shape(t2), "P1", t2, "desecrated")]
        out, missing, shared = mark_mods([("P1", "97% increased Energy Shield", "explicit")], mine)
        self.assertEqual(shared, 1)
        self.assertEqual(missing[0][1], t1, "97% is closer to your 100%")
        self.assertIn("▼ 3", out[0][1])


if __name__ == "__main__":
    unittest.main()
