"""i0502: Exchange Rates showed the raw Python error to players. It now says the problem in plain words.

    python3.12 -m unittest tests.test_rates_problem_i0502"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.rates import Rates  # noqa: E402


class Problem(unittest.TestCase):
    def test_connection_error_in_plain_words(self):
        r = Rates.__new__(Rates)
        r.error, r.table, r.fetched = "HTTPConnectionPool(host='127.0.0.1', port=9): Max retries exceeded with url: /x", {}, 0
        self.assertEqual(r.problem(), "Unable to fetch prices: server offline.")             # A86, owner's words
        self.assertNotIn("HTTPConnectionPool", r.status_text())

    def test_no_error_no_words(self):
        r = Rates.__new__(Rates)
        r.error, r.table, r.fetched = "", {}, 0
        self.assertEqual(r.problem(), "")
        self.assertEqual(r.status_text(), "Rates: none yet")


if __name__ == "__main__":
    unittest.main()
