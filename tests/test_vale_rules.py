"""Each Vale rule in .vale/styles/SoE2 catches its fail example and passes its pass example.
Needs the vale program; without it the test says so and skips. CI installs it."""
import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES = os.path.join(ROOT, "tests", "vale")
VALE = shutil.which("vale")


def alerts(path, rule):
    out = subprocess.run([VALE, "--config", os.path.join(ROOT, ".vale.ini"), "--minAlertLevel", "suggestion",
                          "--output", "JSON", path], capture_output=True, text=True, cwd=ROOT)
    found = json.loads(out.stdout or "{}")
    return [a for f in found.values() for a in f if a.get("Check") == f"SoE2.{rule}"]


@unittest.skipUnless(VALE, "vale is not installed here")
class ValeRules(unittest.TestCase):
    def test_every_rule_has_its_examples(self):
        rules = sorted(f[:-4] for f in os.listdir(os.path.join(ROOT, ".vale", "styles", "SoE2")) if f.endswith(".yml"))
        self.assertEqual(rules, sorted(os.listdir(CASES)))

    def test_each_rule(self):
        for rule in sorted(os.listdir(CASES)):
            with self.subTest(rule=rule):
                self.assertEqual(alerts(os.path.join(CASES, rule, "pass.md"), rule), [], f"{rule} pass")
                self.assertNotEqual(alerts(os.path.join(CASES, rule, "fail.md"), rule), [], f"{rule} fail")


if __name__ == "__main__":
    unittest.main()
