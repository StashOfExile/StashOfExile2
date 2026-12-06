"""3.4.1 (GGG developer guidelines, 12 Nov 2026 wording): refused (4xx) requests in a row pause the trade site
like a 429, and a refused search is judged by the error code, never by the message text.

    python3.12 -m unittest tests.test_ggg_guidelines_341"""
import inspect
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import net  # noqa: E402


class Refused(unittest.TestCase):
    def test_three_refused_in_a_minute_pause(self):
        lim = net.Limiter.__new__(net.Limiter)
        import collections
        import threading
        lim.lock, lim.blocked_until = threading.RLock(), 0.0
        lim.bad_4xx = collections.deque(maxlen=net.BAD_4XX_MAX)
        self.assertEqual(lim.refused(100), 0)
        self.assertEqual(lim.refused(110), 0)
        self.assertEqual(lim.refused(120), net.BAD_4XX_PAUSE)
        self.assertGreaterEqual(lim.blocked_until, 120 + net.BAD_4XX_PAUSE)

    def test_spread_out_refusals_do_not_pause(self):
        lim = net.Limiter.__new__(net.Limiter)
        import collections
        import threading
        lim.lock, lim.blocked_until = threading.RLock(), 0.0
        lim.bad_4xx = collections.deque(maxlen=net.BAD_4XX_MAX)
        for t in (0, 50, 200):
            self.assertEqual(lim.refused(t), 0)

    def test_call_pauses_on_4xx_not_only_429(self):
        src = inspect.getsource(net.call)
        self.assertIn("400 <= r.status_code < 500", src)
        self.assertIn("LIMITER.refused()", src)


class ErrorCode(unittest.TestCase):
    def test_no_decision_reads_the_message(self):
        from soe2 import app, pricecheck_page
        for mod in (app, pricecheck_page):
            src = inspect.getsource(mod)
            self.assertNotIn('"complex" in', src, mod.__name__)
            self.assertNotIn('"league" in low', src, mod.__name__)
        self.assertIn('rec["err_code"] = code', inspect.getsource(app))


if __name__ == "__main__":
    unittest.main()
