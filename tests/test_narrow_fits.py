"""bl-s, Finish Line item 4: parts that ran past the page edge in the Drawer now fit. The Strat Tracker's three step
cards go two or one to a row, and the theme preview in Settings › Appearance is as wide as the room beside the names.

    python3.12 -m unittest tests.test_narrow_fits          or tests/runall.sh"""
import os
import sys
import tempfile
import tkinter as tk
import types
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-narrowfit-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import style as S                                # noqa: E402


class NarrowFits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2 import themes as TH
        S.apply_look(TH.DEFAULT, cls.root)
        S.setup_style(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def pump(self):
        for _ in range(6):
            self.root.update()

    def host(self, w, h):
        self.root.geometry(f"{w}x{h}+0+0")
        f = tk.Frame(self.root)
        f.pack(fill="both", expand=True)
        self.addCleanup(f.destroy)
        return f

    def test_strat_tracker_cards_wrap_in_the_drawer(self):
        from soe2.ledger_page import LedgerPage
        me = types.SimpleNamespace(fl_new_strat=lambda: None, _fl_to_strats=lambda: None, fl_import_csv=lambda: None,
                                   _fl_empty_fit=getattr(LedgerPage, "_fl_empty_fit", None))
        f = LedgerPage._fl_empty_page(me, self.host(520, 760))
        f.pack(fill="both", expand=True)
        self.pump()
        right = f.winfo_rootx() + f.winfo_width()
        cards = [w for w in f.winfo_children()[0].winfo_children()[2].winfo_children()]
        self.assertEqual(len(cards), 3)
        for c in cards:
            self.assertLessEqual(c.winfo_rootx() + c.winfo_width(), right, "a card ran past the edge")
        self.assertEqual(len({c.winfo_rooty() for c in cards}), 2, "two rows")
        self.root.geometry("900x760")
        self.pump()
        self.assertEqual(len({c.winfo_rooty() for c in cards}), 1, "one row again on a wide page")

    def test_theme_preview_fits_beside_the_names(self):
        from soe2 import themepick, themes as TH
        ThemePicker, MIN_W = themepick.ThemePicker, getattr(themepick, "MIN_W", 400)
        parent = self.host(760, 600)
        tp = ThemePicker(parent, TH.DEFAULT, lambda tid: None, shape=lambda: "drawer")
        tp.pack(fill="x", anchor="w")
        self.pump()
        right = parent.winfo_rootx() + parent.winfo_width()
        drawn = int(float(str(tp.cv.cget("width"))))                 # the width it is drawn at, cut off or not
        self.assertLessEqual(tp.cv.winfo_rootx() + drawn, right, "the preview ran past the edge")
        self.assertGreaterEqual(drawn, MIN_W)


if __name__ == "__main__":
    unittest.main()
