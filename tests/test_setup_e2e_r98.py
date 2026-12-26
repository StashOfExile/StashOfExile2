"""r98 (owner, step 7: "Setup's toggles don't save"): one end-to-end test per Setup page, on the real app. Each
changes a value on its page, clicks Done the way the button does, and checks the setting changed in SETTINGS and in
settings.json on disk. X or Esc applies nothing: the picks need Done.

    python3.12 -m unittest tests.test_setup_e2e_r98"""
import json
import os
import sys
import tempfile
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-setup-e2e-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402
offline.on()                                            # the whole app starts here: as on a PC with no internet

from soe2.config import P, SETTINGS                     # noqa: E402

SHARE_KEYS = ("usage_ping", "share_prices", "share_asked", "error_reports", "error_asked", "lb_share")


def disk():
    with open(P("settings.json"), encoding="utf-8") as f:
        return json.load(f)


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class SetupEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2.app import App
        cls.app = App(cls.root)
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except tk.TclError:
            pass
        from soe2 import lineicons
        lineicons._CACHE.clear()

    def setUp(self):
        self.app.league_list = ["Standard", "Hardcore", "Test League"]
        self.app.league_var.set("Standard")
        SETTINGS["league"] = "Standard"
        SETTINGS["market_league"] = "Standard"
        self.w = None

    def tearDown(self):
        try:
            if self.w is not None and self.w.winfo_exists():
                self.w.destroy()
        except tk.TclError:
            pass
        self.app.feat_win = None

    def open(self):
        """Settings › General › Features › Run setup again."""
        with mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "", create=True):
            self.w = self.app.features_picker()
        self.root.update()
        self.w.setup_state["shape"].set("full")         # (no Drawer under Xvfb)
        return self.w

    def done(self):
        """To the last page with the Next buttons, then Done - the buttons' own commands."""
        w = self.w
        with mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "", create=True):
            for _ in range(9):
                if str(w.setup_next.cget("text")) == "Done":
                    break
                w.setup_next.invoke()
                self.root.update()
            self.assertEqual(str(w.setup_next.cget("text")), "Done")
            w.setup_next.invoke()
        self.root.update()
        self.assertFalse(w.winfo_exists(), "Done closes Setup")

    def test_features_page(self):
        w = self.open()
        w.setup_go(0)
        key = next(iter(w.setup_state["feats"]))
        from soe2 import features as FEAT
        was = FEAT.page_on(key)                              # 3.4.6: Setup lists pages
        w.setup_state["feats"][key].set(not was)
        self.done()
        self.assertEqual(FEAT.page_on(key), not was)
        self.assertEqual(key in (disk().get("pages_off") or []), was)

    def test_league_on_the_first_page(self):
        w = self.open()
        w.setup_go(0)
        cb = w.setup_league
        cb.set("Hardcore")
        cb.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.done()
        self.assertEqual(SETTINGS["league"], "Hardcore")
        self.assertEqual(disk()["league"], "Hardcore")

    def test_overlay_and_helpers_pages(self):
        from soe2 import features as FEAT
        FEAT.set_on("overlay", True)
        self.app.breach_cfg()["on"] = True
        w = self.open()
        w.setup_state["overlay"].set("yes")
        w.setup_go(4)
        w.setup_state["helpers"]["breach"].set(False)
        self.done()
        self.assertFalse(self.app.helper_switch_on("breach"))
        self.assertFalse(disk()["breach_alert"]["on"])
        self.assertTrue(FEAT.on("overlay"))
        self.assertTrue(disk()["features"]["overlay"])

    def test_overlay_off(self):
        from soe2 import features as FEAT
        FEAT.set_on("overlay", True)
        w = self.open()
        w.setup_state["overlay"].set("no")
        self.done()
        self.assertFalse(FEAT.on("overlay"))
        self.assertFalse(disk()["features"]["overlay"])
        FEAT.set_on("overlay", True)

    def test_sharing_page_only_help_improve(self):
        """r98 step 7: tick only Help improve Stash of Exile, click Done -> only it is on, in Settings and on disk."""
        SETTINGS.update(usage_ping=True, share_prices=True, share_asked=True, error_reports=False, lb_share=True)
        w = self.open()
        for k, v in w.setup_state["share"].items():
            v.set(k == "errors")
        self.done()
        from soe2 import communitymods as CM, errorreports as ER, usage as US
        self.assertEqual((US.on(), CM.sharing(), bool(SETTINGS.get("lb_share", True)), ER.on()),
                         (False, False, False, True))
        self.assertEqual((self.app.usage_var.get(), self.app.cm_share_var.get(), self.app.cy_lb_var.get(),
                          self.app.er_var.get()), (False, False, False, True), "Settings › Privacy & community")
        d = disk()
        self.assertEqual((d.get("usage_ping"), d.get("share_prices"), d.get("lb_share"), d.get("error_reports"),
                          d.get("error_asked")), (False, False, False, True, True))

    def test_sharing_page_turns_things_on(self):
        SETTINGS.update(usage_ping=False, share_prices=False, share_asked=False, error_reports=False,
                        error_asked=False, lb_share=True)
        w = self.open()
        for k in ("usage", "share", "errors"):
            w.setup_state["share"][k].set(True)
        self.done()
        d = disk()
        self.assertEqual((d.get("usage_ping"), d.get("share_prices"), d.get("share_asked"), d.get("error_reports"),
                          d.get("lb_share")), (True, True, True, True, True))
        self.assertEqual((self.app.usage_var.get(), self.app.cm_share_var.get(), self.app.er_var.get()),
                         (True, True, True), "Settings › Privacy & community")

    def test_a_rerun_with_no_change_keeps_everything(self):
        SETTINGS.update(usage_ping=True, share_prices=True, share_asked=True, error_reports=True, error_asked=True,
                        lb_share=False)
        self.open()
        self.done()
        d = disk()
        self.assertEqual([bool(d.get(k)) for k in SHARE_KEYS], [True, True, True, True, True, False])

    def test_x_or_esc_on_the_last_page_applies_nothing(self):
        """Chosen: X and Esc cancel. Nothing changes, so nothing is shared without Done."""
        SETTINGS.update(usage_ping=False, share_prices=False, error_reports=False, lb_share=True)
        from soe2.config import save_json
        save_json("settings.json", SETTINGS)
        for close in ("x", "esc"):
            w = self.open()
            w.setup_go(7)
            for v in w.setup_state["share"].values():
                v.set(not v.get())
            if close == "x":
                w.protocol("WM_DELETE_WINDOW")
                w.tk.call(w.protocol("WM_DELETE_WINDOW"))
            else:
                w.event_generate("<Escape>")
            self.root.update()
            self.assertFalse(w.winfo_exists(), close)
            d = disk()
            self.assertEqual((d.get("usage_ping"), d.get("share_prices"), d.get("error_reports"), d.get("lb_share")),
                             (False, False, False, True), close)


if __name__ == "__main__":
    unittest.main()
