"""n20261202zh: tools/check_hosts.py fails when the app's code or bundled data names an internet address that is not
on its allowlist, and passes on the app as it is."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import check_hosts as CH                                  # noqa: E402


class CheckHosts(unittest.TestCase):
    def test_the_app_passes(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "check_hosts.py")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_planted_address_fails(self):
        d = tempfile.mkdtemp(prefix="hosts")
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, "soe2", "online"))
        os.makedirs(os.path.join(d, "data"))
        with open(os.path.join(d, "soe2", "online", "x.py"), "w", encoding="utf-8") as f:
            f.write('import requests\nrequests.get("https://evil.example.org/collect")\n'
                    'OK = "https://poe.ninja/api"\n')
        with open(os.path.join(d, "data", "y.json"), "w", encoding="utf-8") as f:
            f.write('{"a": "http://tracker.example.net/p"}')
        bad = CH.scan(d)
        self.assertEqual(sorted(h for _w, h in bad), ["evil.example.org", "tracker.example.net"])
        self.assertEqual(CH.main(d), 1)

    def test_a_subdomain_of_an_allowed_site_is_not_allowed_by_itself(self):
        self.assertTrue(CH.allowed("www.pathofexile.com"))
        self.assertTrue(CH.allowed("POE.NINJA"))
        self.assertFalse(CH.allowed("poe.ninja.evil.example"))
        self.assertFalse(CH.allowed("evilpoe.ninja"))
        self.assertFalse(CH.allowed("x.soe2-board.stashofexile2.workers.dev"))

    def test_placeholders_and_local_addresses_are_not_hosts(self):
        self.assertEqual(CH.hosts('"https://host/path?q#f" http://localhost:8787 http://127.0.0.1/ https://example.com'),
                         [])

    def test_a_listed_host_nothing_uses_fails(self):
        from unittest import mock
        with mock.patch.dict(CH.ALLOWED, {"old.gone.example.io": "browser: a page the app no longer links"}):
            self.assertIn(("ALLOWED, used nowhere", "old.gone.example.io"), CH.scan())

    def test_every_allowed_host_says_why(self):
        for host, why in CH.ALLOWED.items():
            self.assertTrue(why.strip(), host)
            self.assertEqual(host, host.lower())


if __name__ == "__main__":
    unittest.main()
