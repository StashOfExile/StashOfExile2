"""Alerts: Your reminders sorts by its headings, and the alert card's pickers are the one dropdown."""
import tkinter as tk
import unittest
from unittest import mock

from soe2 import breaks as BR
from soe2.alerts_page import AlertsPage


class Reminders(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()
        from soe2 import listkit
        listkit._patch_treeview()

    def tearDown(self):
        self.root.destroy()

    def test_headings_sort_and_mark(self):
        p = AlertsPage.__new__(AlertsPage)
        p.root = self.root
        p.dlg_parent = lambda: self.root
        custom = [{"text": "Water", "every": 30}, {"text": "Stretch", "every": 120}, {"text": "Food", "every": 5}]
        with mock.patch.dict(BR.SETTINGS, {"breaks": {"on": True, "every": 60, "custom": custom}}):
            win = p.break_custom_open()
            tv = next(w for w in win.winfo_children() if w.winfo_class() == "Treeview")
            self.assertEqual(tv.sorter.kinds, {"#0": "word", "every": "time"})
            tv.tk.call(tv.heading("#0", "command"))
            self.assertEqual([tv.item(i, "text") for i in tv.get_children()], ["Food", "Stretch", "Water"])
            self.assertEqual(tv.heading("#0", "text"), "Reminder ▲")
            tv.tk.call(tv.heading("every", "command"))
            self.assertEqual([tv.item(i, "text") for i in tv.get_children()], ["Stretch", "Water", "Food"])
            self.assertEqual(tv.heading("every", "text"), "Every ▼")
            self.assertEqual(tv.heading("#0", "text"), "Reminder")
            combos = [w for f in win.winfo_children() for w in f.winfo_children() if w.winfo_class() == "TCombobox"]
            self.assertEqual((str(combos[0].cget("state")), int(combos[0].cget("width"))), ("readonly", 10))
            win.destroy()


if __name__ == "__main__":
    unittest.main()
