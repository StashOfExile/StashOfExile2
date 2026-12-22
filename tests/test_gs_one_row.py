"""r221 owner: Game Search shows each game thing once. A tablet from two data files is one row with both sets of
fields; a changed unique is one card tagged Changed, and Compare uses the patches picked."""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import gamecards, gamesearch, gamesnap  # noqa: E402
from soe2.core import gs_merge as M  # noqa: E402

# real separate things that share a name and kind, each with its reason
ALLOWED = {
    "precursor tower": "six map variants of one tower, each its own area with its own area id",
    "devastation": "two different notables an amulet can be anointed with, different stats and emotions",
    "the copper citadel": "two areas with their own area ids, the citadel and its quest version at level 75",
    "strike true": "two different notables an amulet can be anointed with, different stats and emotions",
    "puppet master chance": "two different notables 1.0 removed, each with its own stats",
}


def unique(name, **kw):
    return dict({"n": name, "g": "Unique Items", "c": "Belt", "k": "", "t": "Unique Belt", "ln": name.lower(),
                 "lk": "", "lt": "unique belt"}, **kw)


def changed(name):
    return {"n": name, "g": "Changed in 1.0", "c": "Unique Belt", "k": "changed", "t": "", "ln": name.lower(),
            "lk": "changed", "lt": name.lower(), "chg": [("changed", "+20 to Strength", "+10 to Strength")],
            "chg_status": "Changed", "vs": ("0.5.5.10", "1.0.0.2.4"),
            "labels": ("Forbidden Rites · 0.5.5.10", "Conquerors · 1.0.0.2.4")}


class WholeData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        gamesearch.forget()
        cls.d = gamesearch.load()

    @classmethod
    def tearDownClass(cls):
        gamesearch.forget()

    def test_no_name_and_kind_twice(self):
        seen, twice = {}, set()
        for r in self.d["rows"]:
            k = M.key(r)
            if k in seen and k[0] not in ALLOWED:
                twice.add((r["n"], seen[k], r["g"]))
            seen.setdefault(k, r["g"])
        self.assertFalse(twice, sorted(twice)[:20])

    def test_every_tablet_is_one_row_with_both_sets_of_fields(self):
        tablets = [r for r in self.d["rows"] if r.get("c") == "Tablet" and r["g"] == "Tablets"]
        self.assertTrue(tablets)
        for t in tablets:
            same = [r for r in self.d["rows"] if r["n"] == t["n"]]
            self.assertEqual(len(same), 1, t["n"])
        got = [r for r in gamesearch.search("breach tablet") if r["n"] == "Breach Tablet"]
        self.assertEqual(len(got), 1)
        row = got[0]
        self.assertTrue(M.in_group(row, "Tablets") and M.in_group(row, "Endgame Items"), M.groups_of(row))
        card = gamecards.card(row)
        props = dict(card["props"])
        self.assertIn("Uses", props)
        self.assertIn("Mods that can roll", props)
        self.assertTrue(row.get("wiki"), "the wiki link stays")
        self.assertIn("Adds an Otherworldy Breach to a Map", card["lines"])

    def test_changes_view_keeps_every_change_row(self):
        self.assertTrue(all(M.is_change(r) for r in self.d.get("changes") or ()))


class ChangedIsATag(unittest.TestCase):
    def setUp(self):
        gamesearch.forget()
        self.addCleanup(gamesearch.forget)

    def test_merge(self):
        rows, changes = M.merge([changed("Ingenuity"), unique("Ingenuity"),
                                 {"n": "Ingenuity", "g": "Anoints", "c": "Amulet Anoint", "t": "x"}])
        cards = [r for r in rows if r["g"] != "Anoints"]
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["g"], "Unique Items")
        self.assertTrue(M.in_group(cards[0], "Changed in 1.0"))
        self.assertEqual(gamecards.card(cards[0])["chips"][:1], ["Changed"])
        self.assertIsNone(cards[0].get("chg"), "the card is the unique's own, not a change card")
        self.assertEqual(len(changes), 1, "the Changes view still has it")

    def test_ingenuity_once_with_compare_on(self):
        from soe2.config import SETTINGS
        with mock.patch.object(gamesnap, "change_rows", return_value=[changed("Ingenuity")]), \
                mock.patch.dict(SETTINGS, {"gs_side_by_side": True, "gs_compare": ["0.1.0", "1.0.0.2.4"]}):
            got = [r for r in gamesearch.search("ingenuity") if r["g"] != gamesearch.ANOINTS
                   and r["g"] not in M.PASSIVE_GROUPS]           # A125: the notable Ingenuity is its own thing
        self.assertEqual([r["n"] for r in got], ["Ingenuity"])
        self.assertTrue(M.in_group(got[0], "Changed in 1.0"))


class ComparePicked(unittest.TestCase):
    def page(self):
        from soe2.pages import gs_tabs as GT
        p = GT.GameSearchTabs.__new__(GT.GameSearchTabs)
        p.gs_patches = ["1.0.0.2.4", "0.5.5.10", "0.1.0"]
        return p

    def test_uses_the_picked_versions(self):
        asked = []

        def at(row, v):
            asked.append(v)
            return [f"line at {v}"]
        row = M.merge([changed("Ingenuity"), unique("Ingenuity")])[0][0]
        with mock.patch.object(gamesnap, "lines_at", at), mock.patch.object(gamesnap, "label", lambda v: f"L {v}"):
            view = self.page()._gs_pv_make(row, "1.0.0.2.4", "0.1.0", True)
        self.assertEqual(sorted(set(asked)), ["0.1.0", "1.0.0.2.4"])
        self.assertEqual(view["heads"], ("L 0.1.0", "L 1.0.0.2.4"))

    def test_a_change_row_never_compares_a_fixed_pair(self):
        row = changed("Only In Changes")
        with mock.patch.object(gamesnap, "lines_at", lambda r, v: None), \
                mock.patch.object(gamesnap, "label", lambda v: f"L {v}"):
            view = self.page()._gs_pv_make(row, "1.0.0.2.4", "0.1.0", True)
            same = self.page()._gs_pv_make(row, "1.0.0.2.4", "0.5.5.10", True)
        from soe2.pages.gs_tabs import NO_DATA
        self.assertEqual(view, {"note": NO_DATA.format(patch="L 0.1.0")})
        self.assertEqual(same["heads"], row["labels"], "its own pair is the pair picked")


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class OnThePage(unittest.TestCase):
    """The Tablets and Endgame Items categories both list the one Breach Tablet card."""

    def test_both_categories_list_it(self):
        from soe2 import search_page as SP, style as S, themes as TH
        from soe2.config import SETTINGS
        from soe2.pages import gs_tabs as GT
        root = tk.Tk()
        self.addCleanup(root.destroy)
        S.apply_look(TH.DEFAULT, root)
        with mock.patch.dict(SETTINGS, {"gs_tabs": {"tabs": [{"id": "t1", "q": "", "cat": None}], "current": "t1"},
                                        "gs_side_by_side": False}), \
                mock.patch.object(GT, "save_json"), mock.patch.object(SP, "save_json"):
            page = SP.SearchPage.__new__(SP.SearchPage)
            page.root = root
            body = tk.Frame(root)
            body.pack(fill="both", expand=True)
            page.build_search_window(body)
            page.gs_q.set("breach tablet")
            for g in (None, "Tablets", "Endgame Items"):
                page.gs_active = g
                page.gs_render()
                root.update()
                names = [r["n"] for r in page.gs_last]
                self.assertEqual(names.count("Breach Tablet"), 1, g)
            if page.gs_job:
                root.after_cancel(page.gs_job)


if __name__ == "__main__":
    unittest.main()
