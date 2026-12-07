"""Linux desktop-shortcut socket setup."""
import os
import stat
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import linkeys as LK                           # noqa: E402


@unittest.skipUnless(hasattr(os, "getuid"), "Linux and macOS only")
class SocketSetup(unittest.TestCase):
    def test_socket_file_mode(self):
        d = tempfile.mkdtemp()
        os.chmod(d, 0o700)
        path = os.path.join(d, "s.sock")
        seen = []
        real_bind = LK.socket.socket.bind

        def bind(sock, p):
            real_bind(sock, p)
            seen.append(stat.S_IMODE(os.stat(p).st_mode))
        k = LK.SocketKeys(mock.Mock(), path)
        with mock.patch.object(LK.socket.socket, "bind", bind):
            self.assertEqual(k.open(), "")
        k.srv.close()
        self.assertEqual(seen, [0o600])

    def test_socket_folder_check(self):
        d = tempfile.mkdtemp()
        os.chmod(d, 0o777)
        k = LK.SocketKeys(mock.Mock(), os.path.join(d, "s.sock"))
        self.assertIn("closed to other users", k.open())
        self.assertIsNone(k.srv)


if __name__ == "__main__":
    unittest.main()
