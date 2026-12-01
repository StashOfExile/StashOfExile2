"""r93 (owner, 2026-11-30): Report a bug is public, so its log part never carries item text or chat lines."""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("HOME", tempfile.mkdtemp(prefix="soe2-r93l-"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import buglog


class PublicLog(unittest.TestCase):
    def test_only_code_places_and_the_type(self):
        e = ("--- 2026-11-30 10:00:00  v3.4.0  [error]  price check\n"
             "Rare Sirenscale Gloves +45 to maximum Life\n"
             "Traceback (most recent call last):\n"
             '  File "soe2/pricecheck.py", line 12, in search\n'
             "ValueError: bad mod +45 to maximum Life\n"
             "@From P1: wtb your gloves")
        out = buglog.public(e)
        self.assertIn("--- 2026-11-30 10:00:00  v3.4.0  [error]  price check", out)
        self.assertIn('File "soe2/pricecheck.py", line 12, in search', out)
        self.assertIn("ValueError", out)
        for bad in ("Sirenscale", "maximum Life", "wtb", "@From"):
            self.assertNotIn(bad, out)

    def test_a_thread_dump_keeps_its_frames(self):
        dump = 'Thread 0x0001 (most recent call first):\n  File "soe2/app.py", line 9 in loop\nsome item text'
        out = buglog.public(dump)
        self.assertIn('File "soe2/app.py", line 9 in loop', out)
        self.assertNotIn("item text", out)


if __name__ == "__main__":
    unittest.main()
