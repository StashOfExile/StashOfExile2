"""Tests for modules that had none: whispers, util, csvexport, valuelog, errorreports. Behavior unchanged; these pin
down what the code does today."""
import csv
import os
import tempfile
import unittest
from unittest import mock


class Whispers(unittest.TestCase):
    def test_parse_from(self):
        from soe2.whispers import parse_from
        self.assertEqual(parse_from("@From Somebody: hi there"), ("Somebody", "hi there"))
        self.assertEqual(parse_from("@From <GUILD> Somebody: hi"), ("Somebody", "hi"))
        self.assertIsNone(parse_from("@To Somebody: hi"))
        self.assertIsNone(parse_from(""))
        self.assertIsNone(parse_from(None))

    def test_parse_trade_listed(self):
        from soe2.whispers import parse_trade
        d = parse_trade("Hi, I would like to buy your Grand Ring listed for 5 divine in Standard "
                        '(stash tab "~b/o 1 div"; position: left 3, top 5)')
        self.assertEqual((d["item"], d["price"], d["league"]), ("Grand Ring", "5 divine", "Standard"))
        self.assertEqual((d["tab"], d["left"], d["top"]), ("~b/o 1 div", 3, 5))

    def test_parse_trade_bulk_and_not_a_trade(self):
        from soe2.whispers import parse_trade
        d = parse_trade("Hi, I'd like to buy your 10 Chaos Orb for my 1 Divine Orb in Standard.")
        self.assertEqual((d["item"], d["price"], d["league"]), ("10 Chaos Orb", "1 Divine Orb", "Standard"))
        self.assertIsNone(parse_trade("hello, want to party?"))
        self.assertIsNone(parse_trade(""))
        odd = parse_trade("I would like to buy your stuff, ok?")
        self.assertEqual(odd["item"], "")                      # a request in an unknown shape: still a trade

    def test_where(self):
        from soe2.whispers import where
        self.assertEqual(where({"tab": "A", "left": 1, "top": 2}), 'Tab "A" · left 1, top 2')
        self.assertEqual(where({"tab": "", "left": None, "top": None}), "")
        self.assertEqual(where({"left": 0, "top": 0}), "left 0, top 0")


class Util(unittest.TestCase):
    def test_mmss(self):
        from soe2.util import mmss
        self.assertEqual(mmss(0), "0:00")
        self.assertEqual(mmss(65), "1:05")
        self.assertEqual(mmss(-5), "0:00")
        self.assertEqual(mmss(3600), "1h 0m")
        self.assertEqual(mmss(3725), "1h 2m")

    def test_amounts(self):
        from soe2.util import _amt, _num
        self.assertEqual(_amt(5810), "5,810")
        self.assertEqual(_amt(83), "83")
        self.assertEqual(_amt(0.4), "0.4")
        self.assertEqual(_num(2.0), "2")
        self.assertEqual(_num(2.25), "2.2")


class CsvExport(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="soe2-csv-")

    def _read(self, name):
        with open(os.path.join(self.dir, name), newline="", encoding="utf-8") as f:
            return list(csv.reader(f))

    def test_map_profit_rows(self):
        from soe2.csvexport import write_map_profit
        p = os.path.join(self.dir, "mp.csv")
        runs = [{"t": 200, "map": "B", "secs": 90, "div": 0.5, "unknown": 1,
                 "rows": {"Chaos Orb": (10, 14, 0.01), "Odd Thing": (0, 1, None)}},
                {"t": 100, "map": "A", "secs": 60, "div": 0, "rows": {}}]
        self.assertEqual(write_map_profit(p, runs), 2)
        rows = self._read("mp.csv")
        self.assertEqual(rows[0][:3], ["finished_at", "map", "map_seconds"])
        self.assertEqual([r[1] for r in rows[1:]], ["A", "B", "B"])          # oldest first, a row per item
        self.assertEqual(rows[1][6:], ["", "", "", "", "", ""])               # a map with nothing counted
        chaos = next(r for r in rows if r[6] == "Chaos Orb")
        self.assertEqual(chaos[9], "4")
        self.assertEqual(chaos[11], "0.04")
        odd = next(r for r in rows if r[6] == "Odd Thing")
        self.assertEqual((odd[10], odd[11]), ("", ""))                       # no price: empty, never 0

    def test_lb_times_sorted_without_names(self):
        from soe2.csvexport import write_lb_times
        p = os.path.join(self.dir, "lb.csv")
        es = [{"cat": "acts", "key": "Act 2", "secs": 900, "cls": "Monk", "name": "SomeChar"},
              {"cat": "acts", "key": "Act 1", "secs": 600, "cls": "Monk"},
              {"cat": "acts", "key": "Act 1", "secs": 500, "cls": "Monk"}]
        self.assertEqual(write_lb_times(p, es), 3)
        rows = self._read("lb.csv")
        self.assertEqual([(r[1], r[2]) for r in rows[1:]], [("Act 1", "500"), ("Act 1", "600"), ("Act 2", "900")])
        self.assertNotIn("SomeChar", open(p, encoding="utf-8").read())

    def test_wealth_items(self):
        from soe2.csvexport import write_wealth_items
        p = os.path.join(self.dir, "w.csv")
        n = write_wealth_items(p, [({"name": "Divine Orb", "type": "Divine Orb", "stash": "C", "qty": 3}, 1.0, 3.0,
                                    "poe.ninja"), ({"type": "Odd"}, None, None, None)])
        self.assertEqual(n, 2)
        rows = self._read("w.csv")
        self.assertEqual(rows[1], ["Divine Orb", "Divine Orb", "C", "3", "1.0", "3.0", "poe.ninja"])
        self.assertEqual(rows[2], ["Odd", "Odd", "", "1", "", "", ""])


class ValueLogs(unittest.TestCase):
    def _log(self):
        from soe2 import valuelog as VL
        with mock.patch.object(VL, "load_json", lambda *a: {}):
            return VL.ValueLog()

    def test_add_needs_a_price_and_text(self):
        log = self._log()
        self.assertIsNone(log.add({"est": None, "raw": "x"}, "L"))
        self.assertIsNone(log.add({"est": 1, "raw": ""}, "L"))
        self.assertIsNone(log.add({"est": 1, "raw": "x", "skip": True}, "L"))
        e = log.add({"est": 2.5, "raw": "Item\nRing", "item": {"name": "N", "base": "Ring", "class": "Rings"}}, "L")
        self.assertEqual((e["est"], e["mark"], e["base"]), (2.5, "new", "Ring"))

    def test_mark_is_kept_and_remove_restore(self):
        from soe2.valuelog import sig_of
        log = self._log()
        rec = {"est": 1, "raw": "R", "item": {}}
        log.add(rec, "L")
        self.assertTrue(log.mark(dict(rec, mark="listed")))
        self.assertEqual(log.add(rec, "L")["mark"], "listed")      # a new price keeps the mark
        self.assertFalse(log.mark({"raw": "other"}))
        gone = log.remove([sig_of("R"), "nope"])
        self.assertEqual(list(gone), [sig_of("R")])
        self.assertEqual(log.items, {})
        log.restore(gone)
        self.assertIn(sig_of("R"), log.items)

    def test_top_filters_and_sorts(self):
        log = self._log()
        for i, (lg, est) in enumerate((("L", 1), ("L", 5), ("Other", 9), ("L", 3))):
            log.add({"est": est, "raw": f"r{i}", "item": {"base": "Ring", "class": "Rings"}}, lg)
        top = log.top("L", lambda base, cls: "gear", "gear", limit=2)
        self.assertEqual([e["est"] for e in top], [5, 3])

    def test_save_caps_the_size(self):
        from soe2 import valuelog as VL
        log = self._log()
        log.items = {str(i): {"ts": i} for i in range(VL.VALUE_LOG_MAX + 5)}
        saved = {}
        with mock.patch.object(VL, "save_json", lambda name, data: saved.update(data) or True):
            log.save()
        self.assertEqual(len(saved["items"]), VL.VALUE_LOG_MAX)
        self.assertNotIn("0", saved["items"])                      # the oldest go first


class ErrorReports(unittest.TestCase):
    HEAD = "--- 2026-11-29 10:00:00  v3.4.0  [{kind}]  {place}"

    def test_traceback_becomes_frames_and_type(self):
        from soe2.errorreports import item
        body = ('Traceback (most recent call last):\n  File "C:\\Users\\someone\\soe2\\app.py", line 12, in run\n'
                '  File "C:\\Users\\someone\\soe2\\net.py", line 40, in get\nValueError: bad value from Someone')
        when, it = item(self.HEAD.format(kind="error", place="price check"), body)
        self.assertEqual(when, "2026-11-29 10:00:00")
        self.assertEqual(it["frames"], ["app.py:run:12", "net.py:get:40"])
        self.assertEqual(it["etype"], "ValueError")
        self.assertEqual(it["msg"], "")                             # the error's text never goes
        self.assertNotIn("someone", repr(it).lower())

    def test_net_names_the_endpoint_only(self):
        from soe2.errorreports import item
        _w, it = item(self.HEAD.format(kind="net", place="HTTP 429 at something"),
                      'https://www.pathofexile.com/api/trade2/search/x?q=secret {"message": "Rate limit exceeded"}')
        self.assertEqual(it["place"], "HTTP 429 trade search")
        self.assertEqual(it["msg"], "Rate limit exceeded")
        self.assertNotIn("secret", repr(it))

    def test_debug_keeps_only_the_place(self):
        from soe2.errorreports import item
        _w, it = item(self.HEAD.format(kind="debug", place="show more"), "my item Kaom's Heart, account x")
        self.assertEqual((it["frames"], it["msg"], it["etype"]), ([], "", ""))

    def test_unsafe_or_unknown_dropped(self):
        from soe2.errorreports import item
        self.assertIsNone(item("not a header", ""))
        self.assertIsNone(item(self.HEAD.format(kind="chat", place="x"), ""))
        self.assertIsNone(item(self.HEAD.format(kind="error", place="name@example.com said <hi>"), ""))

    def test_collect_counts_repeats_and_respects_since(self):
        from soe2.errorreports import collect
        text = "\n".join([self.HEAD.format(kind="caught", place="a.py:f:1"),
                          "--- 2026-11-29 11:00:00  v3.4.0  [caught]  a.py:f:1",
                          "--- 2026-11-29 12:00:00  v3.4.0  [caught]  b.py:g:2"])
        got, newest = collect(text)
        self.assertEqual(sorted((g["place"], g["n"]) for g in got), [("a.py:f:1", 2), ("b.py:g:2", 1)])
        self.assertEqual(newest, "2026-11-29 12:00:00")
        got2, _ = collect(text, since="2026-11-29 11:00:00")
        self.assertEqual([g["place"] for g in got2], ["b.py:g:2"])

    def test_safe_row(self):
        from soe2.errorreports import safe_row
        good = {"kind": "error", "place": "price check", "type": "ValueError", "frames": "app.py:run:12 < net.py:get:4",
                "msg": "", "n": 3, "installs": 2, "first": 1, "last": 2, "first_v": "3.3.0", "last_v": "3.4.0",
                "os": "win10"}
        self.assertTrue(safe_row(good))
        self.assertFalse(safe_row(dict(good, kind="chat")))
        self.assertFalse(safe_row(dict(good, place="C:\\Users\\name")))
        self.assertFalse(safe_row(dict(good, n=True)))
        self.assertFalse(safe_row(dict(good, os="windows <script>")))
        self.assertFalse(safe_row(dict(good, frames=" < ".join(["a.py:f:1"] * 7))))
        self.assertFalse(safe_row("not a dict"))


if __name__ == "__main__":
    unittest.main()
