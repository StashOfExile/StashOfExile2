"""The link safety scan: Cloudflare's malware-blocking DNS, asked about the site name only, answers kept for a day.
Off until the owner turns it on; while off, links typed into the app are held as not checked yet. No live network:
every request is a stand-in, and a real request fails the test.

    python3.12 -m unittest tests.test_linkscan"""
import os
import sys
import unittest
import urllib.request
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2.core import linkscan as LS  # noqa: E402  the path is set first

GOOD = {"Status": 0, "Answer": [{"type": 1, "data": "93.184.216.34"}]}
BAD = {"Status": 0, "Answer": [{"type": 1, "data": "0.0.0.0"}]}


def no_network(*_a, **_k):
    raise AssertionError("a test made a live request")


class Base(unittest.TestCase):
    def setUp(self):
        self.disk = {}
        self.saved = []
        p = [mock.patch.object(LS, "_load", lambda: dict(self.disk)),
             mock.patch.object(LS, "_save", lambda d: self.saved.append(d)),
             mock.patch.object(urllib.request, "urlopen", no_network)]
        for x in p:
            x.start()
            self.addCleanup(x.stop)
        LS.forget()
        self.addCleanup(LS.forget)
        self.asked = []

    def fetch(self, answers):
        def f(url):
            self.asked.append(url)
            host = url.split("name=", 1)[1].split("&", 1)[0]
            a = answers.get(host)
            if a == "down":
                raise OSError("offline")
            return a
        return f


class Answer(Base):
    def test_what_an_answer_means(self):
        self.assertEqual(LS.answer(GOOD), LS.SAFE)
        self.assertEqual(LS.answer(BAD), LS.BLOCKED)
        self.assertEqual(LS.answer({"Status": 0, "Answer": [{"type": 28, "data": "::"}]}), LS.BLOCKED)
        self.assertEqual(LS.answer(dict(GOOD, Comment=["EDE(17): Filtered"])), LS.BLOCKED)
        self.assertEqual(LS.answer({"Status": 2}), LS.UNKNOWN)
        self.assertEqual(LS.answer({"Status": 3}), LS.UNKNOWN)
        self.assertEqual(LS.answer({"Status": 0, "Answer": []}), LS.UNKNOWN)
        self.assertEqual(LS.answer({"Status": 0, "Answer": [{"type": 5, "data": "x.example."}]}), LS.UNKNOWN)
        self.assertEqual(LS.answer(None), LS.UNKNOWN)
        self.assertEqual(LS.answer("0.0.0.0"), LS.UNKNOWN)

    def test_only_the_site_name_is_sent(self):
        self.assertEqual(LS.ask("maxroll.gg", self.fetch({"maxroll.gg": GOOD})), LS.SAFE)
        self.assertEqual(self.asked, ["https://security.cloudflare-dns.com/dns-query?name=maxroll.gg&type=A"])

    def test_no_answer_is_unknown(self):
        self.assertEqual(LS.ask("down.example", self.fetch({"down.example": "down"})), LS.UNKNOWN)

    def test_the_real_request_asks_for_json_with_the_app_name(self):
        seen = {}
        env = mock.patch.dict(os.environ)           # urlopen is faked here, so the tests' no-network guard can step aside
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("SOE2_NO_BOARD", None)

        class R:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, n):
                return b'{"Status": 0, "Answer": [{"type": 1, "data": "1.2.3.4"}]}'

        def fake(req, timeout):
            seen.update(url=req.full_url, accept=req.get_header("Accept"), ua=req.get_header("User-agent"), t=timeout)
            return R()
        with mock.patch.object(urllib.request, "urlopen", fake):
            self.assertEqual(LS.ask("maxroll.gg"), LS.SAFE)
        self.assertEqual(seen["url"], LS.query_url("maxroll.gg"))
        self.assertEqual(seen["accept"], "application/dns-json")
        self.assertIn("StashOfExile2", seen["ua"])


class Off(Base):
    """The switch off: what the app did before the owner's privacy line went in."""
    def setUp(self):
        super().setUp()
        p = mock.patch.object(LS, "ON", False)
        p.start()
        self.addCleanup(p.stop)

    def test_on_since_the_privacy_line(self):
        self.assertTrue(LS.__dict__.get("ON") is False)   # patched here; see test_on_in_the_build below

    def test_off_a_link_from_before_works_and_nothing_is_asked(self):
        u = "https://maxroll.gg/poe2/x"
        self.assertEqual(LS.state(u, "source"), LS.OFF)
        self.assertTrue(LS.clickable(u, "source"))
        self.assertFalse(LS.want(u, "source", fetch=self.fetch({})))
        self.assertEqual(self.asked, [])

    def test_off_a_typed_link_is_held(self):
        u = "https://maxroll.gg/poe2/new"
        self.assertTrue(LS.hold(u))
        self.assertEqual(LS.state(u, "source"), LS.HELD)
        self.assertFalse(LS.clickable(u, "source"))
        self.assertFalse(LS.postable(u, "source"))
        self.assertEqual(self.saved[-1]["held"], [u])

    def test_held_survives_a_restart(self):
        u = "https://maxroll.gg/poe2/new"
        LS.hold(u)
        self.disk = self.saved[-1]
        LS.forget()
        self.assertTrue(LS.held(u))

    def test_a_link_that_fails_the_basic_check_is_never_clickable(self):
        self.assertEqual(LS.state("http://maxroll.gg/", "source"), LS.BAD)
        self.assertFalse(LS.clickable("https://evil.example/", "source"))


class Strats(Off):
    def test_a_held_source_is_not_posted(self):
        LS.hold("https://maxroll.gg/new")
        srcs = [{"title": "a", "url": "https://maxroll.gg/new"}, {"title": "b", "url": "https://maxroll.gg/old"}]
        self.assertEqual(LS.postable_sources(srcs), [srcs[1]])

    def test_an_imported_file_keeps_good_links_held_and_drops_bad_ones(self):
        srcs = [{"title": "a", "url": "https://maxroll.gg/x"}, {"title": "b", "url": "http://evil.example/"},
                {"title": "c", "url": "https://evil.example/"}]
        self.assertEqual(LS.import_sources(srcs), [srcs[0]])
        self.assertTrue(LS.held("https://maxroll.gg/x"))


class Build(unittest.TestCase):
    def test_on_in_the_build(self):
        self.assertTrue(LS.ON, "owner 9 Dec: privacy line in, scan on")

    def test_tests_never_reach_the_network(self):
        with mock.patch.dict(os.environ, {"SOE2_NO_BOARD": "1"}):
            with self.assertRaises(RuntimeError):
                LS._fetch(LS.query_url("maxroll.gg"))


class On(Base):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(LS, "ON", True)
        p.start()
        self.addCleanup(p.stop)

    def test_unclickable_until_an_answer(self):
        u = "https://maxroll.gg/poe2/x"
        self.assertEqual(LS.state(u, "source"), LS.CHECKING)
        self.assertFalse(LS.clickable(u, "source"))
        got = []
        self.assertTrue(LS.want(u, "source", got.append, self.fetch({"maxroll.gg": GOOD}), wait=True))
        self.assertEqual(got, [LS.SAFE])
        self.assertTrue(LS.clickable(u, "source"))

    def test_blocked_stays_unclickable(self):
        u = "https://www.youtube.com/watch?v=x"
        LS.want(u, "source", fetch=self.fetch({"www.youtube.com": BAD}), wait=True)
        self.assertEqual(LS.state(u, "source"), LS.BLOCKED)
        self.assertFalse(LS.clickable(u, "source"))

    def test_no_answer_means_could_not_check_and_unclickable(self):
        u = "https://maxroll.gg/x"
        LS.want(u, "source", fetch=self.fetch({"maxroll.gg": "down"}), wait=True)
        self.assertEqual(LS.state(u, "source"), LS.UNKNOWN)
        self.assertFalse(LS.clickable(u, "source"))
        self.assertNotIn("maxroll.gg", (self.saved[-1]["hosts"] if self.saved else {}))

    def test_an_answer_is_kept_for_a_day(self):
        u = "https://maxroll.gg/x"
        LS.want(u, "source", fetch=self.fetch({"maxroll.gg": GOOD}), wait=True)
        at = self.saved[-1]["hosts"]["maxroll.gg"]["at"]
        self.assertEqual(LS.known("maxroll.gg", at + LS.DAY - 1), LS.SAFE)
        self.assertIsNone(LS.known("maxroll.gg", at + LS.DAY + 1))
        self.assertFalse(LS.want("https://maxroll.gg/other", "source", fetch=self.fetch({})))
        self.assertEqual(len(self.asked), 1, "one request per site per day")

    def test_a_kept_answer_is_read_from_disk(self):
        import time
        self.disk = {"hosts": {"maxroll.gg": {"v": "safe", "at": time.time()}}, "held": []}
        LS.forget()
        self.assertTrue(LS.clickable("https://maxroll.gg/x", "source"))

    def test_hold_does_nothing_while_on(self):
        self.assertFalse(LS.hold("https://maxroll.gg/x"))


if __name__ == "__main__":
    unittest.main()
