"""After the update splash closes, the app comes back through app_show, so it keeps its Drawer or Full window shape."""
import unittest
from unittest import mock

import tkinter as tk

from soe2.app import App


class SplashClose(unittest.TestCase):
    def test_close_shows_the_app_through_app_show(self):
        fake = mock.Mock()
        fake._upd_splash = splash = mock.Mock()
        App._upd_splash_close(fake)
        splash.close.assert_called_once_with(fade=False)
        fake.app_show.assert_called_once_with(focus=True, why="restore")
        fake.root.deiconify.assert_not_called()
        self.assertIsNone(fake._upd_splash)

    def test_a_gone_window_is_logged_not_raised(self):
        fake = mock.Mock()
        fake._upd_splash = mock.Mock()
        fake.app_show.side_effect = tk.TclError("bad window path name")
        with mock.patch("soe2.app.buglog.caught") as caught:
            App._upd_splash_close(fake)
        caught.assert_called_once_with()

    def test_no_splash_does_nothing(self):
        fake = mock.Mock()
        fake._upd_splash = None
        App._upd_splash_close(fake)
        fake.app_show.assert_not_called()


if __name__ == "__main__":
    unittest.main()
