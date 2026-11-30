"""FINAL_LINES_V2 (owner, 2026-11-30): the final privacy lines, pinned word for word, and one term for mod lines the
app doesn't know: "unrecognized mod lines"."""
import glob
import os
import sys
import tempfile
import unittest

os.environ.setdefault("HOME", tempfile.mkdtemp(prefix="soe2-v2-"))
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from soe2 import community_page as CP
from soe2 import communitymods as CM
from soe2 import errorreports as ER
from soe2 import usage as US
from soe2.chrome import split_note


class Lines(unittest.TestCase):
    def test_community_data_sharing(self):
        self.assertEqual(CM.SHARE_LINE, (
            "About once an hour, sends the StashOfExile2 community server your prices from trade site searches, Mod "
            "Book ratings, map ranks, campaign zones missing from the built-in guide, and unrecognized mod lines. With "
            "a community name and Leaderboard times on, it also sends your best times, with class, level and deaths. "
            "Each send carries a random install ID, never your name, character or account. Turn it off any time in "
            "Settings › Privacy & community."))
        self.assertEqual(CM.SHARE_TITLE,
                         "Share prices, ratings, map ranks, new zones and unrecognized mod lines with the community?")
        self.assertEqual(CM.SHORT, (
            "Prices, ratings, map ranks, new zones, unrecognized mod lines and, with a community name and Leaderboard "
            "times on, best times, about once an hour, with a random install ID. Never your name, character or "
            "account."))

    def test_count_me(self):
        self.assertTrue(US.LINE.endswith("It is the same ID each time. Never your name, character or account."))
        self.assertEqual(US.DETAIL, (
            "A separate ID, used only for Count me as a user. It is not the install ID. The server stores it hashed "
            "with the time it was last seen, and deletes it after 30 days without hearing from this PC. Leave and "
            "delete my data deletes it immediately."))

    def test_error_report_details_one_fact_per_line(self):
        self.assertEqual([k for k, _t in ER.DETAILS],
                         ["Where", "Error type", "How often", "Also sent", "Trade site errors", "Install ID"])
        self.assertNotIn("ValueError", " ".join(t for _k, t in ER.DETAILS))
        self.assertTrue(ER.NEVER.endswith("Reports go only to the StashOfExile2 community server and are never "
                                          "published."))

    def test_privacy_page_line_and_more(self):
        self.assertNotIn(CP.LEAVES_PC.split(".")[0], CP.LEAVES_PC_MORE, "the ⓘ doesn't repeat the line")
        self.assertIn("keeps no copy of your IP address", CP.LEAVES_PC)
        self.assertEqual(split_note(CP.RIGHTS)[1], "", "one visible sentence")
        self.assertEqual(len(CP.RIGHTS_MORE.splitlines()), 5)

    def test_one_term(self):
        for path in glob.glob(os.path.join(ROOT, "soe2", "*.py")) + [os.path.join(ROOT, "README.md"),
                                                                    os.path.join(ROOT, "docs", "PRIVACY.md")]:
            if path.endswith("whatsnew.py"):                # (release history keeps its words)
                continue
            src = open(path, encoding="utf-8").read()
            for old in ("mod lines the app didn't recognize", "mod lines the app couldn't read", "unread mod lines"):
                self.assertNotIn(old, src, path)


if __name__ == "__main__":
    unittest.main()
