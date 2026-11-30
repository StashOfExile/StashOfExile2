"""r87 (owner): two results that were Not right, fixed before r93.
1. The Drawer opened on the other side once by a price check came back on that side after a taskbar restore.
2. The read mark said "Reading the screen" on a press where no helper found anything."""
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

os.environ.setdefault("HOME", tempfile.mkdtemp(prefix="soe2-r87-"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import drawer as D
from soe2 import drawer_page as DP


class Host(DP.DrawerHost):
    def __init__(self):
        self.cfg = {"share": 0.3}
        self.placed = []
        self.drawer_st = D.DrawerState("drawer", "right")
        self.drawer_st.away()
        self.drawer_ad = types.SimpleNamespace(outer_rect=lambda: (0, 0, 700, 1400), hwnd=lambda: None,
                                               place=lambda r: self.placed.append(r))
        self.root = None
        self._drawer_side_now, self._drawer_rect_now, self._drawer_dock_miss = "left", None, 0
        self._drawer_showing_until = 0

    def drawer_cfg(self):
        return self.cfg

    def drawer_wm_state(self):
        return "normal"

    def drawer_game_rect(self):
        return (0, 0, 2560, 1440)

    def _drawer_compact(self):
        pass

    def apply_topmost(self):
        pass

    def drawer_strip_paint(self):
        pass

    def drawer_asks_soon(self, ms=1500):
        pass


class TaskbarRestore(unittest.TestCase):
    def test_restore_uses_your_side_not_the_price_checks_flip(self):
        h = Host()
        h.drawer_on_map()
        self.assertEqual(h._drawer_side_now, "right")
        self.assertTrue(h.placed)
        x, _y, w, _h = h.placed[-1]
        self.assertEqual(x + w, 2560)                    # (docked on the game's right edge)


class ReadMarkFound(unittest.TestCase):
    def test_top_up_counts_only_an_inventory_with_items(self):
        from soe2 import topup_page as TP
        self.assertFalse(TP.inventory_found({"open": True, "cells": []}))
        self.assertFalse(TP.inventory_found({"open": False}))
        self.assertFalse(TP.inventory_found(None))
        self.assertTrue(TP.inventory_found({"open": True, "cells": [{"name": "Orb"}]}))

    def test_a_job_with_no_found_is_not_counted_as_found(self):
        from soe2 import temple_page as TM
        self.assertFalse(TM.console_found(None))
        self.assertFalse(TM.console_found((None, None, None, None)))
        self.assertTrue(TM.console_found(({"have": 18}, [], None, None)))


if __name__ == "__main__":
    unittest.main()
