"""The Linux AppImage: the update folder is writable, the update check picks the right file, and the swap."""
import hashlib
import os
import stat
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import config as CFG                            # noqa: E402 - after the sys.path line
from soe2 import updates as U                             # noqa: E402 - after the sys.path line
from soe2.core import appimage as AI                      # noqa: E402 - after the sys.path line

BODY = b"\x7fELF" + b"x" * 100
URL = f"https://github.com/{U.REPO}/releases/download/v3.4.13/"
NAMES = ("StashOfExile2.exe", "StashOfExile2-3.4.13-linux.tar.gz", "StashOfExile2-3.4.13-x86_64.AppImage",
         "SHA256SUMS", "SHA256SUMS-appimage.txt")


def release(tag="v3.4.13", names=NAMES):
    return {"tag_name": tag, "assets": [{"name": n, "browser_download_url": URL + n} for n in names]}


class Mount:
    """An AppImage-like layout: Apps/StashOfExile2.AppImage, and a read-only mount with the app inside."""

    def __init__(self):
        self.top = tempfile.mkdtemp()
        self.apps = os.path.join(self.top, "Apps")
        self.mount = os.path.join(self.top, ".mount_StashOabc")
        self.exe = os.path.join(self.mount, "usr", "lib", "StashOfExile2", "StashOfExile2")
        os.makedirs(os.path.dirname(self.exe))
        os.makedirs(self.apps)
        self.image = os.path.join(self.apps, "StashOfExile2-3.4.12-x86_64.AppImage")
        for p in (self.exe, self.image):
            with open(p, "wb") as f:
                f.write(b"\x7fELF old")
        for d, _dirs, _files in os.walk(self.mount):
            os.chmod(d, 0o555)
        self.env = {"APPIMAGE": self.image, "APPDIR": self.mount}

    def close(self):
        for d, _dirs, _files in os.walk(self.mount):
            os.chmod(d, 0o755)


class Resp:
    status_code = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def iter_content(self, n):
        yield BODY


class RunningFile(unittest.TestCase):
    def setUp(self):
        self.m = Mount()
        self.addCleanup(self.m.close)

    def test_from_inside_the_mount_the_app_folder_is_the_appimage_folder(self):
        got = CFG.find_app_dir(frozen=True, exe=self.m.exe, env=self.m.env)
        self.assertEqual(got, self.m.apps)
        self.assertNotIn(".mount_", got)
        self.assertTrue(os.access(got, os.W_OK))

    def test_the_mount_itself_is_read_only(self):
        self.assertFalse(os.stat(os.path.dirname(self.m.exe)).st_mode & stat.S_IWUSR)

    def test_a_leftover_variable_never_counts(self):
        other = os.path.join(self.m.top, "elsewhere", "StashOfExile2")
        self.assertIsNone(AI.running_file(True, other, self.m.env))
        self.assertEqual(CFG.find_app_dir(frozen=True, exe=other, env=self.m.env), os.path.dirname(other))

    def test_not_frozen_or_no_variable_is_not_an_appimage(self):
        self.assertIsNone(AI.running_file(False, self.m.exe, self.m.env))
        self.assertIsNone(AI.running_file(True, self.m.exe, {}))
        self.assertEqual(CFG.find_app_dir(frozen=True, exe=self.m.exe, env={}), os.path.dirname(self.m.exe))

    def test_the_update_downloads_next_to_the_appimage_and_swaps_in(self):
        image = AI.running_file(True, self.m.exe, self.m.env)
        dest = U.appimage_dest(image)
        self.assertEqual(os.path.dirname(dest), self.m.apps)
        asset = {"name": NAMES[2], "browser_download_url": URL + NAMES[2], "size": len(BODY),
                 "digest": "sha256:" + hashlib.sha256(BODY).hexdigest()}
        with mock.patch("requests.get", lambda *a, **k: Resp()):
            ok, msg, verified = U.download_asset(asset, dest)
        self.assertTrue(ok and verified, msg)
        self.assertIsNone(AI.install(dest, image))
        self.assertFalse(os.path.exists(dest))
        with open(image, "rb") as f:
            self.assertEqual(f.read(), BODY)
        self.assertTrue(os.stat(image).st_mode & stat.S_IXUSR)

    def test_a_file_that_is_not_a_linux_program_is_refused(self):
        dest = U.appimage_dest(self.m.image)
        body = b"MZ" + b"x" * 10
        asset = {"name": NAMES[2], "browser_download_url": URL + NAMES[2], "size": len(body),
                 "digest": "sha256:" + hashlib.sha256(body).hexdigest()}

        class Bad(Resp):
            def iter_content(self, n):
                yield body
        with mock.patch("requests.get", lambda *a, **k: Bad()):
            ok, msg, _v = U.download_asset(asset, dest)
        self.assertFalse(ok)
        self.assertIn("not a Linux program", msg)
        self.assertFalse(os.path.exists(dest))

    def test_a_failed_swap_says_why_and_keeps_the_old_file(self):
        why = AI.install(os.path.join(self.m.apps, "missing.new"), self.m.image)
        self.assertIn("FileNotFoundError", why)
        with open(self.m.image, "rb") as f:
            self.assertEqual(f.read(), b"\x7fELF old")

    def test_selftest_line(self):
        line = U.selftest_line(image=self.m.image)
        self.assertIn("update saves=True, AppImage install=True, update picks StashOfExile2-99.0.0-x86_64.AppImage", line)
        self.assertEqual(os.listdir(self.m.apps), [os.path.basename(self.m.image)])


class AssetChoice(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(U.sys, "platform", "linux")
        p.start()
        self.addCleanup(p.stop)

    def test_an_appimage_install_picks_the_appimage(self):
        self.assertEqual(U.pick_asset(release(), frozen=True, image="/x/S.AppImage")["name"], NAMES[2])

    def test_a_tar_gz_install_keeps_the_tar_gz(self):
        self.assertEqual(U.pick_asset(release(), frozen=True, image=False)["name"], NAMES[1])

    def test_no_appimage_on_the_release_means_no_download(self):
        rel = release(names=NAMES[:2])
        self.assertIsNone(U.pick_asset(rel, frozen=True, image="/x/S.AppImage"))
        self.assertIsNone(U.newest_linux([rel], image="/x/S.AppImage"))

    def test_newest_release_with_this_install_s_file(self):
        rels = [release("v3.4.13"), release("v3.4.14", NAMES[:2]), {"tag_name": "v3.4.15-linux-preview", "prerelease": True}]
        self.assertEqual(U.newest_linux(rels, image="/x/S.AppImage")["tag_name"], "v3.4.13")
        self.assertEqual(U.newest_linux(rels, image=False)["tag_name"], "v3.4.15-linux-preview")

    def test_tar_gz_selftest_line(self):
        line = U.selftest_line(app_dir=tempfile.mkdtemp(), image=False)
        self.assertIn("update saves=True, AppImage install=False, update picks StashOfExile2-99.0.0-linux.tar.gz", line)


class ShortcutCommand(unittest.TestCase):
    """The --key command a desktop shortcut runs names the .AppImage file, never the mount that is gone next start."""

    def setUp(self):
        self.m = Mount()
        self.addCleanup(self.m.close)
        for p in (mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(sys, "executable", self.m.exe),
                  mock.patch.dict(os.environ, self.m.env)):
            p.start()
            self.addCleanup(p.stop)

    def test_key_command_names_the_appimage(self):
        from soe2 import linkeys as LK
        cmd = LK.key_command("F9")
        self.assertTrue(cmd.startswith(self.m.image), cmd)
        self.assertNotIn(".mount_", cmd)
        self.assertTrue(cmd.endswith("--key F9"))

    def test_writer_without_socat_names_the_appimage(self):
        from soe2 import linkeys as LK
        with mock.patch("shutil.which", lambda *_a, **_k: None):
            cmd = LK.writer("/tmp/x.sock")
        self.assertTrue(cmd.startswith(self.m.image), cmd)
        self.assertNotIn(".mount_", cmd)

    def test_a_folder_build_keeps_its_own_program(self):
        from soe2 import linkeys as LK
        with mock.patch.dict(os.environ, {"APPIMAGE": "", "APPDIR": ""}):
            self.assertTrue(LK.key_command("F9").startswith(self.m.exe))


if __name__ == "__main__":
    unittest.main()
