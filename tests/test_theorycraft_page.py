"""Theorycraft page: a status click, a note, a new pick or a Validated move changes the rows it touches in place;
the builds list keeps its rows; the file is saved on each change."""
import os
import sys
import tkinter as tk
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2.core import theorycraft as TC  # noqa: E402

DEADLY = {"n": "Deadly Poison I", "c": "Support Gem", "k": "support, chaos"}
HAZARD = {"n": "Controlled Hazard", "c": "Support Gem", "k": "support"}


class Page(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()
        self.saved = []
        store = TC.empty()
        b = TC.new_build(store, "Caltrop Poison")
        TC.add_keywords(b, ["Poison", "Hazard"])
        self.store = store
        app = types.SimpleNamespace(_say=lambda *a: None)
        from soe2.pages import theorycraft_page as TP
        with mock.patch.object(TC, "load", lambda lj: self.store), \
                mock.patch.object(TC, "save", lambda sj, st: self.saved.append(1)):
            self.v = TP.TheorycraftView(app, tk.Frame(self.root))
        self.p = mock.patch.object(TC, "save", lambda sj, st: self.saved.append(1))
        self.p.start()
        self.addCleanup(self.p.stop)
        self.b = self.store["builds"][0]

    def tearDown(self):
        self.root.destroy()

    def test_status_click_changes_one_row_in_place(self):
        s = self.v.steps
        s.vec_kw.set("Poison")
        s.add_vector(DEADLY)
        s.vec_kw.set("Hazard")
        s.add_vector(HAZARD)
        rows = dict(s.vrows)
        vid = next(v["id"] for v in self.b["vectors"] if v["n"] == "Deadly Poison I")
        s.cycle(vid)
        s.cycle(vid)
        self.assertEqual(TC.vector(self.b, vid)["status"], "works")
        self.assertEqual(s.vrows, rows, "the same row widgets")
        self.assertEqual(s.vrows[vid].status.cget("text"), "✓ Works")
        self.assertIn(vid, s.val_widgets)
        self.assertTrue(self.saved)

    def test_validated_move_keeps_the_row_widgets(self):
        s = self.v.steps
        for kw, p in (("Poison", DEADLY), ("Hazard", HAZARD)):
            s.vec_kw.set(kw)
            s.add_vector(p)
        for v in list(self.b["vectors"]):
            TC.set_status(self.b, v["id"], "works")
        s.refresh()
        before = {k: w[0] for k, w in s.val_widgets.items()}
        second = TC.validated(self.b)[1]["id"]
        s.move(second, -1)
        self.assertEqual(TC.validated(self.b)[0]["id"], second)
        self.assertEqual({k: w[0] for k, w in s.val_widgets.items()}, before)
        self.assertEqual(s.val_widgets[second][1].cget("text"), "1")

    def test_dropped_goes_to_its_fold(self):
        s = self.v.steps
        s.vec_kw.set("Poison")
        s.add_vector(DEADLY)
        vid = self.b["vectors"][0]["id"]
        TC.set_status(self.b, vid, "dropped")
        s.refresh()
        self.assertIs(s.vrows[vid].master, s.drop_area)
        self.assertIn("Tried and dropped · 1", s.drop_head.cget("text"))

    def test_builds_list_keeps_rows_and_duplicate_selects_the_copy(self):
        tv = self.v.tv
        first = tv.get_children()[0]
        self.v.duplicate()
        self.assertIn(first, tv.get_children())
        self.assertEqual(len(tv.get_children()), 2)
        self.assertEqual(self.v.cur, tv.get_children()[1])

    def test_no_builds_shows_the_empty_state(self):
        self.v.cur = self.b["id"]
        self.v.delete()
        self.assertEqual(self.v.empty.winfo_manager(), "place")
        self.assertFalse(self.v.scroll.winfo_manager())

    def test_the_button_goes_after_one_click(self):
        from soe2.ui import fax
        with mock.patch.dict("soe2.config.SETTINGS", {}, clear=False), mock.patch("soe2.ui.fax.save_json"):
            fax.SETTINGS.pop(fax.KEY, None)
            self.assertFalse(fax.gone())
            self.v.fax_btn = tk.Button(self.root)
            card = self.v.fax()
            self.assertIsNone(self.v.fax_btn)
            self.assertTrue(fax.gone())
            self.assertTrue(card.winfo_exists())
            card.event_generate("<Escape>")
            self.root.update()
            self.assertFalse(card.winfo_exists())


if __name__ == "__main__":
    unittest.main()
