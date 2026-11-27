"""3.3.0 owner: Make an Item (chance per mod, Krakenbul's weights) and the Craft Cost Tracker (BETA).

    DISPLAY=:99 python3.12 -m unittest tests.test_makeitem"""
import os
import sys
import tempfile
import types
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import craftcost as CC, makeitem as MI  # noqa: E402


class Chance(unittest.TestCase):
    def test_ring_has_weights(self):
        self.assertEqual(MI.weight_base("Sapphire Ring"), "RING")
        opts = MI.options("Sapphire Ring", 82)
        total = MI.total_weight(opts)
        life = next(o for o in opts if o["tpl"] == "+# to maximum Life" and o["tier"] == 1)
        self.assertEqual((life["side"], life["ilvl"], life["weight"]), ("Prefix", 54, 1000))
        self.assertAlmostEqual(MI.chance(life, total), 1000 / total)
        self.assertEqual(life["text"], "+(100–119) to maximum Life")

    def test_item_level_limits_tiers(self):
        self.assertFalse([o for o in MI.options("Sapphire Ring", 40) if o["ilvl"] > 40])

    def test_side_full_and_same_group(self):
        opts = [o for o in MI.options("Sapphire Ring", 82) if not o["desecrated"]]
        pre = []
        for o in opts:
            if o["side"] == "Prefix" and not MI.can_add(pre, o):
                pre.append(o)
            if len(pre) == 3:
                break
        more = next(o for o in opts if o["side"] == "Prefix" and o["group"] not in {m["group"] for m in pre})
        self.assertEqual(MI.can_add(pre, more), "Prefixes full")
        twin = next(o for o in opts if o["group"] == pre[0]["group"] and o["key"] != pre[0]["key"])
        self.assertEqual(MI.can_add(pre[:1], twin), "Already on the item")

    def test_item_text_reads_as_gear(self):
        from soe2 import gear
        opts = MI.options("Sapphire Ring", 82)
        life = next(o for o in opts if o["tpl"] == "+# to maximum Life" and o["tier"] == 1)
        it = gear.parse_gear(MI.item_text("Sapphire Ring", 82, [life]))
        self.assertEqual((it["base"], it["ilvl"]), ("Sapphire Ring", 82))
        self.assertTrue(any("maximum Life" in m["text"] for m in it["mods"]))

    def test_no_weight_shows_a_dash(self):
        self.assertEqual(MI.pct(None), "no weight data")


class R73(unittest.TestCase):
    """Checklist r73: hybrids priced, item level steps mods down, tiers to swap."""

    def test_hybrid_is_two_lines_with_capitals(self):
        opts = MI.options("Slicing Quarterstaff", 82)
        hy = next(o for o in opts if " / " in o["tpl"] and "cold damage" in o["tpl"].lower())
        self.assertIn("Cold Damage", hy["text"])
        lines = MI.item_text("Slicing Quarterstaff", 82, [hy]).splitlines()
        self.assertTrue(any("Cold Damage" in ln and "/" not in ln for ln in lines))
        self.assertTrue(any("Freeze Buildup" in ln for ln in lines))

    def test_item_level_steps_down(self):
        hi = MI.options("Sapphire Ring", 82)
        life = next(o for o in hi if o["tpl"] == "+# to maximum Life" and o["tier"] == 1)
        down = MI.best_allowed(life, MI.options("Sapphire Ring", 40))
        self.assertTrue(down and down["ilvl"] <= 40 and down["group"] == life["group"])

    def test_tiers_of(self):
        hi = MI.options("Sapphire Ring", 82)
        life = next(o for o in hi if o["tpl"] == "+# to maximum Life" and o["tier"] == 1)
        ts = MI.tiers_of(life, hi)
        self.assertEqual([t["tier"] for t in ts], sorted(t["tier"] for t in ts))
        self.assertGreater(len(ts), 3)


class CraftCost(unittest.TestCase):
    def test_total_and_missing(self):
        prices = {"Exalted Orb": 0.01, "Regal Orb": 0.002}.get
        c = {"base_cost": 1.0, "steps": [{"used": [{"name": "Exalted Orb", "qty": 3}]},
                                         {"used": [{"name": "Unknown Orb", "qty": 1}]}]}
        tot, missing = CC.total(c, prices)
        self.assertAlmostEqual(tot, 1.03)
        self.assertEqual(missing, 1)

    def test_used_between(self):
        self.assertEqual(CC.used_between({"Exalted Orb": 10, "Regal Orb": 2}, {"Exalted Orb": 7, "Regal Orb": 2}),
                         [{"name": "Exalted Orb", "qty": 3}])


class Pages(unittest.TestCase):
    def test_both_pages_build(self):
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception:
            raise unittest.SkipTest("no display")
        self.addCleanup(root.destroy)
        from soe2 import style as S, themes as TH
        S.apply_look(TH.DEFAULT, root)
        S.setup_style(root)
        from soe2.makeitem_page import MakeItemView
        from soe2.craftcost_page import CraftCostView
        app = types.SimpleNamespace(records={}, add_item_text=lambda t: None, shell=None)
        mv = MakeItemView(app, tk.Frame(root))
        self.assertTrue(mv.tree.get_children())
        self.assertEqual(str(mv.check_btn.cget("state")), "disabled", "greyed out until there is a mod")
        first = mv.tree.get_children(mv.tree.get_children()[0])[0]
        mv.tree.selection_set(first)
        mv.add()
        self.assertEqual(len(mv.mods), 1)
        self.assertEqual(str(mv.check_btn.cget("state")), "normal")
        cv = CraftCostView(app, tk.Frame(root))
        cv.cur.set("Exalted Orb")
        cv.qty.set("2")
        cv.add_step()
        self.assertEqual(len(cv.craft["steps"]), 1)


if __name__ == "__main__":
    unittest.main()
