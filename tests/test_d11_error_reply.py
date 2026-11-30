"""d11 (owner, 2026-11-30): an error report never carries item text, a character name or a chat line - not in its
place, type, code places or the trade site's reply."""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("HOME", tempfile.mkdtemp(prefix="soe2-d11-"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import errorreports as ER


class SiteReply(unittest.TestCase):
    def test_known_reply_and_stat_id(self):
        self.assertEqual(ER.site_reply("Unknown stat provided: explicit.stat_3299347043"),
                         "Unknown stat provided: explicit.stat_3299347043")

    def test_item_text_after_a_colon_is_dropped(self):
        self.assertEqual(ER.site_reply("Unknown stat provided: Kaom's Heart"), "Unknown stat provided")

    def test_any_other_reply_is_other(self):
        for t in ("Kaom's Heart is not listed", "Player SomeName whispered you", "@From P1: hi there"):
            self.assertEqual(ER.site_reply(t), "other")

    def test_a_traceback_never_sends_its_message(self):
        head = "--- 2026-11-30 10:00:00  v3.4.0  [error]  pricecheck"
        body = ('Traceback (most recent call last):\n  File "x/pricecheck.py", line 12, in search\n'
                "ValueError: Rare Sirenscale Gloves from P1: hello")
        _w, it = ER.item(head, body)
        self.assertEqual((it["etype"], it["msg"]), ("ValueError", ""))
        self.assertNotIn("Sirenscale", repr(it))

    def test_net_entry_reply_goes_through_the_filter(self):
        head = "--- 2026-11-30 10:00:00  v3.4.0  [net]  HTTP 400 trade search"
        body = '/trade2/search  {"error":{"code":2,"message":"Unknown item: Kaom\'s Heart"}}'
        _w, it = ER.item(head, body)
        self.assertEqual(it["msg"], "other")


if __name__ == "__main__":
    unittest.main()
