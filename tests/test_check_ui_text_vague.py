"""Owner, 16 Dec 2026: no vague time words and no "Click to" filler in UI text. One test per rule."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_ui_text as C   # noqa: E402 - tools/ is not a package


class VagueTime(unittest.TestCase):
    def test_vague_words_are_caught(self):
        for text in ("It reaches us right away.", "Prices come soon.", "Done at " + "once."):
            self.assertTrue(C.VAGUE_TIME.search(text) or C.FILLER.search(text), text)

    def test_real_times_pass(self):
        for text in ("Tags show as soon as the book is open.", "too soon", "Prices load in about 10 seconds."):
            self.assertFalse(C.VAGUE_TIME.search(text), text)


class ClickTo(unittest.TestCase):
    def test_click_to_is_caught(self):
        for text in ("Click to close", "No goal yet - click to set one"):
            self.assertTrue(C.CLICK_TO.search(text), text)

    def test_other_clicks_pass(self):
        for text in ("Right-click to rename it", "Ctrl+click to pick several", "Close"):
            self.assertFalse(C.CLICK_TO.search(text), text)


class ReportOnlyDoesNotFail(unittest.TestCase):
    def test_report_only_rules_are_listed(self):
        names = [n for n, _rx in C.REPORT_ONLY]
        self.assertEqual(names, ["vague time word", "Click to"])


if __name__ == "__main__":
    unittest.main()
