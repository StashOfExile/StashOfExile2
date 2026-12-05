"""r131 owner: typing "gre" in Compare a currency showed no list. The list now opens and narrows as you type, Enter
picks the first match. An open dropdown list no longer trips the Drawer's click-away check.

    python3.12 -m unittest tests.test_typed_pick_r131"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import drawer_page  # noqa: E402
from soe2.exchange_page import ExchangePage  # noqa: E402

NAMES = ["Divine Orb", "Gold", "Greater Chaos Orb", "Greater Exalted Orb", "Orb of Annulment"]


class Page(ExchangePage):
    def cmp_table(self):
        return {}, {}

    def cmp_names(self):
        return list(NAMES)

    def cmp_draw(self):
        self.drawn = self.cmp_pick.get()


class OpensAsYouType(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(self.root.destroy)
        self.p = Page()
        self.p.root = self.root
        f = tk.Frame(self.root)
        f.pack()
        with mock.patch("soe2.exchange_page.ttk.Treeview"), mock.patch("soe2.exchange_page.ttk.Scrollbar"):
            try:
                self.p.build_compare(f)
            except Exception:
                pass                                     # only the box matters here
        self.root.update()
        self.box = self.p.cmp_box

    def type(self, text):
        e = self.box.entry
        e.focus_force()
        for ch in text:
            e.insert("end", ch)
            e.event_generate("<KeyRelease>", keysym=ch)
        self.root.update()

    def test_list_opens_and_narrows_while_typing(self):
        self.type("gre")
        self.assertIsNotNone(self.box.pop, "the list opens with no click")
        self.assertEqual(self.box.shown, ["Greater Chaos Orb", "Greater Exalted Orb"])
        self.assertTrue(self.box.pop.winfo_ismapped())

    def test_enter_picks_the_first_match(self):
        self.type("gre")
        self.box.entry.event_generate("<Return>")
        self.root.update()
        self.assertEqual(self.p.cmp_pick.get(), "Greater Chaos Orb")
        self.assertIsNone(self.box.pop)

    def test_contains_match_too(self):
        self.type("annul")
        self.assertEqual(self.box.shown, ["Orb of Annulment"])

    def test_the_list_asks_for_currency_pictures(self):
        """r132 owner: the list lost its currency pictures. It asks the art cache for each name."""
        self.assertIsNotNone(self.box.icon)
        self.assertEqual(self.box.icon.__self__.__class__.__name__, "LocalIcons")


class ClickAway(unittest.TestCase):
    def test_open_list_grab_is_not_an_error(self):
        app = mock.Mock()
        app.drawer_cfg.return_value = {"click_away": True}
        app._drawer_showing_until = 0
        app.min_ok_until = 0
        app.root.grab_current.side_effect = KeyError("popdown")
        with mock.patch.object(drawer_page.D, "can_watch", return_value=True), \
                mock.patch.object(drawer_page.D, "fg_state") as fg:
            drawer_page.DrawerHost._drawer_click_away(app)
            fg.assert_not_called()


if __name__ == "__main__":
    unittest.main()
