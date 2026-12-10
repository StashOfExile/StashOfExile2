"""Settings: Unmatched mods and Recent messages sort by their headings; the clock and game title pickers are the one
dropdown."""
import os
import tempfile
import time
import tkinter as tk
import types
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME

from soe2 import settings_page as SP  # noqa: E402  the test home is set first


class Lists(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        from soe2 import listkit
        listkit._patch_treeview()
        self.p = SP.SettingsPage.__new__(SP.SettingsPage)
        self.p.root = self.root
        self.p.dlg_parent = lambda: self.root

    def test_unmatched_mods_sort(self):
        self.p.unmatched_rows = lambda _cache: [("+# to Spirit", "Not listed"), ("Adds # Fire Damage", "Not listed"),
                                                ("+#% to Cold Resistance", "Not listed")]
        self.p.unmatched_open()
        tv = self.p.unm_tv
        self.assertEqual(tv.sorter.kinds, {"mod": "word", "near": "word", "shared": "word"})
        tv.tk.call(tv.heading("mod", "command"))
        self.assertEqual([tv.set(i, "mod") for i in tv.get_children()],
                         ["+# to Spirit", "+#% to Cold Resistance", "Adds # Fire Damage"])
        self.assertEqual(tv.heading("mod", "text"), "Mod ▲")
        tv.tk.call(tv.heading("mod", "command"))
        self.assertEqual(tv.set(tv.get_children()[0], "mod"), "Adds # Fire Damage")
        self.assertEqual(tv.heading("mod", "text"), "Mod ▼")

    def test_recent_messages_sort_and_keep_order_on_refill(self):
        base = time.mktime((2026, 12, 9, 10, 0, 0, 0, 0, -1))
        hist = [{"ts": base, "title": "Bravo", "kind": "info"}, {"ts": base + 3600, "title": "Alpha", "kind": "info"},
                   {"ts": base + 60, "title": "Charlie", "kind": "info"}]
        self.p.toasts = types.SimpleNamespace(history=hist, on_history=None)
        self.p.build_toast_log(self.root)
        tv = self.p.toast_tv
        self.assertEqual(tv.sorter.kinds, {"msg": "word"}, "When is a time of day over several days")
        self.assertEqual([tv.set(i, "msg") for i in tv.get_children()], ["Charlie", "Alpha", "Bravo"], "the last one shown first")
        tv.tk.call(tv.heading("msg", "command"))
        self.assertEqual([tv.set(i, "msg") for i in tv.get_children()], ["Alpha", "Bravo", "Charlie"])
        self.assertEqual((tv.heading("msg", "text"), tv.heading("when", "text")), ("Message ▲", "When"))
        hist.append({"ts": base + 7200, "title": "Aardvark", "kind": "info"})
        self.p.toasts.on_history()
        self.root.update()
        self.assertEqual(tv.set(tv.get_children()[0], "msg"), "Aardvark", "a refill keeps the order")


if __name__ == "__main__":
    unittest.main()
