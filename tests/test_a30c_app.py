"""A30: the tables of the real app sort on a heading click, and its hand-made dropdowns are the one dropdown.
One App for the whole file: Regex, Farming Strategies, Map Profit, Price Checks and the rest.

    DISPLAY=:93 python3.12 -m unittest tests.test_a30c_app"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-a30c-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import tkinter as tk  # noqa: E402


def col(tv, c, parent=""):
    return [tv.item(i, "text") if c == "#0" else tv.set(i, c) for i in tv.get_children(parent)]


class AppTables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2.app import App
        cls.app = App(cls.root)
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except tk.TclError:
            pass
        from soe2 import lineicons
        lineicons._CACHE.clear()

    def click(self, tv, c):
        tv.sorter.click(c)
        self.root.update()

    def mark(self, tv, c):
        return tv.heading(c, "text")[-1]

    def is_dropdown(self, cb, width=None):
        self.assertEqual(cb.winfo_class(), "TCombobox")
        self.assertTrue(getattr(cb, "_typeahead", False), "typeable: the one dropdown")
        if width is not None:
            self.assertEqual(int(cb.cget("width")), width)

    # ---- Regex
    def test_regex_mod_lists(self):
        a = self.app
        tv = a.rx_lists["want"]["tree"]
        self.assertEqual(set(tv.sorter.kinds), {"val", "star", "mod", "where"})
        self.click(tv, "mod")
        mods = col(tv, "mod")
        self.assertGreater(len(mods), 3)
        self.assertEqual(mods, sorted(mods, key=str.casefold))
        self.assertEqual(self.mark(tv, "mod"), "▲")
        self.click(tv, "mod")
        self.assertEqual(col(tv, "mod"), sorted(mods, key=str.casefold, reverse=True))
        a.rx_filter()                                    # a search refills: the order stays
        self.root.update()
        self.assertEqual(col(tv, "mod"), sorted(mods, key=str.casefold, reverse=True))

    def test_regex_favorites(self):
        a = self.app
        a.rx_favs[:] = [{"name": "Bravo", "kind": "tablet", "state": None, "search": "abcdef", "tags": []},
                        {"name": "alpha", "kind": "waystone", "state": None, "search": "ab", "tags": ["x"]},
                        {"name": "Charlie", "kind": "relic", "state": None, "search": "abcd", "tags": []}]
        a.rx_fill_favorites()
        self.root.update()
        tv = a.rx_fav_tv
        self.assertNotIn("copy", tv.sorter.kinds, "the Copy button column doesn't sort")
        self.click(tv, "name")
        self.assertEqual(col(tv, "name"), ["alpha", "Bravo", "Charlie"])
        self.click(tv, "len")
        self.assertEqual(col(tv, "name"), ["Bravo", "Charlie", "alpha"], "longest first")
        self.assertEqual(tv.heading("len", "text"), "Length ▼")
        a.rx_favs.append({"name": "Delta", "kind": "tablet", "state": None, "search": "abc", "tags": []})
        a.rx_fill_favorites()
        self.root.update()
        self.assertEqual(col(tv, "name"), ["Bravo", "Charlie", "Delta", "alpha"])

    # ---- Favorites: its list keeps your own order (drag to reorder); the group box is the one dropdown
    def test_favorites_group_box(self):
        a = self.app
        seen = {}

        def answer():
            dlg = next(w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)
                       and w.title() == "Move to group")
            cb = next(w for w in dlg.winfo_children() if w.winfo_class() == "TCombobox")
            seen["typeable"] = getattr(cb, "_typeahead", False)
            seen["width"] = int(cb.cget("width"))
            cb.set("(no group)")
            dlg.event_generate("<Return>")
        self.root.after(300, answer)
        self.assertEqual(a.fav_group_choice("Move to group"), "")
        self.assertEqual(seen, {"typeable": True, "width": 32})

    # ---- Price Checks: the history box, kept for its callers, is the one dropdown
    def test_price_checks_history_box(self):
        from unittest import mock
        a = self.app
        self.is_dropdown(a.pc_hist_cb, 20)
        with mock.patch.object(a, "pc_pick_hist") as pick:
            a.pc_hist_cb.event_generate("<<ComboboxSelected>>")
            pick.assert_called_once()

    # ---- Bulk Pricing: the list sorts with its own headings (by each item's own values); the filters are the one
    # dropdown, and a pick never starts a search
    def test_bulk_filter_boxes(self):
        from unittest import mock
        a = self.app
        for box in (a.cat_box, a.rar_box, a.type_box):
            self.is_dropdown(box, 18)
        with mock.patch.object(a, "on_cat") as on_cat, mock.patch.object(a.engine, "add") as add:
            a.rar_box.event_generate("<<ComboboxSelected>>")
            on_cat.assert_called_once_with(changed="rar")
            add.assert_not_called()

    # ---- Leaderboards: its two lists keep their own best-first heading sort; the three boxes are the one dropdown
    def test_leaderboard_boxes(self):
        from unittest import mock
        a = self.app
        if not hasattr(a, "lb_league_box"):
            a.shell.open("leaderboard")
            self.root.update()
        self.is_dropdown(a.lb_league_box, 28)
        self.is_dropdown(a.lb_cls_box, 16)
        with mock.patch.object(a, "lb_refresh") as r:
            a.lb_cls_box.event_generate("<<ComboboxSelected>>")
            r.assert_called_once()


if __name__ == "__main__":
    unittest.main()
