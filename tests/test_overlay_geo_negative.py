"""An Overlay window on a screen left of or above the main one: Tk writes its spot as +-1920, which must read."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2.overlaywin import OverlayWindow  # noqa: E402


class Fake:
    def __init__(self, geo):
        self.g = geo

    def geometry(self):
        return self.g


class NegativeSpot(unittest.TestCase):
    def test_left_and_above_the_main_screen(self):
        self.assertEqual(OverlayWindow._geo(Fake("300x200+-1920+-50")), (-1920, -50, 300, 200))

    def test_on_the_main_screen(self):
        self.assertEqual(OverlayWindow._geo(Fake("300x200+40+60")), (40, 60, 300, 200))


if __name__ == "__main__":
    unittest.main()
