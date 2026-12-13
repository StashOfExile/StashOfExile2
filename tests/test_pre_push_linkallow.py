"""pre_push allows a forum's site address in the two link allow lists only, as tools/check_banned.py does."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import pre_push as P  # noqa: E402

NAMES = ["examplefor"]


class LinkAllow(unittest.TestCase):
    def test_site_address_in_an_allow_list_passes(self):
        for path in ("soe2/core/linkallow.py", "board/src/linkallow.js"):
            self.assertEqual(P.named_here('+    "examplefor.com",', NAMES, path), [])

    def test_plain_name_in_an_allow_list_is_still_caught(self):
        self.assertEqual(P.named_here("+# examplefor is allowed", NAMES, "soe2/core/linkallow.py"), [1])

    def test_site_address_anywhere_else_is_caught(self):
        self.assertEqual(P.named_here('+URL = "https://examplefor.com"', NAMES, "soe2/sourcelinks.py"), [1])


if __name__ == "__main__":
    unittest.main()
