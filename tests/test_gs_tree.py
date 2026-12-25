"""Game Search's category tree, r223: Passives with its four children, Class › Ascendancy under Ascendancy
Passives with a Hidden child where hidden nodes exist, a pick that keeps every widget, and the result rows' name,
stats and details sections.

    DISPLAY=:88 python3.12 -m unittest tests.test_gs_tree"""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import config, gamesearch  # noqa: E402
from soe2.core import datafiles, gs_rowhead as RH, gs_tree as GT  # noqa: E402

ORACLE_HIDDEN = "Ascendancy Passives › Druid › Oracle › Hidden"
RITUALIST = "Ascendancy Passives › Huntress › Ritualist"


def project_data(test):
    """Game Search on the project's data/ files: the data folder is left out."""
    p = mock.patch.object(config, "P", lambda name: os.path.join(ROOT, "_no_data_folder_", name))
    p.start()
    test.addCleanup(p.stop)
    datafiles.forget()
    gamesearch.forget()
    test.addCleanup(datafiles.forget)
    test.addCleanup(gamesearch.forget)


class Tree(unittest.TestCase):
    def setUp(self):
        project_data(self)
        d = gamesearch.load()
        self.rows = d["rows"]
        self.tree = GT.build(d["order"] + [gamesearch.ANOINTS], self.rows)
        self.counts = GT.counts(self.rows)

    def test_passives_has_its_four_children_with_counts(self):
        p = self.tree.node(GT.PARENT + "Passives")
        self.assertEqual(p.label, "Passives")
        kids = [self.tree.node(k) for k in p.kids]
        self.assertEqual([k.label for k in kids], ["Small Passives", "Notable Passives", "Keystones",
                                                   "Campaign Passives"])
        got = [self.counts.get(k.id, 0) for k in kids]
        for n, about, give in zip(got, (900, 1094, 38, 34), (60, 60, 4, 4)):          # (a patch adds a few)
            self.assertAlmostEqual(n, about, delta=give)
        self.assertEqual(self.counts[p.id], sum(got))

    def test_oracle_hidden_lists_every_hidden_node(self):
        hid = self.tree.node(ORACLE_HIDDEN)
        self.assertEqual(hid.label, "Hidden")
        self.assertEqual(self.tree.path(hid.id), ["Druid", "Oracle", "Hidden"])
        rows = [r for r in self.rows if GT.in_node(r, hid.id)]
        self.assertEqual(len(rows), self.counts[hid.id])
        notables = [r for r in rows if r["g"] == "Notable Passives"]
        self.assertEqual(len(notables), 42, "the 42 hidden notables")
        self.assertEqual(len(rows), 42 + 65, "and the 65 hidden small passives")
        self.assertTrue(all(dict(r["props"]).get("Hidden") == "Yes" for r in rows))
        self.assertEqual(self.counts["Notable Passives › Hidden"], 42)

    def test_only_oracle_has_a_hidden_child(self):
        hidden = [n.id for n in self.tree.nodes if n.label == GT.HIDDEN and n.id.startswith("Ascendancy Passives")]
        self.assertEqual(hidden, [ORACLE_HIDDEN])

    def test_ritualist_lists_devotion_to_the_king(self):
        rows = [r for r in self.rows if GT.in_node(r, RITUALIST)]
        self.assertIn("passive/38813", [r.get("id") for r in rows])
        self.assertTrue(all(r["g"] == "Ascendancy Passives" for r in rows))
        self.assertEqual(self.tree.path(RITUALIST), ["Huntress", "Ritualist"])
        self.assertEqual(self.tree.heading(RITUALIST), ("Huntress › Ritualist", "Ascendancy Passives"))

    def test_a_shared_node_is_under_both_ascendancies(self):
        lich = [r for r in self.rows if GT.in_node(r, "Ascendancy Passives › Witch › Lich")]
        abyssal = [r for r in self.rows if GT.in_node(r, "Ascendancy Passives › Witch › Abyssal Lich")]
        both = {id(r) for r in lich} & {id(r) for r in abyssal}
        self.assertTrue(both)

    def test_a_category_keeps_its_own_name_as_its_id(self):
        for g in ("Armour", "Tablets", gamesearch.ANOINTS, "Passives"):
            self.assertEqual(self.tree.node(g).id, g)
        self.assertEqual(self.tree.node("Armour").parent, GT.PARENT + "Items")
        self.assertEqual(self.tree.heading("Armour"), ("Armour", "Items"))
        self.assertEqual(self.tree.heading(None), ("", ""))

    def test_order_parents_and_children(self):
        top = [self.tree.node(k).label for k in self.tree.top]
        self.assertEqual(top, sorted(top, key=str.lower))
        self.assertIn("Items", top)
        self.assertNotIn("Armour", top)
        cls = [self.tree.node(k).label for k in self.tree.node("Ascendancy Passives").kids]
        self.assertEqual(cls, sorted(cls))
        self.assertIn("Druid", cls)

    def test_groups_under(self):
        self.assertEqual(GT.groups_under(self.tree, GT.PARENT + "Gems"), {"Skill Gems", "Support Gems", "Spirit Gems"})
        self.assertEqual(GT.groups_under(self.tree, "Armour"), {"Armour"})


class RowHead(unittest.TestCase):
    def test_a_passive_row(self):
        row = {"n": "Devotion to the King", "g": "Ascendancy Passives", "c": "Huntress | Ritualist", "db": True,
               "props": [["Kind", "Ascendancy Notable"], ["Class", "Huntress"], ["Ascendancy", "Ritualist"],
                         ["Reached by", "x"]]}
        pill, who, details = RH.head(row, "Huntress | Ritualist", [tuple(p) for p in row["props"]])
        self.assertEqual((pill, who), (("Ascendancy Notable",), "Huntress › Ritualist"))
        self.assertEqual(details, [("Reached by", "x")])

    def test_a_hidden_notable(self):
        props = [("Kind", "Notable"), ("Class", "Druid"), ("Ascendancy", "Oracle"), ("Hidden", "Yes")]
        pill, who, details = RH.head({"g": "Notable Passives", "db": True}, "Notable", props)
        self.assertEqual((pill, who), (("Notable",), "Druid › Oracle"))
        self.assertEqual(details, [("Hidden", "Yes")])

    def test_an_item_row_keeps_its_kind_and_props(self):
        props = [("Armour", "45")]
        self.assertEqual(RH.head({"g": "Armour"}, "Body Armour · Strength", props),
                         (("Body Armour",), "Strength", props))


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class OnThePage(unittest.TestCase):
    def setUp(self):
        project_data(self)
        from soe2 import search_page as SP, style as S, themes as TH
        from soe2.config import SETTINGS
        from soe2.pages import gs_tabs as GTabs
        self.root = tk.Tk()
        self.root.geometry("1600x1000")
        self.addCleanup(self.root.destroy)
        S.apply_look(TH.DEFAULT, self.root)
        for p in (mock.patch.dict(SETTINGS, {"gs_tabs": {"tabs": [{"id": "t1", "q": "", "cat": None}],
                                                         "current": "t1"}, "gs_side_by_side": False}),
                  mock.patch.object(GTabs, "save_json"), mock.patch.object(SP, "save_json")):
            p.start()
            self.addCleanup(p.stop)
        self.page = SP.SearchPage.__new__(SP.SearchPage)
        self.page.root = self.root
        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)
        self.page.build_search_window(body)
        self.root.update()
        self.addCleanup(self._cancel)

    def _cancel(self):
        for job in (self.page.gs_job, getattr(self.page, "gs_save_job", None)):
            if job:
                self.root.after_cancel(job)

    def widgets(self):
        tv = self.page.gs_tree
        return ([str(w) for w in tv.frame.winfo_children()] + [str(r[1]) for r in self.page._gs_chip_rows]
                + [str(self.page.gs_cards), str(self.page.gs_cards.canvas), str(self.page.gs_title)])

    def test_oracle_hidden_shows_its_rows(self):
        self.page.gs_pick(ORACLE_HIDDEN)
        self.root.update()
        self.assertEqual(len(self.page.gs_last), 107)
        self.assertEqual(self.page.gs_title.cget("text"), "Druid › Oracle › Hidden")
        self.assertEqual(self.page.gs_title_sub.cget("text"), "Ascendancy Passives")
        self.assertTrue(self.page.gs_tree.shown(ORACLE_HIDDEN), "its branch is open")

    def test_a_pick_keeps_the_tree_and_the_list(self):
        self.page.gs_pick("Ascendancy Passives")
        self.root.update()
        before = self.widgets()
        for pick in (RITUALIST, ORACLE_HIDDEN, GT.PARENT + "Passives", "Armour", None):
            self.page.gs_pick(pick)
            self.root.update()
            self.assertEqual(self.widgets(), before, pick)
        self.page.gs_pick(RITUALIST)
        self.root.update()
        self.assertIn("passive/38813", [r.get("id") for r in self.page.gs_last])
        name = self.page.gs_tree.row(RITUALIST)[3]
        self.assertIn("✓", name.cget("text"), "the picked row has a mark, not color alone")
        self.assertEqual(name.cget("font").split()[-1], "bold")
        self.page.gs_tree.fold(GT.PARENT + "Passives")
        self.page.gs_q.set("life")
        self.page._gs_go()
        self.root.update()
        self.assertEqual(self.widgets(), before, "a search re-counts in place")

    def test_fold_and_keys(self):
        tv = self.page.gs_tree
        par = GT.PARENT + "Passives"
        self.assertFalse(tv.shown("Keystones"), "folded at the start")
        tv.toggle(par)
        self.root.update()
        self.assertTrue(tv.shown("Keystones"))
        tv.focus_node(par)
        tv.key("Down")
        self.assertEqual(tv.cursor, "Passives")
        tv.key("Return")
        self.root.update()
        self.assertEqual(self.page.gs_active, "Passives")
        tv.key("Up")
        tv.key("Left")
        self.root.update()
        self.assertFalse(tv.shown("Keystones"))

    def test_a_pick_elsewhere_folds_the_branch_a_pick_opened(self):
        tv = self.page.gs_tree
        tv.toggle(GT.PARENT + "Items")                    # opened by hand: stays open
        self.page.gs_pick(ORACLE_HIDDEN)
        self.root.update()
        self.assertTrue(tv.shown(ORACLE_HIDDEN))
        self.page.gs_pick("Tablets")
        self.root.update()
        self.assertFalse(tv.shown(ORACLE_HIDDEN))
        self.assertFalse(tv.shown("Ascendancy Passives › Druid"))
        self.assertTrue(tv.shown("Armour"))

    def test_result_row_sections(self):
        self.page.gs_pick(RITUALIST)
        self.root.update()
        cv = self.page.gs_cards.canvas
        words = [cv.itemcget(i, "text") for i in cv.find_all() if cv.type(i) == "text"]
        self.assertIn("Devotion to the King", words)
        self.assertIn("Ascendancy Notable", words)
        self.assertIn("Huntress › Ritualist", words)
        self.assertNotIn("Huntress | Ritualist", words)
        self.assertNotIn("Kind", words)


if __name__ == "__main__":
    unittest.main()
