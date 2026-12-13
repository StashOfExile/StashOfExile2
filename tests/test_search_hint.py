"""d63 owner: gray words inside each empty search box, one shared part (soe2/ui/hint.py), and the words per page.

    python3.12 -m unittest tests.test_search_hint"""
import inspect
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Hint(unittest.TestCase):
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

    def test_shows_when_empty_hides_when_typed_and_keeps_its_label(self):
        import tkinter as tk
        from tkinter import ttk
        from soe2.ui.hint import hint
        var = tk.StringVar()
        other = ttk.Entry(self.root)
        other.pack()
        e = ttk.Entry(self.root, textvariable=var, width=22)
        e.pack()
        lab = hint(e, var, "Search maps")
        self.root.update()
        self.assertEqual((lab.cget("text"), lab.winfo_manager()), ("Search maps", "place"))
        var.set("x")
        self.assertEqual(lab.winfo_manager(), "")
        var.set("")
        self.assertEqual(lab.winfo_manager(), "place")
        e.focus_force()
        e.event_generate("<FocusIn>")
        self.root.update()
        self.assertEqual(lab.winfo_manager(), "", "the box has the keyboard: the words make room")
        self.assertIs(lab, e.winfo_children()[0], "one label, kept and reused")


class Words(unittest.TestCase):
    def test_each_page_has_its_owner_words(self):
        from soe2 import calendar_page, mapprofit_page, moneymakers_page, playtime_page, share_page
        from soe2.pages import bossledger_page
        for mod, words in ((calendar_page, "Search events"), (share_page, "Search favorites"),
                           (mapprofit_page, "Search maps"), (bossledger_page, "Search bosses"),
                           (playtime_page, "Search days"), (moneymakers_page, "Search mods")):
            self.assertIn(f'"{words}")', inspect.getsource(mod), mod.__name__)


if __name__ == "__main__":
    unittest.main()
