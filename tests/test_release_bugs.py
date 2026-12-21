"""A121: the release notes end with one hidden line for every bug and suggestion code the release ships, which the
SoE2 bot reads to reply in the bug and suggestion posts. A code in the wrong form stops the notes.

    python3.12 -m unittest tests.test_release_bugs"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def notes(entries, ver="9.0.0"):
    """Runs a copy of tools/release_notes.py over a made-up NOTES, outside git so no tag limits the versions."""
    d = tempfile.mkdtemp()
    try:
        os.makedirs(os.path.join(d, "tools"))
        os.makedirs(os.path.join(d, "soe2"))
        shutil.copy(os.path.join(ROOT, "tools", "release_notes.py"), os.path.join(d, "tools"))
        with open(os.path.join(d, "soe2", "whatsnew.py"), "w", encoding="utf-8") as f:
            f.write(f"NOTES = {entries!r}\n")
        return subprocess.run([sys.executable, os.path.join(d, "tools", "release_notes.py"), ver], cwd=d,
                              capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    finally:
        shutil.rmtree(d, ignore_errors=True)


class BugLine(unittest.TestCase):
    def test_codes_make_one_hidden_line_at_the_end(self):
        r = notes({"9.0.0": {"bugs": "B-2 potential,  S-2 added", "lead": [("✓", "Fixed", [("•", "A fix.")])]}})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip().splitlines()[-1], "<!-- bugs: B-2 potential, S-2 added -->")

    def test_no_codes_no_line(self):
        r = notes({"9.0.0": {"lead": [("✓", "Fixed", [("•", "A fix.")])]}})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("bugs:", r.stdout)

    def test_bad_code_stops_the_notes(self):
        r = notes({"9.0.0": {"bugs": "B-2 maybe"}})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("B-2 maybe", r.stderr)

    def test_3412_carries_its_codes(self):
        sys.path.insert(0, ROOT)
        from soe2 import whatsnew
        self.assertEqual(whatsnew.NOTES["3.4.12"].get("bugs"), "B-2 potential, S-2 added")


if __name__ == "__main__":
    unittest.main()
