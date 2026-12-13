"""Reports and Manual feed sort by their headings: words A to Z, counts and prices high to low first."""
import os
import sys
import tempfile
import time
import tkinter as tk
import types
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME

from soe2 import datareports as DR, datareports_page, feed_page  # noqa: E402  the test home is set first


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Lists(unittest.TestCase):
    def setUp(self):
        from soe2 import listkit, style
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        style.apply_look()
        listkit._patch_treeview()

    def test_reports(self):
        class H(datareports_page.DataReportsPage):
            def dlg_parent(self):
                return self.root

            def run_bg(self, work, done):
                return done(work())

            def share_is_admin(self):
                return True
        h = H()
        h.root = self.root
        rows = [{"id": i, "page": "search", "ref": "r", "kind": "wrong", "item": item, "line": "", "note": "",
                 "version": "", "n": n, "status": "open"} for i, item, n in ((1, "Rod", 3), (2, "Axe", 12), (3, "Cap", 1))]
        with mock.patch.object(DR, "reports", lambda: (True, rows)):
            dlg = h.dr_reports()
        tv = dlg.dr_parts["tv"]
        self.assertEqual(tv.sorter.kinds["n"], "number")
        tv.tk.call(tv.heading("n", "command"))
        self.assertEqual(list(tv.get_children()), ["2", "1", "3"])
        self.assertEqual(tv.heading("n", "text"), "Reports ▼")
        tv.tk.call(tv.heading("item", "command"))
        self.assertEqual(list(tv.get_children()), ["2", "3", "1"])
        self.assertEqual((tv.heading("item", "text"), tv.heading("n", "text")), ("Item ▲", "Reports"))
        dlg.destroy()

    def test_manual_feed(self):
        now = time.time()
        fed = [{"sig": "a", "ts": now, "name": "Beast Grip", "div": 2.5, "lines": ["+10 to Strength"]},
               {"sig": "b", "ts": now - 60, "name": "Apex Crown", "div": None, "lines": ["+5 to Dexterity"]},
               {"sig": "c", "ts": now - 120, "name": "Corsair Coat", "div": 12.0, "lines": ["+1 to Level"]}]
        p = feed_page.FeedPage()
        p.root = self.root
        tab = tk.Frame(self.root)
        with mock.patch.object(feed_page, "MARKET", types.SimpleNamespace(fed=lambda: fed)):
            p.build_feed(tab)
        tv = p.fd_list
        self.assertTrue(p.fd_btn.instate(["disabled"]), "i0543: Feed it is grayed until an item is read")
        self.assertTrue(p.fd_forget_btn.instate(["disabled"]), "Forget selected is grayed until a row is picked")
        tv.selection_set("a")
        self.root.update()
        self.assertFalse(p.fd_forget_btn.instate(["disabled"]))
        tv.selection_set(())
        self.root.update()
        self.assertTrue(p.fd_forget_btn.instate(["disabled"]))
        self.assertEqual(tv.sorter.kinds, {"item": "word", "price": "number", "mods": "word"})
        tv.tk.call(tv.heading("price", "command"))
        self.assertEqual(list(tv.get_children()), ["c", "a", "b"], "high first, no price last")
        self.assertEqual(tv.heading("price", "text"), "Price ▼")
        tv.tk.call(tv.heading("price", "command"))
        self.assertEqual(list(tv.get_children()), ["a", "c", "b"])
        tv.tk.call(tv.heading("item", "command"))
        self.assertEqual(list(tv.get_children()), ["b", "a", "c"])
        self.assertEqual(tv.heading("item", "text"), "Item ▲")
        mods = p.fd_tv
        self.assertEqual(mods.sorter.kinds, {"mod": "word", "before": "number", "after": "number"},
                         "r188: the Mod Book cells sort by their median")
        for i, (mod, before) in enumerate((("b mod", "3 listings"), ("a mod", "the trade site doesn't know it"),
                                           ("c mod", "12 listings"))):
            mods.insert("", "end", iid=str(i), values=("☐", mod, before, ""))
        mods.tk.call(mods.heading("mod", "command"))
        self.assertEqual(list(mods.get_children()), ["1", "0", "2"])
        self.assertEqual(mods.heading("mod", "text"), "Mod ▲")


if __name__ == "__main__":
    unittest.main()
