"""Owner, 23 Dec 2026: Setup's theme and Overlay steps by picture, and Setup once more for players who have the app:
their own picks set, a line on step 1 that says not to skip it, and Skip changes nothing."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from soe2 import migrations as M  # noqa: E402
from soe2.config import SETTINGS  # noqa: E402
from soe2.core import setup_rules as SR  # noqa: E402
import test_setup_a115 as A115  # noqa: E402


class Once(unittest.TestCase):
    def test_only_players_who_have_the_app(self):
        old, new = {"seen_version": "3.4.13"}, {}
        M._setup_again_a151(old)
        M._setup_again_a151(new)
        self.assertTrue(old["setup_again"])
        self.assertNotIn("setup_again", new)
        self.assertIn("setup_again_a151", [s[0] for s in M.STEPS])


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Again(unittest.TestCase):
    setUp0 = A115.SetupSteps.setUp
    texts = A115.SetupSteps.texts
    first = False

    def setUp(self):
        self.setUp0()
        self.w.destroy()
        self.app.feat_win = None
        self.look = {"look": "classic", "layout": "xpbar"}
        self.app.merged_layout, self.app.ov_look = (lambda: self.look["layout"]), (lambda: self.look["look"])
        self.app.tracker_cfg = lambda: self.look
        self.app.merged_set = lambda layout=None: self.look.update(layout=layout, built=self.look.get("built", 0) + 1)
        self.app.drawer_defer = lambda fn: False
        from soe2.config import APP_VERSION
        SETTINGS.update(setup_again=True, features_asked="done", seen_version=APP_VERSION, whatsnew_lead=APP_VERSION)
        with mock.patch("soe2.whatsnew.lead_due", lambda *a: False), mock.patch("soe2.features.on", lambda k: True), \
                mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "line", create=True):
            self.w = self.app.features_maybe()
        self.root.update()

    def test_step_1_says_not_to_skip_it(self):
        self.assertIsNotNone(self.w)
        shown = self.texts()
        for t in (SR.UPDATE_HEAD, SR.UPDATE_LINE, SR.UPDATE_SKIP):
            self.assertIn(t, shown)

    def test_their_own_overlay_is_picked(self):
        st = self.w.setup_state
        self.assertEqual((st["layout"], st["style"]), ("xpbar", "classic"))

    def test_skip_changes_nothing_and_it_stays_away(self):
        with mock.patch.object(self.app, "alerts_toggle", side_effect=AssertionError), \
                mock.patch.object(self.app, "features_apply", side_effect=AssertionError):
            self.w.setup_skip_link.event_generate("<Button-1>")
            self.root.update()
        self.assertFalse(self.w.winfo_exists())
        self.assertNotIn("setup_again", SETTINGS)
        self.assertEqual(self.look, {"look": "classic", "layout": "xpbar"})
        self.assertIsNone(self.got["share"])
        self.assertIsNone(self.app.features_maybe())

    def test_setup_is_small_and_never_scrolls(self):
        """r236 owner: it filled a 1440p screen. One size of its own, on any screen."""
        from soe2 import features_page as FP
        st = self.w.setup_state
        ui = max(1.0, float(self.w.tk.call("tk", "scaling")) / (96 / 72))
        self.assertLessEqual(st["size"][1], int(FP.SETUP_H * ui))
        self.assertFalse(st["scroll"], st["heights"])

    def test_the_style_under_the_mouse_is_shown(self):
        """r236 owner: "hover on the styles doesn't show the preview". The real mouse, on the row's name."""
        self.w.setup_go(3)
        self.root.update()
        look = self.w.setup_look

        def mouse_on(k):
            lab = look.rows[k][1]
            lab.event_generate("<Motion>", warp=True, x=lab.winfo_width() // 2, y=lab.winfo_height() // 2)
            done = self.root.after(300, lambda: None)
            while str(done) in str(self.root.tk.call("after", "info")):
                self.root.update()
        mouse_on("ledger")
        mouse_on("gloom")
        self.assertEqual(look.shown, "gloom")
        self.assertEqual(look.style, "classic", "only a click picks it")
        look.note.event_generate("<Motion>", warp=True, x=2, y=2)
        done = self.root.after(300, lambda: None)
        while str(done) in str(self.root.tk.call("after", "info")):
            self.root.update()
        self.assertEqual(look.shown, "classic", "off the list: the picked one again")

    def test_done_sets_the_picked_look_once(self):
        self.w.setup_go(3)
        self.w.setup_look.pick(layout="panel")
        self.w.setup_look.pick(style="ledger")
        self.w.setup_done()
        self.assertEqual(self.look, {"look": "ledger", "layout": "panel", "built": 1})
        self.assertNotIn("setup_again", SETTINGS)

    def test_done_with_no_change_rebuilds_nothing(self):
        self.w.setup_done()
        self.assertNotIn("built", self.look)


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class New(unittest.TestCase):
    setUp = A115.SetupSteps.setUp
    texts = A115.SetupSteps.texts
    first = True

    def test_a_new_player_sees_no_update_line_and_gets_bloodsteel(self):
        self.assertNotIn(SR.UPDATE_HEAD, self.texts())
        st = self.w.setup_state
        self.assertEqual((st["layout"], st["style"]), ("panel", "bloodsteel"))
        self.app.setup_look_apply = lambda layout, style: self.got.update(look=(layout, style))
        self.w.setup_skip()
        self.assertEqual(self.got["look"], ("panel", "bloodsteel"), "Skip keeps the new default")


if __name__ == "__main__":
    unittest.main()
