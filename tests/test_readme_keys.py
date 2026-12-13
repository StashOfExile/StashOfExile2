"""n20261209f, n20261209g: README's Contents line and Keyboard shortcuts table; the check fails on drift."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_readme_keys as B   # noqa: E402
import check_readme_keys as K   # noqa: E402


class Drift(unittest.TestCase):
    def setUp(self):
        with open(B.README, encoding="utf-8") as f:
            self.text = f.read()

    def test_the_readme_matches_now(self):
        self.assertEqual(K.problems(self.text), [])

    def test_a_changed_key_fails(self):
        bad = self.text.replace("| Ctrl+D | Price Check |", "| Ctrl+P | Price Check |")
        self.assertNotEqual(bad, self.text)
        self.assertTrue(any("Keyboard shortcuts differ" in p for p in K.problems(bad)))

    def test_a_new_app_key_fails_until_built(self):
        from unittest import mock
        more = B.rows() + [("F9", "New Thing", "App")]
        with mock.patch.object(B, "rows", lambda: more):
            self.assertTrue(K.problems(self.text))

    def test_a_section_missing_from_contents_fails(self):
        bad = self.text.replace(" · [Community](#community)", "")
        self.assertTrue(any("Contents line" in p for p in K.problems(bad)))

    def test_this_pcs_keys_never_reach_the_readme(self):
        from soe2.config import SETTINGS
        keep = SETTINGS.get("pc_key")
        SETTINGS["pc_key"] = "Ctrl+Q"
        try:
            self.assertIn(("Ctrl+D", "Price Check", "Price Checks"), B.rows())
            self.assertEqual(SETTINGS["pc_key"], "Ctrl+Q", "the settings in use are put back")
        finally:
            SETTINGS.pop("pc_key", None) if keep is None else SETTINGS.__setitem__("pc_key", keep)

    def test_slug(self):
        self.assertEqual(K.slug("Built to follow the game's rules"), "built-to-follow-the-games-rules")


if __name__ == "__main__":
    unittest.main()
