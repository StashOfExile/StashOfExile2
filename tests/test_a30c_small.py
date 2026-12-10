"""A30: every table sorts on a heading click. Compare a currency, Scan stash's check window and Play Time.

    DISPLAY=:93 python3.12 -m unittest tests.test_a30c_small"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import tkinter as tk  # noqa: E402
from soe2 import listkit  # noqa: E402


def col(tv, c):
    return [tv.item(i, "text") if c == "#0" else tv.set(i, c) for i in tv.get_children("")]


class Base(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(self.root.destroy)
        listkit._patch_treeview()                        # the app does this at start-up: listkit.install

    def click(self, tv, c):
        tv.tk.call(tv.heading(c, "command"))
        self.root.update()

    def mark(self, tv, c):
        return tv.heading(c, "text")[-1]


class Compare(Base):
    def test_amount_and_currency_sort(self):
        from soe2 import exchange_page as X
        tbl = {"divine": 1.0, "chaos": 0.0025, "exalted": 0.01, "perfect": 0.52}
        names = {"divine": "Divine Orb", "chaos": "Chaos Orb", "exalted": "Exalted Orb", "perfect": "Perfect Orb"}

        class Page(X.ExchangePage):
            def cmp_table(self):
                return dict(tbl), dict(names)

            def cmp_names(self):
                return list(names.values())
        p = Page()
        p.root = self.root
        f = tk.Frame(self.root)
        f.pack()
        p.build_compare(f)
        p.cmp_pick.set("Perfect Orb")
        self.root.update()
        tv = p.cmp_tv
        self.assertEqual(set(tv.sorter.kinds), {"amt", "cur"})
        self.click(tv, "amt")
        self.assertEqual(col(tv, "cur"), ["Chaos Orb", "Exalted Orb", "Divine Orb"], "most first")
        self.assertEqual(self.mark(tv, "amt"), "▼")
        self.click(tv, "cur")
        self.assertEqual(col(tv, "cur"), ["Chaos Orb", "Divine Orb", "Exalted Orb"])
        self.assertEqual(self.mark(tv, "cur"), "▲")
        self.assertEqual(tv.heading("amt", "text"), "Amount")
        p.cmp_pick.set("Divine Orb")                     # a new pick refills: the order stays by name
        self.root.update()
        self.assertEqual(col(tv, "cur"), ["Chaos Orb", "Exalted Orb", "Perfect Orb"])


class StashScanCheck(Base):
    def test_item_count_tab_sort(self):
        from soe2 import stashscan_page as SS

        class Page(SS.StashScanPage):
            def dlg_parent(self):
                return self.root
        p = Page()
        p.root = self.root
        tab = SS.ORDER[0]
        ss = {"got": {tab: [("Gold", 5), ("Chaos Orb", 1200), ("Alchemy Orb", 40)]}, "unread": {tab: ["Bad Orb"]}}
        with mock.patch.object(SS, "gone_rows", return_value=[]):
            p.stash_scan_review(ss)
        self.root.update()
        dlg = p.ss_review
        tv = next(w for w in dlg.winfo_children()[1].winfo_children() if w.winfo_class() == "Treeview")
        self.click(tv, "qty")
        self.assertEqual(col(tv, "item"), ["Chaos Orb", "Alchemy Orb", "Gold", "Bad Orb"], "unread ? last")
        self.assertEqual(self.mark(tv, "qty"), "▼")
        self.click(tv, "item")
        self.assertEqual(col(tv, "item"), ["Alchemy Orb", "Bad Orb", "Chaos Orb", "Gold"])
        self.click(tv, "item")
        self.assertEqual(col(tv, "item")[0], "Gold")
        self.assertEqual(self.mark(tv, "item"), "▼")
        self.assertIn("tab", tv.sorter.kinds)


class PlayTime(Base):
    def test_days_and_numbers_sort(self):
        from soe2 import playtime as PT
        from soe2 import playtime_page as PP

        def day(runs, deaths):
            d = PT._day()
            d.update(runs=runs, deaths=deaths, played=3600)
            return d
        dd = {"2026-11-01": day(3, 0), "2026-11-20": day(9, 2), "2026-10-05": day(1, 5)}
        with mock.patch.object(PT, "days", return_value=dd), mock.patch.object(PT, "wealth_by_day", return_value={}):
            f = tk.Frame(self.root)
            f.pack()
            v = PP.PlayTimeView(object(), f)
            v.rng.set("All time")
            v.show()
            self.root.update()
            tv = v.tree
            self.click(tv, "#0")
            self.assertEqual(col(tv, "#0"), ["2026-11-20", "2026-11-01", "2026-10-05"], "newest first")
            self.assertEqual(tv.heading("#0", "text"), "Day ▼")
            self.click(tv, "runs")
            self.assertEqual(col(tv, "runs"), ["9", "3", "1"])
            self.click(tv, "deaths")
            self.click(tv, "deaths")
            self.assertEqual(col(tv, "deaths"), ["0", "2", "5"])
            self.assertEqual(self.mark(tv, "deaths"), "▲")
            v.show()                                     # a refill keeps the order
            self.root.update()
            self.assertEqual(col(tv, "deaths"), ["0", "2", "5"])

    def test_range_box_is_the_one_dropdown(self):
        from soe2 import playtime as PT
        from soe2 import playtime_page as PP
        with mock.patch.object(PT, "days", return_value={}), mock.patch.object(PT, "wealth_by_day", return_value={}):
            f = tk.Frame(self.root)
            f.pack()
            v = PP.PlayTimeView(object(), f)
            cb = next(w for w in v.page.winfo_children()[0].winfo_children() if w.winfo_class() == "TCombobox")
            self.assertTrue(getattr(cb, "_typeahead", False))
            self.assertEqual(int(cb.cget("width")), 14)
            with mock.patch.object(v, "show") as show:
                cb.set("All time")
                cb.event_generate("<<ComboboxSelected>>")
                show.assert_called_once()


if __name__ == "__main__":
    unittest.main()
