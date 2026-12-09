"""Calendar: the list sorts by Name and Kind; the time pickers are the one dropdown."""
import datetime as dt
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

from soe2 import calendar_data as CD, calendar_page


def boxes(w):
    out = []
    for c in w.winfo_children():
        if c.winfo_class() == "TCombobox":
            out.append(c)
        out += boxes(c)
    return out


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Page(unittest.TestCase):
    def setUp(self):
        from soe2 import listkit, style
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        style.apply_look()
        listkit._patch_treeview()
        CD.reset({})
        for target, repl in ((CD, ("save", lambda: True)), (calendar_page, ("save_json", lambda *a: True))):
            p = mock.patch.object(target, *repl)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(CD.reset)
        day = dt.date.today() + dt.timedelta(days=3)
        CD.set_board([{"id": i, "kind": k, "name": n, "start": CD.at(day, h), "end": 0}
                      for i, k, n, h in (("b1", "race", "Mid", 9), ("b2", "league", "Zed", 12),
                                         ("b3", "race", "Alpha", 20))])

        class H(calendar_page.CalendarPage):
            def list_register(self, key, tree, delete=None, multi=True):
                pass

            def dlg_parent(self):
                return self.root

            def share_is_admin(self):
                return True

            def cal_plan_shown(self):
                return True

            def run_bg(self, work, done):
                return done(work())
        self.h = H()
        self.h.root = self.root
        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)
        with mock.patch.object(self.root, "after", lambda *a, **k: None):
            self.h.build_calendar(body)
        self.h.cal_view.pick("List", notify=False)
        self.h.cal_view_changed(save=False)
        self.root.update()

    def test_list_sorts_by_name_and_kind(self):
        tv = self.h.cal_tv
        self.assertEqual(tv.sorter.kinds, {"#0": "word", "kind": "word"})
        tv.tk.call(tv.heading("#0", "command"))
        self.assertEqual(list(tv.get_children()), ["b3", "b1", "b2"])
        self.assertEqual(tv.heading("#0", "text"), "Name ▲")
        tv.tk.call(tv.heading("#0", "command"))
        self.assertEqual(list(tv.get_children()), ["b2", "b1", "b3"])
        self.assertEqual(tv.heading("#0", "text"), "Name ▼")
        self.h.cal_refresh()
        self.root.update()
        self.assertEqual(list(tv.get_children()), ["b2", "b1", "b3"], "a refill keeps the order")

    def test_time_pickers(self):
        row, read = calendar_page.CalendarPage._cal_time(self.root, 20, 30)
        got = boxes(row)
        self.assertIn(len(got), (2, 3))
        self.assertEqual([str(b.cget("state")) for b in got], ["readonly"] * len(got))
        self.assertEqual([int(b.cget("width")) for b in got[:2]], [3, 3])
        self.assertEqual(read(), (20, 30))


if __name__ == "__main__":
    unittest.main()
