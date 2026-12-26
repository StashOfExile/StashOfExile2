"""A115, owner's OK 21 Dec 2026: Setup's lines on every row, Map Boss's line and tip, one Automatic updates switch,
one Share info switch over the 5, and the first Setup's X or Esc applying the X-close defaults.

    python3.12 -m unittest tests.test_setup_a115"""
import os
import sys
import tkinter as tk
import unittest
from tkinter import ttk
from unittest import mock

from soe2.config import SETTINGS
from soe2.core import setup_rules as SR

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SHARE = ("usage", "stats", "share", "lb", "errors")


class Rules(unittest.TestCase):
    def test_updates_on_sets_both(self):
        self.assertEqual(SR.updates_settings(True), {"auto_check_updates": True, "auto_update": True})

    def test_updates_off_sets_both_off(self):
        self.assertEqual(SR.updates_settings(False), {"auto_check_updates": False, "auto_update": False})

    def test_x_close_updates_check_on_install_off(self):
        self.assertEqual(SR.X_CLOSE_UPDATES, {"auto_check_updates": True, "auto_update": False})

    def test_share_mix(self):
        self.assertEqual(SR.share_mix([True] * 5), (True, ""))
        self.assertEqual(SR.share_mix([False] * 5), (False, ""))
        self.assertEqual(SR.share_mix([True, True, True, False, False]), (None, "3 of 5 on"))

    def test_x_close_share_all_off(self):
        self.assertEqual(SR.x_close_share(SHARE), {k: False for k in SHARE})

    def test_page_line_names_the_price_check_key(self):
        self.assertEqual(SR.page_line("pricecheck", "Ctrl+D"), "Price the item under your mouse with Ctrl+D.")
        self.assertEqual(SR.page_line("nosuchpage"), "")

    def test_every_page_and_helper_has_a_line(self):
        from soe2 import features as FEAT
        from soe2.alerts_page import AlertsPage
        for k in FEAT.page_keys():
            if k != "tracker":
                self.assertTrue(SR.page_line(k, "Ctrl+D"), k)
        for _g, ks in AlertsPage.HELPER_GROUPS:
            for k in ks:
                if k not in ("focus", "desecrate"):
                    self.assertIn(k, SR.HELPER_LINES)

    def test_no_parentheses_and_short_tips(self):
        words = [*SR.PAGE_LINES.values(), *SR.HELPER_LINES.values(), *SR.HELPER_TIPS.values(), SR.SKIP_TIP,
                 SR.UPDATES_LINE, SR.UPDATES_TIP_INSTALLS, SR.UPDATES_TIP_ASKS, SR.SHARE_ALL_LINE]
        for t in words:
            self.assertNotIn("(", t)
        for t in (*SR.HELPER_TIPS.values(), SR.SKIP_TIP, SR.UPDATES_TIP_INSTALLS, SR.UPDATES_TIP_ASKS):
            self.assertLessEqual(len(t.split()), 15, t)


def make_app(root):
    from test_setup_340 import make_app as base
    a = base(root)
    a.HELPER_GROUPS = [("In maps", ["breach", "mapboss"]), ("Misc", ["music"])]
    a.HELPER_NAMES = {"breach": "Breach", "mapboss": "Map Boss", "music": "Music Controls"}
    return a


def walk(x, out=None):
    out = [] if out is None else out
    for c in x.winfo_children():
        out.append(c)
        walk(c, out)
    return out


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class SetupSteps(unittest.TestCase):
    first = True

    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("200x100+0+0")
        import gc
        self.addCleanup(gc.collect)
        self.addCleanup(self.root.destroy)
        from soe2 import style
        style.apply_look()
        p = mock.patch.dict(SETTINGS, {"league": "", "usage_ping": False, "usage_stats": False, "share_prices": False,
                                       "error_reports": False, "auto_update": False, "auto_check_updates": False})
        p.start()
        self.addCleanup(p.stop)
        SETTINGS.pop("lb_share", None)
        self.app = make_app(self.root)
        self.app.league_list = []
        q = mock.patch("soe2.config.load_json", lambda *a, **k: {})
        q.start()
        self.addCleanup(q.stop)
        for name in ("soe2.features_page.save_json",):
            s = mock.patch(name, lambda *a, **k: True)
            s.start()
            self.addCleanup(s.stop)
        self.got = {"share": None, "shape": None, "asked": 0, "log": []}
        a = self.app
        a.setup_share_apply = lambda picks: self.got.update(share=dict(picks))
        a.features_apply = lambda: None
        a.alerts_toggle = lambda k, v: None
        a.ov_enabled, a.ov_enable = (lambda: True), (lambda on: None)
        a.drawer_setup_pick = lambda shape: self.got.update(shape=shape)
        a.setup_then_ask = lambda: self.got.update(asked=self.got["asked"] + 1)
        a._say = lambda *a_, **k: None
        a.setup_log = lambda how: self.got["log"].append(how)
        with mock.patch("soe2.features.on", lambda k: True), \
                mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "today's line", create=True):
            self.w = a.features_picker(first=self.first)
        self.root.update()

    def texts(self):
        return [str(c.cget("text")) for c in walk(self.w) if c.winfo_class() == "Label" and c.winfo_ismapped()]

    # ---- step 1 and step 5: the lines show on every row
    def test_step_1_shows_each_page_line_on_its_row(self):
        self.w.setup_go(0)
        self.root.update()
        shown = self.texts()
        for k in self.w.setup_state["feats"]:
            head = SR.PAGE_LINES[k].split("{")[0]
            self.assertTrue(any(head in t for t in shown), k)

    def test_step_1_compact_still_shows_the_lines(self):
        self.w.setup_state["compact"] = True
        self.w.setup_go(0)
        self.root.update()
        shown = self.texts()
        self.assertIn(SR.PAGE_LINES["wealth"], shown)
        self.assertIn(SR.PAGE_LINES["maps"], shown)

    def test_step_5_lines_and_map_boss_tip(self):
        from soe2.style import Tooltip
        self.w.setup_go(4)
        self.root.update()
        shown = self.texts()
        self.assertIn("Beta · " + SR.HELPER_LINES["mapboss"], shown)
        self.assertIn(SR.HELPER_LINES["breach"], shown)
        self.assertIn(SR.HELPER_LINES["music"], shown)
        tips = []
        real = Tooltip.__init__

        def grab(t, widget, text="", *a, **k):
            tips.append(text)
            return real(t, widget, text, *a, **k)
        with mock.patch.object(Tooltip, "__init__", grab), \
                mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "", create=True):
            self.w.setup_go(4)
        self.assertIn(SR.HELPER_TIPS["mapboss"], tips)

    # ---- step 7: Automatic updates
    def test_step_7_one_switch_preselected_on(self):
        self.w.setup_go(7)
        self.root.update()
        boxes = [c for c in walk(self.w) if isinstance(c, ttk.Checkbutton)]
        self.assertEqual([str(b.cget("text")) for b in boxes][:2], [SR.UPDATES_NAME, SR.SHARE_ALL_NAME])
        self.assertTrue(self.w.setup_state["updates"].get(), "ON on a first Setup")
        self.assertNotIn("On", [str(c.cget("text")) for c in walk(self.w) if isinstance(c, ttk.Radiobutton)])
        self.assertIn(SR.UPDATES_LINE, self.texts())

    def _done(self, on):
        self.w.setup_go(7)
        self.w.setup_state["updates"].set(on)
        self.w.setup_done()

    def test_done_with_updates_on_sets_both(self):
        self._done(True)
        self.assertEqual((SETTINGS["auto_check_updates"], SETTINGS["auto_update"]), (True, True))

    def test_done_with_updates_off_sets_both_off(self):
        SETTINGS["auto_check_updates"] = True
        self._done(False)
        self.assertEqual((SETTINGS["auto_check_updates"], SETTINGS["auto_update"]), (False, False))

    # ---- step 7: Share info
    def share(self):
        self.w.setup_go(7)
        self.root.update()
        return self.w.setup_share

    def test_share_info_sets_all_5(self):
        parts = self.share()
        sw = parts["switch"]
        sw.invoke()
        self.root.update()
        self.assertEqual({k: v.get() for k, v in self.w.setup_state["share"].items()}, {k: True for k in SHARE})
        sw.invoke()
        self.root.update()
        self.assertEqual({k: v.get() for k, v in self.w.setup_state["share"].items()}, {k: False for k in SHARE})

    def test_share_info_off_leaves_no_gap_where_the_name_box_was(self):
        """r237 owner's screenshots: on, then off, left the community name's space empty."""
        from soe2 import board as BRD
        with mock.patch.object(BRD, "configured", lambda: True), mock.patch.object(BRD, "signed_in", lambda: None):
            parts = self.share()
            slot = parts["name_box"].master
            off = slot.winfo_height()
            for _again in range(2):
                parts["switch"].invoke()
                self.root.update()
                self.assertGreater(slot.winfo_height(), off + 40, "on: the name box shows")
                parts["switch"].invoke()
                self.root.update()
                self.assertEqual(slot.winfo_height(), off)

    def test_a_mix_shows_mixed(self):
        parts = self.share()
        sh = self.w.setup_state["share"]
        for k in ("usage", "stats", "share"):
            sh[k].set(True)
        self.root.update()
        self.assertEqual(str(parts["mix"].cget("text")), "◐ 3 of 5 on")
        self.assertTrue(parts["mix"].winfo_manager())
        self.assertIn("alternate", parts["switch"].state())
        for k in ("lb", "errors"):
            sh[k].set(True)
        self.root.update()
        self.assertFalse(parts["mix"].winfo_manager(), "all on: no mix line")
        self.assertTrue(parts["all"].get())
        self.assertNotIn("alternate", parts["switch"].state())

    def test_sharing_starts_off_and_the_5_rows_are_folded(self):
        parts = self.share()
        self.assertFalse(parts["all"].get())
        self.assertFalse(any(v.get() for v in self.w.setup_state["share"].values()))
        self.assertFalse(parts["folded"].winfo_manager(), "folded until clicked")
        parts["fold"].event_generate("<Button-1>")
        self.root.update()
        self.assertTrue(parts["folded"].winfo_manager())
        self.assertTrue(str(parts["fold"].cget("text")).endswith(SR.SHARE_FOLD))

    def test_the_window_keeps_its_widgets_on_a_pick(self):
        parts = self.share()
        before = walk(self.w)
        parts["switch"].invoke()
        self.w.setup_state["share"]["lb"].set(False)
        parts["fold"].event_generate("<Button-1>")
        self.root.update()
        after = walk(self.w)
        self.assertTrue(set(before) <= set(after), "a pick, a mix and a fold change widgets in place")
        self.assertTrue(all(c.winfo_exists() for c in before))
        self.w.setup_go(7)
        before = walk(self.w)
        self.w.setup_state["updates"].set(False)
        self.root.update()
        self.assertEqual(walk(self.w), before)

    # ---- X or Esc
    def test_x_applies_the_x_close_defaults(self):
        from soe2 import features as FEAT
        SETTINGS.pop("features_asked", None)
        was = FEAT.page_on("plan")
        with mock.patch.object(FEAT, "set_page", lambda k, v: self.got.setdefault("pages", {}).__setitem__(k, v)), \
                mock.patch.object(FEAT, "set_on", lambda k, v: self.got.__setitem__("overlay", v)):
            self.w.tk.call(self.w.protocol("WM_DELETE_WINDOW"))
        self.root.update()
        self.assertFalse(self.w.winfo_exists())
        self.assertEqual(SETTINGS["features_asked"], "done", "Setup doesn't reopen")
        self.assertEqual((SETTINGS["auto_check_updates"], SETTINGS["auto_update"]), (True, False))
        self.assertEqual(self.got["share"], {k: False for k in SHARE})
        self.assertEqual(self.got["shape"], "full")
        self.assertEqual(self.got["asked"], 0, "no sharing window afterward")
        self.assertTrue(self.got["overlay"])
        self.assertEqual(self.got["pages"]["plan"], was, "same as Skip: an opt-in page stays as it is")
        self.assertTrue(self.got["pages"]["pricecheck"])
        self.assertEqual(self.got["log"], [SR.X_CLOSE_HOW])

    def test_esc_applies_the_same(self):
        SETTINGS.pop("features_asked", None)
        self.w.focus_force()
        self.w.event_generate("<Escape>")
        self.root.update()
        self.assertFalse(self.w.winfo_exists())
        self.assertEqual(SETTINGS["features_asked"], "done")
        self.assertEqual(self.got["shape"], "full")

    # ---- Skip
    def test_skip_is_unchanged_but_its_tip(self):
        from soe2.style import Tooltip
        tips = []
        real = Tooltip.__init__

        def grab(t, widget, text="", *a, **k):
            tips.append(text)
            return real(t, widget, text, *a, **k)
        self.w.destroy()
        self.app.feat_win = None
        with mock.patch.object(Tooltip, "__init__", grab), mock.patch("soe2.features.on", lambda k: True):
            self.w = self.app.features_picker(first=True)
        self.assertIn(SR.SKIP_TIP, tips)
        self.w.setup_skip()
        self.root.update()
        self.assertIsNone(self.got["share"], "Skip never sets sharing")
        self.assertEqual((SETTINGS["auto_check_updates"], SETTINGS["auto_update"]), (False, False),
                         "Skip never sets updates")
        self.assertEqual(self.got["log"], ["Skip"])
        self.assertEqual(self.got["asked"], 0, "the sharing question comes later, after 600 ms")


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class RunAgain(SetupSteps):
    """Settings › Run setup again: X cancels and the Updates switch shows what is set now."""
    first = False

    def test_x_applies_the_x_close_defaults(self):
        SETTINGS["features_asked"] = "done"
        self.w.tk.call(self.w.protocol("WM_DELETE_WINDOW"))
        self.root.update()
        self.assertFalse(self.w.winfo_exists())
        self.assertIsNone(self.got["share"], "nothing applied")
        self.assertEqual((SETTINGS["auto_check_updates"], SETTINGS["auto_update"]), (False, False))

    def test_esc_applies_the_same(self):
        self.w.event_generate("<Escape>")
        self.root.update()
        self.assertIsNone(self.got["share"])

    def test_step_7_one_switch_preselected_on(self):
        self.w.setup_go(7)
        self.assertFalse(self.w.setup_state["updates"].get(), "Run setup again: what is set now")

    def test_skip_is_unchanged_but_its_tip(self):
        pass


if __name__ == "__main__":
    unittest.main()
