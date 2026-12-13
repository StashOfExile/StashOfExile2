"""One link checker for the app: https only, no user name, IP address, port or non-ASCII host, a length cap, and each
field's own allow list. The board keeps the same lists in board/src/linkallow.js.

    python3.12 -m unittest tests.test_links"""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2.core import linkallow as LA  # noqa: E402  the path is set first
from soe2.core import links as LK  # noqa: E402  the path is set first

# The forum's hosts come from the allow list itself, so its name is spelled only there.
FORUM = sorted(LA.FIELDS["source"]["hosts"], key=len)
MAIN, SUBS = FORUM[0], FORUM[1:]


class Basics(unittest.TestCase):
    def test_a_plain_https_link_passes(self):
        self.assertEqual(LK.check("https://maxroll.gg/poe2/farming", "source"), LK.OK)
        self.assertTrue(LK.ok("https://maxroll.gg/poe2/farming", "source"))

    def test_https_only(self):
        for u in ("http://maxroll.gg/x", "ftp://maxroll.gg/", "javascript:alert(1)", "data:text/html,hi",
                  "file:///C:/x", "//maxroll.gg/", "maxroll.gg/x"):
            self.assertEqual(LK.check(u, "source"), LK.R_HTTPS, u)

    def test_no_user_part(self):
        for u in ("https://user:pw@maxroll.gg/", "https://poe.ninja@evil.com/", "https://@maxroll.gg/"):
            self.assertEqual(LK.check(u, "source"), LK.R_USER, u)

    def test_no_ip_address(self):
        for u in ("https://1.2.3.4/", "https://[::1]/", "https://3232235777/", "https://0x7f.0.0.1/"):
            self.assertEqual(LK.check(u, "event"), LK.R_IP, u)

    def test_no_port(self):
        self.assertEqual(LK.check("https://maxroll.gg:8080/", "source"), LK.R_PORT)
        self.assertEqual(LK.check("https://maxroll.gg:443/", "source"), LK.R_PORT)

    def test_plain_ascii_hosts_only(self):
        for u in ("https://xn--maxrll-wxa.gg/", "https://www.xn--yutube-wqf.com/", "https://mаxroll.gg/",
                  "https://exa_mple.com/", "https://-bad.com/"):
            self.assertEqual(LK.check(u, "event"), LK.R_HOST, u)

    def test_spaces_and_backslashes_are_not_links(self):
        for u in ("https://maxroll.gg/a b", "https://maxroll.gg\\@evil.com/", "https://maxroll.gg/\n", "", None, 5,
                  "https://", "https:///maxroll.gg"):
            self.assertNotEqual(LK.check(u, "source"), LK.OK, repr(u))

    def test_length_cap(self):
        long = "https://maxroll.gg/" + "a" * 400
        self.assertEqual(LK.check(long, "source"), LK.R_LONG)
        self.assertEqual(LK.check("https://example.com/" + "a" * 5000, "event"), LK.R_LONG)

    def test_trailing_dot_host(self):
        self.assertEqual(LK.check("https://maxroll.gg./x", "source"), LK.OK)

    def test_unknown_field_refuses(self):
        self.assertEqual(LK.check("https://maxroll.gg/", "nowhere"), LK.R_SITE)

    def test_host_of(self):
        self.assertEqual(LK.host_of("https://WWW.YouTube.com/watch?v=1"), "www.youtube.com")
        self.assertEqual(LK.host_of("https://maxroll.gg./x"), "maxroll.gg")
        self.assertEqual(LK.host_of("not a link"), "")


class Source(unittest.TestCase):
    def test_listed_sites_and_subdomains(self):
        for u in ("https://www.youtube.com/watch?v=abc", "https://m.youtube.com/x", "https://poe2db.tw/us/Abyss",
                  "https://MAXROLL.GG/poe2"):
            self.assertEqual(LK.check(u, "source"), LK.OK, u)

    def test_other_sites(self):
        for u in ("https://example.com/", "https://maxroll.gg.evil.com/", "https://evilmaxroll.gg/", "https://bit.ly/x"):
            self.assertEqual(LK.check(u, "source"), LK.R_SITE, u)

    def test_the_forum_takes_only_its_game_boards(self):
        self.assertEqual(len(FORUM), 3)
        for h in FORUM:
            for path in ("/r/pathofexile2", "/r/pathofexile2/", "/r/PathOfExile2/comments/abc/title/",
                         "/r/pathofexilebuilds/x", "/r/pathof", "/R/PATHOFEXILE2?x=1", "/r/pathofexile2#top"):
                self.assertEqual(LK.check(f"https://{h}{path}", "source"), LK.OK, h + path)
            for path in ("", "/", "/r/poe2", "/r/pathofexile2foo", "/r/pathof2", "/r/pathof-x", "/user/x",
                         "/r/other/r/pathofexile2", "/r/pathofexile2x/"):
                self.assertEqual(LK.check(f"https://{h}{path}", "source"), LK.R_SITE, h + path)

    def test_the_forum_has_no_other_subdomains(self):
        for u in (f"https://np.{MAIN}/r/pathofexile2", f"https://evil{MAIN}/r/pathofexile2",
                  f"https://{MAIN}.evil.com/r/pathofexile2"):
            self.assertEqual(LK.check(u, "source"), LK.R_SITE, u)

    def test_the_forum_https_only(self):
        self.assertEqual(LK.check(f"http://{MAIN}/r/pathofexile2", "source"), LK.R_HTTPS)

    def test_the_forum_hosts_are_its_main_domain_and_www_and_old(self):
        self.assertEqual(sorted(SUBS), sorted(["www." + MAIN, "old." + MAIN]))


class OtherFields(unittest.TestCase):
    def test_trade(self):
        self.assertEqual(LK.check("https://www.pathofexile.com/trade2/search/poe2/Standard/Ab3dE5fG", "trade"), LK.OK)
        self.assertEqual(LK.check("https://pathofexile.com/trade/search/poe2/Standard/Ab3", "trade"), LK.OK)
        self.assertEqual(LK.check("https://evil.com/trade2/search/poe2/Standard/Ab3", "trade"), LK.R_SITE)
        self.assertEqual(LK.check("https://www.pathofexile.com/forum/view-thread/1", "trade"), LK.R_SITE)
        self.assertEqual(LK.check("https://www.pathofexile.com/trade2/search/poe2/S/" + "H" * 3000, "trade"), LK.OK)

    def test_news(self):
        for u in ("https://store.steampowered.com/news/app/2694490/view/1", "https://steamcommunity.com/games/x",
                  "https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1",
                  "https://pathofexile2.com/community/patch-notes"):
            self.assertEqual(LK.check(u, "news"), LK.OK, u)
        for u in ("https://example.com/x", "https://evil.akamaihd.net/news/x", "https://steamstore-a.akamaihd.net/x"):
            self.assertEqual(LK.check(u, "news"), LK.R_SITE, u)

    def test_event_takes_any_site_with_the_basic_rules(self):
        self.assertEqual(LK.check("https://example.com/race", "event"), LK.OK)
        self.assertEqual(LK.check("http://example.com/race", "event"), LK.R_HTTPS)


class Text(unittest.TestCase):
    def test_find(self):
        self.assertEqual(LK.find("a https://maxroll.gg/x b https://youtu.be/y"), ["https://maxroll.gg/x", "https://youtu.be/y"])

    def test_text_ok(self):
        self.assertTrue(LK.text_ok("", "source"))
        self.assertTrue(LK.text_ok("By Krakenbul", "source"))
        self.assertTrue(LK.text_ok("https://www.youtube.com/watch?v=abc Krakenbul", "source"))
        self.assertTrue(LK.text_ok(f"https://old.{MAIN}/r/pathofexile2/comments/x a post", "source"))
        self.assertFalse(LK.text_ok("https://maxroll.gg/x and https://evil.com/y", "source"))
        self.assertFalse(LK.text_ok("see www.evil.com/x", "source"))
        self.assertFalse(LK.text_ok("see evil.com/free-currency", "source"))
        self.assertFalse(LK.text_ok("maxroll.gg/poe2/x", "source"))

    def test_a_number_is_not_a_link(self):
        self.assertTrue(LK.text_ok("costs 1.5 div, 2.0x faster", "source"))


class Box(unittest.TestCase):
    def test_a_source_box_checks_every_link_in_its_line(self):
        self.assertEqual(LK.check_box("https://www.youtube.com/watch?v=abc GimmickNL's guide", "source"), LK.OK)
        self.assertEqual(LK.check_box("GimmickNL's guide", "source"), LK.OK)
        self.assertEqual(LK.check_box("https://maxroll.gg/x https://evil.com/y", "source"),
                         "Only links from known Path of Exile sites or YouTube.")
        self.assertEqual(LK.check_box("https://evil.com/trade2/search/poe2/Standard/Ab3", "trade"), LK.R_SITE)
        self.assertEqual(LK.check_box("http://maxroll.gg/x by me", "source"), LK.R_HTTPS)

    def test_other_boxes_take_one_link(self):
        self.assertEqual(LK.check_box(" https://example.com/race ", "event"), LK.OK)
        self.assertEqual(LK.check_box("https://example.com/race and more", "event"), LK.R_BAD)


class Shim(unittest.TestCase):
    def test_sourcelinks_reads_the_same_lists(self):
        from soe2.core import sourcelinks as SL
        self.assertEqual(tuple(SL.DOMAINS), tuple(LA.FIELDS["source"]["domains"]))
        self.assertTrue(SL.link_ok(f"https://www.{MAIN}/r/pathofexile2/x"))
        self.assertFalse(SL.link_ok(f"https://www.{MAIN}/r/other"))


class BoardMatches(unittest.TestCase):
    def test_the_board_lists_the_same_sites(self):
        with open(os.path.join(ROOT, "board", "src", "linkallow.js"), encoding="utf-8") as f:
            js = f.read()
        start = js.index("export const FIELDS = ") + len("export const FIELDS = ")
        end = js.index(";\n// end FIELDS")
        self.assertEqual(json.loads(js[start:end]), LA.FIELDS)

    def test_the_board_has_the_same_basic_rules(self):
        with open(os.path.join(ROOT, "board", "src", "links.js"), encoding="utf-8") as f:
            js = f.read()
        for name in ("R_HTTPS", "R_USER", "R_IP", "R_PORT", "R_HOST", "R_LONG", "R_SITE", "MAX_LEN"):
            want = getattr(LK, name)
            self.assertIn(f"export const {name} = {json.dumps(want)};", js, name)


if __name__ == "__main__":
    unittest.main()
