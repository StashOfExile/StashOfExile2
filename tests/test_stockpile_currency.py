"""Owner, 7 Dec 2026: the Stockpile's Buy under is a number in a currency you pick, div, ex or chaos; Item is a
typeable list of items the app can price; How many and Buy under take numbers only.

    DISPLAY=:88 python3.12 -m unittest tests.test_stockpile_currency"""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-stock-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import focus as F                       # noqa: E402
from soe2.config import SETTINGS                  # noqa: E402

RATE = {"exalted": 0.01, "chaos": 0.005}.get       # div per one: 100 ex or 200 chaos to a divine


class Fresh(unittest.TestCase):
    def setUp(self):
        self._old = SETTINGS.get("focus")
        SETTINGS["focus"] = {}
        self.p = mock.patch.object(F, "save", lambda: None)
        self.p.start()

    def tearDown(self):
        self.p.stop()
        if self._old is None:
            SETTINGS.pop("focus", None)
        else:
            SETTINGS["focus"] = self._old


class Units(Fresh):
    def test_row_keeps_its_unit(self):
        r = F.add_stock("Omen of Light", 3, 50, "ex")
        self.assertEqual((r["under"], r["unit"]), (50, "ex"))

    def test_unknown_unit_is_div(self):
        self.assertEqual(F.add_stock("X", 1, 2, "mirror")["unit"], "div")

    def test_old_rows_are_div(self):
        self.assertEqual(F.stock_unit({"name": "X", "under": 2}), "div")

    def test_under_in_div(self):
        self.assertEqual(F.under_div({"under": 2}, RATE), 2.0)
        self.assertAlmostEqual(F.under_div({"under": 50, "unit": "ex"}, RATE), 0.5)
        self.assertAlmostEqual(F.under_div({"under": 100, "unit": "chaos"}, RATE), 0.5)
        self.assertIsNone(F.under_div({"under": None, "unit": "ex"}, RATE))
        self.assertIsNone(F.under_div({"under": 50, "unit": "ex"}, lambda k: None), "no rate: no guess")

    def test_in_unit(self):
        self.assertAlmostEqual(F.in_unit(0.4, "ex", RATE), 40)
        self.assertEqual(F.in_unit(0.4, "div", RATE), 0.4)
        self.assertIsNone(F.in_unit(0.4, "ex", lambda k: None))
        self.assertIsNone(F.in_unit(None, "ex", RATE))


class Status(Fresh):
    def test_cheap_in_exalted(self):
        row = {"name": "A", "goal": 5, "under": 50, "unit": "ex"}
        self.assertEqual(F.stock_status(row, 0, 0.4, RATE), "cheap")       # 40 ex, under 50
        self.assertEqual(F.stock_status(row, 0, 0.6, RATE), "ok")          # 60 ex
        self.assertEqual(F.stock_status(row, 5, 0.4, RATE), "done")

    def test_no_rate_is_not_cheap(self):
        row = {"name": "A", "under": 50, "unit": "ex"}
        self.assertEqual(F.stock_status(row, 0, 0.0001, lambda k: None), "ok")

    def test_div_rows_need_no_rate(self):
        row = {"name": "A", "under": 2}
        self.assertEqual(F.stock_status(row, 0, 1.5, lambda k: None), "cheap")


class Reminder(Fresh):
    def test_reminder_speaks_the_rows_unit(self):
        F.add_stock("Omen of Light", 5, 50, "ex")
        F.cfg()["pokes"]["prices"] = True
        now = time.time()
        F.state()["seen"], F.state()["where"] = now, "town"
        with mock.patch.object(F, "_rate", RATE):
            p = F.due(now, in_town=True, session=True, prices=lambda n: 0.4, have=lambda n: 0)
            self.assertEqual(p["kind"], "price")
            _t, body, _w, _b = F.poke_text(p)
        self.assertIn("Omen of Light is 40 ex, under your 50 ex.", body)


class Form(unittest.TestCase):
    """The form's numbers: How many takes whole numbers, Buy under one decimal point."""
    def test_number_rules(self):
        from soe2 import plan_page as PP
        ok = PP._num_ok
        for t, whole, want in (("", True, True), ("12", True, True), ("1.5", True, False), ("erewr", True, False),
                               ("1.5", False, True), (".5", False, True), ("1.2.3", False, False),
                               ("eeee", False, False), ("-1", False, False)):
            self.assertEqual(ok(t, whole), want, (t, whole))


if __name__ == "__main__":
    unittest.main()


class FormWidgets(Fresh):
    """The form adds a priced item only, in the picked currency, and keeps its widgets."""
    def test_add_from_the_list(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        from soe2 import plan_page as PP

        class Page(PP.GamePlanPage):
            def gp_fill(self):
                self.filled = getattr(self, "filled", 0) + 1
        pg = Page()
        pg.root = root
        pg.gp_s_groups = {"Currency": ["Divine Orb", "Exalted Orb"], "Omens": ["Omen of Light"]}
        try:
            pg._gp_stock(tk.Frame(root))
            root.update_idletasks()
            add, box = pg.gp_s_add, pg.gp_s_pickbox
            self.assertEqual(str(add.cget("state")), "disabled", "no item picked: Add is gray")
            pg.gp_s_pick.set("omen of light")
            self.assertEqual(str(add.cget("state")), "normal")
            pg.gp_s_pick.set("poopybutt fakename")
            self.assertEqual(str(add.cget("state")), "disabled", "a name the app can't price can't be added")
            self.assertIsNone(pg.gp_add_stock())
            pg.gp_s_cat.set("Omens")
            self.assertEqual(pg.gp_stock_filter(), ["Omen of Light"])
            pg.gp_s_pick.set("Omen of Light")
            pg.gp_s_goal.set("3")
            pg.gp_s_under.set("50")
            pg.gp_s_unit.set("ex")
            row = pg.gp_add_stock()
            self.assertEqual((row["name"], row["goal"], row["under"], row["unit"]), ("Omen of Light", 3, 50.0, "ex"))
            self.assertIs(pg.gp_s_pickbox, box, "adding keeps the form's widgets")
            self.assertEqual(pg.gp_s_pick.get(), "")
        finally:
            root.destroy()
