"""1.0 launch: the trade site drops a stat id. The search for that item is refused with GGG's error code 2. The app
reads the code, never the message. The next Search press for any item first downloads the trade site's mod list again,
at most once in 10 minutes, so the stat the site no longer knows is left out of the search with its note.

    python3.12 -m unittest tests.test_unknown_stat_l3"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-l3-test-")
for _k in ("HOME", "APPDATA", "USERPROFILE"):
    os.environ[_k] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import engine as EN  # noqa: E402
from soe2 import net  # noqa: E402

UNKNOWN = '{"error":{"code":2,"message":"Unknown stat provided: explicit.stat_1"}}'


class Reply:
    def __init__(self, status, text):
        self.status_code, self.text, self.headers, self.elapsed = status, text, {}, None

    def json(self):
        import json
        return json.loads(self.text)


class Limiter:
    def cls_of(self, *a):
        return "search"

    def acquire(self, *a):
        pass

    def update(self, *a):
        pass

    def refused(self):
        return 0


def refused(status, text):
    with mock.patch.object(net, "LIMITER", Limiter()), \
            mock.patch.object(net.requests, "request", lambda *a, **k: Reply(status, text)), \
            mock.patch("soe2.online.tradeswitch.off", lambda: False):
        net.call("POST", "https://www.pathofexile.com/api/trade2/search/poe2/Standard", json={})


class NetCode(unittest.TestCase):
    def test_a_refused_request_carries_its_code(self):
        with self.assertRaises(net.Refused) as cm:
            refused(400, UNKNOWN)
        e = cm.exception
        self.assertIsInstance(e, RuntimeError, "every old except RuntimeError still catches it")
        self.assertEqual((e.status, e.code), (400, 2))
        self.assertIn("server said:", str(e), "the item's error line reads it as before")

    def test_a_reply_with_no_code(self):
        with self.assertRaises(net.Refused) as cm:
            refused(500, "<html>oops</html>")
        self.assertEqual((cm.exception.status, cm.exception.code), (500, None))


def engine():
    e = EN.Engine.__new__(EN.Engine)
    e.table = {"old": {"explicit": "explicit.stat_1"}}
    return e


class StaleList(unittest.TestCase):
    def press(self, e, price, age=3600):
        """One Search press: price_rec with this stand-in for the search; the mod list's file is age seconds old."""
        loads = []

        def load(force=False):
            loads.append(force)
            return {"new": {"explicit": "explicit.stat_2"}}
        rec = {"item": {"mods": []}}
        with mock.patch.object(e, "_price_rec", price), mock.patch.object(e, "_load_stats", load), \
                mock.patch.object(e, "resolve_rec", lambda r: r.update(resolved_again=True)), \
                mock.patch.object(EN.os.path, "getmtime", lambda p: EN.time.time() - age):
            try:
                e.price_rec(rec)
            except net.Refused:
                pass
        return loads, rec

    def refuse(self, code):
        def price(rec, tell):
            raise net.Refused("400 for POST  | server said: ''", 400, code)
        return price

    def test_code_2_gets_a_new_mod_list_on_the_next_press(self):
        e = engine()
        loads, _rec = self.press(e, self.refuse(2))
        self.assertEqual(loads, [], "nothing is sent again by itself")
        loads, rec = self.press(e, lambda rec, tell: None)
        self.assertEqual(loads, [True], "the next press downloads the list first")
        self.assertEqual(e.table, {"new": {"explicit": "explicit.stat_2"}})
        self.assertTrue(rec.get("resolved_again"), "the item's mods are matched to the new list")
        loads, _rec = self.press(e, lambda rec, tell: None)
        self.assertEqual(loads, [], "once")

    def test_offline_keeps_the_saved_list(self):
        e = engine()
        self.press(e, self.refuse(2))

        def load(force=False):
            raise OSError("offline")
        rec = {"item": {"mods": []}}
        with mock.patch.object(e, "_price_rec", lambda rec, tell: None), mock.patch.object(e, "_load_stats", load), \
                mock.patch.object(EN.os.path, "getmtime", lambda p: EN.time.time() - 3600):
            e.price_rec(rec)
        self.assertEqual(e.table, {"old": {"explicit": "explicit.stat_1"}})

    def test_other_codes_change_nothing(self):
        e = engine()
        self.press(e, self.refuse(3))
        loads, _rec = self.press(e, lambda rec, tell: None)
        self.assertEqual(loads, [])

    def test_a_list_under_10_minutes_old_is_kept(self):
        e = engine()
        self.press(e, self.refuse(2))
        loads, _rec = self.press(e, lambda rec, tell: None, age=120)
        self.assertEqual(loads, [], "a refused search again soon after: the list is new already")

    def test_no_list_request_while_the_site_has_us_waiting(self):
        e = engine()
        self.press(e, self.refuse(2))
        for st in ({"blocked": 30, "wait": 0}, {"blocked": 0, "wait": 5}):
            with mock.patch.object(net.LIMITER, "state", lambda st=st: st):
                loads, _rec = self.press(e, lambda rec, tell: None)
            self.assertEqual(loads, [], "nothing waits out a block: the press only meets the block")
        with mock.patch.object(net.LIMITER, "state", lambda: {"blocked": 0, "wait": 0}):
            loads, _rec = self.press(e, lambda rec, tell: None)
        self.assertEqual(loads, [True], "the next press after the block gets the new list")

    def test_a_stat_gone_from_the_new_list_is_not_a_valid_id(self):
        e = engine()
        e.table = {f"m{i}": {"explicit": f"explicit.stat_{i}"} for i in range(600)}
        self.assertIn("explicit.stat_7", e._valid_ids())
        e.table = {f"m{i}": {"explicit": f"explicit.stat_{i}"} for i in range(600) if i != 7}
        self.assertNotIn("explicit.stat_7", e._valid_ids(), "left out of the search, with its note")


if __name__ == "__main__":
    unittest.main()
