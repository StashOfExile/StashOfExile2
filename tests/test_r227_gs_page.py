"""r227, Game Search on the page after the owner's r226 test, through the real widgets:

  * a click on a branch's name opens it, picks it, and a second click folds it, the same as its arrow
  * the operator legend is one line with no ⓘ
  * kind:keystone or kind:rune lists keystones and runes on the page
  * a unique's mods all show, with no more or less; long flavor text may still fold

    DISPLAY=:88 python3.12 -m unittest tests.test_r227_gs_page"""
import os
import sys
import tempfile
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-r227page-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from soe2 import gamesearch  # noqa: E402
from soe2.core import gs_tree as GT  # noqa: E402
from test_gs_tree import project_data  # noqa: E402

PASSIVES = GT.PARENT + "Passives"


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class OnThePage(unittest.TestCase):
    def setUp(self):
        project_data(self)
        from soe2 import search_page as SP, style as S, themes as TH
        from soe2.config import SETTINGS
        from soe2.pages import gs_tabs as GTabs
        self.SP = SP
        self.root = tk.Tk()
        self.root.geometry("1600x1000")
        self.addCleanup(self.root.destroy)
        S.apply_look(TH.DEFAULT, self.root)
        for p in (mock.patch.dict(SETTINGS, {"gs_tabs": {"tabs": [{"id": "t1", "q": "", "cat": None}],
                                                         "current": "t1"}, "gs_side_by_side": False}),
                  mock.patch.object(GTabs, "save_json"), mock.patch.object(SP, "save_json")):
            p.start()
            self.addCleanup(p.stop)
        self.page = SP.SearchPage.__new__(SP.SearchPage)
        self.page.root = self.root
        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)
        self.page.build_search_window(body)
        self.root.update()
        self.addCleanup(self._cancel)

    def _cancel(self):
        for job in (self.page.gs_job, getattr(self.page, "gs_save_job", None)):
            if job:
                self.root.after_cancel(job)

    def click_name(self, nid):
        self.page.gs_tree.row(nid)[3].event_generate("<Button-1>")
        self.root.update()

    def search(self, text):
        self.page.gs_q.set(text)
        self.page._gs_go()
        self.root.update()
        return self.page.gs_last

    # ---- the tree
    def test_a_click_on_a_branch_name_opens_and_folds_it(self):
        tv = self.page.gs_tree
        before = [str(w) for w in tv.frame.winfo_children()]
        self.assertFalse(tv.shown("Keystones"))
        self.click_name(PASSIVES)
        self.assertTrue(tv.shown("Keystones"), "the first click opens it")
        self.assertEqual(self.page.gs_active, PASSIVES, "and picks it")
        self.click_name(PASSIVES)
        self.assertFalse(tv.shown("Keystones"), "the second click folds it")
        self.assertEqual(self.page.gs_active, PASSIVES, "it stays picked")
        self.search("life")
        self.assertFalse(tv.shown("Keystones"), "a search keeps it folded")
        self.click_name(PASSIVES)
        self.assertTrue(tv.shown("Keystones"), "a third click opens it again")
        self.assertEqual([str(w) for w in tv.frame.winfo_children()], before, "rows kept, not rebuilt")

    def test_a_click_on_an_open_branch_picked_below_folds_it(self):
        tv = self.page.gs_tree
        self.page.gs_pick("Keystones")
        self.root.update()
        self.assertTrue(tv.shown("Keystones"))
        self.click_name(PASSIVES)
        self.assertFalse(tv.shown("Keystones"))
        self.assertEqual(self.page.gs_active, PASSIVES)

    def test_the_arrow_folds_the_picked_branch_for_good(self):
        tv = self.page.gs_tree
        self.click_name(PASSIVES)
        tv.row(PASSIVES)[2].event_generate("<Button-1>")
        self.root.update()
        self.assertFalse(tv.shown("Keystones"))
        self.search("fire")
        self.assertFalse(tv.shown("Keystones"), "a search keeps it folded")

    def test_a_leaf_click_still_picks(self):
        self.click_name(PASSIVES)
        self.click_name("Keystones")
        self.assertEqual(self.page.gs_active, "Keystones")

    # ---- the legend
    def test_the_legend_is_one_line_with_no_info_mark(self):
        lg = self.page.gs_legend
        self.assertEqual(lg.master.winfo_children(), [lg], "nothing beside it")
        self.assertNotIn("ⓘ", lg.cget("text"))
        self.assertEqual(lg.cget("text"), self.SP.LEGEND)
        self.assertNotIn("\n", self.SP.LEGEND)
        self.assertLessEqual(lg.winfo_reqwidth(), 1920 - 240 - 32, "fits one line at 1080p")

    # ---- the search on the page
    def test_keystones_or_runes_on_the_page(self):
        got = self.search("kind:keystone or kind:rune")
        ks = {id(r) for r in gamesearch.search("kind:keystone")}
        ru = {id(r) for r in gamesearch.search("kind:rune")}
        self.assertTrue(ks and ru)
        self.assertEqual({id(r) for r in got}, ks | ru)
        self.assertEqual(self.search("kind:keystone OR kind:rune"), got)

    def test_level_compare_on_the_page(self):
        got = self.search("level>=60 kind:rune")
        self.assertTrue(got)
        self.assertEqual(len(self.search("level>60=rune")), len(self.search("level>60 rune")))

    # ---- a unique's mods
    def test_a_unique_shows_every_mod_with_no_more(self):
        self.search('name:"kaom\'s heart"')
        cards = self.page.gs_cards
        rows = [r for r in cards.rows if r["g"] == "Unique Items"]
        self.assertTrue(rows)
        r = rows[0]
        lay = cards._layout(r)
        words = " ".join(op[3] for op in lay["ops"] if op[0] == "text")
        for line in r["ul"]:
            for w in line.split():
                self.assertIn(w, words)
        self.assertNotIn("more ›", words, "no more or less on a unique")

    def test_every_unique_lists_every_stat(self):
        from soe2 import gamecards
        from soe2.core import gs_sections
        cards = self.page.gs_cards
        rows = [r for r in gamesearch.load()["rows"] if r["g"] == "Unique Items" and len(r.get("ul") or ()) > 3]
        self.assertTrue(rows)
        for r in rows[:40]:
            stats = gs_sections.sections(r, gamecards.card(r))["stats"]
            words = [op[3] for op in cards._layout(r)["ops"] if op[0] == "text"]
            last = stats[-1].split()[-1]
            self.assertIn(last, words, r["n"])


if __name__ == "__main__":
    unittest.main()
