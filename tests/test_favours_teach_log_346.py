"""r184 owner: Omen of Bartering didn't read after a Ctrl+C teach, and nothing said why. A copy that can't teach a
Favours reward's picture now writes the reason to favours_log.

    python3.12 -m unittest tests.test_favours_teach_log_346"""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

H = tempfile.mkdtemp(prefix="soe2-fvteach-")
os.environ["HOME"] = os.environ["APPDATA"] = H
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import favours_page as FP  # noqa: E402

COPY = "Item Class: Omen\nRarity: Currency\nOmen of Bartering\n--------\nStack Size: 1/10"
PAGE = FP.FavoursPage


class Teach(unittest.TestCase):
    def setUp(self):
        self.lines = []
        self.p = mock.patch.object(FP, "fv_log", self.lines.append)
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def test_late_copy_says_why(self):
        h = PAGE.__new__(PAGE)
        h.fv_last = (time.time() - FP.LEARN_SECS - 30, None, None, None)
        self.assertFalse(h.favours_copy_learn(COPY))
        self.assertTrue(self.lines and "Omen of Bartering" in self.lines[0] and "Read Key" in self.lines[0], self.lines)

    def test_no_read_this_run_stays_quiet(self):
        h = PAGE.__new__(PAGE)
        h.fv_last = None
        self.assertFalse(h.favours_copy_learn(COPY))
        h.fv_last = (time.time() - 3600, None, None, None)
        self.assertFalse(h.favours_copy_learn(COPY))
        self.assertEqual(self.lines, [])

    def test_mouse_off_the_grid_says_why(self):
        h = PAGE.__new__(PAGE)
        h.fv_last = (time.time(), (0, 0, 2560, 1440), (100, 100, 70), None)
        h.root = mock.Mock()
        h.root.winfo_pointerxy.return_value = (5, 5)
        with mock.patch("soe2.screenread.to_screen", lambda xy: xy):
            self.assertFalse(h.favours_copy_learn(COPY))
        self.assertTrue(self.lines and "outside the Favours grid" in self.lines[0], self.lines)


if __name__ == "__main__":
    unittest.main()
