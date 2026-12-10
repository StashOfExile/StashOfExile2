"""3.4.0 owner: the window's X keeps the app running in the tray; Quit, the updater and Close to system tray OFF still
close it fully. One tray setting, an ON | OFF switch applied immediately; the old two migrate. Go to Hideout starts on F5 for new
installs only."""
import inspect
import os
import sys
import types
import tkinter as tk
import unittest
from types import SimpleNamespace
from unittest import mock

from soe2 import app as A
from soe2 import overlay as OV
from soe2.config import SETTINGS


def fake(tray_ok=True):
    calls = []
    me = SimpleNamespace(calls=calls, in_tray=False,
                         tray=SimpleNamespace(available=tray_ok, show_icon=lambda: tray_ok),
                         root=SimpleNamespace(withdraw=lambda: calls.append("withdraw"),
                                              after=lambda ms, f: calls.append("notice")),
                         shell=SimpleNamespace(hide_all=lambda: calls.append("hide_all")),
                         on_close=lambda: calls.append("on_close"), x_notice=lambda: None)
    return me


class X(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(SETTINGS, {"x_action": "tray", "x_notice_off": False})
        p.start()
        self.addCleanup(p.stop)

    def test_x_puts_the_app_in_the_tray_and_says_so_once(self):
        me = fake()
        A.App.on_x(me)
        self.assertEqual(me.calls, ["hide_all", "withdraw", "notice"])
        self.assertTrue(me.in_tray)

    def test_dont_show_again_keeps_the_notice_away(self):
        SETTINGS["x_notice_off"] = True
        me = fake()
        A.App.on_x(me)
        self.assertNotIn("notice", me.calls)

    def test_the_setting_makes_x_quit(self):
        SETTINGS["x_action"] = "close"
        me = fake()
        A.App.on_x(me)
        self.assertEqual(me.calls, ["on_close"])

    def test_no_tray_means_x_quits(self):
        me = fake(tray_ok=False)
        A.App.on_x(me)
        self.assertEqual(me.calls, ["on_close"])

    def test_quit_and_the_updater_still_close_fully(self):
        self.assertIn("self.on_close()", inspect.getsource(A.App.ev_tray))
        upd = inspect.getsource(A.App)
        self.assertIn("self.on_close()\n        os._exit(0)", upd, "the updater closes, then exits the process")
        self.assertIn("self.root.destroy()", inspect.getsource(A.App.on_close))

    def test_the_window_x_goes_through_on_x(self):
        self.assertIn('root.protocol("WM_DELETE_WINDOW", self.on_x)', inspect.getsource(A.App.__init__))

    def test_on_x_starts_no_timer_or_reading(self):
        src = inspect.getsource(A.App.on_x)
        for word in ("clip", "screen", "read", "Thread", "every"):
            self.assertNotIn(word, src.split('"""')[-1], word)

    def test_one_setting_on_general_window(self):
        self.assertEqual(A.App.FINE_WINDOW, ("x_action",))
        spec = [f for f in A.App.FINE if f[0] == "x_action"]
        self.assertEqual([f[1] for f in spec], ["Close to system tray"])
        self.assertEqual(spec[0][2], "switch")              # owner: an ON | OFF switch, not a dropdown
        self.assertEqual(spec[0][3], ("close", "tray"))     # (OFF value, ON value): the x_action values stay
        self.assertEqual(spec[0][6], "")                    # owner: no "Applies immediately" after it

    def test_the_name(self):
        from soe2 import names
        self.assertIn("Close to system tray", names.FEATURES)
        self.assertNotIn("When you click X", names.FEATURES)
        for old in ("When you click X", "X closes the app", "Put away to the system tray"):
            self.assertEqual(names.OLD[old], "Close to system tray", old)

    def test_applied_at_once(self):
        SETTINGS["x_action"] = "close"                      # (on_x reads it on each X: no restart)
        me = fake()
        A.App.on_x(me)
        self.assertEqual(me.calls, ["on_close"])
        SETTINGS["x_action"] = "tray"
        me = fake()
        A.App.on_x(me)
        self.assertIn("withdraw", me.calls)

    def test_a_minimize_stays_on_the_taskbar(self):
        src = inspect.getsource(A.App.on_unmap)
        self.assertNotIn("show_icon", src)
        self.assertFalse(hasattr(A.App, "go_tray"))


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Notice(unittest.TestCase):
    def test_dont_show_again_is_saved(self):
        root = tk.Tk()
        import gc
        self.addCleanup(gc.collect)             # (runs after destroy: Tk's leftovers go on the main thread)
        self.addCleanup(root.destroy)
        from soe2 import style
        style.apply_look()
        me = SimpleNamespace(root=root)
        with mock.patch.dict(SETTINGS, {"x_notice_off": False}), mock.patch.object(A, "save_json", lambda *a: True):
            w = A.App.x_notice(me)
            texts = [c.cget("text") for c in w.winfo_children() if "text" in c.keys()]
            self.assertIn("Still running in the tray. Right-click the tray icon to quit.", texts)
            box = [c for c in w.winfo_children() if c.winfo_class() == "TCheckbutton"][0]
            box.invoke()
            [c for c in w.winfo_children() if c.winfo_class() == "TButton"][0].invoke()
            self.assertTrue(SETTINGS["x_notice_off"])


class Migration(unittest.TestCase):
    def run_step(self, S):
        from soe2 import migrations
        S["migrations_done"] = [s[0] for s in migrations.STEPS if s[0] != "x_action_340"]
        self.assertEqual(migrations.run(S, "settings"), ["x_action_340"])
        self.assertNotIn("tray", S)
        return S["x_action"]

    def test_x_quit_keeps_close(self):
        old = {"x_action": "tray", "x_closes": True, "tray": True}      # removed keys: old settings, test data
        self.assertEqual(self.run_step(old), "close")

    def test_x_to_the_tray_keeps_the_tray(self):
        old = {"x_action": "tray", "x_closes": False, "tray": False}    # removed keys: old settings, test data
        self.assertEqual(self.run_step(old), "tray")

    def test_a_new_install_keeps_the_default(self):
        self.assertEqual(self.run_step({"x_action": "tray"}), "tray")


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class SettingsRow(unittest.TestCase):
    def test_the_switch_saves_at_once(self):
        root = tk.Tk()
        import gc
        self.addCleanup(gc.collect)
        self.addCleanup(root.destroy)
        from soe2 import style
        from soe2.settings_page import SettingsPage
        style.apply_look()
        me = SimpleNamespace(root=root, FINE=A.App.FINE, _below_text=SettingsPage._below_text,
                             _fine_on=SettingsPage._fine_on)
        me.on_fine = lambda k: SettingsPage.on_fine(me, k)
        f = tk.Frame(root)
        with mock.patch.dict(SETTINGS, {"x_action": "tray"}), mock.patch("soe2.settings_page.save_json",
                                                                           lambda *a: True):
            SettingsPage.build_fine_tuning(me, f, keys=A.App.FINE_WINDOW, defaults=False)
            box = [c for c in f.winfo_children()[0].winfo_children() if c.winfo_class() == "TCheckbutton"]
            self.assertEqual([b.cget("text") for b in box], ["Close to system tray"])
            self.assertEqual([c.winfo_class() for c in f.winfo_children()[0].winfo_children()], ["TCheckbutton"])
            self.assertTrue(me.fine_vars["x_action"].get())             # default ON: X keeps the app in the tray
            box[0].invoke()
            self.assertEqual(SETTINGS["x_action"], "close")             # OFF: X quits
            box[0].invoke()
            self.assertEqual(SETTINGS["x_action"], "tray")
            SETTINGS["x_action"] = "close"
            SettingsPage.fine_defaults(me, ["x_action"])
            self.assertEqual(SETTINGS["x_action"], "tray")
            self.assertTrue(me.fine_vars["x_action"].get())


class HideoutKey(unittest.TestCase):
    def test_new_installs_start_on_f5(self):
        self.assertEqual(OV.DEFAULTS["hideout_key"], "F5")
        s = {}
        OV.keep_hideout_key(s, fresh=True)
        self.assertNotIn("hideout_key", s.get("overlay", {}))

    def test_an_existing_install_keeps_f1(self):
        s = {"seen_version": "3.3.3"}
        OV.keep_hideout_key(s, fresh=False)
        self.assertEqual(s["overlay"]["hideout_key"], "F1")

    def test_a_changed_key_stays(self):
        s = {"overlay": {"hideout_key": "F7"}}
        OV.keep_hideout_key(s, fresh=False)
        self.assertEqual(s["overlay"]["hideout_key"], "F7")


if __name__ == "__main__":
    unittest.main()


class QuitFromTheLoop(unittest.TestCase):
    """Issue #313: Quit from the tray runs inside poll_events. After the window is gone the loop draws nothing more
    (each status step logged a TclError on destroyed widgets) and isn't scheduled again."""

    def loop(self, events):
        import queue
        calls = []
        q = queue.Queue()
        for e in events:
            q.put(e)

        def close():
            calls.append("quit")
            me._closing = True

        me = SimpleNamespace(
            calls=calls, ui_q=q, dirty=False, last_save=0,
            ev_tray=lambda what: close() if what == "quit" else calls.append("tray " + what),
            ev_status=lambda s: calls.append("status " + s),
            copy_mark_check=lambda: calls.append("step"), update_status=lambda: calls.append("step"),
            update_limit_ui=lambda: calls.append("step"), lang_check=lambda: None, search_buttons=types.SimpleNamespace(paint=lambda: None),
            log_error=lambda where: calls.append("error " + where),
            root=SimpleNamespace(after=lambda ms, f: calls.append("again")), poll_events=None)
        A.App.poll_events(me)
        return me

    def test_nothing_runs_after_quit(self):
        me = self.loop([("tray", "quit"), ("status", "late")])
        self.assertEqual(me.calls, ["quit"], "no later event, no status step, no next round")

    def test_a_normal_round_is_unchanged(self):
        me = self.loop([("status", "hello")])
        self.assertEqual(me.calls, ["status hello", "step", "step", "step", "again"])

    def test_on_close_marks_the_window_as_going_before_it_destroys_it(self):
        src = inspect.getsource(A.App.on_close)
        self.assertLess(src.index("self._closing = True"), src.index("self.root.destroy()"))
