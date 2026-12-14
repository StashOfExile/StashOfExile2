"""Usage Statistics: counts of pages opened and tools used, a week at a time, sent with no ID."""
import datetime
import os
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME

from soe2.core import usagestats as US  # noqa: E402  the test home is set first

W1, W2, W3 = "2026-W50", "2026-W51", "2026-W52"


class Weeks(unittest.TestCase):
    def test_week_of(self):
        self.assertEqual(US.week_of(datetime.date(2026, 12, 14)), "2026-W51")
        self.assertEqual(US.week_of(datetime.date(2027, 1, 1)), "2026-W53")

    def test_counts_this_week(self):
        s = US.count("pages", "Price Checks", None, W1)
        s = US.count("pages", "Price Checks", s, W1)
        s = US.count("tools", "Read Key", s, W1)
        self.assertEqual(s["pages"], {"Price Checks": 2})
        self.assertEqual(s["tools"], {"Read Key": 1})
        self.assertIsNone(US.report(s, "3.5.0"), "nothing to send during the week")

    def test_a_new_week_sets_the_last_one_aside(self):
        s = US.count("pages", "Price Checks", None, W1)
        s = US.count("tools", "Read Key", s, W2)
        self.assertEqual(s["week"], W2)
        self.assertEqual(s["tools"], {"Read Key": 1})
        self.assertEqual(US.report(s, "3.5.0"), {"week": W1, "v": "3.5.0", "pages": {"Price Checks": 1}, "tools": {}})
        s = US.sent(s, W1)
        self.assertIsNone(US.report(s, "3.5.0"))

    def test_an_unsent_week_is_replaced_by_the_next(self):
        s = US.count("pages", "Price Checks", None, W1)
        s = US.count("pages", "Calendar", s, W2)
        s = US.roll(s, W3)
        self.assertEqual(US.report(s, "v")["week"], W2)
        self.assertEqual(US.report(s, "v")["pages"], {"Calendar": 1})

    def test_an_empty_week_sends_nothing(self):
        s = US.roll(US.roll(None, W1), W2)
        self.assertIsNone(US.report(s, "v"))

    def test_sent_for_another_week_keeps_the_report(self):
        s = US.roll(US.count("tools", "Notes", None, W1), W2)
        self.assertIsNotNone(US.report(US.sent(s, W3), "v"))


class Limits(unittest.TestCase):
    def test_cap_per_name(self):
        s = None
        for _ in range(US.CAP + 20):
            s = US.count("tools", "Read Key", s, W1)
        self.assertEqual(s["tools"]["Read Key"], US.CAP)

    def test_names_and_kinds(self):
        s = US.count("items", "Gold Ring", None, W1)
        s = US.count("pages", "", s, W1)
        s = US.count("pages", "x" * 61, s, W1)
        self.assertEqual((s["pages"], s["tools"]), ({}, {}))

    def test_at_most_max_names(self):
        s = None
        for i in range(US.MAX_NAMES + 5):
            s = US.count("pages", f"Page {i}", s, W1)
        self.assertEqual(len(s["pages"]), US.MAX_NAMES)

    def test_bad_saved_state(self):
        s = US.count("pages", "Calendar", {"week": W1, "pages": {"Calendar": "lots", "Map": -3}, "done": "x"}, W1)
        self.assertEqual(s["pages"], {"Calendar": 1})
        self.assertIsNone(s["done"])

    def test_report_holds_counts_and_version_only(self):
        s = US.roll(US.count("tools", "Read Key", None, W1), W2)
        self.assertEqual(set(US.report(s, "3.5.0")), {"week", "v", "pages", "tools"})

    def test_every_event_tool_is_a_tool(self):
        self.assertTrue(set(US.EVENT_TOOLS.values()) <= set(US.TOOLS))


if __name__ == "__main__":
    unittest.main()


class Sending(unittest.TestCase):
    """soe2/online/usagestats_send.py: the switch, the counts file and the weekly send."""

    def setUp(self):
        from soe2 import config as CF
        from soe2.online import usagestats_send as USS
        self.CF, self.USS = CF, USS
        self.old = CF.SETTINGS.get(USS.KEY)
        CF.save_json(USS.FILE, {})

    def tearDown(self):
        self.CF.SETTINGS[self.USS.KEY] = bool(self.old)
        self.CF.save_json(self.USS.FILE, {})

    def state(self):
        return self.CF.load_json(self.USS.FILE, {})

    def test_off_by_default_counts_nothing(self):
        self.CF.SETTINGS.pop(self.USS.KEY, None)
        self.assertFalse(self.USS.on())
        self.USS.note("pages", "Price Checks")
        self.assertEqual(self.state(), {})
        self.assertFalse(self.USS.send_due(call=lambda *a, **k: self.fail("nothing is sent while off")))

    def test_on_counts_and_sends_the_last_full_week_once(self):
        self.USS.set_on(True)
        self.USS.note("pages", "Price Checks")
        self.USS.note("tools", "Read Key")
        self.assertEqual(self.state()["pages"], {"Price Checks": 1})
        self.assertFalse(self.USS.send_due(call=lambda *a, **k: self.fail("the week isn't over")))
        s = self.state()
        s["week"] = "2020-W01"                                  # the counts are from a finished week
        self.CF.save_json(self.USS.FILE, s)
        got = []

        def call(method, path, body=None, **k):
            got.append((method, path, body))
            return True, {"ok": True}
        self.assertTrue(self.USS.send_due(call=call))
        self.assertEqual(got[0][:2], ("POST", "/usage/week"))
        self.assertEqual(set(got[0][2]), {"week", "v", "pages", "tools"}, "no ID")
        self.assertEqual(got[0][2]["tools"], {"Read Key": 1})
        self.assertFalse(self.USS.send_due(call=call), "sent once")
        self.assertEqual(len(got), 1)

    def test_a_failed_send_is_kept_for_next_time(self):
        self.USS.set_on(True)
        self.CF.save_json(self.USS.FILE, {"week": "2020-W01", "pages": {"Calendar": 2}, "tools": {}})
        self.assertFalse(self.USS.send_due(call=lambda *a, **k: (False, "offline")))
        self.assertEqual(self.state()["done"]["pages"], {"Calendar": 2})

    def test_off_deletes_the_counts(self):
        self.USS.set_on(True)
        self.USS.note("pages", "Price Checks")
        self.USS.set_on(False)
        self.assertEqual(self.state(), {})

    def test_the_owners_words(self):
        self.assertEqual(self.USS.NAME, "Usage Statistics")
        self.assertEqual(self.USS.LINE, "Once a week, sends which pages you opened and which tools you used, "
                                        "and how often. Nothing else.")

    def test_settings_and_setup_draw_the_switch(self):
        from soe2.community_page import share_now, share_rows
        row = [r for r in share_rows() if r[0] == "stats"]
        self.assertEqual(row, [("stats", self.USS.NAME, self.USS.LINE, "")])
        self.assertIn("stats", share_now())


class Hooks(unittest.TestCase):
    def setUp(self):
        from soe2.online import usagestats_send as USS
        self.USS, self.seen = USS, []
        self.real = USS.note
        USS.note = lambda kind, name: self.seen.append((kind, name))

    def tearDown(self):
        self.USS.note = self.real

    def test_events_count_their_tools(self):
        from soe2.app import App
        for ev in (("look",), ("clipread", 3), ("regexkey", 1), ("drawer", "key"), ("drawer", "esc_game"),
                   ("priced", 1), ("goto",)):
            App._usage_note(ev)
        self.assertEqual(self.seen, [("tools", "Read Key"), ("tools", "Item copy"), ("tools", "Regex key"),
                                     ("tools", "Drawer key"), ("tools", "Go to anything")])

    def test_every_page_name_is_one_the_board_takes(self):
        import json
        import glob
        import re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "board", "src", "usage_names.json"), encoding="utf-8") as f:
            known = json.load(f)
        titles = set()
        for path in glob.glob(os.path.join(root, "soe2", "modules", "*.py")):
            with open(path, encoding="utf-8") as f:
                titles |= set(re.findall(r'^\s*key, title\b[^=]*=\s*"[^"]*",\s*"([^"]+)"', f.read(), re.M))
        self.assertGreater(len(titles), 20, "the page titles were found")
        self.assertEqual(sorted(titles - set(known["pages"])), [])
        self.assertEqual(sorted(US.TOOLS), known["tools"])


class AdminRows(unittest.TestCase):
    def test_least_used_first_newest_week_first(self):
        from soe2.online import usage_review as UR
        got = {"weeks": [{"week": "2026-W50", "reports": 3, "pages": [{"name": "Calendar", "total": 9, "installs": 3}],
                          "tools": [{"name": "Notes", "total": 1, "installs": 1}]},
                         {"week": "2026-W51", "reports": 1, "pages": [{"name": "Mod Lab", "total": 2, "installs": 1},
                                                                       {"name": "Bad", "total": "x"}, "y"],
                          "tools": []}]}
        self.assertEqual([r[1:] for r in UR.rows(got)], [("2026-W51", "Page", "Mod Lab", 2, 1),
                                                         ("2026-W50", "Tool", "Notes", 1, 1),
                                                         ("2026-W50", "Page", "Calendar", 9, 3)])
        self.assertEqual(UR.status(got), "Newest week 2026-W51: 1 report.")
        self.assertEqual(UR.status({"weeks": []}), UR.EMPTY)
        self.assertEqual(UR.rows(None), [])


@unittest.skipUnless(os.environ.get("DISPLAY") or __import__("sys").platform == "win32", "needs a display")
class AdminWindow(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        from soe2 import listkit, style
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        style.apply_look()
        listkit._patch_treeview()

        class App:
            pass
        a = self.app = App()
        a.root = self.root
        a.dlg_parent = lambda: self.root
        a.run_bg = lambda work, done: done(work())
        a.ur_admin = lambda: True

    def test_fills_and_reload_keeps_widgets(self):
        from soe2.pages import usage_review as page
        got = {"weeks": [{"week": "2026-W51", "reports": 2, "pages": [{"name": "Mod Lab", "total": 2, "installs": 1}],
                          "tools": [{"name": "Read Key", "total": 9, "installs": 2}]}]}
        answers = [(True, got), (True, {"weeks": []}), (False, "admins only")]
        w = page.open_list(self.app, fetch=lambda: answers.pop(0))
        parts = w.us_parts
        tv = parts["tv"]
        self.assertEqual([tv.item(i, "values")[2] for i in tv.get_children()], ["Mod Lab", "Read Key"])
        self.assertEqual(parts["msg"].cget("text"), "Newest week 2026-W51: 2 reports.")
        self.assertFalse(parts["copy"].instate(["disabled"]))
        kids = [str(x) for x in w.winfo_children()]
        parts["reload"]()
        self.assertEqual(tv.get_children(), ())
        self.assertEqual(parts["msg"].cget("text"), "No reports yet.")
        self.assertTrue(parts["copy"].instate(["disabled"]), "Copy all needs rows")
        parts["reload"]()
        self.assertEqual(parts["msg"].cget("text"), "admins only")
        self.assertEqual([str(x) for x in w.winfo_children()], kids, "a reload keeps every widget")
        self.assertIs(page.open_list(self.app), w, "a second open raises the same window")

    def test_not_for_players(self):
        from soe2.pages import usage_review as page
        self.app.ur_admin = lambda: False
        self.assertIsNone(page.open_list(self.app, fetch=lambda: self.fail("nothing is asked")))
