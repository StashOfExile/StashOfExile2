"""Worm, r229, 22 Dec 2026: Renamed "should stand out more than that, maybe in orange, following the same ~changed
standard we use elsewhere". One place says how a change looks, soe2/core/changemark.py, and every screen takes it."""
import glob
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import gamecards, gamesearch, themes  # noqa: E402
from soe2.core import changemark as CM, gs_sections  # noqa: E402
from soe2.style import contrast, mix  # noqa: E402


class OneStandard(unittest.TestCase):
    def test_compare_uses_it(self):
        from soe2.cardlist import CardList
        self.assertIs(CardList.MARK, CM.MARK)
        self.assertIs(CardList.BAND, CM.BAND)
        self.assertEqual(CardList.LEGEND, (("+ added", "green"), ("− removed", "red"), ("~ changed", "accent")))

    def test_nothing_else_spells_the_marks(self):
        bad = []
        for f in glob.glob(os.path.join(ROOT, "soe2", "**", "*.py"), recursive=True):
            if f.endswith(("changemark.py", "whatsnew.py")):       # What's New is text a person wrote
                continue
            with open(f, encoding="utf-8") as fh:
                for i, line in enumerate(fh, 1):
                    if re.search(r'"(~ ?|\+ |− )(Changed|Renamed|New|Removed|added|removed|changed)', line):
                        bad.append(f"{os.path.relpath(f, ROOT)}:{i}")
        self.assertEqual(bad, [])

    def test_a_renamed_and_a_removed_row(self):
        row = next(r for r in gamesearch.search("infernoclasp") if r["n"] == "Molten Tenet")
        self.assertEqual(gs_sections.sections(row, gamecards.card(row))["marks"], [("changed", "~ Renamed from Infernoclasp")])
        row = next(r for r in gamesearch.search("poison iii") if r["n"] == "Poison III")
        self.assertEqual(gs_sections.sections(row, gamecards.card(row))["marks"], [("removed", "− Removed")])

    def test_a_compared_row(self):
        """The rows of Removed in 1.0 and Changed in 1.0 carry the same marks, once."""
        rows = [r for r in gamesearch.search("poison") if r.get("chg_status")]
        self.assertGreater(len(rows), 3)
        for r in rows:
            s = gs_sections.sections(r, gamecards.card(r))
            kind = CM.STATUS[r["chg_status"]]
            self.assertEqual([w for k, w in s["marks"] if k == kind][:1], [CM.say(kind, r["chg_status"])], r["n"])
            self.assertFalse(s["who"].startswith(r["chg_status"]), s["who"])

    def test_the_lines_under_the_stats(self):
        self.assertEqual([CM.of(x) for x in ("New in 1.0", "Changed in 1.0", "Removed in 1.0", "Renamed from A, B", "Supports x")],
                         ["added", "changed", "removed", "changed", None])

    def test_the_words_read_on_their_fill_in_every_theme(self):
        packs = themes.load_packs()
        self.assertGreater(len(packs), 10)
        for pid, p in packs.items():
            c = p.legacy()
            for kind, (_s, ck) in CM.MARK.items():
                for g in (c["panel"], c["bg"]):
                    band = mix(g, c[ck], CM.MIX[kind])
                    self.assertGreaterEqual(contrast(CM.legible(c[ck], band, c["text"]), band), 4.5, (pid, kind))


if __name__ == "__main__":
    unittest.main()
