"""n20261207e: Game Search compares any two game versions there are snapshots of."""
import gzip
import json
import os
import sys
import tempfile
import tkinter as tk
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import gamesnap  # noqa: E402

VS = ["0.4.0.3", "0.5.2", "0.5.5.10"]


def snap(v, life):
    return {"game_version": v, "uniques": {"Ring": {"group": "Rings", "explicit": [f"+{life} to maximum Life"]}},
            "gems": {}}


class PickPair(unittest.TestCase):
    def test_default_two_newest(self):
        self.assertEqual(gamesnap.pick_pair(VS), ("0.5.2", "0.5.5.10"))
        self.assertEqual(gamesnap.pick_pair(VS, ["0.3", "0.5.2"]), ("0.5.2", "0.5.5.10"), "a version not there")

    def test_any_two_older_first(self):
        self.assertEqual(gamesnap.pick_pair(VS, ["0.4.0.3", "0.5.5.10"]), ("0.4.0.3", "0.5.5.10"))
        self.assertEqual(gamesnap.pick_pair(VS, ["0.5.5.10", "0.4.0.3"]), ("0.4.0.3", "0.5.5.10"))

    def test_same_or_too_few(self):
        self.assertIsNone(gamesnap.pick_pair(VS, ["0.5.2", "0.5.2"]))
        self.assertIsNone(gamesnap.pick_pair(["0.5.2"]))


class ChangeRows(unittest.TestCase):
    def setUp(self):
        gamesnap.reset()
        self.addCleanup(gamesnap.reset)
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        for v, life in zip(VS, (10, 20, 30)):
            with gzip.open(os.path.join(self.t.name, f"poe2-{v}.json.gz"), "wt") as f:
                json.dump(snap(v, life), f)

    def test_picked_pair(self):
        rows = gamesnap.change_rows(self.t.name, ["0.4.0.3", "0.5.5.10"])
        self.assertEqual(rows[0]["vs"], ("0.4.0.3", "0.5.5.10"))
        self.assertEqual(rows[0]["chg"], [("changed", "+30 to maximum Life", "+10 to maximum Life")])
        self.assertEqual(rows[0]["g"], "Changed in 0.5")
        self.assertEqual(gamesnap.change_rows(self.t.name)[0]["vs"], ("0.5.2", "0.5.5.10"))
        self.assertEqual(gamesnap.change_rows(self.t.name, ["0.5.2", "0.5.2"]), [])


class PatchView(unittest.TestCase):
    """a37: one patch for all of Game Search, read from the snapshot and the uniques' histories."""

    def setUp(self):
        gamesnap.reset()
        self.addCleanup(gamesnap.reset)
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        astra = {"group": "Amulets", "implicit": ["+(5-7) to all Attributes"],
                 "explicit": ["+(50-100) to all Attributes"],
                 "versions": {"Current": ["+(5-7) to all Attributes", "+(50-100) to all Attributes"],
                              "Pre 0.2.0": ["+(5-7) to all Attributes", "+(80-100) to all Attributes"]}}
        with gzip.open(os.path.join(self.t.name, "poe2-0.5.5.10.json.gz"), "wt") as f:
            json.dump({"game_version": "0.5.5.10", "uniques": {"Astramentis": astra},
                       "gems": {"Fireball": {"text": "Shoots a ball", "first_level": ["10 damage"]}}}, f)

    def test_list(self):
        got = gamesnap.patch_list(self.t.name)
        self.assertEqual(got[0], "0.5.5.10")
        self.assertIn("0.2.0", got)
        self.assertIn("0.1.0", got)
        self.assertNotIn("0.5.5", got)

    def test_lines(self):
        row = {"n": "Astramentis", "g": "Unique Items"}
        self.assertEqual(gamesnap.lines_at(row, "0.1.0", self.t.name)[1], "+(80-100) to all Attributes")
        self.assertEqual(gamesnap.lines_at(row, "0.5.5.10", self.t.name)[1], "+(50-100) to all Attributes")
        gem = {"n": "Fireball", "g": "Skill Gems"}
        self.assertEqual(gamesnap.lines_at(gem, "0.5.5.10", self.t.name), ["Shoots a ball", "10 damage"])
        self.assertIsNone(gamesnap.lines_at(gem, "0.2.0", self.t.name), "no snapshot of that patch")
        self.assertIsNone(gamesnap.lines_at({"n": "Iron Ring", "g": "Rings"}, "0.2.0", self.t.name))


class Bar(unittest.TestCase):
    """The two dropdowns: a pick saves the pair and keeps the page's widgets."""

    def test_pick_saves_and_keeps_widgets(self):
        from unittest import mock
        from soe2 import search_page as SP
        from soe2.config import SETTINGS
        try:
            root = tk.Tk()
        except tk.TclError as e:
            self.skipTest(f"no display: {e}")
        was = SETTINGS.get("gs_compare")
        try:
            root.withdraw()
            row = tk.Frame(root)
            row.pack()
            page = SP.SearchPage.__new__(SP.SearchPage)                  # the App mixin, without the App
            fake = type("S", (), {"versions": staticmethod(lambda: VS), "pick_pair": staticmethod(gamesnap.pick_pair),
                                  "label": staticmethod(lambda v: f"L {v}")})
            SETTINGS.pop("gs_compare", None)
            page._gs_compare_bar(row, fake)
            boxes = page.gs_cmp_boxes
            self.assertEqual([b.get() for b in boxes], ["L 0.5.2", "L 0.5.5.10"])
            self.assertEqual(list(boxes[0].cget("values")), ["L 0.5.5.10", "L 0.5.2", "L 0.4.0.3"], "newest first")
            page.gs_cmp[0].set("L 0.4.0.3")
            with mock.patch.object(SP, "save_json"), mock.patch.object(SP.gamesearch, "forget") as fg, \
                    mock.patch.object(SP.gamesearch, "load", return_value={"order": []}):
                page.gs_render = lambda: None
                page.gs_compare_pick()
                self.assertEqual(SETTINGS["gs_compare"], ["0.4.0.3", "0.5.5.10"])
                fg.assert_called_once()
                page.gs_compare_pick()
                fg.assert_called_once()                       # the same pair: nothing is read again
            self.assertEqual(page.gs_cmp_note.cget("text"), "")
            page.gs_cmp[0].set("L 0.5.5.10")
            with mock.patch.object(SP, "save_json"), mock.patch.object(SP.gamesearch, "forget"), \
                    mock.patch.object(SP.gamesearch, "load", return_value={"order": []}):
                page.gs_compare_pick()
            self.assertEqual(page.gs_cmp_note.cget("text"), page.SAME_VERSION, "the same version twice says so")
            self.assertIs(page.gs_cmp_boxes[0], boxes[0])
            self.assertTrue(boxes[0].winfo_exists())
        finally:
            if was is None:
                SETTINGS.pop("gs_compare", None)
            else:
                SETTINGS["gs_compare"] = was
            root.destroy()


if __name__ == "__main__":
    unittest.main()
