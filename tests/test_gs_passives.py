"""Passives in Game Search, A125: finding them, the Class | Ascendancy filter with its Hidden pill, and one row per
passive next to the weapon of the same name.

    python3.12 -m unittest tests.test_gs_passives

Game Search reads the project's own data here, never a data folder an earlier run left behind."""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import config, gamesearch  # noqa: E402
from soe2.core import datafiles, gs_passives as GP  # noqa: E402


def project_data(test):
    """Game Search on the project's data/ files: the data folder is left out."""
    p = mock.patch.object(config, "P", lambda name: os.path.join(ROOT, "_no_data_folder_", name))
    p.start()
    test.addCleanup(p.stop)
    datafiles.forget()
    gamesearch.forget()
    test.addCleanup(datafiles.forget)
    test.addCleanup(gamesearch.forget)


def props(row):
    return dict(row.get("props") or ())


class Finding(unittest.TestCase):
    def setUp(self):
        project_data(self)
        self.rows = gamesearch.load()["rows"]

    def test_devotion_to_the_king_by_all_three_searches(self):
        for q in ("Devotion", "Queen's Procession", "Ritualist"):
            got = [r for r in gamesearch.search(q) if r.get("id") == "passive/38813"]
            self.assertEqual(len(got), 1, q)
        row = next(r for r in self.rows if r.get("id") == "passive/38813")
        self.assertEqual(row["g"], "Ascendancy Passives")
        self.assertTrue(GP.matches(row, "Huntress | Ritualist"))
        self.assertTrue(GP.matches(row, "Huntress"))
        self.assertFalse(GP.matches(row, "Druid | Oracle"))

    def test_oracle_hidden_finds_every_hidden_node(self):
        hidden = [r for r in self.rows if props(r).get("Hidden") == "Yes"]
        self.assertTrue(hidden)
        found = {id(r) for r in gamesearch.search("oracle hidden")}
        self.assertTrue(all(id(r) in found for r in hidden))
        own = [r for r in hidden if props(r)["Reached by"] == "Allocate The Unseen Path as Oracle"]
        nodes = sum(int(props(r).get("On the tree", "1")) for r in own)
        self.assertEqual(nodes, 197 - 21, "197 nodes; the 21 masteries are pictures with no row")
        self.assertTrue(all(GP.matches(r, "Druid | Oracle", hidden=True) for r in hidden))

    def test_unseen_path_card(self):
        row = next(r for r in self.rows if r.get("id") == "passive/5571")
        self.assertEqual(props(row)["Reveals"], "197 nodes")

    def test_no_notable_folds_into_a_weapon_of_its_name(self):
        for name in ("Greatsword", "Morning Star", "Piercing Claw"):
            rows = [r for r in self.rows if r["n"] == name]
            self.assertEqual(len([r for r in rows if r["g"] == "Notable Passives"]), 1, name)
            self.assertNotIn("Notable Passives", [g for r in rows for g in r.get("also") or ()], name)
            self.assertTrue([r for r in rows if r["g"] == "Weapons"], f"{name}: the weapon row stays")


class Filter(unittest.TestCase):
    def row(self, cls="", asc="", hidden=False, g="Notable Passives"):
        p = [["Class", cls]] if cls else []
        p += [["Ascendancy", asc]] if asc else []
        p += [["Hidden", "Yes"]] if hidden else []
        return {"n": "x", "g": g, "c": "Notable", "props": p, "db": True}

    def test_choices_come_from_the_rows(self):
        rows = [self.row("Witch", "Lich, Abyssal Lich"), self.row("Druid", "Oracle", True), self.row("Duelist"),
                self.row()]
        values, groups = GP.choices(rows)
        self.assertEqual(values, ["Druid", "Druid | Oracle", "Duelist", "Witch", "Witch | Abyssal Lich",
                                  "Witch | Lich"])
        self.assertEqual(groups["Witch | Lich"], "Witch")

    def test_matches(self):
        lich = self.row("Witch", "Lich, Abyssal Lich")
        self.assertTrue(GP.matches(lich, "Witch | Abyssal Lich"))
        self.assertTrue(GP.matches(lich, ""))
        self.assertFalse(GP.matches(lich, "", hidden=True))
        self.assertFalse(GP.matches(self.row(), "Witch"))
        self.assertTrue(GP.matches(self.row(), ""))

    def test_only_on_the_passive_categories(self):
        self.assertTrue(GP.is_passive_group("Keystones"))
        self.assertFalse(GP.is_passive_group("Weapons"))
        self.assertFalse(GP.is_passive_group(None))


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class OnThePage(unittest.TestCase):
    """The filter shows on the passive categories and keeps its widgets on a pick."""

    def setUp(self):
        project_data(self)
        from soe2 import search_page as SP, style as S, themes as TH
        from soe2.config import SETTINGS
        from soe2.pages import gs_tabs as GT
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        S.apply_look(TH.DEFAULT, self.root)
        for p in (mock.patch.dict(SETTINGS, {"gs_tabs": {"tabs": [{"id": "t1", "q": "", "cat": None}],
                                                         "current": "t1"}, "gs_side_by_side": False}),
                  mock.patch.object(GT, "save_json"), mock.patch.object(SP, "save_json")):
            p.start()
            self.addCleanup(p.stop)
        self.page = SP.SearchPage.__new__(SP.SearchPage)
        self.page.root = self.root
        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)
        self.page.build_search_window(body)
        self.root.update()

    def widgets(self):
        pf = self.page.gs_pf
        return [str(w) for w in (pf.frame, pf.box, pf.pill)] + sorted(str(w) for w in pf.frame.winfo_children())

    def test_shown_only_on_passive_categories(self):
        pf = self.page.gs_pf
        self.page.gs_pick("Tablets")
        self.root.update()
        self.assertFalse(pf.frame.winfo_ismapped())
        self.page.gs_pick("Ascendancy Passives")
        self.root.update()
        self.assertTrue(pf.frame.winfo_ismapped())

    def test_a_pick_keeps_its_widgets_and_filters(self):
        pf = self.page.gs_pf
        self.page.gs_pick("Ascendancy Passives")
        self.root.update()
        before = self.widgets()
        pf.pick("Huntress | Ritualist")
        self.root.update()
        self.assertEqual(self.widgets(), before)
        self.assertTrue(self.page.gs_last)
        self.assertTrue(all(GP.matches(r, "Huntress | Ritualist") for r in self.page.gs_last))
        self.assertIn("passive/38813", [r.get("id") for r in self.page.gs_last])
        pf.pick("Druid | Oracle")
        self.page.gs_pick("Notable Passives")
        pf.toggle_hidden()
        self.root.update()
        self.assertEqual(self.widgets(), before)
        self.assertTrue(pf.hidden)
        self.assertIn("✓", pf.pill.cget("text"), "a lit pill shows a mark and its word")
        self.assertEqual(len(self.page.gs_last), 42, "the 42 hidden notables")
        pf.pick(pf.ANY)
        pf.toggle_hidden()
        self.root.update()
        self.assertEqual(self.widgets(), before)
        self.assertGreater(len(self.page.gs_last), 1000)


if __name__ == "__main__":
    unittest.main()
