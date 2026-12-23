"""Passives in Game Search, A125: finding them, matching a row to its class and ascendancy, and one row per passive
next to the weapon of the same name. The category tree that lists them is tests/test_gs_tree.py.

    python3.12 -m unittest tests.test_gs_passives

Game Search reads the project's own data here, never a data folder an earlier run left behind."""
import os
import sys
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


if __name__ == "__main__":
    unittest.main()
