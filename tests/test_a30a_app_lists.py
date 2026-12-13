"""App lists: Mod rules sort by Rating best first and by words; the learned list keeps the order you picked when it is
drawn again; every picker is the one dropdown."""
import os
import tempfile
import tkinter as tk
import types
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME

from soe2 import app as A  # noqa: E402  the test home is set first


class Lists(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        from soe2 import listkit, style
        style.apply_look()
        listkit._patch_treeview()
        a = self.a = A.App.__new__(A.App)
        a.root, a.rt = self.root, {}
        a.list_register = lambda *x, **k: None

    def test_mod_rules(self):
        tab = tk.Frame(self.root)
        self.a.build_rules_page(tab, "tablet")
        tv = self.a.rt["tablet"].tv
        self.assertEqual(tv.sorter.kinds, {"tier": "rank", "type": "word", "mod": "word", "on": "word",
                                           "learned": "word"})
        for i, (tier, mod) in enumerate((("C, set by the app", "b"), ("S", "c"), ("F", "a"), ("A", "d"))):
            tv.insert("", "end", iid=str(i), values=(tier, "Prefix", mod, "All tablets", "-"))
        tv.tk.call(tv.heading("tier", "command"))
        self.assertEqual(list(tv.get_children()), ["1", "3", "0", "2"], "S first, F last")
        self.assertEqual(tv.heading("tier", "text"), "Rating ▲")
        tv.tk.call(tv.heading("mod", "command"))
        self.assertEqual(list(tv.get_children()), ["2", "0", "1", "3"])

    def test_learned_list_keeps_your_order(self):
        a = self.a
        frame = tk.Frame(self.root)
        a.mem_view, a.mem_filter = tk.StringVar(value="Single mods"), tk.StringVar()
        a.page_open = lambda _t: True
        a.rules_cat = lambda: "tablet"
        a.rt["tablet"] = types.SimpleNamespace(mem_frame=frame, mem_info=tk.Label(self.root),
                                               mem_empty=tk.Label(self.root))
        a.mb_base_ok = lambda _b, _c: True
        rows = [("Tablet", "x", 3, 1, 2, 3, 0), ("Tablet", "y", 40, 1, 2, 3, 0), ("Tablet", "z", 12, 1, 2, 3, 0)]
        with mock.patch.object(A.MARKET, "mod_summary", lambda: rows), \
                mock.patch.object(A.MARKET, "accuracy_text", lambda: ""):
            a.refresh_memory(True)
            tv = a.mem_tv
            self.assertNotIn("med", tv.sorter.kinds, "prices in mixed units don't sort")
            tv.tk.call(tv.heading("n", "command"))
            self.assertEqual([tv.set(i, "n") for i in tv.get_children()], ["40", "12", "3"])
            a.refresh_memory(True)
            self.root.update()
            tv = a.mem_tv
            self.assertEqual([tv.set(i, "n") for i in tv.get_children()], ["40", "12", "3"], "drawn again, same order")
            self.assertEqual(tv.heading("n", "text"), "Listings seen ▼")

    def test_no_dropdown_made_by_hand(self):
        import inspect
        src = inspect.getsource(A)
        self.assertNotIn("ttk.Combobox(", src)
        self.assertEqual(src.count("dropdown(cv, var, names, width=20, "), 2, "the trade filter boxes keep Tk's width")


if __name__ == "__main__":
    unittest.main()
