"""Dashboard: a part is hidden when its feature is off (nothing greyed out; the rest moves up and widens), and a
Start here card is hidden once it is done.

    python3.12 -m unittest tests.test_dashboard_parts          (or tests/runall.sh)"""
import os
import sys
import tempfile
import time
import tkinter as tk
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-dash-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import dashboard_page as D            # noqa: E402
from soe2 import features as FEAT               # noqa: E402
from soe2.config import SETTINGS                # noqa: E402


class FakeApp:
    def __init__(self, recs=()):
        self.recs, self.records, self.shell = list(recs), {}, None

    def pc_recs(self):
        return self.recs


REC = {"id": 1, "src": "pc", "time": time.time(), "item": {"name": "Tabula Rasa"}, "est": 1.0, "prices": [1]}
WEALTH = {"total": 5.0, "today": 1.0, "n": 3, "ts": time.time(), "series": []}


class Parts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.geometry("1200x900")
        from soe2 import style
        style.apply_look()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        for k in ("wealth", "price", "overlay"):
            FEAT.set_on(k, True)
        self._feat = dict(FEAT.cfg())
        self._wn, self._mp = D.wealth_numbers, D.map_numbers
        D.wealth_numbers = lambda now=None: None
        D.map_numbers = lambda now=None: None
        self._hr = D.helper_rows
        D.helper_rows = lambda: [("Map profit", False), ("Temple Helper", False)]

    def tearDown(self):
        D.wealth_numbers, D.map_numbers, D.helper_rows = self._wn, self._mp, self._hr
        FEAT.cfg().update(self._feat)

    def page(self, recs=()):
        d = D.Dashboard(FakeApp(recs), self.root)
        d.pack(fill="both", expand=True)
        self.root.update()
        d.redraw()
        return d

    @staticmethod
    def texts(d):
        # a theme may draw box titles in capitals: read them back as written
        got = [d.itemcget(i, "text") for i in d.find_all() if d.type(i) == "text"]
        return [t.capitalize() if len(t) > 3 and t.isupper() else t for t in got]

    @staticmethod
    def edges(d, text):
        for i in d.find_all():
            if d.type(i) == "text" and d.itemcget(i, "text") in (text, text.upper()):
                return d.bbox(i)

    def test_wealth_off_no_wealth_tiles(self):
        d = self.page()
        self.assertIn("Stash worth", self.texts(d))
        self.assertIn("Change", self.texts(d))
        self.assertIn("At a glance", [t.capitalize() for t in self.texts(d)])    # the numbers share one titled box
        FEAT.set_on("wealth", False)
        d.redraw()
        t = self.texts(d)
        self.assertNotIn("Stash worth", t)
        self.assertNotIn("Change", t)
        self.assertNotIn("See what you have earned", t)
        self.assertIn("Items price checked today", t)

    def test_price_off_no_pickup_helpers_full_width(self):
        d = self.page()
        before = d.bbox(self.find(d, "All helpers"))
        FEAT.set_on("price", False)
        d.redraw()
        t = self.texts(d)
        self.assertNotIn("Pick up where you left off", t)
        self.assertNotIn("Items price checked today", t)
        self.assertNotIn("Know what an item is worth", t)
        self.assertIn("Helpers", t)
        after = d.bbox(self.find(d, "All helpers"))
        self.assertGreater(after[2], before[2] - 1)              # the right edge stays
        self.assertLess(d.bbox(self.find(d, "Helpers"))[0], 60)  # ... and it starts at the page margin

    @staticmethod
    def find(d, text):
        for i in d.find_all():
            if d.type(i) == "text" and d.itemcget(i, "text") in (text, text.upper()):
                return i

    def test_all_off_empty_state_one_button(self):
        for k in ("wealth", "price", "overlay"):
            FEAT.set_on(k, False)
        d = self.page()
        t = self.texts(d)
        self.assertIn("Your Dashboard shows the parts you turn on.", t)
        self.assertEqual(sorted(a for a in d.acts if a.startswith("b_")), ["b_feat"])
        for gone in ("Start here", "Helpers", "Pick up where you left off", "Stash worth"):
            self.assertNotIn(gone, t)

    def test_done_card_hidden(self):
        d = self.page()
        self.assertIn("Know what an item is worth", self.texts(d))
        self.assertIn("Start here", self.texts(d))
        d = self.page([REC])
        self.assertNotIn("Know what an item is worth", self.texts(d))
        self.assertIn("See what you have earned", self.texts(d))
        D.wealth_numbers = lambda now=None: WEALTH
        D.helper_rows = lambda: [("Map profit", True)]
        d = self.page([REC])
        self.assertNotIn("Start here", self.texts(d))            # all three done: the section goes

    def test_visible_parts(self):
        v = D.visible_parts(False, False, False)
        self.assertTrue(v["start_price"] and v["start_wealth"] and v["start_overlay"] and not v["empty"])
        FEAT.set_on("overlay", False)
        v = D.visible_parts(False, False, False)
        self.assertFalse(v["start_overlay"] or v["map"])


if __name__ == "__main__":
    unittest.main()


class PatchBadge(Parts):
    """n20261130y owner: new patch notes put a badge beside the Patch Notes title; the one switch hides it."""
    def setUp(self):
        super().setUp()
        from soe2 import patchnotes as PN
        self.keep = {k: SETTINGS.get(k) for k in ("patch_new", "patch_alert_off")}
        self._refresh = PN.refresh
        PN.refresh = lambda *a, **k: False                   # no board in tests

    def tearDown(self):
        from soe2 import patchnotes as PN
        PN.refresh = self._refresh
        for k, v in self.keep.items():
            SETTINGS.pop(k, None) if v is None else SETTINGS.__setitem__(k, v)
        super().tearDown()

    def test_badge_and_its_switch(self):
        SETTINGS["patch_new"] = ["https://a", "https://b"]
        SETTINGS.pop("patch_alert_off", None)
        d = self.page()
        self.assertIn("● 2 new", self.texts(d))
        SETTINGS["patch_alert_off"] = True
        d.redraw()
        self.assertNotIn("● 2 new", self.texts(d))
        SETTINGS.pop("patch_alert_off", None)
        SETTINGS["patch_new"] = []
        d.redraw()
        self.assertFalse(any(t.endswith(" new") and t.startswith("●") for t in self.texts(d)))

    def test_an_admin_hides_a_post_ggg_took_down(self):
        """A146, owner: the 1.0.1 notes stayed listed after GGG removed the post."""
        from unittest import mock
        from soe2 import patchnotes as PN
        U = "https://pathofexile2.com/community/post/"
        have = {"at": 1, "notes": [{"title": "1.0.1 Patch Notes", "url": U + "1", "at": 2},
                                   {"title": "1.0.0c Hotfix 5", "url": U + "2", "at": 1}]}
        SETTINGS["patch_new"] = [U + "1", U + "2"]
        with mock.patch.object(PN, "cached", lambda: have), \
                mock.patch.object(PN, "save_json", lambda f, d: have.update(d) if f == PN.FILE else None):
            d = self.page()
            self.assertNotIn("Hide", self.texts(d), "players never see it")
            d.app.share_is_admin = lambda: True
            d.app.run_bg = lambda work, done: done(work())
            d.redraw()
            self.assertEqual(self.texts(d).count("Hide"), 2, "each post, not the pinned link")
            with mock.patch("tkinter.messagebox.askyesno", return_value=False), mock.patch("soe2.board.call") as call:
                d.acts["pnhide_1"]()
            call.assert_not_called()
            with mock.patch("tkinter.messagebox.askyesno", return_value=True), \
                    mock.patch("tkinter.messagebox.showinfo") as told, \
                    mock.patch("soe2.board.call", return_value=(False, "down")):
                d.acts["pnhide_1"]()
            told.assert_called_once()
            self.assertEqual(len(have["notes"]), 2, "the board said no: the row stays")
            with mock.patch("tkinter.messagebox.askyesno", return_value=True), \
                    mock.patch("soe2.board.call", return_value=(True, {"hidden": 1})) as call:
                d.acts["pnhide_1"]()
            call.assert_called_once_with("POST", "/patchnotes/hide", body={"url": U + "1"})
            d.redraw()
            self.assertNotIn("1.0.1 Patch Notes", self.texts(d))
            self.assertIn("1.0.0c Hotfix 5", self.texts(d))
            self.assertEqual(SETTINGS["patch_new"], [U + "2"], "and it is no longer counted as new")

    def test_no_fetch_while_hidden_or_in_the_tray(self):
        from soe2 import patchnotes as PN
        asked = []
        PN.refresh = lambda *a, **k: asked.append(1)
        for w in self.root.winfo_children():
            w.destroy()
        d = self.page()
        self.root.deiconify()
        self.root.update()
        d.redraw()
        self.assertTrue(d.winfo_viewable())
        self.assertTrue(asked, "shown: the fetch runs")
        asked.clear()
        d.app.in_tray = True
        d.redraw()
        self.assertEqual(asked, [], "in the tray: a timer's redraw asks nothing")
        d.app.in_tray = False
        d.pack_forget()
        self.root.update()
        d.redraw()
        self.assertEqual(asked, [], "on another page: nothing")



class SharePrompt(Parts):
    """i0502 #16: the share card's words wrap left of its buttons, and the box holds them."""
    def test_words_stay_left_of_the_buttons(self):
        for w in self.root.winfo_children():
            w.destroy()
        d = self.page()
        for wide in (1100, 700):
            d.delete("all")
            bottom = d._share_prompt(20, 20, wide, False)
            words = d.bbox("sh_words")
            buttons = d.bbox("sh_yes")
            self.assertLess(words[2], buttons[0], f"width {wide}")
            self.assertLessEqual(words[3], bottom, "the box holds the words")
            self.assertLessEqual(d.bbox("sh_card")[3], bottom + 2)
            items = d.find_all()
            self.assertEqual(d.find_withtag("sh_card")[0], items[0], "the box is under the words")


class UsagePrompt(Parts):
    """r236: the Count me as a user card's line ran under its buttons."""
    def test_words_stay_left_of_the_buttons(self):
        for w in self.root.winfo_children():
            w.destroy()
        d = self.page()
        for wide in (1100, 980, 700):
            d.delete("all")
            bottom = d._usage_prompt(20, 20, wide, False)
            words = d.bbox("us_words")
            self.assertLess(words[2], d.bbox("us_yes")[0], f"width {wide}")
            self.assertLessEqual(words[3], bottom, "the box holds the words")
            self.assertEqual(d.find_withtag("us_card")[0], d.find_all()[0], "the box is under the words")
