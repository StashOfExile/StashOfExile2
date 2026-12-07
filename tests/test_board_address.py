"""The board's address."""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import board as B                               # noqa: E402
from soe2.config import SETTINGS                          # noqa: E402


class Address(unittest.TestCase):
    def test_board_address(self):
        self.assertTrue(B.BOARD_URL.startswith("https://"))
        with mock.patch.dict(os.environ, {"SOE2_TEST_BOARD": ""}), \
             mock.patch.dict(SETTINGS, {"board_url": "http://elsewhere.example"}):
            self.assertEqual(B.url(), B.BOARD_URL)

    def test_board_address_with_shared_data(self):
        from soe2 import moneymakers as MM
        with mock.patch.object(MM, "shared", return_value={"board_url": "http://elsewhere.example"}):
            self.assertEqual(B.url(), B.BOARD_URL)

    def test_saved_address_keeps_its_key(self):
        seen = {}

        class R:
            status_code = 200

            def json(self):
                return {"ok": True}

        def get(method, address, **kw):
            seen.update(address=address, auth=kw["headers"].get("Authorization"))
            return R()
        with mock.patch.dict(os.environ, {"SOE2_TEST_BOARD": "", "SOE2_NO_BOARD": ""}), \
             mock.patch.dict(SETTINGS, {"board_url": B.BOARD_URL + "/"}), \
             mock.patch.object(B, "load_json", return_value={"token": "saved-key", "user": {"name": "x"}}):
            ok, _ = B.call("GET", "/me", get=get)
        self.assertTrue(ok)
        self.assertEqual(seen, {"address": B.BOARD_URL + "/me", "auth": "Bearer saved-key"})

    def test_test_board(self):
        with mock.patch.dict(os.environ, {"SOE2_TEST_BOARD": "1"}), \
             mock.patch.dict(SETTINGS, {"board_url": "http://board.test/"}):
            self.assertEqual(B.url(), "http://board.test")


if __name__ == "__main__":
    unittest.main()
