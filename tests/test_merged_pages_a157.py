"""Owner, 25 Dec 2026, the audit canvas: Mod Lab is part of Settings \u203a Price checking ("Yes, it could be put with MODS YOU
HAVEN'T RATED"), Market Insights a tab of Price Checks ("It could be a tab under Price Checks.")."""
import os
import sys
import tkinter as tk
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.dirname(os.path.abspath(__file__))]
import offline                                          # noqa: E402
offline.on()                                            # the whole app starts here: as on a PC with no internet

from soe2 import features as FEAT, migrations, sidebar  # noqa: E402


class Lists(unittest.TestCase):
    def test_neither_is_a_page(self):
        side = [k for _g, ks in sidebar.GROUPS for k in ks]
        for k in ("ratemods", "insights"):
            self.assertNotIn(k, side)
            self.assertNotIn(k, FEAT.page_keys())

    def test_a_page_that_was_off_leaves_no_trace(self):
        S = {"pages_off": ["regex", "ratemods", "insights"],
             "migrations_done": [s[0] for s in migrations.STEPS if s[0] != "merged_pages_a157"]}
        self.assertEqual(migrations.run(S, "settings"), ["merged_pages_a157"])
        self.assertEqual(S["pages_off"], ["regex"])


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class InTheApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from soe2.app import App
        cls.root = tk.Tk()
        cls.root.geometry("1300x900+0+0")
        cls.app = App(cls.root)
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def test_every_old_way_to_mod_lab_opens_it_in_settings(self):
        a = self.app
        a.shell.open("pricecheck")
        a.shell.open("ratemods")                              # a saved page, a Dashboard tip, Go to anything
        self.root.update()
        self.assertTrue(a.shell.is_open("settings"))
        self.assertEqual(a.set_nb.titles[a.set_nb.cur], "Price checking")
        self.assertTrue(str(a.rm_page).startswith(str(a.rm_host)))
        self.assertGreaterEqual(int(a.rm_host.cget("height")), 520)
        for name in ("rm_setcv", "rm_cardcv", "rm_tablecv", "rm_seg", "ask_unrated_var"):
            self.assertTrue(getattr(a, name, None) is not None, name)
        a.rm_open("Rings")
        self.assertEqual(a.rm_set, "Rings")

    def test_a_rating_there_is_a_rating(self):
        from unittest import mock
        a = self.app
        a.shell.open("ratemods")
        with mock.patch.object(a, "rm_rate") as rate:
            a.rm_key_rate("S")
        rate.assert_called_once()

    def test_market_insights_is_a_tab(self):
        a = self.app
        self.assertEqual(a.shell.tab_titles("pricecheck"), ["History", "Favorites", "Market Insights"])
        a.shell.open("insights")
        self.root.update()
        self.assertEqual((a.shell.active, a.pc_view.get()), ("pricecheck", "Market Insights"))
        self.assertTrue(a.pc_ins_page.winfo_ismapped())
        self.assertEqual(set(a.ins_tables), {"mine", "seen"})
        a.shell.open_tab("pricecheck", "Check")
        self.root.update()
        self.assertFalse(a.pc_ins_page.winfo_ismapped())


if __name__ == "__main__":
    unittest.main()
