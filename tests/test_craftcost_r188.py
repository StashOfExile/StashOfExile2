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

    def test_fill_from_copy_starts_the_craft_over(self):
        c = {"name": "old", "base": "Gold Ring", "ilvl": 40, "base_cost": 3.0, "mods": []}
        CC.fill_from_copy(c, "Sapphire Ring", 82, [{"copied": "+95 to maximum Life", "side": "Prefix"}], "Doom Grasp")
        self.assertEqual((c["name"], c["base"], c["ilvl"], c["base_cost"]), ("Doom Grasp", "Sapphire Ring", 82, None))
        self.assertEqual(c["mods"], [{"text": "+95 to maximum Life", "side": "Prefix"}])
        CC.fill_from_copy(c, "Sapphire Ring", None, [])
        self.assertEqual((c["name"], c["ilvl"]), ("", None))

    def test_bad_shapes_fail_soft(self):
        d = {"crafts": {"a": {"id": 1, "steps": None}, "b": "junk"}}
        CC.migrate_item_mods(d)
        self.assertEqual([c["id"] for c in d["crafts"]], [1])
        self.assertEqual((d["crafts"][0]["steps"], d["crafts"][0]["mods"]), ([], []))
        d = {"crafts": [1, None, {"id": 2}]}
        CC.migrate_item_mods(d)
        self.assertEqual([c["id"] for c in d["crafts"]], [2])
        self.assertEqual(CC.migrate_item_mods({"crafts": "x"})["crafts"], [])
        with open(P(CC.FILE), "w", encoding="utf-8") as f:
            json.dump([1, 2], f)
        self.assertEqual(CC.load()["crafts"], [])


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
        self.assertIn("+(10–139) to maximum Life", list(cv.res_box.cget("values")))

    def test_copy_in_fills_base_and_item_view_in_place(self):
        cv = self.view()
        before = (cv.res_box, cv.itemview.frame, cv.itemview.head, cv.scan)
        where = cv.take_copy(fixture("rare_ring"))
        self.assertEqual(where, "Craft Cost Tracker")
        self.assertEqual(cv.base.get(), "Sapphire Ring")
        self.assertEqual(len(cv.craft["mods"]), 5)
        self.assertEqual(cv.itemview.shown("Prefix"), ["+95 to maximum Life", "+60 to maximum Mana"])
        cv.cur.set("Exalted Orb")
        cv.res.set("+# to Accuracy Rating")
        cv.add_step()
        self.assertTrue(any("Accuracy Rating" in t and "#" not in t for t in cv.itemview.shown("Prefix")))
        self.assertEqual(before, (cv.res_box, cv.itemview.frame, cv.itemview.head, cv.scan), "same widgets")

    def test_what_it_gave_has_a_full_width_row(self):
        """r189 step 13: What it gave sits on its own row under Currency used and How many, as wide as the row."""
        cv = self.view()
        info = cv.res_box.grid_info()
        add = cv.res_box.master
        cur_row = max(int(w.grid_info()["row"]) for w in add.grid_slaves(column=0) if w is not cv.res_box
                      and w.winfo_class() == "TCombobox")
        self.assertGreater(int(info["row"]), cur_row)
        self.assertEqual(int(info["columnspan"]), add.grid_size()[0])
        self.assertIn("e", str(info["sticky"]))
        self.assertIn("w", str(info["sticky"]))
        self.root.geometry("900x700")
        cv.page.master.pack(fill="both", expand=True)
        self.root.update()
        self.assertGreaterEqual(cv.res_box.winfo_width(), add.winfo_width() - 2)

    def test_nothing_runs_past_the_page_in_the_drawer(self):
        """bl-s: in the Drawer, Item level, Base cost, Remove step and the Scan stash columns ran past the edge."""
        cv = self.view()
        cv.new()
        self.root.geometry("760x900")
        cv.page.master.pack(fill="both", expand=True)
        for _ in range(4):
            self.root.update()
        right = cv.page.winfo_rootx() + cv.page.winfo_width()
        out = []

        def walk(w):
            for k in w.winfo_children():
                if k.winfo_ismapped() and k.winfo_rootx() + k.winfo_width() > right + 1:
                    out.append((k.winfo_class(), str(k)))
                walk(k)
        walk(cv.page)
        self.assertEqual(out, [])
        cols = ["#0"] + list(cv.scan["columns"])
        self.assertLessEqual(sum(int(cv.scan.column(c, "width")) for c in cols), cv.scan.winfo_width())
        steps = [c for c in cv.tree["displaycolumns"] if c != "#all"]
        self.assertLessEqual(sum(int(cv.tree.column(c, "width")) for c in steps), cv.tree.winfo_width())

    def test_not_an_item_says_so_and_stays(self):
        cv = self.view()
        self.assertIsNone(cv.take_copy("hello"), "the copy key's read goes on to Price Checks")
        press(cv.paste, "hello")
        self.assertIn("Not an item", cv.paste.status_text())

    def test_ctrl_v_on_the_box_copies_the_base_in(self):
        """r189 step 14: click the box, press Ctrl+V: the craft takes the item's base, item level and mods."""
        cv = self.view()
        press(cv.paste, fixture("rare_belt_desecrated"))
        self.assertEqual((cv.base.get(), cv.ilvl.get()), ("Heavy Belt", "82"))
        self.assertEqual(len(cv.craft["mods"]), 3)
        self.assertIn("✓ Heavy Belt", cv.paste.status_text())

    def test_copy_into_a_craft_with_steps_starts_a_new_one(self):
        cv = self.view()
        cv.cur.set("Exalted Orb")
        cv.add_step()
        old, n = cv.craft["id"], len(cv.craft["steps"])
        cv.take_copy(fixture("rare_ring"))
        self.assertNotEqual(cv.craft["id"], old)
        self.assertEqual(len(next(c for c in cv.d["crafts"] if c["id"] == old)["steps"]), n, "its steps stay")

    def test_copy_into_an_empty_craft_resets_it(self):
        cv = self.view()
        cv.name.set("my craft")
        cv.base_cost.set("5")
        cv._save_start()
        cv.take_copy(fixture("rare_ring"))
        self.assertEqual((cv.name.get(), cv.base_cost.get(), cv.ilvl.get()), ("Doom Grasp", "", "82"))

    def test_no_crafts_shows_the_empty_state_until_new_craft(self):
        """d63 owner: with no craft saved, the page says No crafts yet. with a New craft button; the panels stay."""
        from unittest import mock
        with mock.patch.object(CC, "load", lambda: {"crafts": []}), mock.patch.object(CC, "save", lambda d: None):
            cv = self.view()
            before = (cv.tree, cv.scan, cv.itemview.frame)
            self.assertEqual(cv.d["crafts"], [], "opening the page saves no craft")
            self.assertEqual(cv.empty.winfo_manager(), "place")
            self.assertEqual(cv.empty.title_lbl.cget("text"), "No crafts yet.")
            self.assertEqual(cv.empty.btn.cget("text"), "New craft")
            self.assertTrue(cv.del_craft_btn.instate(["disabled"]), "nothing to delete: grayed")
            cv.empty.btn.invoke()
            self.assertFalse(cv.del_craft_btn.instate(["disabled"]))
            self.assertEqual(len(cv.d["crafts"]), 1)
            self.assertEqual(cv.empty.winfo_manager(), "")
            CC.delete(cv.d, cv.d["crafts"][0]["id"])
            cv.show()
            self.assertEqual(cv.empty.winfo_manager(), "place", "deleting the last craft brings it back")
            self.assertEqual(before, (cv.tree, cv.scan, cv.itemview.frame), "same widgets")

    def test_annul_step_takes_the_mod_off_the_item_view(self):
        cv = self.view()
        cv.take_copy(fixture("rare_ring"))
        cv.cur.set("Orb of Annulment")
        cv.res.set("+95 to maximum Life")
        cv.add_step()
        self.assertEqual(cv.itemview.shown("Prefix"), ["+60 to maximum Mana"])
        self.assertFalse(any("#" in t for s in ("Prefix", "Suffix") for t in cv.itemview.shown(s)))



def press(pastebox, text):
    """Ctrl+V on the paste box: one key press, one clipboard read through clipread."""
    from soe2 import clipread
    reads = []
    clipread.READER[0] = lambda: (reads.append(1), text)[1]
    try:
        out = pastebox.paste(types.SimpleNamespace(type="2", keysym="v"))
    finally:
        clipread.READER[0] = None
    assert reads == [1], reads
    return out


if __name__ == "__main__":
    unittest.main()
