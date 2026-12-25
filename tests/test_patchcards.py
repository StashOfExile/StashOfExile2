"""Game Search Compare's Changes view, owner's mockups C and D: number cards, new and removed chips."""
import gzip
import json
import os
import sys
import tempfile
import tkinter as tk
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import gamesnap  # noqa: E402
from soe2.core import patchcards as PC  # noqa: E402


def row(name, chg, status="Changed", cls="Unique Boots"):
    return {"n": name, "c": cls, "g": "Changed in 1.0", "chg_status": status, "chg": chg}


class Name(unittest.TestCase):
    def test_view_is_called_changes(self):
        """Owner, 13 Dec 2026: the Dashboard has Patch Notes, so this view is Changes."""
        from soe2.pages.gs_notes import VIEWS
        self.assertEqual(dict(VIEWS)["notes"], "Changes")


class Numbers(unittest.TestCase):
    def test_which_way(self):
        self.assertEqual(PC.number_change("30% increased Movement Speed", "(15-30)% increased Movement Speed"),
                         ("30%", "(15-30)%", "higher"))
        self.assertEqual(PC.number_change("+60 to Spirit", "+100 to Spirit"), ("+60", "+100", "lower"))
        self.assertEqual(PC.number_change("-10% to Cold Resistance", "-5% to Cold Resistance")[2], "lower")

    def test_same_numbers_no_change(self):
        self.assertIsNone(PC.number_change("Gain 1 Endurance Charge", "Gain 1 endurance charge"))


class Cards(unittest.TestCase):
    def test_only_number_changes_make_cards(self):
        rows = [row("Beetlebite", [("changed", "(15-20)% increased Movement Speed",
                                    "(20-30)% increased Movement Speed")]),
                row("Wording", [("changed", "Gain a Charge", "Gain a charge")]),
                row("Brand New", [("new", "+10 to Strength", "")], status="New")]
        cs = PC.cards(rows)
        self.assertEqual([c["n"] for c in cs], ["Beetlebite"])
        self.assertEqual((cs[0]["now"], cs[0]["was"], cs[0]["way"]), ("(15-20)%", "(20-30)%", "lower"))

    def test_search_words_narrow(self):
        rows = [row("Beetlebite", [("changed", "+2 to Strength", "+1 to Strength")]),
                row("Alpha's Howl", [("changed", "+60 to Spirit", "+100 to Spirit")], cls="Unique Helmet")]
        self.assertEqual([c["n"] for c in PC.cards(rows, ["spirit"])], ["Alpha's Howl"])
        self.assertEqual([c["n"] for c in PC.cards(rows, ["helmet", "alpha"])], ["Alpha's Howl"])

    def test_split_line_lights_the_number(self):
        self.assertEqual(PC.split_line("Gain 30 Rage", "30"), ("Gain ", "30", " Rage"))


class Chips(unittest.TestCase):
    def setUp(self):
        gamesnap.reset()
        self.addCleanup(gamesnap.reset)
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        old = {"game_version": "0.5.5.10", "uniques": {"Old Ring": {}, "Kept": {}}, "gems": {"Ambush": {}}}
        new = {"game_version": "1.0.0.2.4", "uniques": {"Kept": {}, "New Ring": {}},
               "gems": {"Quill Burst": {}, "[DNT-UNUSED] Test": {}}}
        for d in (old, new):
            with gzip.open(os.path.join(self.t.name, f"poe2-{d['game_version']}.json.gz"), "wt") as f:
                json.dump(d, f)

    def test_new_and_removed_without_dev_names(self):
        with mock.patch.object(gamesnap, "folder", return_value=self.t.name), \
                mock.patch.object(gamesnap, "_all_folders", return_value=[self.t.name]):
            gamesnap.reset()
            new, gone = PC.chips(("0.5.5.10", "1.0.0.2.4"))
        self.assertEqual(new, ["New Ring", "Quill Burst"])
        self.assertEqual(gone, ["Ambush", "Old Ring"])


@unittest.skipUnless(os.environ.get("DISPLAY"), "needs a display")
class View(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.geometry("1100x700")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def make(self):
        from soe2.ui.patchcards_view import PatchNotesView
        opened = []
        v = PatchNotesView(self.root, bg="#111111", on_open=lambda n, g: opened.append((n, g)))
        v.pack(fill="both", expand=True)
        self.addCleanup(v.destroy)
        rows = [row(f"Unique {i}", [("changed", f"+{i + 1} to Strength", f"+{i} to Strength")]) for i in range(7)]
        v.set_data(PC.cards(rows), [f"New {i}" for i in range(40)], ["Gone One"], ("Changed in 1.0", "Removed in 1.0"))
        self.root.update()
        return v, opened

    def test_three_across_and_a_click_opens(self):
        v, opened = self.make()
        cards = [h for h in v.hits if h[4] == "open" and h[5][1] == "Changed in 1.0" and h[5][0].startswith("Unique")]
        self.assertEqual(len(cards), 7)
        self.assertEqual(len({h[1] for h in cards[:3]}), 1, "the first three share a row")
        self.assertNotEqual(cards[0][1], cards[3][1])
        x1, y1, x2, y2 = cards[0][:4]
        v._click(mock.Mock(x=(x1 + x2) // 2, y=(y1 + y2) // 2))
        self.assertEqual(opened, [("Unique 0", "Changed in 1.0")])

    def test_more_chip_opens_the_rest(self):
        v, _ = self.make()
        chips = [h for h in v.hits if h[4] == "open" and str(h[5][0]).startswith("New ")]
        self.assertEqual(len(chips), 30)
        more = next(h for h in v.hits if h[4] == "more")
        v._click(mock.Mock(x=more[0] + 2, y=more[1] + 2))
        self.assertEqual(len([h for h in v.hits if h[4] == "open" and str(h[5][0]).startswith("New ")]), 40)

    def test_same_data_draws_nothing_again(self):
        v, _ = self.make()
        before = v.canvas.find_all()
        v.set_data(v.cards, v.new, v.gone, v.groups)
        self.assertEqual(v.canvas.find_all(), before)

    def test_empty(self):
        from soe2.ui.patchcards_view import EMPTY, PatchNotesView
        v = PatchNotesView(self.root, bg="#111111")
        v.pack(fill="both", expand=True)
        self.addCleanup(v.destroy)
        v.set_data([], [], [])
        self.root.update()
        texts = [v.canvas.itemcget(i, "text") for i in v.canvas.find_all()]
        self.assertIn(EMPTY, texts)


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class OnThePage(unittest.TestCase):
    """The View row shows with Compare; Changes swaps the cards out; a card opens the entry in Side by side."""

    def setUp(self):
        from soe2 import search_page as SP, style as S, themes as TH
        from soe2.config import SETTINGS
        from soe2.pages import gs_notes as GN, gs_tabs as GT
        if len(gamesnap.versions()) < 2:
            self.skipTest("needs two game data snapshots")
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.geometry("1400x900+0+0")
        S.apply_look(TH.DEFAULT, self.root)
        keys = ("gs_tabs", "gs_recent", "gs_compare", "gs_side_by_side", "gs_cmp_view")
        was = {k: SETTINGS.get(k) for k in keys}

        def back():
            for k, v in was.items():
                SETTINGS.pop(k, None) if v is None else SETTINGS.__setitem__(k, v)
        self.addCleanup(back)
        SETTINGS.update({"gs_tabs": {"tabs": [{"id": "t1", "q": "", "cat": None}], "current": "t1"},
                         "gs_side_by_side": True, "gs_cmp_view": "notes"})
        SETTINGS.pop("gs_compare", None)
        for m in (GT, SP, GN):
            p = mock.patch.object(m, "save_json")
            p.start()
            self.addCleanup(p.stop)
        page = self.page = SP.SearchPage.__new__(SP.SearchPage)
        page.root = self.root
        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)
        page.build_search_window(body)
        self.addCleanup(lambda: page.gs_job and self.root.after_cancel(page.gs_job))
        page.gs_render()
        self.root.update()

    def test_notes_then_a_card_opens_side_by_side(self):
        p = self.page
        view = p.gs_cards.notes_view
        self.assertTrue(p.gs_view.winfo_ismapped(), "the View row shows while Compare is on")
        self.assertTrue(view.winfo_ismapped())
        self.assertFalse(p.gs_cards.winfo_ismapped())
        card = next(h for h in view.hits if h[4] == "open" and h[5][1] and h[5][1].startswith("Changed in"))
        x1, y1, x2, y2 = card[:4]
        view.canvas.yview_moveto(0)
        view._click(mock.Mock(x=(x1 + x2) // 2, y=(y1 + y2) // 2))
        self.root.update()
        name, group = card[5]
        self.assertEqual(p.gs_q.get(), f'"{name}"')
        self.assertEqual(p.gs_active, group)
        self.assertIn(f"{name}|{group}", p.gs_open)
        self.assertFalse(view.winfo_ismapped())
        self.assertTrue(p.gs_view.on("side"))

    def test_a_category_click_filters(self):
        """r205 owner: the categories on the left work in Changes."""
        p = self.page
        view = p.gs_cards.notes_view
        p.gs_tree.toggle("@Gems")                          # r223: Skill Gems sits under Gems in the tree
        self.root.update()
        row = next(r for r in p._gs_chip_rows if r[0] == "Skill Gems")
        all_cards = len(view.cards)
        row[3].event_generate("<Button-1>")
        self.root.update()
        self.assertEqual(p.gs_active, "Skill Gems")
        self.assertTrue(view.winfo_ismapped(), "still the Changes view")
        self.assertTrue(0 < len(view.cards) < all_cards)
        self.assertTrue(all(c["c"] in ("Skill Gem", "Spirit Gem") for c in view.cards), {c["c"] for c in view.cards})
        self.assertEqual(int(row[4].cget("text").replace(",", "")),
                         len({c["n"] for c in view.cards} | set(view.new) | set(view.gone)))
        self.assertEqual(row[3].cget("font").split()[-1], "bold")
        allrow = p._gs_chip_rows[0]
        allrow[3].event_generate("<Button-1>")
        self.root.update()
        self.assertEqual(len(view.cards), all_cards)

    def test_compare_off_hides_the_view_row(self):
        p = self.page
        p.gs_sbs.set(False)
        p.gs_patch_pick()
        self.root.update()
        self.assertFalse(p.gs_view.winfo_ismapped())
        self.assertFalse(p.gs_cards.notes_view.winfo_ismapped())


class R202Fixes(unittest.TestCase):
    """r202 owner: search by kind, the game's gem words, the older patch on the left, no newline inside a row."""

    def test_kind_is_searchable_and_gem_words(self):
        pairs = gamesnap.pairs(gamesnap.versions())
        if not pairs:
            self.skipTest("needs two game data snapshots")
        rows = gamesnap.change_rows(picked=pairs[-1])                # (what 1.0 changed, after a point patch too)
        howl = next(r for r in rows if r["n"] == "Alpha's Howl")
        self.assertIn("helmet", howl["lt"])
        kinds = {r["c"] for r in rows}
        self.assertFalse(kinds & {"active", "support", "spirit"}, kinds)
        self.assertIn("Skill Gem", kinds)

    def test_older_left_and_one_line(self):
        from soe2.pages import gs_tabs as GT
        page = GT.GameSearchTabs.__new__(GT.GameSearchTabs)
        page.gs_patches = ["1.0", "0.5"]
        lines = {"1.0": ["Grants you 0.35 Flask\ncharges"], "0.5": ["Grants you 0.17 Flask\ncharges"]}
        with mock.patch.object(gamesnap, "lines_at", lambda row, v: lines[v]), \
                mock.patch.object(gamesnap, "_vkey", lambda v: tuple(int(x) for x in v.split("."))), \
                mock.patch.object(gamesnap, "label", lambda v: v):
            view = page._gs_pv_make({"n": "x"}, "1.0", "0.5", True)
        self.assertEqual(view["heads"], ("0.5", "1.0"))
        self.assertEqual(view["rows"][0][1:], ("Grants you 0.17 Flask charges", "Grants you 0.35 Flask charges"))


if __name__ == "__main__":
    unittest.main()
