"""A157 8, 10 and 11, owner: the price card's cog has its own menu, Quick settings and the cog change what Settings \u203a Price
checking holds, and All settings\u2026 opens Settings."""
import os
import sys
import tkinter as tk
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.dirname(os.path.abspath(__file__))]
import offline                                          # noqa: E402
offline.on()                                            # the whole app starts here: as on a PC with no internet

from soe2.config import DEFAULTS, SETTINGS             # noqa: E402

KEYS = ("range_factor", "price_unit", "min_results", "spread_warn")


def texts(w):
    out = []
    for c in w.winfo_children():
        try:
            out.append(str(c.cget("text")))
        except tk.TclError:
            pass
        out += texts(c)
    return out


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Menu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from soe2.app import App
        cls.root = tk.Tk()
        cls.root.geometry("1100x800+0+0")
        cls.app = App(cls.root)
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        cls.app.ov_quick_close()
        cls.root.destroy()

    def setUp(self):
        was = {k: SETTINGS.get(k) for k in KEYS}
        self.addCleanup(SETTINGS.update, was)
        self.addCleanup(self.app.ov_quick_close)
        p = mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: (0, 0, 2560, 1440))
        p.start()
        self.addCleanup(p.stop)
        for where in ("soe2.settings_page.save_json", "soe2.app.save_json"):       # (the next test file reads the same folder)
            q = mock.patch(where, lambda *a, **k: True)
            q.start()
            self.addCleanup(q.stop)

    def test_the_cog_opens_the_price_options_alone(self):
        self.app.ov_quick_prices(types.SimpleNamespace(x_root=900, y_root=100))
        got = texts(self.app.ov_quick_win)
        for w in ("Price check settings", "Search Min", "Show prices in", "Fewest listings for a price", "Warn when prices vary",
                  "Defaults", "Listings", "All settings\u2026"):
            self.assertIn(w, got)
        for w in ("HELPERS", "Layout", "Style"):
            self.assertNotIn(w, got)
        self.app.ov_quick_prices()
        self.assertIsNone(self.app.ov_quick_win, "pressed again: closed")

    def test_quick_settings_has_them_too(self):
        self.app.ov_quick_show()
        got = texts(self.app.ov_quick_win)
        self.assertIn("Search Min", got)
        self.assertIn("HELPERS", got)

    def test_a_low_game_window_leaves_them_to_the_cog(self):
        with mock.patch("soe2.alerts_page.game_rect", lambda *a, **k: (0, 0, 1280, 720)):
            self.app.ov_quick_show()
            self.assertNotIn("Search Min", texts(self.app.ov_quick_win))

    def test_one_value_everywhere(self):
        self.app.ov_quick_prices()
        a = self.app
        a.search_option_set("range_factor", .8)
        self.assertEqual((SETTINGS["range_factor"], a.fine_vars["range_factor"].get()), (.8, "20% below"))
        a.search_option_set("min_results", 7)
        self.assertEqual((SETTINGS["min_results"], a.fine_vars["min_results"].get()), (7, "7"))
        a.search_option_set("price_unit", "divine")
        self.assertEqual((SETTINGS["price_unit"], a.unit_var.get()), ("divine", "Divine Orbs"))
        a._ovq_search_defaults()
        self.assertEqual([SETTINGS[k] for k in KEYS[:1] + KEYS[2:]], [DEFAULTS[k] for k in KEYS[:1] + KEYS[2:]])
        self.assertEqual(a.ovq_search["range_factor"].get(), "10% below")

    def test_a_value_typed_in_settings_is_in_the_list(self):
        SETTINGS["spread_warn"] = 35
        words = {k: w for k, _n, w in self.app.search_options()}["spread_warn"]
        self.assertEqual((words[35], words[0]), ("35 times the lowest", "Off"))

    def open_all(self, opener):
        """A price check over the game opens Price Checks when the app next has the keyboard."""
        a = self.app
        a._pc_open_later = True
        opener()
        a.ov_quick_all()
        a._pc_open_pending()
        self.root.update()
        return a.shell.is_open("settings"), a.set_nb.titles[a.set_nb.cur]

    def test_all_settings_opens_settings_not_price_checks(self):
        self.assertEqual(self.open_all(self.app.ov_quick_show), (True, "Overlay"))
        self.assertEqual(self.open_all(self.app.ov_quick_prices), (True, "Price checking"))

    def test_the_overlay_page_links_to_its_settings(self):
        self.app.set_nb.select(0)
        self.app.tk_ov_set_btn.invoke()
        self.assertEqual(self.app.set_nb.titles[self.app.set_nb.cur], "Overlay")


if __name__ == "__main__":
    unittest.main()
