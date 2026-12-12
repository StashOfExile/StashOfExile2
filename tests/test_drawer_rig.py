"""The Drawer rig, tools/test_drawer.py, runs with every test run. It was never part of the run before 9 Dec 2026.

KNOWN lists a failing rig test with the reason it waits. Anything else that fails, fails this test. A KNOWN test that
passes again fails too, so its line gets removed."""
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KNOWN = {"T7": "the update splash brings the window forward itself; fix waits until after launch, owner 8 Dec 2026",
         "T3": "the Drawer starts as a Full window in the rig since the handle change 3856091; Roadmap n20261212j, "
               "to check on the owner's PC, 12 Dec 2026",
         "T9b": "same cause as T3: after Setup the Drawer doesn't take over in the rig; Roadmap n20261212j, 12 Dec 2026"}


@unittest.skipUnless(sys.platform.startswith("linux") and shutil.which("Xvfb"), "needs Linux and Xvfb")
class DrawerRig(unittest.TestCase):
    def test_the_rig(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "test_drawer.py")], cwd=ROOT,
                           capture_output=True, text=True, timeout=900)
        rows = {name: word for word, name in re.findall(r"^(PASS|FAIL|TODO)\s+(\S+)", r.stdout, re.M)}
        self.assertTrue(rows, "the rig printed no results: " + (r.stdout + r.stderr)[-400:])
        failed = sorted(n for n, w in rows.items() if w == "FAIL")
        self.assertEqual([n for n in failed if n not in KNOWN], [], r.stdout[-1500:])
        self.assertEqual([n for n in KNOWN if rows.get(n) == "PASS"], [], "a KNOWN test passes: remove its line")


if __name__ == "__main__":
    unittest.main()
