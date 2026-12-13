"""r191 owner notes on Farming Strategies:

  * a saved strat shows everything New strat took: play style too, and tags wrap instead of dropping off
  * one layout at every width: the opened strat's boxes stack in the Drawer's order, full window too
  * Profit Per Hour: the author can type it; with no tracked runs it says Not verified
  * Loot to sell: a typeable dropdown of the Currency Exchange items, free text too, never a link
  * 7 Cost per run: a manual cost, used when no waystone, tablet or fragment has a price

    python3.12 -m unittest tests.test_strat_r191"""
import os
import sys
import tempfile
import tkinter as tk
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-r191-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from soe2 import moneymakers as MM                      # noqa: E402
from soe2.config import SETTINGS, save_json            # noqa: E402
from soe2.core import stratparts as SP                 # noqa: E402
import test_strats_find as TF                           # noqa: E402


class Data(unittest.TestCase):
    def test_exchange_names(self):
        cur = {"Divine Orb": {"trade": "divine", "category": "Currency"}, "Omen of X": {"trade": "omen-x",
               "category": "Omen"}, "A Quest Thing": {"trade": "q", "category": "QuestItem"},
               "No Trade Id": {"category": "Currency"}}
        self.assertEqual(SP.exchange_names(cur), ["Divine Orb", "Omen of X"])

    def test_money_field(self):
        self.assertEqual(SP.money_field({"amount": 3, "unit": "ex"}, lambda e: None), {"amount": 3, "unit": "ex"})
        self.assertEqual(SP.money_field({"amount": 2, "unit": "vaal"}, lambda e: 0.5), {"amount": 0.5, "unit": "div"})
        self.assertIsNone(SP.money_field({"amount": 2, "unit": "vaal"}, lambda e: None), "no rate: nothing kept")
        self.assertIsNone(SP.money_field({}, lambda e: 1))
        self.assertIsNone(SP.money_field({"amount": -1, "unit": "div"}, lambda e: 1))

    def test_not_verified_without_tracked_runs(self):
        s = TF.strat("x", "X", profit=(5.0, 5.0))
        s.pop("ledger", None)
        ph = MM.per_hour(s)
        self.assertFalse(ph["verified"])
        self.assertEqual(ph["count"], "Not verified")
        self.assertTrue(MM.per_hour(dict(s, ledger={"div_per_hour": 4.0}))["verified"], "the author tracked runs")
        self.assertTrue(MM.per_hour(s, {"per_hour": 3.0, "runs": 4})["verified"], "you tracked runs")
        self.assertEqual(MM.validate(dict(s, est_profit={"amount": 5, "unit": "div"})), [])

    def test_manual_cost_used_without_item_prices(self):
        s = {"items": [{"kind": "fragment", "base": "X"}], "est_cost": {"amount": 2, "unit": "div"}}
        self.assertEqual(MM.run_cost(s)["value"], 2)
        s["items"][0]["est"] = {"amount": 1, "unit": "div"}
        self.assertEqual(MM.run_cost(s)["value"], 1, "item prices win")

    def test_parts_list_is_the_one_place(self):
        from soe2.stratnew import StratNewPage
        for k in SP.part_keys():
            self.assertTrue(hasattr(StratNewPage, "_nw_part_" + k), k)
            self.assertTrue(hasattr(StratNewPage, "_nw_line_" + k), k)
        self.assertEqual(SP.part_keys()[-1], "cost")
        self.assertEqual(SP.PARTS[-1]["title"], "Cost per run")


class Page(unittest.TestCase):
    setUpClass = classmethod(TF.Page.setUpClass.__func__)
    tearDownClass = classmethod(TF.Page.tearDownClass.__func__)

    def setUp(self):
        SETTINGS["league"] = "Standard"
        save_json(MM.FILE, {"schema": MM.SCHEMA, "revision": 999, "strats": TF.STRATS, "oneliners": []})
        save_json(MM.MINE, [])
        save_json("strat_draft.json", {})
        for w in self.root.winfo_children():
            w.destroy()
        self.root.geometry("1400x900")
        self.app = TF.make_app(self.root)
        self.body = tk.Frame(self.root)
        self.body.pack(fill="both", expand=True)
        self.app.build_money_window(self.body)
        self.pump()

    def tearDown(self):
        SETTINGS["league"] = ""

    def pump(self, n=6):
        for _ in range(n):
            self.root.update()
        for cv in (self.app.mm_new_cv, self.app.mm_detail_cv):
            if cv._job:
                cv.redraw()
        self.root.update()

    def words(self, cv):
        return " | ".join(cv.itemcget(i, "text") for i in cv.find_all() if cv.type(i) == "text")

    def fill(self):
        a = self.app
        d = a.mm_new_open()
        nw = a.mm_nw
        nw["name"].var.set("Full strat")
        a.mm_new_pick("mech", "Abyss")
        a.mm_new_pick("play", "SSF friendly")
        a.mm_new_pick("budget", MM.BUDGET_CHIPS[1][1])
        a.mm_new_pick("effort", "Hard")
        nw["steps"][0].var.set("Run maps")
        self.pump()
        return d

    def test_saved_strat_shows_all_and_profit_not_verified(self):
        a = self.app
        d = self.fill()
        a.mm_nw["prices"][id(d["cost_run"])][0].var.set("1.5")
        a.mm_nw["prices"][id(d["profit_hr"])][0].var.set("12")
        out = a.mm_new_save()
        self.assertEqual(out["est_cost"], {"amount": 1.5, "unit": "div"})
        self.assertEqual(out["est_profit"], {"amount": 12.0, "unit": "div"})
        self.pump()
        dv = a.mm_detail_cv
        dv.redraw()
        w = self.words(dv)
        for want in ("SSF friendly", "PROFIT PER HOUR", "12 div", "Not verified", "1.5 div", "Hard"):
            self.assertIn(want, w)
        self.assertNotIn("| PER HOUR |", "| " + w + " |")

    def test_edit_keeps_an_older_range(self):
        a = self.app
        s = dict(TF.strat("rng", "Ranged", profit=(2.0, 6.0)), origin="mine")
        s.pop("origin")
        save_json(MM.MINE, [s])
        a.mm_new_open(dict(s))
        self.pump()
        out = a.mm_new_build()
        self.assertEqual(out["est_profit"], s["est_profit"], "untouched: kept as it was")

    def test_one_column_at_full_width(self):
        a = self.app
        self.fill()
        a.mm_new_save()
        self.pump()
        dv = a.mm_detail_cv
        dv.redraw()
        names = [f.__name__ for f in a.mm_detail_parts()]
        self.assertEqual(names[:3], ["_mm_device_card", "_mm_steps_card", "_mm_money_card"], "the Drawer's order")
        heads = [i for i in dv.find_all() if dv.type(i) == "text" and dv.itemcget(i, "text") in
                 ("HOW IT GOES", "ATLAS MASTER", "CONTENT", "How it goes", "Content")]
        xs = {round(dv.bbox(i)[0]) for i in heads}
        self.assertEqual(len(xs), 1, f"every box starts at the same left edge: {xs}")

    def test_loot_dropdown_and_no_links(self):
        a = self.app
        self.fill()
        box = a.mm_nw["loot"]
        self.assertEqual(box.winfo_class(), "TCombobox")
        self.assertIn("Divine Orb", list(box.cget("values")))
        box.var.set("My own thing")
        a.mm_new_loot_add()
        self.assertIn("My own thing", a.mm_nd["loot"], "free text too")
        box.var.set("https://example.com/x")
        a.mm_new_loot_add()
        self.assertNotIn("https://example.com/x", a.mm_nd["loot"], "never a link")

    def test_step_seven_drawn(self):
        a = self.app
        self.fill()
        a.mm_new_cv.redraw()
        w = self.words(a.mm_new_cv)
        self.assertIn("7 · Cost per run", w)
        self.assertIn("PROFIT PER HOUR", w)
        self.assertIn("Cost per run · optional", w)


if __name__ == "__main__":
    unittest.main()
