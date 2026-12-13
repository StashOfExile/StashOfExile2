"""Every input field is a URL field or a no-links field (owner, 9 Dec). A no-links field refuses http://, https://,
www. and bare site names such as name.com/path, and lets numbers, item text, times and the app's own file names through.
The cases live in board/test/link_cases.json, so the board's copy runs the same ones.

    python3.12 -m unittest tests.test_fieldrule"""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2.core import fieldrule as FR  # noqa: E402  the path is set first

with open(os.path.join(ROOT, "board", "test", "link_cases.json"), encoding="utf-8") as f:
    CASES = json.load(f)


class SharedCases(unittest.TestCase):
    def test_every_link_case_is_caught(self):
        missed = [t for t in CASES["links"] if not FR.looks_like_link(t)]
        self.assertEqual(missed, [])

    def test_every_plain_case_passes(self):
        caught = [t for t in CASES["plain"] if FR.looks_like_link(t)]
        self.assertEqual(caught, [])

    def test_there_are_many_cases_both_ways(self):
        self.assertGreaterEqual(len(CASES["links"]), 40)
        self.assertGreaterEqual(len(CASES["plain"]), 60)


class Reason(unittest.TestCase):
    def test_a_link_gets_the_short_message(self):
        self.assertEqual(FR.no_links_reason("see www.example.com"), "Links aren't allowed here.")
        self.assertEqual(FR.no_links_reason("name.gg"), FR.MESSAGE)

    def test_plain_text_gets_none(self):
        for t in ("1.5", "0.000 div", "+10% to Fire", "3:45", "app_log.txt", "", None):
            self.assertIsNone(FR.no_links_reason(t), t)

    def test_not_text_is_read_as_text(self):
        self.assertIsNone(FR.no_links_reason(12.5))
        self.assertTrue(FR.looks_like_link(b"www.example.com".decode()))

    def test_long_text_stays_quick(self):
        import time
        t0 = time.perf_counter()
        FR.looks_like_link("a." * 20000 + "b")
        FR.looks_like_link("1.5 " * 20000)
        self.assertLess(time.perf_counter() - t0, 1.0)


class NoTkinter(unittest.TestCase):
    def test_module_does_not_import_tkinter(self):
        with open(os.path.join(ROOT, "soe2", "core", "fieldrule.py"), encoding="utf-8") as f:
            self.assertNotRegex(f.read(), r"(?m)^\s*(import|from)\s+tkinter")


if __name__ == "__main__":
    unittest.main()
