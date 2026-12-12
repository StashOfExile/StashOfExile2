"""a37: Game Search's browser-style tabs. + opens one, × closes one, a click shows one; each keeps its own search and
category; a switch shows a frame built once, and the tabs are saved."""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.pages import gs_tabs as GT  # noqa: E402


class Pure(unittest.TestCase):
    def test_title(self):
        self.assertEqual(GT.tab_title("  ", "Game Search"), "Game Search")
        self.assertEqual(GT.tab_title("cold   -support", "G"), "cold -support")
        self.assertEqual(len(GT.tab_title("x" * 50, "G")), GT.TITLE_CHARS)

    def test_saved(self):
        self.assertEqual(GT.saved_tabs(None), ([{"id": "t1", "q": "", "cat": None}], "t1"))
        tabs, cur = GT.saved_tabs({"tabs": [{"id": "t1", "q": "a"}, {"id": "t4", "q": "b", "cat": "Armour"}, "bad"],
                                   "current": "t4"})
        self.assertEqual([t["id"] for t in tabs], ["t1", "t4"])
        self.assertEqual((tabs[1]["cat"], cur), ("Armour", "t4"))
        self.assertEqual(GT.saved_tabs({"tabs": [{"id": "t1"}], "current": "gone"})[1], "t1")


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Tabs(unittest.TestCase):
    def setUp(self):
        from soe2 import search_page as SP, style as S, themes as TH
        from soe2.config import SETTINGS
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.geometry("1400x900+0+0")
        S.apply_look(TH.DEFAULT, self.root)
        was = {k: SETTINGS.get(k) for k in ("gs_tabs", "gs_recent")}

        def back():
            for k, v in was.items():
                SETTINGS.pop(k, None) if v is None else SETTINGS.__setitem__(k, v)
        self.addCleanup(back)
        SETTINGS["gs_tabs"] = {"tabs": [{"id": "t1", "q": "astramentis", "cat": None},
                                        {"id": "t2", "q": "", "cat": "Armour"}], "current": "t1"}
        for p in (mock.patch.object(GT, "save_json"), mock.patch.object(SP, "save_json")):
            p.start()
            self.addCleanup(p.stop)
        page = self.page = SP.SearchPage.__new__(SP.SearchPage)       # the App mixin, without the App
        page.root = self.root
        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)
        page.build_search_window(body)
        self.root.update()

    def test_each_tab_its_own_search_built_once(self):
        p = self.page
        self.assertEqual(p._gs_tab_items(), [("t1", "astramentis"), ("t2", "Game Search")])
        first_entry, first_cards = p.gs_entry, p.gs_cards
        self.assertEqual(p.gs_q.get(), "astramentis")
        self.assertIsNone(p.gs_tabs["t2"]["frame"], "a hidden tab is built when first shown")
        p.gs_tab_pick("t2")
        self.root.update()
        self.assertEqual((p.gs_q.get(), p.gs_active), ("", "Armour"))
        self.assertIsNot(p.gs_entry, first_entry)
        second = p.gs_tabs["t2"]["frame"]
        p.gs_tab_pick("t1")
        self.root.update()
        self.assertIs(p.gs_entry, first_entry, "the same widgets come back")
        self.assertIs(p.gs_cards, first_cards)
        self.assertTrue(first_entry.winfo_ismapped())
        self.assertFalse(second.winfo_ismapped())
        p.gs_tab_pick("t2")
        self.assertIs(p.gs_tabs["t2"]["frame"], second, "never built again")

    def test_new_close_and_save(self):
        from soe2.config import SETTINGS
        p = self.page
        p.gs_tab_new()
        self.root.update()
        self.assertEqual(p.gs_order, ["t1", "t2", "t3"])
        self.assertEqual(p.gs_tab_cur, "t3")
        p.gs_q.set("kaom")
        p._gs_flush()
        p._gs_saved()
        self.assertEqual(SETTINGS["gs_tabs"]["tabs"][2], {"id": "t3", "q": "kaom", "cat": None})
        self.assertEqual(SETTINGS["gs_tabs"]["current"], "t3")
        frame = p.gs_tabs["t3"]["frame"]
        p.gs_tab_close("t3")
        self.assertEqual((p.gs_order, p.gs_tab_cur), (["t1", "t2"], "t2"), "the tab beside it shows")
        self.assertFalse(frame.winfo_exists())
        self.assertEqual([t["id"] for t in SETTINGS["gs_tabs"]["tabs"]], ["t1", "t2"])
        p.gs_tab_close("t1")
        self.assertEqual(p.gs_order, ["t2"])
        self.assertTrue(p.gs_strip.closable(), "owner, 12 Dec: a last tab with a category shows its x")
        p.gs_tab_close("t2")
        self.assertEqual((p.gs_order, p.gs_q.get(), p.gs_active), (["t2"], "", None), "x on the last tab: back to the start")
        self.assertFalse(p.gs_strip.closable(), "an empty last tab has no x")
        p.gs_q.set("kaom")
        self.root.update()
        self.assertTrue(p.gs_strip.closable(), "a typed search brings the x back")
        p.gs_q.set("")
        p.gs_pick("Armour")
        self.assertTrue(p.gs_strip.closable(), "so does a picked category")

    def test_strip_clicks(self):
        p = self.page
        p.gs_strip.paint()
        acts = [h[2] for h in p.gs_strip.hits]
        self.assertEqual(acts, [("close", "t1"), ("pick", "t1"), ("close", "t2"), ("pick", "t2"), ("add", None)])
        x = next(h[0] for h in p.gs_strip.hits if h[2] == ("add", None))
        p.gs_strip._click(type("E", (), {"x": x + 2})())
        self.assertEqual(len(p.gs_order), 3)
        words = [p.gs_strip.itemcget(i, "text") for i in p.gs_strip.find_all() if p.gs_strip.type(i) == "text"]
        self.assertIn("+", words)
        self.assertEqual(words.count("×"), 3)
        self.assertEqual(p.gs_strip.add_tip, "New search tab")


if __name__ == "__main__":
    unittest.main()
