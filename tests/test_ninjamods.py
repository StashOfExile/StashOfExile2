"""A95, Worm, 19 Dec 2026: Game Search's newest patch shows each unique's mods this league, from the poe.ninja unique
lists the app already keeps, so a hand-written source a patch behind can't hide a change. Radiant Grief at 1.0 is
the owner's example: Path of Building still had its 0.5 mods."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import gamesnap  # noqa: E402
from soe2.core import ninjamods as N  # noqa: E402
from soe2.core import patchdiff  # noqa: E402


def mod(text):
    return {"text": text, "optional": False}


# The shape of one poe.ninja item overview line, as Wealth reads it; the text is the game's.
RG = {"name": "Radiant Grief", "baseType": "Lace Hood", "corrupted": False, "listingCount": 6959,
      "grantedSkillModifiers": [mod("Level (6-19) Radiance")],
      "explicitModifiers": [mod("(80-100)% increased [Evasion|Evasion] Rating"), mod("+(30-50) to maximum Life"),
                            mod("+(25-34)% to [Resistances|Fire Resistance]"),
                            mod("30% increased [LightRadius|Light Radius]"),
                            mod("Increases and Reductions to [LightRadius|Light Radius] also\napply to "
                                "[Ignite|Ignite] [BuffMagnitude|Magnitude]")]}
RG_RUNE = dict(RG, baseType="Runemastered Lace Hood", listingCount=43, explicitModifiers=[mod("only on runemastered")])
POB_10 = {"base": "Lace Hood", "explicit": ["(80-100)% increased Evasion Rating", "+(25-35)% to Fire Resistance",
                                            "30% increased Light Radius",
                                            "Enemies in your Presence are Ignited as though dealt 200 Base Fire Damage"],
          "versions": {"Current": [], "Pre 0.5.0": ["old"]}}
GAME = {"UniqueMaximumLife9": {"text": "+(30-50) to maximum Life"},
        "UniqueMaximumLife10": {"text": "+(20-60) to maximum Life"},
        "UniqueColdResist3": {"text": "+(20-40)% to [Resistances|Cold Resistance]"}}


class Parse(unittest.TestCase):
    def test_tags_and_breaks(self):
        self.assertEqual(N.clean("30% increased [LightRadius|Light Radius]"), "30% increased Light Radius")
        self.assertEqual(N.lines_of("a [X|b] also\napply [Y]"), ["a b also", "apply Y"])

    def test_plain_line_wins(self):
        got = N.from_overview({"lines": [RG_RUNE, RG, dict(RG, corrupted=True, listingCount=99999)]})
        self.assertEqual(got["Radiant Grief"]["base"], "Lace Hood")
        self.assertEqual(got["Radiant Grief"]["explicit"][0], "Grants Skill: Level (6-19) Radiance")


class TrueRanges(unittest.TestCase):
    def test_seen_rolls_keep_the_mods_range(self):
        self.assertTrue(N.holds("+(25-35)% to Fire Resistance", "+(25-34)% to Fire Resistance"))
        self.assertFalse(N.holds("+(15-25)% to Fire Resistance", "+(25-34)% to Fire Resistance"))
        self.assertFalse(N.holds("+(20-40)% to Lightning Resistance", "-(20-40)% to Lightning Resistance"))

    def test_tightest_game_mod(self):
        idx = N.game_index(GAME)
        self.assertEqual(N.true_line("+(31-49) to maximum Life", [], idx), "+(30-50) to maximum Life")
        self.assertEqual(N.true_line("+(10-15) to maximum Life", [], idx), "+(10-15) to maximum Life", "none holds it")


class RadiantGrief(unittest.TestCase):
    def test_owner_example(self):
        uniques = {"Radiant Grief": {k: (dict(v) if isinstance(v, dict) else list(v)) for k, v in POB_10.items()}}
        self.assertEqual(N.overlay(uniques, N.from_overview({"lines": [RG]}), GAME), 1)
        u = uniques["Radiant Grief"]
        self.assertEqual(u["explicit"], ["Grants Skill: Level (6-19) Radiance", "(80-100)% increased Evasion Rating",
                                         "+(30-50) to maximum Life", "+(25-35)% to Fire Resistance",
                                         "30% increased Light Radius", "Increases and Reductions to Light Radius also",
                                         "apply to Ignite Magnitude"])
        self.assertEqual(u["versions"]["Current"], u["explicit"])
        self.assertEqual(u["versions"]["Pre 0.5.0"], ["old"], "its history stays")
        old_05 = ["(80-100)% increased Evasion Rating", "+(15-25)% to Fire Resistance", "30% increased Light Radius",
                  "Enemies in your Presence are Ignited as though dealt 200 Base Fire Damage"]
        kinds = [k for k, _a, _b in patchdiff.align(old_05, u["explicit"])]
        self.assertEqual(kinds.count("added"), 4)
        self.assertEqual(kinds.count("removed"), 1)
        self.assertEqual(kinds.count("changed"), 1)


class OnlyItsLeague(unittest.TestCase):
    """The lists change the newest snapshot only when they are for that patch's league."""

    def snap(self):
        return {"uniques": {"Radiant Grief": dict(POB_10, explicit=list(POB_10["explicit"]))}, "mods": GAME}

    def prices(self, league):
        return {"league": league, "parts": {"UniqueArmours": {"mods": N.from_overview({"lines": [RG]})}}}

    def test_same_league(self):
        s = self.snap()
        self.assertEqual(gamesnap.league_mods(s, "1.0.0.2.4", self.prices("Conquerors of Wraeclast")), 1)
        self.assertIn("+(30-50) to maximum Life", s["uniques"]["Radiant Grief"]["explicit"])
        s = self.snap()
        self.assertEqual(gamesnap.league_mods(s, "1.0.0.2.4", self.prices("HC Conquerors of Wraeclast")), 1)

    def test_other_league_or_none(self):
        for prices in (self.prices("Forbidden Rites"), {}, {"league": "Conquerors of Wraeclast"}):
            s = self.snap()
            gamesnap.league_mods(s, "1.0.0.2.4", prices)
            self.assertEqual(s["uniques"]["Radiant Grief"]["explicit"], POB_10["explicit"])


if __name__ == "__main__":
    unittest.main()
