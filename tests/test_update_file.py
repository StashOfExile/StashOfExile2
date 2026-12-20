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


class FreeSpace(unittest.TestCase):
    """n20261214k, 14 Dec: a full disk can leave a broken update that fails before the app starts. The update checks
    free space first, where it downloads and where the one-file app unpacks, and downloads nothing when short."""
    MB = 1 << 20

    def disk(self, free_by_dir):
        Usage = type("Usage", (), {})

        def usage(path):
            u = Usage()
            u.free = free_by_dir.get(os.path.normcase(os.path.abspath(path)), 10 ** 12)
            return u
        return usage

    def test_enough_space_is_no_problem(self):
        self.assertIsNone(U.space_short({"size": 80 * self.MB, "name": "a.exe"}, "/d/u.exe", temp="/t",
                                        usage=self.disk({})))

    def test_short_where_it_downloads(self):
        d = os.path.normcase(os.path.abspath("/d"))
        got = U.space_short({"size": 80 * self.MB, "name": "a.exe"}, "/d/u.exe", temp="/t",
                            usage=self.disk({d: 100 * self.MB}))
        self.assertEqual((got["need"], got["free"]), (160, 100))
        self.assertEqual(got["where"], d)

    def test_short_where_the_app_unpacks(self):
        t = os.path.normcase(os.path.abspath("/t"))
        got = U.space_short({"size": 80 * self.MB, "name": "a.exe"}, "/d/u.exe", temp="/t",
                            usage=self.disk({t: 50 * self.MB}))
        self.assertEqual((got["need"], got["free"], got["where"]), (240, 50, t))

    def test_a_linux_archive_needs_no_unpack_room(self):
        t = os.path.normcase(os.path.abspath("/t"))
        self.assertIsNone(U.space_short({"size": 80 * self.MB, "name": "a-linux.tar.gz"}, "/d/a.tar.gz", temp="/t",
                                        usage=self.disk({t: 1})))

    def test_an_unreadable_disk_does_not_block(self):
        def broken(_path):
            raise OSError("no such drive")
        self.assertIsNone(U.space_short({"size": 80 * self.MB, "name": "a.exe"}, "/d/u.exe", temp="/t", usage=broken))

    def test_download_stops_before_it_starts_when_short(self):
        called = []
        dest = os.path.join(tempfile.mkdtemp(), "u.exe")
        here = os.path.normcase(os.path.abspath(os.path.dirname(dest)))
        asset = {"browser_download_url": f"https://github.com/{U.REPO}/releases/download/v9/u.exe",
                 "size": 80 * self.MB, "name": "u.exe", "digest": "sha256:" + "0" * 64}
        with mock.patch("requests.get", lambda *a, **k: called.append(1) or Resp()), \
                mock.patch.object(U, "_disk_usage", self.disk({here: 10 * self.MB})):
            ok, msg, verified = U.download_asset(asset, dest)
        self.assertEqual((ok, verified, called), (False, False, []))
        self.assertEqual(msg, U.SPACE_SHORT.format(need=160, where=here, free=10))
        self.assertFalse(os.path.exists(dest))


if __name__ == "__main__":
    unittest.main()
