"""The Forge's sockets: one box per socket, a picked rune counts in the item's numbers, and a pick keeps the boxes.

    DISPLAY=:88 python3.12 -m unittest tests.test_forge_runes"""
import os
import sys
import tempfile
import types
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-runes-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk  # noqa: E402


class Runes(unittest.TestCase):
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
        self.addCleanup(lambda: SETTINGS.pop("make_item", None) if saved is None else SETTINGS.update(make_item=saved))

    def view(self, base, sockets):
        from soe2.makeitem_page import MakeItemView
        from soe2 import makeitem as MI
        self.assertIn(base, MI.bases())
        mv = MakeItemView(types.SimpleNamespace(records={}, add_item_text=lambda t: None, shell=None),
                          tk.Frame(self.root))
        mv.base.set(base)
        mv.sockets.set(str(sockets))
        mv.reload()
        return mv

    def test_one_box_per_socket(self):
        mv = self.view("Warpick", 2)
        self.assertEqual(len(mv.rune_vars), 2)
        mv.sockets.set("0")
        mv.reload()
        self.assertEqual(mv.rune_vars, [])

    def test_a_rune_counts_and_the_boxes_stay(self):
        from soe2.makeitem_page import weapon_lines, socket_lines
        mv = self.view("Warpick", 2)
        boxes = list(mv.rune_box.winfo_children())
        plain = weapon_lines("Warpick", [], 0)
        mv.rune_vars[0].set("Iron Rune")
        mv._pick_runes()
        self.assertEqual(mv.runes(), ["Iron Rune"])
        self.assertEqual(socket_lines("Warpick", mv.runes()), ["16% increased Physical Damage"])
        self.assertNotEqual(weapon_lines("Warpick", socket_lines("Warpick", mv.runes()), 0), plain)
        self.assertEqual(list(mv.rune_box.winfo_children()), boxes)

    def test_a_typed_name_that_isnt_a_rune_is_empty(self):
        mv = self.view("Warpick", 1)
        mv.rune_vars[0].set("Iron Run")
        self.assertEqual(mv.runes(), [])


if __name__ == "__main__":
    unittest.main()
