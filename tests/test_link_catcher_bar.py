"""r213 owner: Link Catcher's button on the Overlay bar, beside Notes and Calc. It sits there only while Link Catcher
is on; a click shows the box with the caught links and the next click hides it, the same box and rows each time; a
click on a link keeps the box up.

    DISPLAY=:88 python3.12 -m unittest tests.test_link_catcher_bar"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk  # noqa: E402

import test_split_layout as T  # noqa: E402  its FakeApp: the overlay's drawing parts with the rest stubbed
from soe2.config import SETTINGS  # noqa: E402
from soe2.core import linkcatch as LC  # noqa: E402
from soe2.helpers import linkcatch_box as LB  # noqa: E402
from soe2.helpers import linkcatch_win as LCW  # noqa: E402
from soe2.merged_page import MergedOverlay  # noqa: E402
from soe2.ovframed import FramedOverlay  # noqa: E402


class App(FramedOverlay, T.FakeApp):
    """The real bar_buttons, with every other tool switched off."""

    def __init__(self, root):
        super().__init__(root, "micro", layout="xpbar")
        self.mg_win = None
        self.br_reader = object()

    def bar_buttons(self):
        return MergedOverlay.bar_buttons(self)

    def bar_cfg(self):
        return {"app": False}

    def ovr_cfg(self):
        return {"on": False}

    def notes_on_bar(self):
        return False

    def calc_on_bar(self):
        return False

    def stopwatch_on_bar(self):
        return False

    def regex_on_bar(self):
        return False

    def vendor_on_bar(self):
        return False

    def ov_enabled(self):
        return True

    def ov_tip_hide(self, _e=None):
        pass


class LinkCatcherOnTheBar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        T._fresh_caches()
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        T._fresh_caches()

    def setUp(self):
        SETTINGS.pop(LC.SETTING, None)
        LC.cfg()["on"] = True
        self.app = App(self.root)
        self.patches = [mock.patch("soe2.alerts_page.game_rect", return_value=(0, 0, 1920, 1080)),
                        mock.patch("soe2.overlaywin.foreground_ok", return_value=True),
                        mock.patch.object(LB, "save_json"), mock.patch.object(LCW, "save_json"),
                        mock.patch.object(LCW, "_read_history", return_value=None)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        b = getattr(self.app, "_lc_box", None)
        if b is not None:
            b.w.destroy()
        if self.app.mg_win is not None:
            self.app.mg_win.destroy()
        for p in self.patches:
            p.stop()
        SETTINGS.pop(LC.SETTING, None)

    def draw(self):
        """The Bar as the running Overlay draws it. -> its canvas."""
        a = self.app
        a.tracker_helpers_paint = a.merged_close = a.overlay_lock = lambda *x: None
        a.rx_ov_shown = lambda: False
        a.cfg["layout"] = "xpbar"
        a.hud_spots = lambda layout=None: [(573, 1024, 774, 40)]
        a._fr_build({"timer": True})
        a.mg_win.deiconify()
        self.root.update()
        return a.fr_wins[0][2]

    def click(self, cv):
        x0, y0, x1, y1 = cv._fr_at["mg_linkcatch"]
        at = {"x": (x0 + x1) // 2, "y": (y0 + y1) // 2, "rootx": 500, "rooty": 500}
        cv.event_generate("<ButtonPress-1>", **at)
        cv.event_generate("<ButtonRelease-1>", **at)
        self.root.update()

    def lit(self):
        self.app.fr_paint()
        return "linkcatch" in self.app.fr_wins[0][2]._fr_said["on"]

    def test_the_button_shows_only_while_link_catcher_is_on(self):
        self.assertIn("linkcatch", self.app.bar_buttons())
        LC.cfg()["on"] = False
        self.assertNotIn("linkcatch", self.app.bar_buttons())

    def test_its_tooltip_is_its_name(self):
        self.assertEqual(MergedOverlay.TOOL_TIPS["linkcatch"], LC.WORDS["name"])
        cv = self.draw()
        self.assertTrue(cv.find_withtag("mg_linkcatch"))
        self.assertIn("mg_linkcatch", cv._ov_zones)

    def test_a_click_shows_the_box_and_the_next_hides_it_in_place(self):
        cv = self.draw()
        self.click(cv)
        box = self.app._lc_box
        self.assertTrue(box.shown())
        self.assertNotEqual(box.w.state(), "withdrawn")
        self.assertEqual(box.note.cget("text"), LC.WORDS["empty"], "no links yet: the empty line")
        win, frames, note = box.w, [s["frame"] for s in box.slots], box.note
        self.assertTrue(self.lit())
        self.click(cv)
        self.assertFalse(box.shown())
        self.assertEqual(box.w.state(), "withdrawn")
        self.assertFalse(self.lit(), "the icon is no longer lit")
        self.click(cv)
        self.assertTrue(box.shown())
        self.assertIs(self.app._lc_box, box)
        self.assertIs(box.w, win, "the same window, not rebuilt")
        self.assertIs(box.note, note)
        self.assertEqual([s["frame"] for s in box.slots], frames, "the same rows")
        self.assertTrue(all(f.winfo_exists() for f in frames))

    def test_the_box_lists_the_caught_links_and_the_empty_line_goes(self):
        LCW.catch(self.app, {"channel": "Local", "links": LC.find("claude.ai")})
        box = self.app._lc_box
        box.close()
        cv = self.draw()
        self.click(cv)
        self.assertTrue(box.shown())
        self.assertEqual(box.slots[0]["site"].cget("text"), "claude.ai ↗")
        self.assertNotEqual(box.note.cget("text"), LC.WORDS["empty"])

    def test_a_click_on_a_row_keeps_the_box_up(self):
        LCW.catch(self.app, {"channel": "Local", "links": LC.find("claude.ai")})
        box = self.app._lc_box
        slot = box.slots[0]
        with mock.patch("webbrowser.open") as op:
            box._press(slot, mock.Mock(x_root=10, y_root=10))
            self.assertTrue(box._release(slot, mock.Mock(x_root=10, y_root=10)))
        op.assert_called_once_with("https://claude.ai")
        self.assertTrue(box.shown())
        self.assertNotEqual(box.w.state(), "withdrawn")
        self.assertIs(box.slots[0], slot)

    def catch(self, text):
        LCW.catch(self.app, {"channel": "Local", "links": LC.find(text)})

    def test_it_opens_by_itself_once_ever(self):
        """A146, owner: "It should only ever pop up one time, the first time a link appears"."""
        self.catch("claude.ai")
        box = self.app._lc_box
        self.assertTrue(box.shown())
        self.assertTrue(LC.cfg()["box_seen"], "the setting remembers")
        box.close()
        self.catch("example.com")
        self.assertFalse(box.shown(), "a later link never opens it")
        self.assertEqual(box.slots[0]["site"].cget("text"), "example.com ↗", "caught all the same")
        LCW.set_on(self.app, False)
        LC.cfg()["on"] = True
        self.catch("example.org")
        self.assertFalse(box.shown(), "off and on again is not a first time")
        self.assertTrue(LB.toggle(self.app), "the button still opens it")
        self.assertEqual(box.slots[0]["site"].cget("text"), "example.org ↗")

    def test_after_a_restart_it_stays_closed_and_links_are_caught(self):
        LC.cfg()["box_seen"] = True
        self.catch("claude.ai")
        self.assertIsNone(getattr(self.app, "_lc_box", None))
        self.assertTrue(LB.toggle(self.app))
        self.assertEqual(self.app._lc_box.slots[0]["site"].cget("text"), "claude.ai ↗")

    def test_a_first_link_with_the_overlay_off_does_not_use_up_the_one_time(self):
        with mock.patch.object(self.app, "ov_enabled", return_value=False):
            self.catch("claude.ai")
        self.assertFalse(LC.cfg().get("box_seen"))
        self.catch("example.com")
        self.assertTrue(self.app._lc_box.shown())

    def test_with_link_catcher_off_a_click_shows_nothing(self):
        LC.cfg()["on"] = False
        self.assertFalse(LB.toggle(self.app))
        self.assertIsNone(getattr(self.app, "_lc_box", None))


if __name__ == "__main__":
    unittest.main()
