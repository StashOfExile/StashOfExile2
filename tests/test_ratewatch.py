"""Rate limit protection (roadmap n20261201k): reading the trade site's X-Rate-Limit-* / Retry-After headers
(soe2/ratewatch.py), the one warning per window at 80%, and nothing sent while the site blocks searches (net.py).

No window and no network: header fixtures and a fake requests.request.

    python3.12 -m unittest tests.test_ratewatch          (or tests/runall.sh)"""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-ratewatch-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import net, ratewatch as RW                    # noqa: E402

CALM = {"X-Rate-Limit-Policy": "trade-search-request-limit", "X-Rate-Limit-Rules": "Ip,Account",
        "X-Rate-Limit-Ip": "5:10:60,15:60:300,30:300:1800", "X-Rate-Limit-Ip-State": "1:10:0,3:60:0,9:300:0",
        "X-Rate-Limit-Account": "3:5:60", "X-Rate-Limit-Account-State": "1:5:0"}
NEAR = dict(CALM, **{"X-Rate-Limit-Ip-State": "2:10:0,12:60:0,13:300:0"})            # 12 of 15 in 60 s: 80%
BLOCKED = dict(CALM, **{"X-Rate-Limit-Ip-State": "6:10:60,16:60:240,20:300:0", "Retry-After": "240"})
SEARCH = "https://www.pathofexile.com/api/trade2/search/poe2/Standard"


class FakeResponse:
    def __init__(self, status, headers=None):
        self.status_code, self.headers, self.text, self.elapsed = status, headers or {}, "", None

    def json(self):
        return {"ok": True}


class Parse(unittest.TestCase):
    def test_every_rule_with_its_state(self):
        rules = RW.parse(CALM)
        self.assertEqual([(r.name, r.used, r.max, r.window, r.penalty, r.blocked) for r in rules],
                         [("Ip", 1, 5, 10, 60, 0), ("Ip", 3, 15, 60, 300, 0), ("Ip", 9, 30, 300, 1800, 0),
                          ("Account", 1, 3, 5, 60, 0)])
        self.assertEqual([RW.remaining(r) for r in rules], [4, 12, 21, 2])
        self.assertAlmostEqual(RW.share(rules[1]), 0.2)

    def test_header_names_in_any_case(self):
        low = {k.lower(): v for k, v in CALM.items()}
        self.assertEqual(RW.parse(low), RW.parse(CALM))
        self.assertEqual(RW.retry_after({"retry-after": "42"}), 42)

    def test_no_headers_and_broken_headers(self):
        self.assertEqual(RW.parse({}), [])
        self.assertEqual(RW.parse({"X-Rate-Limit-Rules": "Ip"}), [])
        bad = {"X-Rate-Limit-Rules": "Ip, ,Client", "X-Rate-Limit-Ip": "5:10,x:y:z,15:60:300",
               "X-Rate-Limit-Ip-State": "nope,4:60:0", "X-Rate-Limit-Client-State": "1:10:0"}
        self.assertEqual(RW.parse(bad), [RW.Rule("Ip", 4, 15, 60, 300, 0)])

    def test_a_rule_without_a_state_counts_as_unused(self):
        self.assertEqual(RW.parse({"X-Rate-Limit-Rules": "Ip", "X-Rate-Limit-Ip": "5:10:60"}),
                         [RW.Rule("Ip", 0, 5, 10, 60, 0)])

    def test_over_the_max_has_nothing_left(self):
        r = RW.parse(BLOCKED)[0]
        self.assertEqual((r.used, r.max, RW.remaining(r), r.blocked), (6, 5, 0, 60))

    def test_retry_after(self):
        self.assertEqual(RW.retry_after(BLOCKED), 240)
        self.assertEqual(RW.retry_after({"Retry-After": " 7.0 "}), 7)
        self.assertIsNone(RW.retry_after(CALM))
        self.assertIsNone(RW.retry_after({"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}))

    def test_blocked_seconds_is_the_longest_wait(self):
        self.assertEqual(RW.blocked_seconds(RW.parse(CALM)), 0)
        self.assertEqual(RW.blocked_seconds(RW.parse(BLOCKED)), 240)
        self.assertEqual(RW.blocked_seconds(RW.parse(BLOCKED), 600), 600)
        self.assertEqual(RW.blocked_seconds([], 30), 30)
        self.assertEqual(RW.blocked_seconds([]), 0)

    def test_near_is_80_percent_and_over(self):
        self.assertEqual(RW.near(RW.parse(CALM)), [])
        self.assertEqual([(r.used, r.max, r.window) for r in RW.near(RW.parse(NEAR))], [(12, 15, 60)])
        just_under = dict(CALM, **{"X-Rate-Limit-Ip-State": "3:10:0,11:60:0,23:300:0"})
        self.assertEqual(RW.near(RW.parse(just_under)), [])
        self.assertEqual([r.window for r in RW.near(RW.parse(BLOCKED))], [10, 60], "the fullest first")

    def test_by_window_is_what_the_limiter_paced_by(self):
        two = {"X-Rate-Limit-Rules": "Ip,Account", "X-Rate-Limit-Ip": "5:10:60,15:60:300",
               "X-Rate-Limit-Ip-State": "1:10:0,7:60:0", "X-Rate-Limit-Account": "3:10:120",
               "X-Rate-Limit-Account-State": "2:10:30"}
        limits, states = RW.by_window(RW.parse(two))
        self.assertEqual(limits, {10: (3, 10, 120), 60: (15, 60, 300)})
        self.assertEqual(states, {10: (2, 30), 60: (7, 0)})

    def test_words(self):
        self.assertEqual([RW.window_text(s) for s in (1, 10, 60, 300, 3600, 21600)],
                         ["1 second", "10 seconds", "1 minute", "5 minutes", "1 hour", "6 hours"])
        self.assertEqual(RW.near_text(RW.near(RW.parse(NEAR))[0]),
                         "⚠ Near the rate limit: 12 of 15 requests used in 1 minute.")
        self.assertEqual(RW.blocked_text("4:00"), "⏳ Rate limited: you can search again in 4:00.")


class UiText(unittest.TestCase):
    """The owner's rules for UI text: one short sentence, a mark and a word, plain words."""

    def test_one_sentence_each_with_a_mark(self):
        for s in (RW.RL_NEAR, RW.RL_BLOCKED, RW.RL_WORD, RW.RL_WHY, RW.RL_READY):
            self.assertEqual(s.count(". ") + s.count("\n"), 0, s)
            self.assertNotIn("(", s)
            self.assertNotIn(" ".join(("at", "once")), s)    # (the banned words, not written out)
        for s in (RW.RL_NEAR, RW.RL_BLOCKED, RW.RL_WORD, RW.RL_READY):
            self.assertRegex(s, r"^[⚠⏳✓] [A-Z][a-z]+ ", "a mark, then words - never the color alone")
        self.assertLessEqual(len(RW.RL_WHY.split()), 15)


class Notice(unittest.TestCase):
    def test_nothing_under_80_percent(self):
        w = RW.Watch()
        w.feed("search", CALM, 1000)
        self.assertIsNone(w.notice(1001))

    def test_one_warning_per_window(self):
        w = RW.Watch()
        w.feed("search", NEAR, 1000)
        rule = w.notice(1001)
        self.assertEqual((rule.used, rule.max, rule.window), (12, 15, 60))
        self.assertEqual(w.notice(1010), rule, "it stays for a while")
        self.assertIsNone(w.notice(1001 + RW.NOTICE_SECONDS))
        for t in (1030, 1045, 1058):                         # more searches in the same window: no new warning
            w.feed("search", dict(NEAR, **{"X-Rate-Limit-Ip-State": "2:10:0,13:60:0,14:300:0"}), t)
            self.assertIsNone(w.notice(t + 1))
        w.feed("search", NEAR, 1070)                         # the next window, still near: one more
        self.assertIsNotNone(w.notice(1071))

    def test_a_window_that_ran_out_says_nothing(self):
        w = RW.Watch()
        w.feed("search", NEAR, 1000)
        self.assertEqual([r.window for _k, r in w.rules(1061)], [300])
        self.assertIsNone(w.notice(1061), "the 60 s window of that answer is over")

    def test_each_kind_of_request_has_its_own_warning(self):
        w = RW.Watch()
        w.feed("search", NEAR, 1000)
        self.assertIsNotNone(w.notice(1000))
        w.feed("fetch", {"X-Rate-Limit-Rules": "Ip", "X-Rate-Limit-Ip": "12:4:10", "X-Rate-Limit-Ip-State": "11:4:0"},
               1000 + RW.NOTICE_SECONDS)
        rule = w.notice(1000 + RW.NOTICE_SECONDS + 1)
        self.assertEqual((rule.used, rule.max, rule.window), (11, 12, 4))

    def test_an_answer_without_headers_keeps_the_last_state(self):
        w = RW.Watch()
        w.feed("search", NEAR, 1000)
        self.assertEqual(w.feed("search", {"Retry-After": "600"}, 1001), ([], 600))
        self.assertIsNotNone(w.notice(1002))


class LimiterUsesIt(unittest.TestCase):
    def setUp(self):
        self.lim = net.Limiter()
        self.lim.blocked_until = 0.0

    def test_update_learns_rules_and_feeds_the_watch(self):
        with mock.patch.object(net, "rl_log", lambda t: None), mock.patch.object(self.lim, "_save", lambda **k: None):
            self.lim.update("search", NEAR)
        self.assertEqual(self.lim.rules["search"], [(3, 5, 60), (5, 10, 60), (15, 60, 300), (30, 300, 1800)])
        self.assertEqual(self.lim.usage("search")[2], (12, 15, 60), "requests the app didn't make count too")
        self.assertEqual(self.lim.watch.notice(time.time()).used, 12)
        self.assertEqual(self.lim.state()["blocked"], 0)

    def test_a_blocked_state_blocks_without_a_429(self):
        with mock.patch.object(net, "rl_log", lambda t: None):
            self.lim.update("search", BLOCKED)
        self.assertTrue(238 < self.lim.state()["blocked"] <= 241)

    def test_no_search_is_sent_or_kept_waiting_while_blocked(self):
        self.lim.blocked_until = time.time() + 90
        for kind in ("search", "fetch", "exchange"):
            before = len(self.lim.hits[kind])
            with self.assertRaises(net.RateLimited) as cm:
                self.lim.acquire(kind)
            self.assertTrue(str(cm.exception).startswith(net.SLOW_DOWN))
            self.assertEqual(len(self.lim.hits[kind]), before, "nothing was reserved")
        self.assertRegex(str(cm.exception), r"try again in (89|90) s$")


class Call(unittest.TestCase):
    """net.call with a fake requests.request: never a real request to the trade site."""

    def setUp(self):
        self.sent = []
        self.lim = net.Limiter()
        self.lim.blocked_until = self.lim.cooldown_until = 0.0
        self.lim.hits = {k: [] for k in self.lim.hits}
        self.lim.last = {k: 0.0 for k in self.lim.last}
        self.patches = [mock.patch.object(net, "LIMITER", self.lim), mock.patch.object(net, "rl_log", lambda t: None),
                        mock.patch.object(net.Limiter, "_save", lambda self, force=False: None),
                        mock.patch.object(net.requests, "request", self.request)]
        for p in self.patches:
            p.start()
        self.answer = FakeResponse(200, CALM)

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def request(self, method, url, **kw):
        self.sent.append(url)
        return self.answer

    def test_a_429_blocks_every_later_search_for_retry_after(self):
        self.answer = FakeResponse(429, BLOCKED)
        with self.assertRaises(net.RateLimited) as cm:
            net.call("POST", SEARCH)
        self.assertEqual(str(cm.exception), "The trade site asked us to slow down - try again in 240 s")
        self.assertEqual(len(self.sent), 1, "one try, no retry")
        self.assertTrue(239 < self.lim.state()["blocked"] <= 241)
        self.assertEqual(net.rate_blocked_text(), "⏳ Rate limited: you can search again in 4:01.")
        self.answer = FakeResponse(200, CALM)
        for _ in range(3):                                   # Search again, pressed during the wait
            with self.assertRaises(net.RateLimited):
                net.call("POST", SEARCH)
        self.assertEqual(len(self.sent), 1, "nothing goes to the trade site while it blocks us")

    def test_after_the_wait_a_press_searches_again(self):
        self.lim.blocked_until = time.time() - 1
        self.assertEqual(net.rate_blocked_text(), "")
        self.assertEqual(net.call("POST", SEARCH), {"ok": True})
        self.assertEqual(len(self.sent), 1)

    def test_a_429_without_retry_after_uses_the_state(self):
        hd = dict(BLOCKED)
        hd.pop("Retry-After")
        self.answer = FakeResponse(429, hd)
        with self.assertRaises(net.RateLimited) as cm:
            net.call("POST", SEARCH)
        self.assertTrue(str(cm.exception).endswith("try again in 240 s"))

    def test_a_429_with_no_headers_waits_a_minute(self):
        self.answer = FakeResponse(429, {})
        with self.assertRaises(net.RateLimited) as cm:
            net.call("POST", SEARCH)
        self.assertTrue(str(cm.exception).endswith("try again in 60 s"))

    def test_an_answer_near_the_limit_is_one_warning(self):
        self.answer = FakeResponse(200, NEAR)
        net.call("POST", SEARCH)
        self.assertEqual(RW.near_text(self.lim.watch.notice(time.time())),
                         "⚠ Near the rate limit: 12 of 15 requests used in 1 minute.")


if __name__ == "__main__":
    unittest.main()
