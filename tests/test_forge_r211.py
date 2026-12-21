"""The Forge, r211: Clear empties mods, runes and the base; one x empties the rune boxes; Sockets is a 0 to 6
dropdown; item level stops at 86 and quality at 65; quality counts in a weapon's damage; a crafted mod and a rolled
mod with the same words can't both go on; a crafted row shows a range, not a bare #.

    DISPLAY=:88 python3.12 -m unittest tests.test_forge_r211"""
import os
import sys
import tempfile
import types
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-r211-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk  # noqa: E402
from tkinter import ttk  # noqa: E402


class Logic(unittest.TestCase):
    def test_quality_raises_a_martial_weapons_physical_damage(self):
        from soe2.makeitem_page import weapon_lines
        mods = ["(170–179)% increased Physical Damage"]
        at20 = dict(weapon_lines("Akoyan Spear", mods, 20))["Physical Damage"]
        at30 = dict(weapon_lines("Akoyan Spear", mods, 30))["Physical Damage"]
        lo20, lo30 = (int(v.split(" to ")[0].split("-")[0]) for v in (at20, at30))
        self.assertGreater(lo30, lo20)

    def _es_opts(self):
        from soe2 import makeitem as MI
        opts = MI.options("Silk Robe", 82)
        return opts + MI.crafted_options(opts)

    def test_crafted_row_shows_a_range(self):
        crafted = [o for o in self._es_opts() if o.get("crafted")]
        self.assertTrue(crafted)
        es = next(o for o in crafted if o["tpl"] == "#% increased Energy Shield Recharge Rate")
        self.assertNotIn("#", es["text"])
        self.assertEqual(es["text"], "(16–27)% increased Energy Shield Recharge Rate")

    def test_crafted_and_rolled_with_the_same_words_cant_both_go_on(self):
        from soe2 import makeitem as MI
        opts = self._es_opts()
        tpl = "#% increased Energy Shield Recharge Rate"
        rolled = next(o for o in opts if o["tpl"] == tpl and not o.get("crafted"))
        crafted = next(o for o in opts if o["tpl"] == tpl and o.get("crafted"))
        self.assertEqual(MI.can_add([rolled], crafted), "Already on the item")
        self.assertEqual(MI.can_add([crafted], rolled), "Already on the item")
        other = next(o for o in opts if o.get("crafted") and o["tpl"] != tpl and o["side"] == "Suffix")
        self.assertIsNone(MI.can_add([rolled], other))


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        from soe2 import style as S, themes as TH
        S.apply_look(TH.DEFAULT, cls.root)
        S.setup_style(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.root.update()
        cls.root.destroy()

    def setUp(self):
        from soe2.config import SETTINGS
        had = SETTINGS.get("make_item")
        saved = dict(had) if had is not None else None
        SETTINGS.pop("make_item", None)
        self.addCleanup(lambda: SETTINGS.pop("make_item", None) if saved is None else SETTINGS.update(make_item=saved))

    def view(self, base="Warpick", sockets=2):
        from soe2.makeitem_page import MakeItemView
        mv = MakeItemView(types.SimpleNamespace(records={}, add_item_text=lambda t: None, shell=None),
                          tk.Frame(self.root))
        mv.base.set(base)
        mv.sockets.set(str(sockets))
        mv.reload()
        return mv

    def test_sockets_is_a_dropdown_from_0_to_6(self):
        mv = self.view()
        self.assertIsInstance(mv.sock_box, ttk.Combobox)
        self.assertEqual(list(mv.sock_box.cget("values")), [str(n) for n in range(7)])
        self.assertEqual(str(mv.sock_box.cget("state")), "readonly")

    def test_a_typed_22_shows_6(self):
        mv = self.view(sockets=22)
        self.assertEqual(mv.sockets.get(), "6")
        self.assertEqual(len(mv.rune_vars), 6)

    def test_item_level_stops_at_86_and_quality_at_65(self):
        from soe2.config import SETTINGS
        mv = self.view()
        mv.ilvl.set("100")
        mv.quality.set("80")
        mv.reload()
        self.assertEqual((mv.ilvl.get(), mv.quality.get()), ("86", "65"))
        self.assertEqual((SETTINGS["make_item"]["ilvl"], SETTINGS["make_item"]["quality"]), (86, 65))
        mv.quality.set("30")
        mv.reload()
        self.assertEqual(SETTINGS["make_item"]["quality"], 30)

    def test_clear_empties_mods_runes_and_base(self):
        from soe2.config import SETTINGS
        mv = self.view()
        mv.mods = [o for o in mv.opts if o["side"] == "Prefix"][:1]
        mv.rune_vars[0].set("Iron Rune")
        mv._pick_runes()
        mv.clear()
        self.assertEqual(mv.mods, [])
        self.assertEqual(mv.runes(), [])
        self.assertEqual(mv.base.get(), "")
        self.assertEqual(SETTINGS["make_item"].get("runes"), [])
        self.assertEqual(mv.tree.get_children(), ())

    def test_one_x_empties_every_rune_box_and_keeps_them(self):
        mv = self.view(sockets=3)
        boxes = list(mv.rune_box.winfo_children())
        for v in mv.rune_vars:
            v.set("Iron Rune")
        mv._pick_runes()
        mv.clear_runes()
        self.assertEqual([v.get() for v in mv.rune_vars], ["", "", ""])
        self.assertEqual(list(mv.rune_box.winfo_children()), boxes)

    def test_list_marks_a_crafted_twin_already(self):
        mv = self.view(base="Silk Robe", sockets=0)
        tpl = "#% increased Energy Shield Recharge Rate"
        mv.mods = [next(o for o in mv.opts if o["tpl"] == tpl and not o.get("crafted"))]
        mv.fill()
        crafted = next(o for o in mv.opts if o["tpl"] == tpl and o.get("crafted"))
        self.assertIn("Already", mv.tree.set(crafted["key"], "chance"))


if __name__ == "__main__":
    unittest.main()
