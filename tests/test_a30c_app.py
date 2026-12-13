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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402
offline.on()                                            # the whole app starts here: as on a PC with no internet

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
        tv.tk.call(tv.heading(c, "command"))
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

    # ---- Favorites: its list keeps your own order, set by dragging; the group box is the one dropdown
    def test_favorites_group_box(self):
        a = self.app
        seen = {}

        def answer(tries=30):
            dlg = next((w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)
                        and w.title() == "Move to group"), None)
            if dlg is None:                              # not up yet: look again, never leave the test waiting
                return self.root.after(100, answer, tries - 1) if tries else None
            try:
                cb = next(w for w in dlg.winfo_children() if w.winfo_class() == "TCombobox")
                seen["typeable"] = getattr(cb, "_typeahead", False)
                seen["width"] = int(cb.cget("width"))
                cb.set("(no group)")
                dlg.event_generate("<Return>")
            finally:
                if dlg.winfo_exists():
                    dlg.destroy()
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

    # ---- Bulk Pricing: the list sorts with its own headings, by each item's own values; the filters are the one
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

    # ---- Map Profit: the maps list and the check window
    def test_map_profit_list(self):
        from unittest import mock
        a = self.app
        runs = [{"id": "1", "map": "Bluff", "t": 1_700_000_300, "secs": 200, "div": 2.0, "rows": {}, "unknown": 0},
                {"id": "2", "map": "abyss", "t": 1_700_000_200, "secs": 65, "div": 0.5, "rows": {}, "unknown": 0},
                {"id": "3", "map": "Cenotes", "t": 1_700_000_100, "secs": 600, "div": 1.0, "rows": {}, "unknown": 0}]
        tv = a.mp_tv
        with mock.patch.object(a, "mp_runs", return_value=runs):
            a.mp_view.pick("All Time", notify=False)
            a.mp_list_refresh()
            self.root.update()
            self.assertEqual(tv.sorter.kinds, {"a": "word", "b": "time"})
            self.click(tv, "b")
            self.assertEqual(col(tv, "a"), ["Cenotes", "Bluff", "abyss"], "longest first")
            self.assertEqual(tv.heading("b", "text"), "Time ▼")
            self.click(tv, "a")
            self.assertEqual(col(tv, "a"), ["abyss", "Bluff", "Cenotes"])
            self.assertEqual(self.mark(tv, "a"), "▲")
            a.mp_list_refresh()                          # a refill keeps the order, in place
            self.root.update()
            self.assertEqual(col(tv, "a"), ["abyss", "Bluff", "Cenotes"])
            a.mp_view.pick("Daily", notify=False)        # another view: its own columns and kinds
            a.mp_list_refresh()
            self.root.update()
            self.assertEqual(tv.sorter.kinds, {"b": "number"})
            self.assertEqual(str(tv.heading("a", "command")), "")
            self.assertEqual(tv.heading("a", "text"), "Day")
            a.mp_view.pick("All Time", notify=False)
            a.mp_list_refresh()

    def test_map_profit_check_window(self):
        from unittest import mock
        a = self.app
        with mock.patch.object(a, "_mp_gain", return_value={"Gold": 50, "Chaos Orb": 3, "Alchemy Orb": 12}), \
                mock.patch.object(a, "mp_price", return_value=0.01):
            dlg = a.mp_review({})
        self.root.update()
        self.addCleanup(dlg.destroy)
        tv = next(w for w in dlg.winfo_children()[2].winfo_children() if w.winfo_class() == "Treeview")
        self.click(tv, "#0")
        self.assertEqual(col(tv, "#0"), ["Alchemy Orb", "Chaos Orb", "Gold"])
        self.assertEqual(tv.heading("#0", "text"), "Item ▲")
        self.click(tv, "qty")
        self.assertEqual(col(tv, "qty"), ["+50", "+12", "+3"])
        self.assertEqual(self.mark(tv, "qty"), "▼")

    # ---- Wealth: Items keeps its own heading sort; Snapshots sorts by what happened; the range is the one dropdown
    def test_wealth_snapshots_and_range(self):
        from unittest import mock
        from soe2.config import SETTINGS
        from soe2.wealth import WEALTH
        a = self.app
        old = list(WEALTH.snapshots)
        self.addCleanup(lambda: WEALTH.snapshots.__setitem__(slice(None), old))
        lg = SETTINGS.get("league", "")
        WEALTH.snapshots[:] = [{"league": lg, "ts": 1_700_000_000 + i, "total": 1.0 + i, "why": w}
                               for i, w in enumerate(("session start", "counted", "scanned"))]
        a.wealth_side()
        self.root.update()
        tv = a.w_snaps
        self.click(tv, "why")
        self.assertEqual(col(tv, "why"), ["Counted currency", "Scanned stash", "Session start"])
        self.assertEqual(tv.heading("why", "text"), "What happened ▲")
        a.wealth_side()
        self.root.update()
        self.assertEqual(col(tv, "why"), ["Counted currency", "Scanned stash", "Session start"])
        rb = next(w for w in a.w_mode.master.winfo_children() if w.winfo_class() == "TCombobox")
        self.is_dropdown(rb, 10)
        with mock.patch.object(a, "wealth_draw_chart") as draw, mock.patch("soe2.wealth_page.save_json"):
            rb.event_generate("<<ComboboxSelected>>")
            draw.assert_called_once()

    # ---- Farming Strategies › the Forge: the mods and the pairs sort; the Type box is the one dropdown
    def test_forge_mods_and_pairs(self):
        from unittest import mock
        from soe2 import crafthelper as CH
        a = self.app
        def mod(i, text, side):
            return {"id": f"m{i}", "text": text, "tags": ["Any"], "side": side}
        data = [(mod(1, "more rare monsters", "Prefix"), True, ("A", "market", 3), None),
                (mod(2, "increased pack size", "Suffix"), True, ("S", "you", 0), None),
                (mod(3, "Delirious maps", "Prefix"), False, ("C", "market", 9), None)]
        pairs = [{"letter": "B", "base": "tablet", "n": 4}, {"letter": "S", "base": "tablet", "n": 30},
                 {"letter": "A", "base": "tablet", "n": 12}]
        a.mm_tab_only.set(False)
        a.mm_tab_type.set("All")
        with mock.patch.object(a, "mm_tab_data", return_value=data), mock.patch.object(CH, "pairs", return_value=pairs), \
                mock.patch.object(CH, "sid_names", return_value={}), \
                mock.patch.object(CH, "pair_text", side_effect=lambda k, pr, n: f"pair {pr['n']}"):
            a.mm_tab_fill()
        self.root.update()
        tv, pt = a.mm_tab_tree, a.mm_ch_ptree
        self.click(tv, "tier")
        self.assertEqual(col(tv, "tier"), ["S", "A", "C"], "best first")
        self.assertEqual(tv.heading("tier", "text"), "Rating ▲")
        self.click(tv, "mod")
        self.assertEqual(col(tv, "mod"), ["Delirious maps", "Increased pack size", "More rare monsters"])
        self.click(pt, "from")
        self.assertEqual(col(pt, "tier"), ["S", "A", "B"], "most listings first")
        self.assertEqual(self.mark(pt, "from"), "▼")
        self.click(pt, "tier")
        self.click(pt, "tier")
        self.assertEqual(col(pt, "tier"), ["B", "A", "S"])
        self.is_dropdown(a.mm_tab_type_cb, 11)
        with mock.patch.object(a, "mm_tab_fill") as fill:
            a.mm_tab_type_cb.event_generate("<<ComboboxSelected>>")
            fill.assert_called_once()

    # ---- Farming Strategies › Ledger: the sheet keeps its own heading sort; its boxes are the one dropdown
    def test_ledger_boxes(self):
        from unittest import mock
        a = self.app
        self.is_dropdown(a.fl_ver_box, 16)
        with mock.patch.object(a, "fl_ver_picked") as picked:
            a.fl_ver_box.event_generate("<<ComboboxSelected>>")
            picked.assert_called_once()

        def boxes(w):
            for c in w.winfo_children():
                if c.winfo_class() == "TCombobox":
                    yield c
                yield from boxes(c)
        lg = next(c for c in boxes(self.root) if str(c.cget("textvariable")) == str(a.fl_league))
        self.is_dropdown(lg, 18)
        with mock.patch.object(a, "fl_refresh_league") as ref:
            lg.event_generate("<<ComboboxSelected>>")
            ref.assert_called_once()

    def test_ledger_setup_window_boxes(self):
        from soe2 import moneymakers as MM
        a = self.app
        a.fl_edit()
        self.root.update()
        win = next(w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)
                   and w.title().startswith("Strat Tracker"))
        self.addCleanup(win.destroy)

        def boxes(w):
            for c in w.winfo_children():
                if c.winfo_class() == "TCombobox":
                    yield c
                yield from boxes(c)
        by_var = {str(c.cget("textvariable")): c for c in boxes(win)}
        strat = by_var[str(a.fl_ed_strat)]
        self.is_dropdown(strat, 40)
        tree = by_var[str(a.fl_ed_tree_name)]
        self.is_dropdown(tree, 18)
        self.assertEqual(str(tree.cget("state")), "normal", "your own tree name can be typed")
        cat = by_var[str(a.fl_pub_cat)]
        self.is_dropdown(cat, 12)
        self.is_dropdown(a.fl_pub_type_box, 20)
        first = list(MM.CATEGORIES)[0]
        cat.set(first)
        cat.event_generate("<<ComboboxSelected>>")
        self.assertEqual(list(a.fl_pub_type_box.cget("values")), list(MM.TAXONOMY.get(first, ())))


if __name__ == "__main__":
    unittest.main()
