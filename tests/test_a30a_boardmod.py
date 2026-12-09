"""Community History, Inbox and Review queue sort by their headings; Inbox and Review queue sort inside each group."""
import os
import sys
import tempfile
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME

from soe2 import board as B, boardmod_page as BM  # noqa: E402  the test home is set first


def who(name):
    return {"name": name}


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Lists(unittest.TestCase):
    def setUp(self):
        from soe2 import listkit, style
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        style.apply_look()
        listkit._patch_treeview()
        p = self.p = BM.BoardModPage()
        p.root = self.root
        p.dlg_parent = lambda: self.root
        p.run_bg = lambda work, done: done(work())
        p.mm_need_login = lambda _what: False
        p.bm_diff_into = lambda *a, **k: None

    def test_history(self):
        revs = [{"id": i, "created": ts, "author": who(n), "status": "old", "data": {}}
                for i, ts, n in ((1, 1765000000, "Bo"), (2, 1765900000, "Al"), (3, 1765500000, "Cy"))]
        with mock.patch.object(B, "revisions", lambda _pid: (True, {"revisions": revs})):
            self.p.bm_history({"id": 9, "data": {"name": "X"}})
        tv = self.p.bm_hist_tv
        tv.tk.call(tv.heading("when", "command"))
        self.assertEqual(list(tv.get_children()), ["2", "3", "1"], "newest first")
        self.assertEqual(tv.heading("when", "text"), "When ▼")
        tv.tk.call(tv.heading("by", "command"))
        self.assertEqual(list(tv.get_children()), ["2", "1", "3"])
        self.assertEqual((tv.heading("by", "text"), tv.heading("when", "text")), ("By ▲", "When"))

    def test_inbox_sorts_inside_groups(self):
        d = {"suggestions": [{"id": i, "post_name": n, "author": who("Z")} for i, n in ((1, "Rift"), (2, "Abyss"))],
             "mine": [{"id": 3, "post_name": "Ziggurat", "status": "pending"}, {"id": 4, "post_name": "Bog",
                                                                              "status": "live"}]}
        with mock.patch.object(B, "inbox", lambda: (True, d)):
            self.p.bm_inbox()
        tv = self.p.bm_inbox_tv
        self.assertNotIn("#0", tv.sorter.kinds)
        tv.tk.call(tv.heading("strat", "command"))
        self.assertEqual(list(tv.get_children()), ["sug", "mine"], "the groups stay")
        self.assertEqual(list(tv.get_children("sug")), ["s2", "s1"])
        self.assertEqual(list(tv.get_children("mine")), ["m4", "m3"])
        self.assertEqual(tv.heading("strat", "text"), "Strat ▲")

    def test_review_queue_votes(self):
        d = {"revisions": [{"id": i, "post_name": "S", "author": who("A"), "approvals": a, "rejections": 0}
                           for i, a in ((1, 0), (2, 2), (3, 1))]}
        with mock.patch.object(B, "signed_in", lambda: {"reviewer": True}), \
                mock.patch.object(B, "review_queue", lambda: (True, d)):
            self.p.bm_review_queue()
        tv = self.p.bm_rq_tv
        self.assertNotIn("votes", tv.sorter.kinds, "Votes holds two counts: it doesn't sort")
        tv.tk.call(tv.heading("by", "command"))
        self.assertEqual(tv.heading("by", "text"), "By ▲")


if __name__ == "__main__":
    unittest.main()
