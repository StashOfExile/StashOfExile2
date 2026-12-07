"""Bulk Pricing writes your clipboard only when you ask (3.4.0, owner: the first row's name, "Hellion's Dunerunner
Sandals", kept landing on the clipboard while they copied in a web browser).

  * a row the app picks itself (a new item, the list rebuilt, the first row picked) copies nothing
  * your click on one row copies its name (Settings: copy the item's name when you click it)
  * C and O act only on Bulk Pricing, only while the app has the keyboard, never with Ctrl or Alt held
  * F2 does nothing in Bulk Pricing: Stop is the button only

    python3.12 -m unittest tests.test_bulk_no_auto_copy          (or tests/runall.sh)"""
import os
import sys
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))

import test_bulk_layout as BL                             # noqa: E402  (sets HOME first)
from soe2.config import SETTINGS                          # noqa: E402


class NoAutoCopy(unittest.TestCase):
    setUpClass = classmethod(BL.Layout.setUpClass.__func__)
    tearDownClass = classmethod(BL.Layout.tearDownClass.__func__)
    setUp, tearDown, size, pump, fill, pick = (BL.Layout.setUp, BL.Layout.tearDown, BL.Layout.size, BL.Layout.pump,
                                               BL.Layout.fill, BL.Layout.pick)

    def copied(self):
        self.app.copy_name = mock.Mock()
        return self.app.copy_name

    def test_rows_the_app_picks_copy_nothing(self):
        SETTINGS["auto_copy"] = True
        cn = self.copied()
        self.fill(n=3)                                    # the list is built: the first row is picked
        self.assertTrue(self.app.tree.selection(), "the first row is picked")
        self.app.rebuild_tree()                           # (prices came in, a filter changed)
        self.app.rebuild_tree(in_place=True)
        self.pick(2)                                      # (the app jumps to a row: a copy that was already there)
        self.app.bk_autopick(force=True)
        self.pump()
        cn.assert_not_called()

    def click_row(self, rid):
        tree = self.app.tree
        tree.see(str(rid))
        self.pump()
        x, y, w, h = tree.bbox(str(rid), "#1") or tree.bbox(str(rid))
        tree.selection_set(str(rid))
        self.pump()
        return self.app.bk_click_copy(types.SimpleNamespace(x=x + w // 2, y=y + h // 2))

    def test_your_click_copies_the_name(self):
        SETTINGS["auto_copy"] = True
        self.fill(n=3)
        cn = self.copied()
        self.click_row(2)
        cn.assert_called_once_with(self.app.records[2])

    def test_click_copies_nothing_with_the_setting_off(self):
        SETTINGS["auto_copy"] = False
        try:
            self.fill(n=3)
            cn = self.copied()
            self.click_row(2)
            cn.assert_not_called()
        finally:
            SETTINGS["auto_copy"] = True

    def key(self, keysym, state=0, focus=True, page="checks"):
        """A key press as Tk hands it to on_hotkey; focus: the app has the keyboard; page: the page open."""
        self.app.shell = types.SimpleNamespace(active=page)
        w = self.app.tree
        e = types.SimpleNamespace(state=state, widget=w, keysym=keysym)
        fn = mock.Mock()
        with mock.patch.object(self.app.root, "focus_get", lambda: w if focus else None):
            self.app.on_hotkey(e, fn, False)
        return fn.called

    def test_one_key_shortcuts_need_the_app_and_no_ctrl_or_alt(self):
        self.assertTrue(self.key("c"))
        self.assertFalse(self.key("c", state=0x4), "Ctrl+C is not C")
        self.assertFalse(self.key("c", state=0x20000 if sys.platform == "win32" else 0x8), "Alt+C is not C")
        self.assertFalse(self.key("c", focus=False), "the app hasn't the keyboard")

    def test_c_acts_on_bulk_pricing_only(self):
        self.app.shell = types.SimpleNamespace(active="favorites")
        cn = self.copied()
        self.fill(n=2)
        self.pick(1)
        self.app.hk_copy()
        cn.assert_not_called()

    def test_f2_does_nothing(self):
        self.assertEqual(self.app.root.bind_all("<KeyPress-F2>"), "", "no app-wide F2")
        self.assertFalse(hasattr(self.app, "hk_pause"))
        self.assertNotIn("F2", [k for k, *_ in self.app.HOTKEYS])
        self.app.shell = types.SimpleNamespace(active="checks")
        self.app.toggle_pause = mock.Mock()
        self.app.tree.focus_set()
        self.app.tree.event_generate("<KeyPress-F2>")
        self.app.root.update()
        self.app.toggle_pause.assert_not_called()

if __name__ == "__main__":
    unittest.main()
