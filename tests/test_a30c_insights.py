"""A30: Market Insights' tables sort on a heading click; its slot box is the one dropdown.

    DISPLAY=:93 python3.12 -m unittest tests.test_a30c_insights"""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import tkinter as tk  # noqa: E402
from soe2 import listkit  # noqa: E402
from soe2 import insights_page as IP  # noqa: E402

MINE = [{"name": "Doom Coil", "base": "Ring", "est": 9.0, "sig": "a"},
        {"name": "Apex Band", "base": "Amulet", "est": 3.0, "sig": "b"},
        {"name": "Mire Grip", "base": "Gloves", "est": 1.0, "sig": "c"}]
SEEN = [{"base": "Ring", "name": "Zeal Loop", "price": "5 div", "div": 5, "lines": ["+10 to Life"], "seen": time.time()},
        {"base": "Ring", "name": "Bold Loop", "price": "4 div", "div": 4, "lines": ["+90 to Mana"], "seen": time.time()}]


class Host(IP.InsightsPage):
    records = {}

    def list_register(self, *a, **k):
        pass

    def undo_button(self, *a, **k):
        pass

    def ins_kind_fn(self, kind):
        return lambda base, cls="": kind


def col(tv, c):
    return [tv.set(i, c) for i in tv.get_children("")]


class Sorts(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(self.root.destroy)
        listkit._patch_treeview()
        self.h = Host()
        self.h.root = self.root
        f = tk.Frame(self.root)
        f.pack()
        with mock.patch.object(IP.VALUE_LOG, "top", return_value=list(MINE)), \
                mock.patch.object(IP.MARKET, "top_listings", return_value=list(SEEN)):
            self.h.build_insights_window(f)
            self.root.update()

    def test_your_most_valuable(self):
        tv = self.h.ins_tables["mine"][0]
        self.assertEqual(col(tv, "name"), ["Doom Coil", "Apex Band", "Mire Grip"], "worth first, as filled")
        tv.tk.call(tv.heading("name", "command"))
        self.root.update()
        self.assertEqual(col(tv, "name"), ["Apex Band", "Doom Coil", "Mire Grip"])
        self.assertEqual(tv.heading("name", "text"), "Item ▲")
        tv.tk.call(tv.heading("base", "command"))
        tv.tk.call(tv.heading("base", "command"))
        self.assertEqual(col(tv, "base"), ["Ring", "Gloves", "Amulet"])
        self.assertEqual(tv.heading("base", "text"), "Type ▼")
        self.assertEqual(tv.sorter.kinds.get("est"), "price", "r188: Worth sorts by its worth in divines")

    def test_listings_seen(self):
        tv = self.h.ins_tables["seen"][0]
        tv.tk.call(tv.heading("name", "command"))
        self.root.update()
        self.assertEqual(col(tv, "name"), ["Bold Loop", "Zeal Loop"])
        self.assertEqual(tv.heading("name", "text"), "Item ▲")
        tv.tk.call(tv.heading("mods", "command"))
        self.assertEqual(col(tv, "name"), ["Zeal Loop", "Bold Loop"])

    def test_slot_box_is_the_one_dropdown(self):
        cb = self.h.ins_sub_box
        self.assertTrue(getattr(cb, "_typeahead", False))
        self.assertEqual(int(cb.cget("width")), 18)
        with mock.patch.object(self.h, "refresh_insights") as r:
            cb.event_generate("<<ComboboxSelected>>")
            r.assert_called_once()

    def test_slot_box_shows_for_gear_only_and_the_row_wraps(self):
        """i0502: the top row wraps in the Drawer; the slot box still comes and goes with Gear and Tablets."""
        cb = self.h.ins_sub_box
        with mock.patch.object(self.h, "refresh_insights"):
            self.root.update()
            self.assertFalse(cb.winfo_ismapped())
            self.h.ins_kind.pick("Gear")
            self.root.update()
            self.assertTrue(cb.winfo_ismapped())
            self.h.ins_kind.pick("All")
            self.root.update()
            self.assertFalse(cb.winfo_ismapped())
        self.assertTrue(hasattr(cb.master, "_flow_layout"), "the row wraps")


if __name__ == "__main__":
    unittest.main()
