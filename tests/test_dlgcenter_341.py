"""3.4.1 (n20261202i): Windows' own message and file boxes open centered on the app.

    python3.12 -m unittest tests.test_dlgcenter_341"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import dlgcenter as D  # noqa: E402


class Centered(unittest.TestCase):
    def test_middle_of_the_window(self):
        self.assertEqual(D.centered((0, 0, 400, 200), (1000, 100, 2000, 900)), (1300, 400))

    def test_kept_on_the_monitor(self):
        self.assertEqual(D.centered((0, 0, 400, 200), (-300, -100, 100, 100), (0, 0, 1920, 1040)), (0, 0))
        self.assertEqual(D.centered((0, 0, 400, 200), (1800, 900, 2000, 1100), (0, 0, 1920, 1040)), (1520, 840))


class Call(unittest.TestCase):
    def test_other_systems_call_the_box_once(self):
        seen = []
        with unittest.mock.patch.object(D.sys, "platform", "linux"):
            r = D.call_centered(lambda *a, **k: seen.append((a, k)) or "yes", object(), "Title", parent=1)
        self.assertEqual((r, len(seen)), ("yes", 1))


import unittest.mock  # noqa: E402

if __name__ == "__main__":
    unittest.main()
