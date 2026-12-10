"""The shared sort part (sorting plan): keys by the column's stated kind, the heading marks, the order kept on refill."""
import tkinter as tk
import unittest
from tkinter import ttk

from soe2.core import sortkeys as SK


class Keys(unittest.TestCase):
    def ids(self, cells, kind, desc):
        return SK.order(list(enumerate(cells)), kind, desc)

    def test_words_a_to_z_and_empty_last(self):
        self.assertEqual(self.ids(["beta", "", "Alpha", "-", "gamma"], "word", False), [2, 0, 4, 1, 3])
        self.assertEqual(self.ids(["beta", "", "Alpha"], "word", True)[-1], 1, "empty last both ways")

    def test_numbers_read_like_a_person(self):
        self.assertEqual(SK.number("1,234"), 1234)
        self.assertEqual(SK.number("12.5k"), 12500)
        self.assertEqual(SK.number("+3.5 div"), 3.5)
        self.assertEqual(SK.number("5 maps"), 5)
        self.assertEqual(self.ids(["2", "10", "1.5k"], "number", True), [2, 1, 0])

    def test_times_never_sort_as_text(self):
        self.assertEqual(SK.seconds("10m"), 600)
        self.assertEqual(SK.seconds("2m"), 120)
        self.assertEqual(SK.seconds("1:23:45"), 5025)
        self.assertEqual(SK.seconds("3:12"), 192)
        self.assertEqual(SK.seconds("2h 5m"), 7500)
        self.assertEqual(self.ids(["10m", "2m", "1h"], "time", True), [2, 0, 1])

    def test_dates_newest_first(self):
        self.assertEqual(self.ids(["2026-12-01", "2026-12-09 14:05", "2025-01-01"], "date", True), [1, 0, 2])

    def test_ranks_best_first(self):
        self.assertEqual(self.ids(["C", "S", "F", "A"], "rank", False), [1, 3, 0, 2])
        self.assertEqual(self.ids(["3", "1", "2"], "rank", False), [1, 2, 0])

    def test_first_click_direction(self):
        self.assertFalse(SK.FIRST_DESC["word"])
        self.assertTrue(SK.FIRST_DESC["number"] and SK.FIRST_DESC["time"] and SK.FIRST_DESC["date"])
        self.assertFalse(SK.FIRST_DESC["rank"])

    def test_ties_keep_their_order(self):
        self.assertEqual(self.ids(["5", "5", "9", "5"], "number", True), [2, 0, 1, 3])
        self.assertEqual(self.ids(["5", "5", "1"], "number", False), [2, 0, 1])

    def test_what_the_pages_write(self):
        self.assertEqual(SK.number("\u22123.5 div"), -3.5, "the minus sign Map Profit writes")
        self.assertEqual(SK.seconds("1 h 05 min"), 3900)
        self.assertEqual(SK.seconds("1 h 30 min"), 5400)
        self.assertLess(SK.date_key("Dec 03 14:05"), SK.date_key("Dec 09 14:05"))
        self.assertLess(SK.date_key("Fri 11 Dec, 09:00"), SK.date_key("Fri 11 Dec, 18:00"))
        self.assertLess(SK.date_key("Mon 30 Nov"), SK.date_key("Tue 01 Dec"))
        self.assertEqual(self.ids(["◆ League", "● Event", "Drop"], "word", False), [2, 1, 0])

    def test_unknown_kind_fails_loud(self):
        with self.assertRaises(ValueError):
            SK.key("guess", "1")


class Headings(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()
        from soe2 import listkit
        listkit._patch_treeview()

    def tearDown(self):
        self.root.destroy()

    def make(self):
        tv = ttk.Treeview(self.root, columns=("name", "worth"), show="headings")
        tv.heading("name", text="Name")
        tv.heading("worth", text="Worth")
        for n, w in (("b", "2"), ("a", "10"), ("c", "")):
            tv.insert("", "end", values=(n, w))
        return tv

    def names(self, tv):
        return [tv.set(i, "name") for i in tv.get_children()]

    def test_click_sorts_marks_and_turns_around(self):
        from soe2.ui.sortable import sortable
        tv = self.make()
        s = sortable(tv, {"name": "word", "worth": "number"})
        s.click("worth")
        self.assertEqual(self.names(tv), ["a", "b", "c"], "numbers high first, empty last")
        self.assertEqual(tv.heading("worth", "text"), "Worth ▼")
        self.assertEqual(tv.heading("name", "text"), "Name")
        s.click("worth")
        self.assertEqual(self.names(tv), ["b", "a", "c"])
        self.assertEqual(tv.heading("worth", "text"), "Worth ▲")
        s.click("name")
        self.assertEqual(self.names(tv), ["a", "b", "c"])
        self.assertEqual(tv.heading("name", "text"), "Name ▲")

    def test_a_refill_keeps_the_order(self):
        from soe2.ui.sortable import sortable
        tv = self.make()
        sortable(tv, {"name": "word", "worth": "number"}, first="worth")
        tv.delete(*tv.get_children())
        for n, w in (("x", "1"), ("y", "50"), ("z", "7")):
            tv.insert("", "end", values=(n, w))
        self.root.update()                                   # (listkit reapplies when the rows settle)
        self.assertEqual(self.names(tv), ["y", "z", "x"])

    def test_groups_sort_inside(self):
        from soe2.ui.sortable import sortable
        tv = ttk.Treeview(self.root, columns=("n",), show="tree headings")
        tv.heading("n", text="N")
        g = tv.insert("", "end", text="G", values=("",))
        for v in ("1", "3", "2"):
            tv.insert(g, "end", values=(v,))
        sortable(tv, {"n": "number"}).click("n")
        self.assertEqual([tv.set(i, "n") for i in tv.get_children(g)], ["3", "2", "1"])

    def test_groups_keep_their_order_with_top_false(self):
        from soe2.ui.sortable import sortable
        tv = ttk.Treeview(self.root, columns=("n",), show="tree headings")
        tv.heading("n", text="N")
        heads = [tv.insert("", "end", text=t, values=(t,)) for t in ("PREFIXES", "SUFFIXES", "CRAFTED")]
        for v in ("1", "3", "2"):
            tv.insert(heads[1], "end", values=(v,))
        sortable(tv, {"n": "word"}, top=False).click("n")
        self.assertEqual(list(tv.get_children("")), heads, "the groups stay in the page's order")
        self.assertEqual([tv.set(i, "n") for i in tv.get_children(heads[1])], ["1", "2", "3"])

    def test_a_column_can_sort_by_its_own_value(self):
        from soe2.ui.sortable import sortable
        tv = ttk.Treeview(self.root, columns=("cost", "div"), show="headings")
        tv.heading("cost", text="Cost")
        for shown, div in (("30 exalted", "0.2"), ("1.5 div", "1.5"), ("400 chaos", "0.9")):
            tv.insert("", "end", values=(shown, div))
        sortable(tv, {"cost": "number"}, values={"cost": lambda i: tv.set(i, "div")}).click("cost")
        self.assertEqual([tv.set(i, "cost") for i in tv.get_children()], ["1.5 div", "400 chaos", "30 exalted"])

    def test_an_in_place_refill_stays_in_place(self):
        from soe2.inplace import tv_sync
        from soe2.ui.sortable import sortable
        tv = self.make()
        sortable(tv, {"name": "word", "worth": "number"}, first="worth")
        self.root.update()
        rows = [(i, {"values": (tv.set(i, "name"), tv.set(i, "worth"))}) for i in tv.get_children()]
        rows.reverse()                                  # a page refills in its own order
        rows = [(i, {"values": (kw["values"][0], kw["values"][1])}) for i, kw in rows]
        self.assertTrue(tv_sync(tv, rows), "same rows: updated in place, not rebuilt")
        self.assertEqual(self.names(tv), ["a", "b", "c"])


class Dropdown(unittest.TestCase):
    def test_one_look(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(root.destroy)
        from soe2.ui.dropdown import dropdown, fit_width, set_values
        got = []
        v = tk.StringVar(value="Gold")
        cb = dropdown(root, v, ["Gold", "Greater Chaos Orb"], on_pick=got.append)
        self.assertEqual(str(cb.cget("state")), "readonly")
        self.assertTrue(getattr(cb, "_typeahead", False))
        self.assertEqual(int(cb.cget("width")), fit_width(["Gold", "Greater Chaos Orb"]))
        cb.set("Greater Chaos Orb")
        cb.event_generate("<<ComboboxSelected>>")
        self.assertEqual(got, ["Greater Chaos Orb"])
        set_values(cb, ["Divine Orb"])
        self.assertEqual(cb.get(), "Divine Orb", "the old pick is gone: the first one")
        self.assertEqual(str(dropdown(root, tk.StringVar(), [], free=True).cget("state")), "normal")


class Check(unittest.TestCase):
    def test_check_lists_passes(self):
        import subprocess
        import sys
        import os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        r = subprocess.run([sys.executable, os.path.join(root, "tools", "check_lists.py")], capture_output=True,
                           text=True)
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
