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
        self.assertIn("return", src[at:at + 220])
        self.assertEqual(app.UPDATE_LATER, "Can't check for updates right now. Try again later.")
        self.assertIn('mode == "ask"', src[at:at + 160], "only a click on Check for updates says so")


class PlainNumbers(unittest.TestCase):
    """No number shows as 1.03e+04."""
    def test_sig(self):
        from soe2.pricefmt import sig
        self.assertEqual([sig(10300, 4), sig(10345.6), sig(0.52, 4), sig(0.0000476), sig(150, 4), sig(0), sig(1 / 3, 2)],
                         ["10,300", "10,300", "0.52", "0.0000476", "150", "0", "0.33"])
        for v in (1e-9, 3.3e-5, 12345678.9, 1e12):
            self.assertNotIn("e", sig(v))

    def test_no_such_format_is_left(self):
        import importlib.util
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        spec = importlib.util.spec_from_file_location("cn", os.path.join(root, "tools", "check_numbers.py"))
        cn = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cn)
        self.assertEqual(cn.hits(), [])
        self.assertTrue(cn.BAD.search('f"{v:.3g} div"') and cn.BAD.search('"%.4g" % v'))


if __name__ == "__main__":
    unittest.main()
