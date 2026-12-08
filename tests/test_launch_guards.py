"""Launch load: the board's price list is kept for 5 minutes; a GitHub rate limit ends update checks until restart."""
import os
import unittest
from unittest import mock

from soe2 import ninja, updates


class Resp:
    def __init__(self, code=200, data=None):
        self.status_code, self._d = code, data or {}

    def json(self):
        return self._d


class BoardAnswerKept(unittest.TestCase):
    def setUp(self):
        ninja.forget()
        self.env = mock.patch.dict(os.environ, {"SOE2_NINJA": "http://board.test/ninja"})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        ninja.forget()

    def test_same_list_within_5_minutes_is_one_request(self):
        with mock.patch.object(ninja.requests, "get", return_value=Resp()) as g:
            a = ninja.get("/poe2/x", params={"league": "L", "type": "Currency"})
            b = ninja.get("/poe2/x", params={"type": "Currency", "league": "L"})
        self.assertIs(a, b)
        self.assertEqual(g.call_count, 1)

    def test_another_list_is_its_own_request(self):
        with mock.patch.object(ninja.requests, "get", return_value=Resp()) as g:
            ninja.get("/poe2/x", params={"league": "L", "type": "Currency"})
            ninja.get("/poe2/x", params={"league": "L", "type": "Fragments"})
        self.assertEqual(g.call_count, 2)

    def test_asked_again_after_5_minutes(self):
        with mock.patch.object(ninja.requests, "get", return_value=Resp()) as g:
            with mock.patch.object(ninja.time, "time", return_value=1000.0):
                ninja.get("/poe2/x")
            with mock.patch.object(ninja.time, "time", return_value=1000.0 + ninja.KEEP + 1):
                ninja.get("/poe2/x")
        self.assertEqual(g.call_count, 2)

    def test_a_failed_answer_is_not_kept(self):
        with mock.patch.object(ninja.requests, "get", return_value=Resp(500)) as g:
            ninja.get("/poe2/x")
            ninja.get("/poe2/x")
        self.assertEqual(g.call_count, 2)


class GitHubRateLimit(unittest.TestCase):
    def setUp(self):
        updates.LATER["on"] = False

    def tearDown(self):
        updates.LATER["on"] = False

    def check(self, code, linux):
        with mock.patch.object(updates, "linux_build", return_value=linux), \
                mock.patch.object(updates.requests, "get", return_value=Resp(code)) as g:
            first = updates.latest_release()
            second = updates.latest_release()
        self.assertEqual(first, ("later", ""))
        self.assertEqual(second, ("later", ""))
        self.assertEqual(g.call_count, 1, "no second request this app start")

    def test_403_and_429_mean_later_once(self):
        for code in (403, 429):
            for linux in (False, True):
                updates.LATER["on"] = False
                self.check(code, linux)

    def test_other_answers_are_unchanged(self):
        with mock.patch.object(updates, "linux_build", return_value=False), \
                mock.patch.object(updates.requests, "get", return_value=Resp(500)):
            self.assertEqual(updates.latest_release()[0], "error")
        self.assertFalse(updates.LATER["on"])

    def test_the_app_says_nothing(self):
        import inspect
        from soe2 import app
        src = inspect.getsource(app.App.ev_update) if hasattr(app, "App") else open(app.__file__).read()
        at = src.index('kind == "later"')
        self.assertLess(at, src.index('mode == "badge"'))
        self.assertIn("return", src[at:at + 160])


if __name__ == "__main__":
    unittest.main()
