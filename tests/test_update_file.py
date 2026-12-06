"""An update's file installs only when it matches GitHub's checksum."""
import hashlib
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import updates as U                             # noqa: E402

BODY = b"MZ" + b"x" * 100


class Resp:
    status_code = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def iter_content(self, n):
        yield BODY


class UpdateFile(unittest.TestCase):
    def get(self, asset):
        dest = os.path.join(tempfile.mkdtemp(), "u.exe")
        with mock.patch("requests.get", lambda *a, **k: Resp()):
            return U.download_asset(asset, dest), dest

    def asset(self, **kw):
        return dict({"browser_download_url": f"https://github.com/{U.REPO}/releases/download/v9/u.exe",
                     "size": len(BODY)}, **kw)

    def test_matching_checksum_installs(self):
        (ok, _msg, verified), _d = self.get(self.asset(digest="sha256:" + hashlib.sha256(BODY).hexdigest()))
        self.assertTrue(ok and verified)

    def test_no_checksum_is_refused(self):
        (ok, msg, _v), dest = self.get(self.asset())
        self.assertFalse(ok)
        self.assertIn(U.NO_CHECKSUM, msg)
        self.assertFalse(os.path.exists(dest))

    def test_has_checksum(self):
        self.assertTrue(U.has_checksum({"digest": "sha256:" + "a" * 64}))
        self.assertFalse(U.has_checksum({"digest": ""}))
        self.assertFalse(U.has_checksum(None))

    def test_wrong_checksum_is_refused(self):
        (ok, _msg, _v), _d = self.get(self.asset(digest="sha256:" + "0" * 64))
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()
