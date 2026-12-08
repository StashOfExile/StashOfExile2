"""tools/check_media.py: a picture or sound that isn't our own art fails the check."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_media as CM  # noqa: E402


class Media(unittest.TestCase):
    def test_the_repo_is_clean(self):
        self.assertEqual(CM.strays(CM.tracked(ROOT)), [])

    def test_a_planted_file_fails(self):
        for p in ("tests/fixtures/art/chaos.png", "soe2/templates/frame.PNG", "docs/screenshots/overlay.jpg",
                  "soe2/sounds/bulk_done.wav", "tests/fixtures/stash_stacks.png", "library.png"):
            self.assertEqual(CM.strays([p, "soe2/app.py"]), [p], p)

    def test_our_own_art_passes(self):
        self.assertEqual(CM.strays(sorted(CM.OURS)), [])
        for p in CM.OURS:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, p)), p + " is on the list but not in the repo")


if __name__ == "__main__":
    unittest.main()
