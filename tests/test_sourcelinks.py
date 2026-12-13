"""Farming Strategies: a strat's Source takes links from known Path of Exile sites only. Plain text, such as the
author's name, stays allowed; any link in it must pass the allow list.

    python3.12 -m unittest tests.test_sourcelinks"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2.core import sourcelinks as SL  # noqa: E402  the path is set first


class Allowed(unittest.TestCase):
    def test_listed_sites_and_their_subdomains_pass(self):
        for u in ("https://mobalytics.gg/poe-2/builds/x", "https://maxroll.gg/poe2/farming/abyss",
                  "https://www.youtube.com/watch?v=abc", "https://youtu.be/abc", "https://m.youtube.com/watch?v=1",
                  "https://www.pathofexile.com/forum/view-thread/1", "https://pathofexile2.com/",
                  "https://poe2db.tw/us/Abyss", "https://poe.ninja/poe2/economy", "https://pathofbuilding.community/",
                  "https://www.twitch.tv/someone", "https://MAXROLL.GG/poe2", "https://maxroll.gg."):
            self.assertTrue(SL.link_ok(u), u)

    def test_other_sites_fail(self):
        for u in ("https://example.com/", "https://maxroll.gg.evil.com/", "https://evilmaxroll.gg/",
                  "https://youtube.com.example.net/x", "https://notpoe.ninja/", "https://poe.ninja@evil.com/",
                  "https://user:pw@maxroll.gg/", "https://1.2.3.4/", "https://[::1]/", "https://3232235777/",
                  "https://xn--maxrll-wxa.gg/", "https://www.xn--yutube-wqf.com/", "https://maxroll.gg:8080/",
                  "https://mаxroll.gg/", "https://bit.ly/abc", "", "https://", "https:///maxroll.gg"):
            self.assertFalse(SL.link_ok(u), u)

    def test_http_and_other_schemes_fail(self):
        for u in ("http://maxroll.gg/poe2", "javascript:alert(1)", "file:///C:/x", "ftp://maxroll.gg/",
                  "data:text/html,hi", "//maxroll.gg/"):
            self.assertFalse(SL.link_ok(u), u)

    def test_the_blocked_guide_sites_are_never_listed(self):
        self.assertFalse(any("game" in d and d[4:5].isdigit() for d in SL.DOMAINS))
        self.assertNotIn("fextralife.com", SL.DOMAINS)       # never a source: tools/check_rmt.py


class SourceText(unittest.TestCase):
    def test_plain_text_passes(self):
        self.assertTrue(SL.source_ok(""))
        self.assertTrue(SL.source_ok("By Krakenbul"))

    def test_a_good_link_with_an_author_passes(self):
        self.assertTrue(SL.source_ok("https://www.youtube.com/watch?v=abc Krakenbul"))

    def test_any_bad_link_fails(self):
        self.assertFalse(SL.source_ok("https://maxroll.gg/x and https://evil.com/y"))
        self.assertFalse(SL.source_ok("Krakenbul http://youtube.com/watch"))
        self.assertFalse(SL.source_ok("see www.evil.com/x"))
        self.assertFalse(SL.source_ok("see evil.com/free-currency"))

    def test_a_bare_known_domain_without_https_fails(self):
        self.assertFalse(SL.source_ok("maxroll.gg/poe2/x"))

    def test_links_lists_each_link(self):
        self.assertEqual(SL.links("a https://maxroll.gg/x b https://youtu.be/y"), ["https://maxroll.gg/x", "https://youtu.be/y"])

    def test_the_message(self):
        self.assertEqual(SL.MESSAGE, "Only links from known Path of Exile sites or YouTube.")


if __name__ == "__main__":
    unittest.main()
