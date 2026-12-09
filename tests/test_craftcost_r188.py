"""r188 owner, item 19: Craft Cost Tracker keeps a copied base's mods. Saved crafts from before still load.

    python3.12 -m unittest tests.test_craftcost_r188"""
import json
import os
import sys
import tempfile
import types
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import craftcost as CC  # noqa: E402
from soe2.config import P  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fixture(name):
    """One item from the price checker's golden corpus, as the game copies it."""
    with open(os.path.join(ROOT, "tests", "fixtures", "pricecheck_items.txt"), encoding="utf-8") as f:
        for b in f.read().split("=== "):
            head, _, body = b.partition("\n")
            if head.strip() == name:
                return body
    raise KeyError(name)


OLD = {"crafts": [{"id": 1, "ts": 1.0, "base": "Sapphire Ring", "ilvl": 82, "base_cost": 2.0,
                   "steps": [{"used": [{"name": "Exalted Orb", "qty": 1}], "result": "+3 int"}], "before": None}],
       "open": 1}


class Migration(unittest.TestCase):
    def test_old_file_loads_and_gains_mods(self):
        with open(P(CC.FILE), "w", encoding="utf-8") as f:
            json.dump(OLD, f)
        d = CC.load()
        c = d["crafts"][0]
        self.assertEqual(c["mods"], [])
        self.assertEqual(c["steps"][0]["result"], "+3 int")
        self.assertEqual(d["v"], CC.VERSION)

    def test_migration_is_named_and_idempotent(self):
        d = json.loads(json.dumps(OLD))
        CC.migrate_item_mods(d)
        d["crafts"][0]["mods"].append({"text": "+95 to maximum Life", "side": "Prefix"})
        CC.migrate_item_mods(d)
        self.assertEqual(len(d["crafts"][0]["mods"]), 1)

    def test_save_keeps_mods_and_version(self):
        d = CC.load()
        c = CC.new_craft(d, base="Sapphire Ring", ilvl=82)
        c["mods"] = [{"text": "+95 to maximum Life", "side": "Prefix"}]
        CC.save(d)
        again = CC.load()
        self.assertEqual(CC.current(again)["mods"], c["mods"])
        with open(P(CC.FILE), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["v"], CC.VERSION)

    def test_fill_from_copy(self):
        c = {"base": "", "ilvl": None, "mods": []}
        CC.fill_from_copy(c, "Sapphire Ring", 82, [{"copied": "+95 to maximum Life", "side": "Prefix"}],
                          ["Grants a Wish"])
        self.assertEqual((c["base"], c["ilvl"]), ("Sapphire Ring", 82))
        self.assertEqual(c["mods"], [{"text": "+95 to maximum Life", "side": "Prefix"}])


class Page(unittest.TestCase):
    """The page keeps its widgets through a change: new values update in place."""

    def setUp(self):
        try:
            import tkinter as tk
            self.root = tk.Tk()
        except Exception:
            raise unittest.SkipTest("no display")
        self.addCleanup(self.root.destroy)
        from soe2 import style as S, themes as TH
        S.apply_look(TH.DEFAULT, self.root)
        S.setup_style(self.root)

    def view(self):
        import tkinter as tk
        from soe2.craftcost_page import CraftCostView
        app = types.SimpleNamespace(records={}, add_item_text=lambda t: None, shell=None)
        return CraftCostView(app, tk.Frame(self.root))

    def test_result_box_offers_the_base_mods(self):
        cv = self.view()
        cv.base.set("Sapphire Ring")
        cv.ilvl.set("82")
        cv._save_start()
        self.assertIn("+# to maximum Life", list(cv.res_box.cget("values")))

    def test_copy_in_fills_base_and_item_view_in_place(self):
        cv = self.view()
        before = (cv.res_box, cv.itemview.frame, cv.scan)
        where = cv.take_copy(fixture("rare_ring"))
        self.assertEqual(where, "Craft Cost Tracker")
        self.assertEqual(cv.base.get(), "Sapphire Ring")
        self.assertEqual(len(cv.craft["mods"]), 5)
        self.assertEqual(cv.itemview.shown("Prefix"), ["+95 to maximum Life", "+60 to maximum Mana"])
        cv.cur.set("Exalted Orb")
        cv.res.set("+# to Accuracy Rating")
        cv.add_step()
        self.assertIn("+# to Accuracy Rating", cv.itemview.shown("Prefix"))
        self.assertEqual(before, (cv.res_box, cv.itemview.frame, cv.scan), "same widgets after a change")

    def test_not_an_item_says_so(self):
        cv = self.view()
        self.assertIsNone(cv.take_copy("hello"))
        self.assertIn("Not an item", cv.paste.status_text())


if __name__ == "__main__":
    unittest.main()
