"""i0564, the approved Map Library mockup: search first, chips, groups, a side panel, and Rank maps one at a time.
Every pick, rank and skip changes the widgets in place."""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from soe2 import maplib as ML  # noqa: E402


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2 import style as S, themes as TH
        import test_bulk_layout as BL
        S.apply_look(TH.DEFAULT, cls.root)
        S.setup_style(cls.root)
        cls.root.geometry("1400x900+0+0")
        cls.saved = {}
        cls.p = [mock.patch.object(ML, "ranks", lambda: dict(cls.saved)),
                 mock.patch.object(ML, "set_rank", cls.fake_set)]
        for p in cls.p:
            p.start()
        cls.app = BL.make_app(cls.root)
        cls.app.tracker_fill_maps = lambda *a: None
        body = tk.Frame(cls.root)
        body.pack(fill="both", expand=True)
        cls.app.build_map_library(body).pack(fill="both", expand=True)
        cls.app.ml_fill()
        cls.pump()

    @classmethod
    def fake_set(cls, names, rank):
        for n in names:
            if rank:
                cls.saved[n] = rank
            else:
                cls.saved.pop(n, None)
        return dict(cls.saved)

    @classmethod
    def tearDownClass(cls):
        for p in cls.p:
            p.stop()
        for job in cls.root.tk.splitlist(cls.root.tk.call("after", "info")):
            cls.root.tk.call("after", "cancel", job)
        cls.root.destroy()

    @classmethod
    def pump(cls):
        for _ in range(5):
            cls.root.update()

    def setUp(self):
        self.saved.clear()
        self.app.mr_close()

    def test_groups_and_first_row_picked(self):
        tv = self.app.ml_tv
        groups = tv.get_children()
        self.assertEqual(groups[0], "grp:Maps")
        self.assertIn("ranked by you", tv.item(groups[0], "values")[0])
        self.assertTrue(self.app.ml_picked(), "the side panel never starts blank")
        self.assertEqual(self.app.ml_w["name"].cget("text"), self.app.ml_picked()[0])

    def test_side_rank_in_place(self):
        a = self.app
        name = a.ml_picked()[0]
        lab = a.ml_w["you"]
        a.ml_side_rank("A")
        self.assertEqual(self.saved, {name: "A"})
        self.assertIs(a.ml_w["you"], lab)
        self.assertEqual(lab.cget("text"), "A · Great")
        self.assertEqual(a.ml_tv.item(name, "values")[4], "A · Great")
        self.assertTrue(a.ml_w["keys"]["A"].cget("text").endswith("✓"))

    def test_chips_filter_and_keep_the_list(self):
        a = self.app
        tv = a.ml_tv
        a.ml_chip("kind:Tower")
        self.assertIs(a.ml_tv, tv)
        self.assertEqual(tv.get_children(), ("grp:Towers",))
        self.assertTrue(a.ml_chiprow.on("kind:Tower"))
        self.assertFalse(a.ml_chiprow.on("kind:All"))
        self.assertTrue(a.ml_chiprow.chips["kind:Tower"].cget("text").startswith("✓ "), "a mark, not color alone")
        a.ml_chip("word:Great")
        self.assertEqual(tv.get_children(), (), "no Great maps yet")
        a.ml_chip("word:Great")
        a.ml_chip("kind:All")

    def test_rank_one_at_a_time(self):
        a = self.app
        a.mr_open()
        self.pump()
        self.assertTrue(a.mr_view.winfo_ismapped())
        self.assertFalse(a.ml_list_view.winfo_ismapped())
        name_lab = a.mr_w["name"]
        first = a.mr["cur"]
        a.mr_rank("S")
        self.assertEqual(self.saved.get(first), "S")
        self.assertIs(a.mr_w["name"], name_lab, "the card changes in place")
        second = a.mr["cur"]
        self.assertNotEqual(second, first)
        self.assertEqual(a.mr_lists["recent"][0][0].cget("text"), first)
        self.assertEqual(a.mr_lists["recent"][0][1].cget("text"), "S · Great")
        a.mr_skip()
        self.assertNotEqual(a.mr["cur"], second)
        self.assertEqual(a.mr_queue()[-1], second, "a skipped map comes back at the end")
        a.mr_back()
        self.assertEqual(a.mr["cur"], first, "Back shows the map ranked before")
        a.mr_rank("Avoid")
        self.assertEqual(self.saved[first], "Avoid")
        a.mr_close()
        self.pump()
        self.assertTrue(a.ml_list_view.winfo_ismapped())

    def test_a_short_narrow_window_keeps_the_side_whole(self):
        """bl-s: at 1280x720 the side panel was squeezed and Rank it had no room. It keeps its width, scrolls, and
        every list column stays in view."""
        from soe2.pages.maplib_side import SIDE_W
        try:
            self.root.geometry("1040x520+0+0")
            self.pump()
            self.pump()
            self.assertGreaterEqual(self.app.ml_side.winfo_width(), SIDE_W - 2)
            keys = self.app.ml_w["keys"]["S"]
            self.assertTrue(keys.winfo_ismapped())
            tv = self.app.ml_tv
            cols = [c for c in tv["displaycolumns"] if c != "#all"] or list(tv["columns"])
            self.assertLessEqual(sum(int(tv.column(c, "width")) for c in cols), tv.winfo_width())
        finally:
            self.root.geometry("1400x900+0+0")
            self.pump()

    def _pick(self, name):
        tv = self.app.ml_tv
        self.assertTrue(tv.exists(name), name)
        tv.selection_set(name)
        self.pump()

    def _boss_lines(self):
        return [(lab.cget("text"), link.winfo_manager() != "") for row, lab, link in self.app.ml_w["boss_rows"]
                if row.winfo_manager()]

    def test_boss_column_and_panel(self):
        """r221 owner: Map Library listed no bosses. The Boss column holds them and the side panel names each."""
        a = self.app
        tv = a.ml_tv
        cols = list(tv["columns"])
        self.assertEqual(cols[cols.index("kind") + 1], "boss")
        self.assertEqual(tv.heading("boss", "text"), "Boss")
        self.assertEqual(tv.set("Swarm", "boss"), "Volkhar, the Emberborn")
        self._pick("Swarm")
        self.assertEqual(self._boss_lines(), [("Volkhar, the Emberborn", True)])
        self.assertTrue(a.ml_w["boss_rows"][0][2].url.startswith("https://poe2db.tw/"))

    def test_no_boss_shows_a_dash(self):
        from soe2 import bosses as BS
        a = self.app
        tv = a.ml_tv
        none = next(n for g in tv.get_children() for n in tv.get_children(g) if not BS.bosses_for(n))
        self.assertEqual(tv.set(none, "boss"), "–")
        self._pick(none)
        self.assertEqual(self._boss_lines(), [("–", False)])

    def test_sort_by_boss(self):
        a = self.app
        tv = a.ml_tv
        try:
            a.ml_sort_by("boss")
            self.assertEqual(a.ml_sorted.cget("text"), "Sorted by Boss, A to Z")
            self.assertEqual(tv.heading("boss", "text"), "Boss ▲")
            vals = [tv.set(n, "boss") for n in tv.get_children("grp:Maps")]
            named = [v for v in vals if v != "–"]
            self.assertEqual(named, sorted(named, key=str.lower))
            self.assertEqual(vals[len(named):], ["–"] * (len(vals) - len(named)), "maps with no boss go last")
            a.ml_sort_by("boss")
            vals = [tv.set(n, "boss") for n in tv.get_children("grp:Maps") if tv.set(n, "boss") != "–"]
            self.assertEqual(vals, sorted(vals, key=str.lower, reverse=True))
        finally:
            a.ml_sort = ("map", False)
            a.ml_sort_marks()
            a.ml_fill()

    def test_a_pick_keeps_the_widgets(self):
        a = self.app
        tv = a.ml_tv
        self._pick("Swarm")
        rows = list(a.ml_w["boss_rows"])
        kids = tv.get_children("grp:Maps")
        name_lab = a.ml_w["name"]
        from soe2 import bosses as BS
        multi = next(n for n in kids if len(BS.bosses_for(n)) > 1)
        for n in (multi, "Swarm", multi):
            self._pick(n)
        self.assertIs(a.ml_tv, tv)
        self.assertEqual(tv.get_children("grp:Maps"), kids, "a pick does not refill the list")
        self.assertIs(a.ml_w["name"], name_lab)
        self.assertEqual(a.ml_w["boss_rows"][:len(rows)], rows, "boss lines are reused")
        self.assertEqual(len(a.ml_w["boss_rows"]), len(BS.bosses_for(multi)))
        self.assertEqual([t for t, _ in self._boss_lines()], BS.bosses_for(multi))
        self.assertEqual(a.ml_w["name"].cget("text"), multi)

    def test_one_orange_button(self):
        import tkinter.ttk as ttk

        def walk(w):
            yield w
            for k in w.winfo_children():
                yield from walk(k)
        primaries = [w for w in walk(self.app.ml_page) if isinstance(w, ttk.Button)
                     and str(w.cget("style")) == "Primary.TButton"]
        self.assertEqual([w.cget("text") for w in primaries], ["Rank maps one at a time"])


if __name__ == "__main__":
    unittest.main()
