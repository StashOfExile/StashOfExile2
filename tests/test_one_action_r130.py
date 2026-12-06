"""r130 owner: one button, one action. A price check fetched the next 10 listings by itself when the first 10 came
from fewer than 5 sellers; now only Show 10 more loads them.

    python3.12 -m unittest tests.test_one_action_r130"""
import inspect
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import engine as E  # noqa: E402


class NoAutoMore(unittest.TestCase):
    def test_a_stage_fetches_only_the_first_page(self):
        src = inspect.getsource(E)
        self.assertNotIn("more_ids(qid)", src.replace("more_ids(qid, ", "x("))
        self.assertEqual(src.count("fetch_rich("), src.count("fetch_rich(qid, ids, hours)") + src.count("def fetch_rich"))


if __name__ == "__main__":
    unittest.main()
