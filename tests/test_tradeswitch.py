"""One switch for every install (owner, 8 Dec 2026): the board's word turns trade site requests off and on."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import net                      # noqa: E402
from soe2.online import tradeswitch as TS  # noqa: E402


class Switch(unittest.TestCase):
    def setUp(self):
        TS.reset()
        self.addCleanup(TS.reset)

    def test_starts_on_and_takes_the_boards_word(self):
        self.assertFalse(TS.off())
        TS.heard({"X-SOE2-Trade": "off"})
        self.assertTrue(TS.off())
        TS.heard({})                                  # the board said nothing: nothing changes
        TS.heard(None)
        TS.heard({"X-SOE2-Trade": "maybe"})
        self.assertTrue(TS.off())
        TS.heard({"X-SOE2-Trade": "on"})
        self.assertFalse(TS.off())

    def test_off_sends_nothing_to_the_trade_site(self):
        TS.heard({"X-SOE2-Trade": "off"})
        said = []
        with mock.patch.object(net.requests, "request") as req, mock.patch.object(net, "STATUS", said.append):
            for url in ("https://www.pathofexile.com/api/trade2/search/poe2/Standard",
                        "https://www.pathofexile.com/api/trade2/fetch/abc",
                        "https://www.pathofexile.com/api/trade2/data/items"):
                with self.assertRaises(net.TradeOff):
                    net.call("POST", url, json={})
            self.assertEqual(req.call_count, 0, "nothing was sent")
        self.assertEqual(set(said), {TS.OFF_TEXT})
        self.assertTrue(issubclass(net.TradeOff, net.RateLimited), "shown where a wait is shown; never retried")

    def test_only_the_trade_site(self):
        self.assertTrue(net.trade_site("https://www.pathofexile.com/api/trade2/search/poe2/x"))
        self.assertFalse(net.trade_site("https://poe.ninja/poe2/api/economy/leagues"))
        self.assertFalse(net.trade_site("https://example.org/?next=pathofexile.com"))
        self.assertFalse(net.trade_site("https://pathofexile.com.example.org/api/trade2/search"))
        self.assertFalse(net.trade_site("https://example.org/pathofexile.com/x"))

    def test_the_word_rides_on_board_answers(self):
        from soe2 import ninja
        ninja.forget()
        self.addCleanup(ninja.forget)
        r = mock.Mock(status_code=200, headers={"X-SOE2-Trade": "off"})
        with mock.patch.object(ninja, "bases", lambda: ["https://board.example/ninja"]), \
                mock.patch.object(ninja.requests, "get", return_value=r):
            ninja.get("/poe2/api/economy/leagues")
        self.assertTrue(TS.off())
        direct = mock.Mock(status_code=200, headers={"X-SOE2-Trade": "on"})
        ninja.forget()
        with mock.patch.object(ninja, "bases", lambda: ["https://elsewhere.example"]), \
                mock.patch.object(ninja.requests, "get", return_value=direct):
            ninja.get("/poe2/api/economy/leagues")
        self.assertTrue(TS.off(), "only the board's own answer counts, never another site's")

    def test_one_line_no_parenthesis(self):
        self.assertNotIn("(", TS.OFF_TEXT)
        self.assertLessEqual(len(TS.OFF_TEXT.split()), 15)


if __name__ == "__main__":
    unittest.main()
