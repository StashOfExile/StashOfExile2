"""i0502 first-time-user fixes that need no new words (owner d61)."""
import time
import unittest
from unittest import mock


class TradeSitePill(unittest.TestCase):
    """#7: the status bar says nothing about the trade site until this run's first request."""
    def test_a_wait_left_from_the_last_run_is_not_shown(self):
        from soe2 import app as A
        from soe2.net import LIMITER
        fake = type("F", (), {})()
        with mock.patch.dict(LIMITER.hits, {k: [time.time() - 30] for k in LIMITER.hits}):
            self.assertFalse(A.App.trade_used_this_run(fake))
            LIMITER.hits["other"].append(time.time() + 1)
            self.assertFalse(A.App.trade_used_this_run(fake), "the app's own start-up data download is not a check")
            LIMITER.hits["search"].append(time.time() + 1)
            self.assertTrue(A.App.trade_used_this_run(fake))

    def test_wired(self):
        import inspect
        from soe2 import app as A
        src = inspect.getsource(A.App.update_limit_ui)
        self.assertLess(src.index("trade_used_this_run"), src.index("Trade site: wait"))


class ModBookCount(unittest.TestCase):
    """#8: no "Mod Book: 0 mods learned" on a first run."""
    def test_not_at_zero(self):
        import inspect
        from soe2 import app as A
        src = inspect.getsource(A.App)
        self.assertIn('book = f"Mod Book: {known} mods learned" if known else ""', src)


if __name__ == "__main__":
    unittest.main()


class SmallValues(unittest.TestCase):
    """#33: a tiny or zero value in divines reads as people write it, never 0.000 div."""
    def test_sig_not_three_places(self):
        from soe2 import pricefmt as PF
        with mock.patch.object(PF.RATES, "value", lambda cur: None), mock.patch.object(PF, "price_unit", lambda: "auto"):
            self.assertEqual(PF.fmt_div(0), "0 div")
            self.assertEqual(PF.fmt_div(0.0123), "0.0123 div")


class ConvertWithoutRates(unittest.TestCase):
    """#27: no listing prices beside "no rates yet"."""
    def test_wired(self):
        import inspect
        from soe2 import app as A
        self.assertIn("RATES.list_options(x) if eq else", inspect.getsource(A.App.draw_rates))


class Headings(unittest.TestCase):
    """#35, #37: a heading and its sort mark fit their column."""
    def test_fit(self):
        import tkinter as tk
        from tkinter import ttk
        from soe2.ui.sortable import fit_heading
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        try:
            tv = ttk.Treeview(root)
            self.assertGreater(fit_heading(tv, "Elsewhere", 10), 60)
            self.assertEqual(fit_heading(tv, "A", 400), 400)
        finally:
            root.destroy()
