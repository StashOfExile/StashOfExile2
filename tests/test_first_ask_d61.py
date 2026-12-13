"""Owner d61: a new player sees one ask at a time, the error report question first.

    python3.12 -m unittest tests.test_first_ask_d61"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.dashboard_page import first_ask  # noqa: E402


class FirstAsk(unittest.TestCase):
    def test_error_question_first(self):
        self.assertIsNone(first_ask(True, True, True, True))

    def test_one_at_a_time_in_order(self):
        self.assertEqual(first_ask(False, True, True, True), "share")
        self.assertEqual(first_ask(False, False, True, True), "usage")
        self.assertEqual(first_ask(False, False, False, True), "new")
        self.assertIsNone(first_ask(False, False, False, False))


if __name__ == "__main__":
    unittest.main()
