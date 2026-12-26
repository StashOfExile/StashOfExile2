"""Owner, 3 Dec: one highlight color on the Overlay. A lit tool - Notes, Calc, Regex, Exchange Rates while its
window is open - and the Name badge share one color: test_every_bar_a153.test_a_lit_tool_is_the_badges_color. Here:
Classic's colors.

    DISPLAY=:99 python3.12 -m unittest tests.test_one_lit_color"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from soe2 import hudart  # noqa: E402


class OneLitColor(unittest.TestCase):
    def test_classic_bar_accent_is_its_heading_gold(self):
        P = hudart.palette({})
        self.assertEqual(P["accent"], P["head"])
        self.assertEqual(hudart.panel_palette({})["accent"], P["accent"])


if __name__ == "__main__":
    unittest.main()
