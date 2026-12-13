"""Pretrip item 14: only a bandit finding the base didn't have is red; a tool that can't run is yellow."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import pretrip_items as I  # noqa: E402
import pretrip_deps as SE  # noqa: E402


class Item14(unittest.TestCase):
    def b(self):
        return I.Branch(name="x", ref="x", path="/r", head="h", base="b")

    def test_old_finding_is_green(self):
        with mock.patch.object(SE, "new_findings", return_value=[]), mock.patch.object(SE, "audit", return_value=([], None)):
            self.assertIs(SE.item14([self.b()]).ok, True)

    def test_new_finding_is_red(self):
        f = [("soe2/a.py", "B602", "subprocess.run(x, shell=True)")]
        with mock.patch.object(SE, "new_findings", return_value=f), mock.patch.object(SE, "audit", return_value=([], None)):
            it = SE.item14([self.b()])
        self.assertIs(it.ok, False)
        self.assertIn("B602", it.line)

    def test_known_hole_is_red(self):
        with mock.patch.object(SE, "new_findings", return_value=[]), \
                mock.patch.object(SE, "audit", return_value=(["pillow 1.0: GHSA-x"], None)):
            self.assertIs(SE.item14([self.b()]).ok, False)

    def test_tool_missing_is_yellow(self):
        with mock.patch.object(SE, "new_findings", return_value=None), \
                mock.patch.object(SE, "audit", return_value=(None, "no answer")):
            self.assertIsNone(SE.item14([self.b()]).ok)

    def test_new_findings_compares_with_the_base(self):
        b = self.b()
        calls = iter([{("a.py", "B602", "x")}, {("a.py", "B602", "x"), ("a.py", "B108", "y")}])
        with mock.patch.object(I, "changed_paths", return_value=["a.py"]), mock.patch("os.path.exists", return_value=True), \
                mock.patch.object(SE, "_bandit", side_effect=lambda p: next(calls)), \
                mock.patch.object(SE, "_base_copy", return_value=["a.py"]):
            self.assertEqual(SE.new_findings(b), [])


if __name__ == "__main__":
    unittest.main()
