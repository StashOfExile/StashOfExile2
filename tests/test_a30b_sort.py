"""A30 B: the lists of Make an Item, Craft Cost Tracker, Mod Book's Gear rules and Under the Hood sort on a heading
click, with the mark after the heading text; Make an Item sorts inside each group only.

    DISPLAY=:92 python3.12 -m unittest tests.test_a30b_sort"""
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-a30b-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk  # noqa: E402


def click(tree, col):
    """Press the heading as a player would: run its own command."""
    tree.tk.call(tree.heading(col, "command"))


def cells(tree, col, parent=""):
    get = (lambda i: tree.item(i, "text")) if col == "#0" else (lambda i: tree.set(i, col))
    return [get(i) for i in tree.get_children(parent)]


class Gui(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        from soe2 import style as S, themes as TH
        S.apply_look(TH.DEFAULT, cls.root)
        S.setup_style(cls.root)
        from soe2 import listkit
        listkit._patch_treeview()                    # as the app does at start: a refilled list re-sorts

    @classmethod
    def tearDownClass(cls):
        cls.root.update()
        cls.root.destroy()

    def app(self):
        return types.SimpleNamespace(records={}, add_item_text=lambda t: None, shell=None)


class MakeItem(Gui):
    def test_mods_sort_inside_each_group_and_groups_stay(self):
        from soe2.makeitem_page import MakeItemView, GROUPS
        mv = MakeItemView(self.app(), tk.Frame(self.root))
        t = mv.tree
        heads = cells(t, "#0")
        self.assertEqual(heads, [g for g in GROUPS if g in heads])
        click(t, "#0")
        self.assertEqual(t.heading("#0", "text"), "Mod ▲")
        self.assertEqual(cells(t, "#0"), heads, "the groups keep their order")
        for h in t.get_children(""):
            texts = [x.casefold() for x in cells(t, "#0", h)]
            self.assertEqual(texts, sorted(texts))
        click(t, "#0")
        self.assertEqual(t.heading("#0", "text"), "Mod ▼")
        self.assertEqual(cells(t, "#0"), heads, "Z to A turns the mods, never the groups")
        first = t.get_children("")[0]
        texts = [x.casefold() for x in cells(t, "#0", first)]
        self.assertEqual(texts, sorted(texts, reverse=True))

    def test_tier_best_first_and_refill_keeps_it(self):
        from soe2.makeitem_page import MakeItemView
        mv = MakeItemView(self.app(), tk.Frame(self.root))
        t = mv.tree
        click(t, "tier")
        self.assertEqual((t.heading("tier", "text"), t.heading("#0", "text")), ("Tier ▲", "Mod"))
        pre = t.get_children("")[0]
        tiers = [int(x[1:]) for x in cells(t, "tier", pre)]
        self.assertEqual(tiers, sorted(tiers), "T1 first")
        mv.fill()
        self.root.update()
        tiers = [int(x[1:]) for x in cells(t, "tier", t.get_children("")[0])]
        self.assertEqual(tiers, sorted(tiers), "a refill keeps the order picked")

    def test_base_box_still_takes_typing(self):
        from tkinter import ttk
        from soe2.makeitem_page import MakeItemView
        host = tk.Frame(self.root)
        mv = MakeItemView(self.app(), host)
        boxes, todo = [], [host]
        while todo:
            w = todo.pop()
            todo += w.winfo_children()
            if isinstance(w, ttk.Combobox) and str(w.cget("textvariable")) == str(mv.base):
                boxes.append(w)
        self.assertEqual([(str(b.cget("state")), int(b.cget("width"))) for b in boxes], [("normal", 20)])


class CraftCost(Gui):
    def test_cost_sorts_by_value_across_units(self):
        from soe2 import craftcost as CC
        from soe2.craftcost_page import CraftCostView
        cv = CraftCostView(self.app(), tk.Frame(self.root))
        steps = [{"used": [{"name": n, "qty": 1}], "result": r} for n, r in
                 (("A", "b"), ("B", "c"), ("C", "a"))]
        cv.craft["steps"] = steps
        costs = {"A": 0.2, "B": 3.0, "C": None}
        with mock.patch.object(CC, "step_cost", lambda s, *_a: (costs[s["used"][0]["name"]], [])), \
                mock.patch.object(cv, "_fmt", lambda x: {0.2: "30 exalted", 3.0: "3 div"}.get(x, "—")):
            cv.show()
            t = cv.tree
            click(t, "cost")
            self.assertEqual(t.heading("cost", "text"), "Cost ▼")
            self.assertEqual(cells(t, "used"), ["B", "A", "C"], "3 div over 30 exalted; no price last")
            click(t, "cost")
            self.assertEqual(cells(t, "used"), ["A", "B", "C"])
            click(t, "result")
            self.assertEqual((t.heading("result", "text"), t.heading("cost", "text")), ("Result ▲", "Cost"))
            self.assertEqual(cells(t, "result"), ["a", "b", "c"])
            t.selection_set(t.get_children("")[0])
            self.assertEqual(t.selection()[0], "2", "a row keeps its step: Remove step removes the one picked")

    def test_scan_sorts(self):
        from soe2.craftcost_page import CraftCostView
        cv = CraftCostView(self.app(), tk.Frame(self.root))
        s = cv.scan
        for n, b, now, u in (("Exalted Orb", 9, 7, 2), ("Chaos Orb", 3, 3, ""), ("Divine Orb", 12, 11, 1)):
            s.insert("", "end", text=n, values=(b, now, u))
        click(s, "before")
        self.assertEqual(s.heading("before", "text"), "Before ▼")
        self.assertEqual(cells(s, "#0"), ["Divine Orb", "Exalted Orb", "Chaos Orb"])
        click(s, "#0")
        self.assertEqual(cells(s, "#0"), ["Chaos Orb", "Divine Orb", "Exalted Orb"])
        click(s, "used")
        self.assertEqual(cells(s, "#0")[-1], "Chaos Orb", "no count last")


class Host:
    """Just enough of the app for a mixed-in page."""
    def __init__(self, root):
        self.root, self.rt, self.records = root, {}, {}

    def list_register(self, *_a, **_k):
        pass


class GearRules(Gui):
    def test_rating_type_mod_tiers(self):
        from soe2.gearbook_page import GearBookPage
        from soe2 import gearbook as GB
        H = type("H", (Host, GearBookPage), {"mb_rating": staticmethod(lambda k: ""),
                                             "refresh_rules": lambda self, cat=None: self._refresh_picker_rules(cat),
                                             "refresh_memory": lambda self, *a: None,
                                             "rm_open": lambda self, *a: None})
        h = H(self.root)
        tab = tk.Frame(self.root)
        h.build_picker_rules(tab, "gear")
        name = next(n for c, n in GB.classes() if GB.class_mods(c))
        h.gb_pick("gear", name)
        tv = h.rt["gear"].tv
        self.assertTrue(tv.get_children())
        click(tv, "mod")
        self.assertEqual(tv.heading("mod", "text"), "Mod ▲")
        mods = [m.casefold() for m in cells(tv, "mod")]
        self.assertEqual(mods, sorted(mods))
        click(tv, "on")
        self.assertEqual((tv.heading("on", "text"), tv.heading("mod", "text")), ("Tiers ▼", "Mod"))
        nums = [int(x) for x in cells(tv, "on") if x]
        self.assertEqual(nums, sorted(nums, reverse=True))
        h.build_picker_rules(tk.Frame(self.root), "unique")
        self.assertEqual(h.rt["unique"].tv.heading("on", "command"), "", "no heading, no sort")


class UnderTheHood(Gui):
    def test_bases_and_mod_stats(self):
        from soe2.library_page import LibraryPage, MORE
        H = type("H", (Host, LibraryPage), {})
        h = H(self.root)
        h.build_library_page(tk.Frame(self.root))
        h.lib_loaded = True
        h.lib_fill()
        t = h.lib_tree
        top = cells(t, "#0")
        click(t, "#0")
        self.assertEqual(t.heading("#0", "text"), "Class / base group / base ▲")
        self.assertEqual([x.casefold() for x in cells(t, "#0")], sorted(x.casefold() for x in top))
        click(t, "count")
        n = [int(x) for x in cells(t, "count")]
        self.assertEqual(n, sorted(n, reverse=True))
        s = h.lib_stats
        self.assertTrue(s.exists(MORE), "the data has more than 800 mod stats")
        click(s, "mod")
        click(s, "mod")
        self.assertEqual(s.heading("mod", "text"), "Mod wording ▼")
        self.assertEqual(s.get_children("")[-1], MORE, "the more row stays last")
        mods = [m.casefold() for m in cells(s, "mod")[:-1]]
        self.assertEqual(mods, sorted(mods, reverse=True))




class CopyShownOnly(unittest.TestCase):
    def test_a_hidden_column_is_never_copied(self):
        import tkinter as tk
        from tkinter import ttk
        from soe2.listkit import rows_text
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(root.destroy)
        tv = ttk.Treeview(root, columns=("used", "cost", "cost_div"), displaycolumns=("used", "cost"), show="headings")
        i = tv.insert("", "end", values=("Chaos Orb", "1.5 div", "1.5"))
        self.assertEqual(rows_text(tv, [i]), "Chaos Orb\t1.5 div")
        tv2 = ttk.Treeview(root, columns=("a", "b"), show="headings")
        j = tv2.insert("", "end", text="", values=("x", "y"))
        self.assertEqual(rows_text(tv2, [j]), "x\ty")


if __name__ == "__main__":
    unittest.main()
