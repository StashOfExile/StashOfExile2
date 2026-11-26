"""Owner's checklist r67: Exchange Rates without Refresh now, with Rising / Falling and Top Movers; Clear keeps
History; a fold redraws the card only."""
import inspect
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-r67-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Rates(unittest.TestCase):
    def test_no_refresh_button(self):
        from soe2.app import App
        self.assertNotIn('text="Refresh now"', inspect.getsource(App.build_rates_window))

    def test_sorts_and_movers(self):
        from soe2 import rates_view as RV
        self.assertEqual(RV.SORTS, ("Most traded", "Most valuable", "Rising", "Falling", "A–Z"))
        self.assertTrue(hasattr(RV.RatesList, "paint_movers"))


class ClearKeepsHistory(unittest.TestCase):
    def test_clear_view(self):
        from soe2 import pricecheck_page as PP
        cls = next(c for c in vars(PP).values() if isinstance(c, type) and hasattr(c, "pc_clear_view"))

        class Fake:
            pc_rid, shown = 7, "x"
            records = {7: {}}

            def pc_show(self, rec):
                self.shown = rec
        f = Fake()
        cls.pc_clear_view(f)
        self.assertIsNone(f.pc_rid)
        self.assertIsNone(f.shown)
        self.assertIn(7, f.records, "History keeps the check")


class FoldCardOnly(unittest.TestCase):
    def test_fold_redraws_card_only(self):
        from soe2.app import App
        calls = []

        class Fake:
            def pc_show(self, rec, card_only=False):
                calls.append(card_only)

            def show_detail(self, rec):
                calls.append("all")
        App._card_refold(Fake(), {"src": "pc"})
        self.assertEqual(calls, [True])


if __name__ == "__main__":
    unittest.main()
