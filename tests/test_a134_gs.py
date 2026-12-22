"""A134, Game Search after the owner's r227 test, 22 Dec 2026:

  * search words get a wavy underline in the theme's accent and keep their own color, in every theme
  * the hint over the operators has no ⓘ
  * each of Mageblood's legacies shows its bonus, read from the keyword data
  * kind: notable, with a space, reads as kind:notable

    DISPLAY=:88 python3.12 -m unittest tests.test_a134_gs"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_r225_gs_operators import find  # noqa: E402
from test_r227_gs_page import OnThePage as _Page  # noqa: E402
from soe2 import gamecards, gamesearch  # noqa: E402
from soe2.core import gs_query as Q  # noqa: E402
from soe2.ui import wavemark  # noqa: E402

LEGACIES = 14


class Query(unittest.TestCase):
    def test_a_space_after_a_filter_is_fine(self):
        for loose, tight in (("kind: notable", "kind:notable"), ("(fire OR cold) kind: notable", "(fire OR cold) kind:notable"),
                             ('kind: "small passive"', 'kind:"small passive"'), ("fire -kind: notable", "fire -kind:notable"),
                             ("level >= 60", "level>=60"), ("level: 60 .. 70", "level:60..70"), ("KIND: Notable", "kind:notable")):
            self.assertEqual(find(loose), find(tight), loose)
            self.assertEqual(Q.parse(loose).words, Q.parse(tight).words, loose)
        self.assertEqual(find("(fire OR cold) kind: notable"), ["Cold Thing", "Fire Thing"])

    def test_a_filter_with_no_word_yet_changes_nothing(self):
        self.assertEqual(find("fire kind:"), find("fire"))
        self.assertEqual(find("fire kind: OR cold"), find("fire OR cold"))
        self.assertEqual(Q.parse('"level >= 60"').words, ["level >= 60"], "quotes keep their spaces")


class Words(unittest.TestCase):
    def test_every_match_once(self):
        self.assertEqual(gamecards.matches("Firefire of Cold", ["fire", "cold", ""]), [(0, 8), (12, 16)])
        self.assertEqual(gamecards.matches("Legacy", ["leg", "gacy"]), [(0, 6)])
        self.assertEqual(gamecards.matches("Legacy", []), [])

    def test_the_wave_goes_up_and_down_and_ends_at_the_word(self):
        p = wavemark.points(10, 31, 50, 2, 5)
        self.assertEqual((p[0], p[-2]), (10, 31))
        self.assertEqual(set(p[1::2]), {48, 52})


class Page(_Page):
    for _n in dir(_Page):                                  # the page's setup only, not r227's own tests again
        if _n.startswith("test_"):
            locals()[_n] = None
    del _n

    def waves(self, cv):
        return cv.find_withtag("wave")

    def test_matches_wave_in_every_theme_and_keep_their_color(self):
        from soe2 import style as S, themes as TH
        from soe2.style import C
        self.search("legacy of amethyst")
        cv = self.page.gs_cards.canvas
        names = [t.id for t in TH.ordered()]
        self.assertGreater(len(names), 3)
        for name in names:
            S.apply_look(name, self.root)
            self.page.gs_cards._redraw()
            got = self.waves(cv)
            self.assertTrue(got, name)
            self.assertEqual({cv.itemcget(i, "fill") for i in got}, {C["accent"]}, name)
            whole = [i for i in cv.find_all() if cv.type(i) == "text" and cv.itemcget(i, "text") == "Legacy of Amethyst"]
            self.assertEqual({cv.itemcget(i, "fill") for i in whole}, {C["text"]}, name)

    def test_the_stat_blocks_and_the_picked_category_read_in_every_theme(self):
        """Gruvbox Light drew its stat blocks dark with dark text, and the picked category pale on pale."""
        from soe2 import style as S, themes as TH

        def far(a, b):
            return abs(TH.hls(a)[1] - TH.hls(b)[1])
        self.search("legacy of amethyst")
        cv = self.page.gs_cards.canvas
        for name in [t.id for t in TH.ordered()]:
            S.relook(self.root, name)                      # a live change, as Settings does it
            self.root.update()
            C = S.C
            fills = {cv.itemcget(i, "fill") for i in cv.find_all() if cv.type(i) == "rectangle"}
            self.assertTrue(fills, name)
            self.assertGreater(min(far(f, C["text"]) for f in fills), 0.25, (name, fills, C["text"]))
            self.assertEqual({cv.itemcget(i, "fill") for i in self.waves(cv)}, {C["accent"]}, name)
            self.assertEqual(str(cv.cget("bg")), C["panel2"], name)
            row, label = self.page.gs_tree.row(None)[1], self.page.gs_tree.row(None)[3]
            self.assertGreater(far(str(label.cget("fg")), str(row.cget("bg"))), 0.25, name)

    def test_no_search_word_no_wave(self):
        self.search("kind:keystone")
        self.assertFalse(self.waves(self.page.gs_cards.canvas))

    def test_anoints_wave_too(self):
        self.page.gs_pick(gamesearch.ANOINTS)
        self.search("isolation")
        cvs = [w for w in self.page.gs_text.winfo_children() if isinstance(w, tk.Canvas)]
        self.assertTrue(cvs)
        self.assertTrue(all(self.waves(c) for c in cvs))
        self.search("")
        self.root.update()
        self.assertFalse([w for w in self.page.gs_text.winfo_children() if isinstance(w, tk.Canvas)], "none left behind")

    def test_the_hint_has_no_info_mark(self):
        row = self.page.gs_hint.master
        self.assertEqual(row.winfo_children(), [self.page.gs_hint])
        self.assertNotIn("ⓘ", self.page.gs_hint.cget("text"))

    def test_mageblood_says_what_each_legacy_gives(self):
        got = {r["n"]: r for r in self.search("mageblood")}["Mageblood"]
        lines = gamecards.card(got)["lines"]
        legs = [x for x in lines if x.startswith("Legacy of ")]
        self.assertEqual(len(legs), LEGACIES)
        self.assertIn("Legacy of Amethyst: +45% to Chaos Resistance", legs)
        kw = {r["n"]: r["t"] for r in gamesearch.load()["rows"] if r["g"] == "Keywords & Mechanics"}
        for x in legs:
            name, what = x.split(": ", 1)
            self.assertIn(what, kw[name], "the words are the game data's own")
        self.assertIn("Mageblood", [r["n"] for r in self.search('mod:"maximum fire resistance"')], "and they are searched")


del _Page

if __name__ == "__main__":
    unittest.main()
