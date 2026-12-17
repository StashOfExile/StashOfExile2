"""d63 owner words: the empty and error states that gained a button - History, Exchange Rates' poe.ninja line.

    python3.12 -m unittest tests.test_d63_empty_states"""
import os
import sys
import tempfile
import types
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Unreachable(unittest.TestCase):
    def test_only_a_failed_connection_counts(self):
        from soe2.rates import Rates
        r = Rates()
        for err, out in (("", False), ("HTTPSConnectionPool: Max retries exceeded", True), ("Read timed out", True),
                         ("Failed to resolve 'poe.ninja'", True), ("500 Server Error", False)):
            r.error = err
            self.assertIs(r.unreachable(), out, err)
        r.error = "Read timed out"
        self.assertEqual(r.problem(), "Unable to fetch prices: server offline.")             # A86, owner's words


class History(unittest.TestCase):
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

    def test_no_checks_shows_words_and_open_price_checks(self):
        from soe2.config import SETTINGS
        from soe2.pclist import PCList
        opened, recs = [], []
        app = types.SimpleNamespace(pc_recs=lambda: recs, pc_show=lambda r: None, pc_clear=lambda: None,
                                    shell=types.SimpleNamespace(open_tab=lambda k, t: opened.append((k, t))))
        SETTINGS["pc_key"] = "ctrl+d"
        pl = PCList(self.root, app)
        pl.pack(fill="both", expand=True)
        self.root.geometry("600x400")
        self.root.update()
        pl.paint()
        e = pl.empty
        self.assertEqual(e.winfo_manager(), "place")
        self.assertEqual(e.title_lbl.cget("text"), "No price checks yet.")
        self.assertEqual(e.body_lbl.cget("text"), "Press Ctrl+D on an item in game.")
        e.btn.invoke()
        self.assertEqual(opened, [("pricecheck", "Check")])
        recs.append({"id": 1, "item": {"name": "Doom Grasp"}, "state": "done", "est": 1.0, "ts": 0})
        pl.paint()
        self.assertEqual(e.winfo_manager(), "", "a check: the list shows")
        pl.q.set("zzz")
        self.assertEqual(e.winfo_manager(), "", "nothing matches the search: not the empty state")
        self.assertIs(pl.empty, e, "kept and reused")


if __name__ == "__main__":
    unittest.main()
