"""A99, Worm, 20 Dec 2026: a price check on a rare Breach Ring showed "the trade site refused the search:
<!DOCTYPE html>..." The trade site had sent a web page, not JSON. The card and the status bar show one plain line,
never the page's code; the site's own JSON reason still shows as before."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import app as A  # noqa: E402

PAGE = ("403 for POST https://www.pathofexile.com/api/trade2/search/poe2/x  | server said: "
        "'<!DOCTYPE html>\\n<!--[if lt IE 7]> <html class=\"no-js ie6 oldie\" lang=\"en-US\"> <![endif]-->'")
JSON2 = ("400 for POST https://www.pathofexile.com/api/trade2/search/poe2/x  | server said: "
         "'{\"error\":{\"code\":2,\"message\":\"Query is too complex.\"}}'")
JSON3 = ("400 for POST https://www.pathofexile.com/api/trade2/search/poe2/x  | server said: "
         "'{\"error\":{\"code\":3,\"message\":\"Unknown item.\"}}'")


class Stub:
    def __init__(self):
        self.records = {1: {"src": "check"}}
        self.status_text, self.status_until = "", 0

    def update_row(self, rid):
        pass

    def refresh_detail_if_selected(self, rid):
        pass


class NoPageCode(unittest.TestCase):
    def run_error(self, msg, kind="price", rid=1):
        s = Stub()
        A.App.ev_error(s, kind, msg, rid)
        return s

    def test_web_page_one_plain_line(self):
        s = self.run_error(PAGE)
        self.assertEqual(s.records[1]["label"], A.TRADE_NO_ANSWER)
        self.assertNotIn("<", s.records[1]["label"])

    def test_json_reason_as_before(self):
        self.assertEqual(self.run_error(JSON3).records[1]["label"], "the trade site refused the search: Unknown item.")
        self.assertEqual(self.run_error(JSON2).records[1]["label"], "Too many filters for one search: untick a few mods.")

    def test_status_bar_never_shows_the_page(self):
        s = self.run_error(PAGE, kind="fetch", rid=None)
        self.assertNotIn("<", s.status_text)
        self.assertIn(A.TRADE_NO_ANSWER, s.status_text)

    def test_the_line_follows_the_rules(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
        import check_ui_text as C
        self.assertFalse(C.FILLER.search(A.TRADE_NO_ANSWER))
        self.assertNotIn("(", A.TRADE_NO_ANSWER)


if __name__ == "__main__":
    unittest.main()
