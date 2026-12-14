"""n20261130zi: the admins' Review list of unmatched mods, read from the board. A list only: nothing is matched."""
import os
import shutil
import subprocess
import sys
import tempfile
import tkinter as tk
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME

from soe2.online import unmatched_review as UR  # noqa: E402  the test home is set first

DAY = 1796040000          # 2026-11-30 12:00 UTC
GOT = {"at": DAY, "days": 30, "min": 3, "groups": [
    {"text": "+# to maximum Life", "installs": 3, "variants": 4, "first": DAY - 9 * 86400, "last": DAY - 86400},
    {"text": "Adds # to # Fire Damage", "installs": 5, "variants": 1, "first": DAY - 86400, "last": DAY - 3600}]}


class Logic(unittest.TestCase):
    def test_rows_counts_only(self):
        rows = UR.rows(GOT)
        self.assertEqual([r[1:] for r in rows], [("Adds # to # Fire Damage", 5, 1, "2026-11-30", ""),
                                                ("+# to maximum Life", 3, 4, "2026-11-29", "")])
        self.assertEqual(len({r[0] for r in rows}), 2, "one row id each")

    def test_rows_skip_bad(self):
        bad = {"groups": [None, {}, {"text": ""}, {"text": "x", "installs": "lots"}, "line",
                          {"text": "+# to Spirit", "installs": 4}]}
        self.assertEqual([r[1:] for r in UR.rows(bad)], [("+# to Spirit", 4, 1, "", "")])
        self.assertEqual(UR.rows(None), [])
        self.assertEqual(UR.rows({"groups": "x"}), [])

    def test_rows_list_bases_most_installs_first(self):
        """Owner, 13 Dec: each line names the base types it was sent on; the board sends them most installs first."""
        got = {"groups": [{"text": "+# to Spirit", "installs": 6, "bases": [
            {"base": "Gold Ring", "installs": 4}, {"base": "Ruby Ring", "installs": 2}, {"base": ""}, "x",
            {"base": "Iron Ring", "installs": "lots"}]}]}
        self.assertEqual(UR.rows(got)[0][5], "Gold Ring 4, Ruby Ring 2")
        self.assertEqual(UR.bases([]), "")
        self.assertEqual(UR.bases(None), "")

    def test_status(self):
        self.assertEqual(UR.status(GOT), "2 mods from 3 or more installs. Built 2026-11-30 UTC.")
        self.assertEqual(UR.status({"at": DAY, "groups": [GOT["groups"][0]]}),
                         "1 mod from 3 or more installs. Built 2026-11-30 UTC.")
        self.assertEqual(UR.status({"at": DAY, "groups": []}), UR.EMPTY)
        self.assertEqual(UR.status({"at": 0, "groups": []}), UR.NOT_BUILT)

    def test_the_weekly_count_changes_nothing_here(self):
        """n20261130zj: the board's answer gains a week field; today's app shows the same rows and line."""
        week = dict(GOT, week={"since": DAY - 7 * 86400, "unmatched": 2, "resolved": 1, "review": 2,
                               "line": "This week: 2 unmatched mods, 1 resolved, 2 to review"})
        self.assertEqual(UR.rows(week), UR.rows(GOT))
        self.assertEqual(UR.status(week), UR.status(GOT))

    def test_fetch(self):
        asked = []

        def call(method, path, **_k):
            asked.append((method, path))
            return True, GOT
        self.assertEqual(UR.fetch(call), (True, GOT))
        self.assertEqual(asked, [("GET", "/admin/unmatched")], "one read, nothing sent")
        self.assertEqual(UR.fetch(lambda *a, **k: (False, "not found")), (False, UR.NO_ROUTE))
        self.assertEqual(UR.fetch(lambda *a, **k: (False, "admins only")), (False, "admins only"))
        self.assertEqual(UR.fetch(lambda *a, **k: (True, "odd")), (False, UR.NO_ROUTE))

    def test_resolve(self):
        asked = []

        def call(method, path, body=None, **_k):
            asked.append((method, path, body))
            return True, {"ok": True}
        self.assertEqual(UR.resolve(["+# to maximum Life", "Adds # to # Fire Damage"], call=call), (True, ""))
        self.assertEqual(asked, [("POST", "/admin/unmatched/resolve", {"text": "+# to maximum Life"}),
                                 ("POST", "/admin/unmatched/resolve", {"text": "Adds # to # Fire Damage"})])
        asked.clear()
        self.assertEqual(UR.resolve(["+# to maximum Life"], undo=True, call=call), (True, ""))
        self.assertEqual(asked, [("POST", "/admin/unmatched/resolve", {"text": "+# to maximum Life", "undo": True})])
        self.assertEqual(UR.resolve([], call=call), (True, ""))
        self.assertEqual(UR.resolve(["x"], call=lambda *a, **k: (False, "admins only")), (False, "admins only"))
        self.assertEqual(UR.resolve(["x"], call=lambda *a, **k: (False, "not found")), (False, UR.NO_ROUTE))

    def test_the_board_s_own_test_passes(self):
        """The grouping and the daily job: board/test/unmatched.test.mjs."""
        if not shutil.which("node"):
            self.skipTest("needs node")
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        r = subprocess.run(["node", os.path.join(root, "board", "test", "unmatched.test.mjs")], capture_output=True,
                           text=True, timeout=120)
        self.assertIn("unmatched review: ok", r.stdout, r.stderr[-1500:])


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Window(unittest.TestCase):
    def setUp(self):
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
        from soe2.pages import unmatched_review as page
        answers = [(True, GOT), (True, {"at": DAY, "groups": []}), (False, "admins only")]
        w = page.open_list(self.app, fetch=lambda: answers.pop(0))
        parts = w.ur_parts
        tv = parts["tv"]
        self.assertEqual(len(tv.get_children()), 2)
        self.assertEqual(tv.item(tv.get_children()[0], "values")[0], "Adds # to # Fire Damage")
        self.assertIn("2 mods", parts["msg"].cget("text"))
        self.assertEqual(tv.heading("bases", "text"), "Bases")
        self.assertEqual(tv.ur_tips["bases"], page.BASES_TIP)
        self.assertEqual(str(parts["copy"].cget("state")), "normal")
        kids = [str(x) for x in w.winfo_children()]
        parts["reload"]()
        self.assertEqual(len(tv.get_children()), 0)
        self.assertEqual(parts["msg"].cget("text"), UR.EMPTY)
        self.assertIn("disabled", parts["copy"].state())
        parts["reload"]()
        self.assertEqual(parts["msg"].cget("text"), "admins only")
        self.assertEqual([str(x) for x in w.winfo_children()], kids, "the same widgets after each reload")
        self.assertIs(page.open_list(self.app, fetch=lambda: (True, GOT)), w, "a second open raises the same window")

    def _menu_labels(self, tv, row):
        acts = tv.menu_actions((row,))
        return [(a[0], a[2] if len(a) > 2 else True) for a in acts]

    def test_mark_resolved_and_undo(self):
        from soe2 import listkit
        from soe2.pages import unmatched_review as page
        sent = []

        def resolve(texts, undo=False):
            sent.append((list(texts), undo))
            return True, ""
        w = page.open_list(self.app, fetch=lambda: (True, GOT), resolve=resolve)
        parts = w.ur_parts
        tv = parts["tv"]
        kids = [str(x) for x in w.winfo_children()]
        first, second = tv.get_children()
        self.assertEqual(self._menu_labels(tv, first), [("Mark resolved", True), ("Undo resolved", False)])
        blocks = listkit.menu_blocks(tv.menu_actions((first,)))
        self.assertEqual([a[0] for a in blocks["top"]], ["Mark resolved", "Undo resolved"],
                         "Mark resolved is the menu's first line, the bold one")
        tv.selection_set(first)
        tv.menu_actions((first,))[0][1]()
        self.assertEqual(sent, [(["Adds # to # Fire Damage"], False)])
        self.assertEqual(tv.get_children(), (second,), "the row leaves the list in place")
        self.assertIn("1 mod", parts["msg"].cget("text"))
        self.assertEqual(self._menu_labels(tv, second), [("Mark resolved", True), ("Undo resolved", True)])
        tv.menu_actions((second,))[1][1]()
        self.assertEqual(sent[-1], (["Adds # to # Fire Damage"], True))
        self.assertEqual(len(tv.get_children()), 2, "undo puts the row back")
        self.assertEqual(tv.item(tv.get_children()[0], "values")[0], "Adds # to # Fire Damage", "in its place")
        self.assertIn("2 mods", parts["msg"].cget("text"))
        self.assertEqual(self._menu_labels(tv, second)[1], ("Undo resolved", False), "nothing left to undo")
        self.assertEqual([str(x) for x in w.winfo_children()], kids, "the same widgets after each change")

    def test_mark_resolved_several_and_a_refusal(self):
        from soe2.pages import unmatched_review as page
        answers = [(True, ""), (False, "admins only")]
        w = page.open_list(self.app, fetch=lambda: (True, GOT), resolve=lambda texts, undo=False: answers.pop(0))
        parts = w.ur_parts
        tv = parts["tv"]
        rows = tv.get_children()
        tv.selection_set(rows)
        tv.menu_actions(rows)[0][1]()
        self.assertEqual(tv.get_children(), (), "both rows leave")
        self.assertEqual(parts["msg"].cget("text"), UR.EMPTY)
        self.assertIn("disabled", parts["copy"].state())
        w2 = page.open_list(self.app)
        self.assertIs(w2, w)
        # the board refuses an undo: the rows stay off the list and the board's words show
        parts["undo"]()
        self.assertEqual(tv.get_children(), ())
        self.assertEqual(parts["msg"].cget("text"), "admins only")

    def test_players_get_nothing(self):
        from soe2.pages import unmatched_review as page
        self.app.ur_admin = lambda: False
        self.assertIsNone(page.open_list(self.app, fetch=lambda: (True, GOT)))


if __name__ == "__main__":
    unittest.main()
