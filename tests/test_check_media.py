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


    def test_no_picture_hidden_in_data(self):
        self.assertEqual(CM.hidden(ROOT, CM.tracked(ROOT)), [])

    def test_planted_pixels_fail(self):
        import base64
        import json
        blob = base64.b64encode(bytes(range(256))).decode()
        self.assertEqual(CM.pixel_places("tierdata.json", json.dumps({"arts": {"1HAxe01": [blob, 1.0]}})), ["arts.1HAxe01"])
        self.assertEqual(CM.pixel_places("x.json", json.dumps({"tpl": list(range(100))})), ["tpl"])
        self.assertEqual(CM.pixel_places("soe2/new.py", 'X = "' + "A" * 320 + '"'), [""])
        self.assertEqual(CM.pixel_places("soe2/sekhemas.json", json.dumps({"frame": {"parts": {"a": {"tpl": list(range(100))}}}})),
                         ["frame.parts.a.tpl"], "the trial map's frame parts never come back")
        self.assertEqual(CM.pixel_places("x.json", json.dumps({"ids": list(range(1000, 1100)), "w": "word"})), [])


if __name__ == "__main__":
    unittest.main()
