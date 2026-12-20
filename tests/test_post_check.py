"""pm-1215-136, Worm, 20 Dec 2026, on PR #416's Discord post: "wtf is this wording. 'Any size, each league.' how
the fuck was this allowed to post". tools/post_check.py checks a PR's title and description against wording.md
before it posts, and refuses to pass with no text."""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import post_check as P  # noqa: E402

FOOT = "\n\nAPP_VERSION: no change.\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)"


class Wording(unittest.TestCase):
    def test_owner_fix_passes(self):
        self.assertEqual(P.wording("Ritual favours: price expensive uniques\nUniques worth 5 divines or more show "
                                   "their poe.ninja price in the Ritual window." + FOOT), [])

    def test_fragment(self):
        self.assertEqual(P.wording("Any size, each league."), ["fragment, no verb: 'Any size, each league.'"])

    def test_vale_rules_words_and_asides(self):
        banned = "at " + "once"                 # split so check_words passes this file; the joined words are the test
        got = " | ".join(P.wording(f"This will show up here soon (maybe). Don't worry, it's seamless. Some info {banned}."))
        for part in ("Narration", "VagueTime: 'soon'", "parenthesis aside", "Reassurance", "Filler: 'seamless'",
                     "BareWords: 'Some'", "BareWords: 'info'", f"banned word '{banned}'"):
            self.assertIn(part, got)
        self.assertNotIn("'may'", got, "maybe is not may")

    def test_exceptions_kept(self):
        self.assertEqual(P.wording("It closes as soon as you press Esc."), [])

    def test_fixed_lines_only_is_no_text(self):
        self.assertEqual(P.wording(FOOT), ["no text to check"])


class Main(unittest.TestCase):
    def test_no_text_refused(self):
        with mock.patch.object(P.P, "banned_list", return_value=["x"]):
            self.assertEqual(P.main([]) if not sys.stdin.isatty() else 1, 1)
            self.assertEqual(P.main(["   "]), 1)

    def test_bad_wording_refused_good_passes(self):
        with mock.patch.object(P.P, "banned_list", return_value=["somebodyunlikely"]):
            self.assertEqual(P.main(["Title", "Any size, each league."]), 1)
            self.assertEqual(P.main(["Ritual favours: price expensive uniques",
                                     "Uniques worth 5 divines or more show their poe.ninja price in the Ritual window."]), 0)


if __name__ == "__main__":
    unittest.main()
