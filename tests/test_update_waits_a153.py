"""A153 25 and 26. Owner, 24 Dec 2026: "caused two players to die during mapping because it updated, restart, and then
blocked them": a found update never restarts the app or takes focus. It installs at the next start, before any window,
or when Restart to update is pressed. Closing shows a small note until the app is gone."""
import inspect
import os
import tempfile
import tkinter as tk
import unittest
from types import SimpleNamespace
from unittest import mock

from soe2 import app as A
from soe2.core import readyupdate as R


class Waits(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        with open(os.path.join(self.d, "new.exe"), "wb") as f:
            f.write(b"new version")

    def go(self, version="3.4.0", others_now=0, running=False, later=1000):
        """later: how long after the last start, in seconds."""
        self.ran = []
        self.now = getattr(self, "now", 1e9) + later
        with mock.patch.object(R.time, "time", lambda: self.now):
            return R.start(self.d, version, "/x/StashOfExile2.exe", popen=lambda cmd, **k: self.ran.append(cmd),
                           others_now=others_now, running=running)

    def test_a_download_waits_and_installs_at_the_next_start(self):
        R.save(self.d, "new.exe", "v3.5.0")
        self.assertEqual(R.waiting(self.d, "3.4.0"), "v3.5.0")
        self.assertTrue(self.go())
        self.assertEqual(self.ran, [[os.path.join(self.d, "new.exe"), "--finish-update", "/x/StashOfExile2.exe"]])

    def test_nothing_waiting_starts_as_always(self):
        self.assertFalse(self.go())
        self.assertEqual(self.ran, [])

    def test_a_copy_already_open_is_left_alone(self):
        R.save(self.d, "new.exe", "v3.5.0")
        self.assertFalse(self.go(others_now=1))
        self.assertEqual((self.ran, R.waiting(self.d, "3.4.0")), ([], "v3.5.0"))

    def test_a_changed_file_never_runs(self):
        R.save(self.d, "new.exe", "v3.5.0")
        with open(os.path.join(self.d, "new.exe"), "ab") as f:
            f.write(b"!")
        self.assertFalse(self.go())
        self.assertEqual(self.ran, [])
        self.assertFalse(os.path.exists(os.path.join(self.d, "new.exe")))

    def test_the_same_or_an_older_version_is_dropped(self):
        R.save(self.d, "new.exe", "v3.4.0")
        self.assertFalse(self.go())
        self.assertFalse(os.path.exists(os.path.join(self.d, R.NOTE)))

    def test_one_that_never_takes_is_tried_twice(self):
        R.save(self.d, "new.exe", "v3.5.0")
        self.assertEqual([self.go(), self.go(), self.go(), self.go()], [True, True, False, False])
        self.assertEqual((R.failed(self.d), os.listdir(self.d)), ("v3.5.0", [R.NOTE]))
        from soe2 import updates as U
        with mock.patch("soe2.config.APP_VERSION", "3.4.0"):
            U.cleanup_update(self.d, me="/x/a.exe", tries=1, sleep=lambda s: None)
        self.assertEqual(R.failed(self.d), "v3.5.0")                 # remembered: it isn't fetched by itself again

    def test_a_second_start_during_the_swap_only_ends(self):
        R.save(self.d, "new.exe", "v3.5.0")
        self.assertTrue(self.go())
        self.assertTrue(self.go(later=1))                             # a double-click too many
        self.assertEqual(self.ran, [])
        self.assertTrue(self.go(later=60, running=True, others_now=1))
        self.assertEqual(self.ran, [])
        self.assertFalse(self.go(later=300, running=True, others_now=1))     # the new version runs from its own file

    def test_a_start_that_failed_is_no_swap(self):
        R.save(self.d, "new.exe", "v3.5.0")
        with mock.patch("subprocess.Popen", side_effect=OSError):
            self.assertFalse(R.start(self.d, "3.4.0", "/x/StashOfExile2.exe", others_now=0, running=False))
        self.assertFalse(R.swapping(self.d, True))

    def test_a_note_naming_a_file_elsewhere_is_ignored(self):
        R._write(self.d, {"file": "../new.exe", "tag": "v9", "sha256": ""})
        self.assertIsNone(R.waiting(self.d, "3.4.0"))
        self.assertFalse(self.go())

    def test_the_one_file_app_is_not_counted_twice(self):
        n = "StashOfExile2.exe"
        self.assertEqual(R.count([(10, 1, n), (11, 10, n), (1, 0, "explorer.exe")], n, 11), 0)
        self.assertEqual(R.count([(10, 1, n), (11, 10, n), (20, 1, n), (21, 20, n)], n, 11), 2)

    def test_the_clean_up_keeps_a_waiting_download(self):
        from soe2 import updates as U
        os.rename(os.path.join(self.d, "new.exe"), os.path.join(self.d, U.UPDATE_NAME))
        R.save(self.d, U.UPDATE_NAME, "v99.0.0")
        U.cleanup_update(self.d, me="/x/a.exe", tries=1, sleep=lambda s: None)
        self.assertTrue(os.path.exists(os.path.join(self.d, U.UPDATE_NAME)))
        R.save(self.d, U.UPDATE_NAME, "v1.0.0")
        U.cleanup_update(self.d, me="/x/a.exe", tries=1, sleep=lambda s: None)
        self.assertEqual(os.listdir(self.d), [])


class NeverWhileYouPlay(unittest.TestCase):
    def test_a_finished_download_restarts_nothing(self):
        d = tempfile.mkdtemp()
        dest = os.path.join(d, "StashOfExile2_update.exe")
        with open(dest, "wb") as f:
            f.write(b"new")
        me = mock.Mock(spec=A.App)
        me._upd_offer_tag = "v99.0.0"
        with mock.patch.object(A, "FROZEN", True), mock.patch.object(A.sys, "platform", "win32"), \
                mock.patch("soe2.updates.appimage", return_value=""), mock.patch("subprocess.Popen") as pop, \
                mock.patch.object(A, "messagebox") as box:
            A.App.ev_update_downloaded(me, True, "", dest, True)
        pop.assert_not_called()
        self.assertEqual(box.mock_calls, [])                    # no box over the game either
        for name in ("_upd_start_new", "on_close", "restart_app", "app_show", "save_window_place"):
            getattr(me, name).assert_not_called()
        me.update_ready.assert_called_once_with("v99.0.0")
        self.assertEqual(R.waiting(d, "3.4.0"), "v99.0.0")

    def test_one_found_mid_session_is_fetched_quietly(self):
        from soe2.feedback_page import FeedbackPage as F
        me = mock.Mock()
        me._upd_told, me._upd_busy = None, False
        with mock.patch.dict(A.SETTINGS, {"auto_update": True, "auto_check_updates": True}):
            F.update_found(me, "v99.0.0")
        me.check_updates.assert_called_once_with("auto")
        me.info_card.assert_not_called()

    def test_ready_shows_one_button_and_takes_no_focus(self):
        me = mock.Mock(spec=A.App)
        A.App.update_ready(me, "v99.0.0")
        self.assertEqual(me.upd_ready, "v99.0.0")
        self.assertEqual([c[0] for c in me.method_calls], ["ev_update_badge", "_say"])

    def test_the_button_installs_it_by_hand(self):
        from soe2.feedback_page import FeedbackPage as F
        me = SimpleNamespace(upd_ready="v99.0.0", upd_latest="v99.0.0", update_restart=mock.Mock(return_value=1),
                             check_updates=mock.Mock())
        F.update_go(me)
        me.update_restart.assert_called_once_with()
        me.check_updates.assert_not_called()
        me.upd_latest = "v99.1.0"                               # the button names a newer one by now: that is fetched
        F.update_go(me)
        me.update_restart.assert_called_once_with()
        me.check_updates.assert_called_once_with("ask")

    def test_the_button_checks_the_file_and_the_other_copies_first(self):
        d = tempfile.mkdtemp()
        dest = os.path.join(d, "StashOfExile2_update.exe")
        with open(dest, "wb") as f:
            f.write(b"new")
        R.save(d, os.path.basename(dest), "v99.0.0")
        me = mock.Mock(spec=A.App)
        me.upd_ready, me._upd_installing = "v99.0.0", False
        with mock.patch.object(A, "APP_DIR", d), mock.patch("soe2.updates.appimage", return_value=""):
            with mock.patch.object(R, "others", return_value=1):
                A.App.update_restart(me)
            me._upd_start_new.assert_not_called()
            me.app_toast.assert_called_once()
            A.App.update_restart(me)
            me._upd_start_new.assert_called_once()
            me._upd_installing = False
            with open(dest, "ab") as f:
                f.write(b"!")
            A.App.update_restart(me)
            me._upd_start_new.assert_called_once()
            me.check_updates.assert_called_once_with("ask")
        self.assertFalse(os.path.exists(dest))

    def test_one_given_up_is_not_fetched_by_itself(self):
        from soe2.feedback_page import FeedbackPage as F
        me = mock.Mock()
        me._upd_told, me._upd_busy = None, False
        with mock.patch.dict(A.SETTINGS, {"auto_update": True, "auto_check_updates": True}), \
                mock.patch.object(R, "failed", return_value="v99.0.0"):
            F.update_found(me, "v99.0.0")
        me.check_updates.assert_not_called()
        me.info_card.assert_called_once()

    def test_no_new_version_ever_opens_over_the_game(self):
        from soe2 import updates as U
        ran = []
        with mock.patch("shutil.copyfile", side_effect=OSError):
            U.finish_update(os.path.join(tempfile.mkdtemp(), "a.exe"), me="/x/new.exe", tries=2, run=mock.Mock(),
                            popen=lambda cmd, **k: ran.append(cmd), sleep=lambda s: None)
        self.assertEqual(ran, [["/x/new.exe", "--after-update"]])

    def test_nothing_installs_on_close(self):
        self.assertNotIn("_upd_start_new", inspect.getsource(A.App.on_close))

    def test_after_an_update_the_app_starts_put_away_while_the_game_runs(self):
        argv = ["x", "--after-update"]
        self.assertTrue(A.start_quiet(argv, game=True))
        self.assertEqual(argv, ["x"])
        self.assertFalse(A.start_quiet(["x", "--after-update"], game=False))
        self.assertFalse(A.start_quiet(["x"], game=True))
        me = mock.Mock()
        me.root.state.return_value = "iconic"
        A.App.drawer_quiet_start(me)
        me._drawer_away_now.assert_called_once_with("start")
        me.app_show.assert_not_called()

    def test_it_installs_before_any_window(self):
        src = inspect.getsource(A.main)
        self.assertLess(src.index("readyupdate.start("), src.index("tk.Tk("))


class ClosingNote(unittest.TestCase):
    def test_it_outlives_the_app_window(self):
        from soe2.ui import closingnote as N
        root = tk.Tk()
        top = tk.Toplevel(root)
        root.update()
        w = N.show(root)
        self.assertIsNotNone(w)
        self.addCleanup(w.destroy)
        self.assertEqual((root.state(), top.state()), ("withdrawn", "withdrawn"))
        root.destroy()
        w.update()
        self.assertTrue(w.winfo_viewable())
        self.assertEqual(w.winfo_children()[0].cget("text"), N.TEXT)

    def test_the_real_app_shows_it_first(self):
        src = inspect.getsource(A.App.on_close)
        self.assertLess(src.index("closingnote.show"), src.index("save_widths"))
        self.assertLess(src.index("self.root.quit()"), src.index("self.root.destroy()"))
        self.assertIn("CLOSING_NOTE[0] = True", inspect.getsource(A.main))


if __name__ == "__main__":
    unittest.main()
