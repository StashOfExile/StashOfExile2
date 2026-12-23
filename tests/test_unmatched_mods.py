"""3.4.0: unmatched_mods.txt keeps one wording per mod line, never a header, separator or empty line, and the
nearest trade wording weighs rare words above common ones."""
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import communitymods as CM  # noqa: E402
from soe2 import engine as EN  # noqa: E402
from soe2 import mods as M  # noqa: E402
from soe2 import settings_page as SP  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DAZE_STATS = ["Dazes on Hit", "Small Passive Skills in Radius also grant Dazes on Hit", "Allocates Shattering Daze",
              "Allocates Electrifying Daze", "#% increased Daze Buildup",
              "Causes Daze buildup equal to #% of Damage dealt", "#% chance to Maim on Hit"]


def stat_texts():
    """The game data's trade stat wordings: a real list to count word rarity on. The query's own wording is left
    out, as it is missing from the trade site's list."""
    with open(os.path.join(ROOT, "data", "gamedata.json"), encoding="utf-8") as f:
        d = json.load(f)
    out = set(DAZE_STATS)
    for e in d["stats"]:
        out.add(e["ref"])
        out.update(m["string"] for m in e.get("matchers", []))
    out.discard("#% chance to Daze on Hit")
    return sorted(out)


class NotAMod(unittest.TestCase):
    def test_headers_separators_and_empty_lines_are_not_mods(self):
        for line in ("{ Enhancement }", "{ Prefix Modifier \"Hale\" (Tier: 2) }", "｛ Enhancement ｝", "--------",
                     "", "   ", None, "—", "{ Unique Modifier }"):
            self.assertIsNone(M.unmatched_text(line), line)

    def test_a_mod_is_kept(self):
        self.assertEqual(M.unmatched_text("  9%   chance to Daze on Hit "), "9% chance to Daze on Hit")
        self.assertEqual(M.unmatched_text("-10% to Fire Resistance"), "-10% to Fire Resistance")


class RollRange(unittest.TestCase):
    def test_a_roll_range_after_a_number_is_dropped(self):
        self.assertEqual(M.unmatched_text("9(5-10)% chance to Daze on Hit"), "9% chance to Daze on Hit")
        self.assertEqual(M.unmatched_text("Adds 3(2-4) to 7(6-9) Fire Damage"), "Adds 3 to 7 Fire Damage")
        self.assertEqual(M.unmatched_text("1.5(1.2-1.8)% of Damage"), "1.5% of Damage")

    def test_text_in_brackets_stays(self):
        self.assertEqual(M.unmatched_text("#% increased Gold found in Map (Gold Piles)"),
                         "#% increased Gold found in Map (Gold Piles)")


class Kept(unittest.TestCase):
    """The same mod with and without its roll range is one line, written, listed and shared once."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, "unmatched_mods.txt")
        self.p = lambda name: os.path.join(self.dir, name)

    def write(self, *lines):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("".join(ln + "\n" for ln in lines))

    def test_written_once_and_never_a_header(self):
        eng = types.SimpleNamespace(logged_unmatched=set())
        with mock.patch.object(EN, "P", self.p):
            for text in ("9(5-10)% chance to Daze on Hit", "9% chance to Daze on Hit", "{ Enhancement }", "--------"):
                EN.Engine.log_unmatched(eng, text, "closest on trade site: None")
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(f.read(), "9% chance to Daze on Hit\t| closest on trade site: None\n")

    def test_listed_once_and_never_a_header(self):
        self.write("9(5-10)% chance to Daze on Hit\t| closest on trade site: maim on hit",
                   "{ Enhancement }\t| mod header word not known yet: shimmering (the mod is read as usual)",
                   "--------\t| Ring (Ruby Ring)",
                   "9% chance to Daze on Hit\t| closest on trade site: maim on hit")
        with mock.patch.object(SP, "P", self.p):
            rows = SP.SettingsPage.unmatched_rows()
        self.assertEqual([r[0] for r in rows], ["9% chance to Daze on Hit"])

    def test_shared_once_and_never_a_header(self):
        self.write("9(5-10)% chance to Daze on Hit\t| closest on trade site: None",
                   "{ Enhancement }\t| mod header word not known yet: shimmering (the mod is read as usual)",
                   "--------\t| Ring (Ruby Ring)",
                   "\t| Ring (Ruby Ring)",
                   "9% chance to Daze on Hit\t| Grim Bane (Ruby)")
        with mock.patch("soe2.config.P", self.p):
            sent = CM.unmatched_unsent({})
        self.assertEqual([u["text"] for u in sent], ["#% chance to Daze on Hit"])


class Nearest(unittest.TestCase):
    def test_daze_outweighs_chance_on_hit(self):
        near, score = M.nearest_stat("9% chance to Daze on Hit", DAZE_STATS, corpus=stat_texts())
        self.assertEqual(near, "Dazes on Hit")
        self.assertGreater(score, M.NEAREST_FLOOR)

    def test_over_the_whole_list(self):
        texts = stat_texts()
        self.assertEqual(M.nearest_stat("9% chance to Daze on Hit", texts)[0], "Dazes on Hit")

    def test_no_shared_word_offers_nothing(self):
        self.assertEqual(M.nearest_stat("Glorious Vortex", DAZE_STATS, corpus=stat_texts()), (None, 0.0))

    def test_find_stat_offers_it_as_the_guess_and_no_alias(self):
        table = {M.norm(t): {"explicit": f"explicit.stat_{i}"} for i, t in enumerate(stat_texts())}
        sid, _g, _f, guess = M.find_stat("9% chance to Daze on Hit", set(), table)
        self.assertIsNone(sid)                         # not shown to be the same effect: never matched to it
        self.assertEqual(guess, "dazes on hit")


class Dialog(unittest.TestCase):
    def test_no_exact_match_says_so_and_hints_the_nearest(self):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "unmatched_mods.txt"), "w", encoding="utf-8") as f:
            f.write("9(5-10)% chance to Daze on Hit\t| closest on trade site: maim on hit\n"
                    "#% increased Daze Buildup\t| closest on trade site: None\n")
        table = {M.norm(t): {"explicit": "x"} for t in stat_texts()}
        with mock.patch.object(SP, "P", lambda n: os.path.join(d, n)):
            rows = dict(SP.SettingsPage.unmatched_rows(table))
        self.assertEqual(rows["9% chance to Daze on Hit"], "Not on the trade site's filter list · Nearest: Dazes on hit")
        self.assertEqual(rows["#% increased Daze Buildup"], "#% increased daze buildup")


if __name__ == "__main__":
    unittest.main()
