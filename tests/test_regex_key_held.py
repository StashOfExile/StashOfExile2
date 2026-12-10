"""GGG policy: one key press, one game action. A held Regex key pastes once; the next paste needs the key up first."""
import types
import unittest

from soe2 import utilities_page as U


def _page():
    p = types.SimpleNamespace()
    p.rx_first_press = types.MethodType(U.UtilitiesPage.rx_first_press, p)
    p.rx_key_up = types.MethodType(U.UtilitiesPage.rx_key_up, p)
    return p


class HeldRegexKey(unittest.TestCase):
    def test_auto_repeat_of_a_held_key_is_skipped(self):
        p = _page()
        self.assertTrue(p.rx_first_press(0x75))
        for _ in range(4):
            self.assertFalse(p.rx_first_press(0x75))

    def test_key_up_allows_the_next_press(self):
        p = _page()
        self.assertTrue(p.rx_first_press(0x75))
        p.rx_key_up(0x75)
        self.assertTrue(p.rx_first_press(0x75))

    def test_another_key_up_does_not_clear(self):
        p = _page()
        p.rx_first_press(0x75)
        p.rx_key_up(0x41)
        self.assertFalse(p.rx_first_press(0x75))


if __name__ == "__main__":
    unittest.main()
