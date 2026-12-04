"""r130 owner: typing "gre" in Compare a currency did nothing. A click on the arrow put the whole list back, and
Enter picked nothing. The arrow now keeps what was typed, and Enter picks the first match. An open dropdown list
no longer trips the Drawer's click-away check.

    python3.12 -m unittest tests.test_typed_pick_r131"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import drawer_page  # noqa: E402
from soe2.exchange_page import ExchangePage  # noqa: E402

NAMES = ["Divine Orb", "Gold", "Greater Chaos Orb", "Greater Exalted Orb", "Orb of Annulment"]


class Var:
    def __init__(self, v):
        self.v = v

    def get(self):
        return self.v

    def set(self, v):
        self.v = v


class Box:
    def __init__(self):
        self.values = None

    def configure(self, values):
        self.values = values


def page(typed):
    p = mock.Mock()
    p.cmp_pick, p.cmp_box = Var(typed), Box()
    p.cmp_names = lambda: list(NAMES)
    return p


class TypedPick(unittest.TestCase):
    def test_typing_narrows(self):
        p = page("gre")
        ExchangePage.cmp_filter(p)
        self.assertEqual(p.cmp_box.values, ["Greater Chaos Orb", "Greater Exalted Orb"])

    def test_arrow_keeps_the_typed_filter(self):
        src = open(os.path.join(os.path.dirname(drawer_page.__file__), "exchange_page.py"), encoding="utf-8").read()
        self.assertIn('self.cmp_box.bind("<Button-1>", lambda e: self.cmp_filter()', src)

    def test_enter_picks_first_match(self):
        p = page("gre")
        ExchangePage.cmp_pick_typed(p)
        self.assertEqual(p.cmp_pick.get(), "Greater Chaos Orb")
        p.cmp_draw.assert_called_once()

    def test_enter_falls_back_to_contains(self):
        p = page("annul")
        ExchangePage.cmp_pick_typed(p)
        self.assertEqual(p.cmp_pick.get(), "Orb of Annulment")

    def test_enter_no_match_keeps_text(self):
        p = page("zzz")
        ExchangePage.cmp_pick_typed(p)
        self.assertEqual(p.cmp_pick.get(), "zzz")
        p.cmp_draw.assert_not_called()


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
