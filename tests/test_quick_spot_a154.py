"""A154 3, owner, 25 Dec 2026: "when quicksettings is open, the entire rest of the overlay is hidden". The Overlay stays
on screen behind Quick settings, and the box opens clear of it, each group in its own band."""
import sys
import types
import unittest
from unittest import mock

from soe2 import overlaywin as OW, ovquick as Q

GAME = (0, 0, 2560, 1440)


def win(x, y, w, h):
    return types.SimpleNamespace(winfo_ismapped=lambda: True, winfo_rootx=lambda: x, winfo_rooty=lambda: y,
                                 winfo_width=lambda: w, winfo_height=lambda: h)


class Spot(unittest.TestCase):
    def spot(self, wins, size=(1021, 642), g=GAME, now=None):
        me = types.SimpleNamespace(**dict(zip(("mg_win", "mg_win2"), wins)))
        x, y = Q.OverlayQuick._ovq_spot(me, *size, g, 1500, 1400, now)
        for w in wins:
            a, b = w.winfo_rootx(), w.winfo_rooty()
            self.assertFalse(x < a + w.winfo_width() and a < x + size[0] and y < b + w.winfo_height() and b < y + size[1],
                             ((x, y), (a, b)))
        self.assertTrue(g[0] <= x and x + size[0] <= g[2] and g[1] <= y and y + size[1] <= g[3])
        return x, y

    def test_it_opens_in_the_middle_clear_of_every_layout(self):
        for wins in ((win(763, 1350, 1032, 67),), (win(312, 782, 308, 448),), (win(707, 1327, 320, 90), win(1532, 1339, 285, 78))):
            self.assertEqual(self.spot(wins), (769, 399))

    def test_no_room_in_the_middle_goes_beside(self):
        self.assertEqual(self.spot((win(1000, 500, 300, 400),))[0], 1312)

    def test_it_stays_put_while_it_is_clear(self):
        self.assertEqual(self.spot((win(763, 1350, 1032, 67),), now=(5, 6)), (5, 6))


class Shown(unittest.TestCase):
    def test_the_overlay_stays_while_the_box_is_in_front(self):
        box = types.SimpleNamespace(winfo_exists=lambda: True, winfo_id=lambda: 7)
        u = types.SimpleNamespace(GetParent=lambda h: 0)
        with mock.patch.object(OW, "OVER_GAME", []), mock.patch.object(OW, "_LIVE", []), mock.patch.object(OW, "GATE", [True]), \
                mock.patch.object(OW, "GAME_ONLY", [True]), mock.patch.object(sys, "platform", "win32"), \
                mock.patch.object(OW, "_fg_hwnd", lambda: 7), mock.patch("soe2.overlay.game_active", return_value=False), \
                mock.patch("soe2.overlay.game_open", side_effect=[True, False]), \
                mock.patch("ctypes.windll", types.SimpleNamespace(user32=u), create=True):
            self.assertFalse(OW.foreground_ok())
            OW.over_game(box)
            self.assertTrue(OW.foreground_ok())
            self.assertFalse(OW.foreground_ok(), "the game was closed under it")

    def test_the_price_cards_settings_count_too(self):
        import inspect
        from soe2 import pcpop
        self.assertFalse(hasattr(pcpop.PricePopup, "pcpop_settings_show"))       # 25 Dec: the card opens Quick settings
        self.assertIn("over_game(w)", inspect.getsource(Q.OverlayQuick.ov_quick_show))


if __name__ == "__main__":
    unittest.main()
