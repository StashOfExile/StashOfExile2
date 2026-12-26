"""3.4.6 owner, 1 Dec: Quick settings has the opacity slider; it and Overlay › Appearance's are one setting."""
import inspect
import tkinter as tk
import unittest
from unittest import mock

from soe2 import ovquick, settings_page as SP, tracker_page


class OneOpacity(unittest.TestCase):
    def test_the_one_slider(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(root.destroy)
        root.withdraw()
        saved = {}

        class Host(SP.SettingsPage):
            def __init__(self):
                self.root = root
                self.ovq_op_pct = tk.Label(root)
                self.overlay = mock.Mock(cfg={})

            def tracker_cfg(self):
                return saved

            def tracker_save(self):
                pass
        h = Host()
        with mock.patch("soe2.overlaywin.set_all_opacity") as every:
            h.on_ov_opacity(value=191)                       # Quick settings' slider
            self.assertEqual(h.ovq_op_pct.cget("text"), "75%")
            h.on_ov_opacity(value=128)
            self.assertEqual(h.ovq_op_pct.cget("text"), "50%")
        self.assertEqual(saved["opacity"], 128)
        self.assertEqual([c.args[0] for c in every.call_args_list], [191, 128])

    def test_quick_settings_has_the_slider_and_clock_has_its_link(self):
        self.assertIn("self.on_ov_opacity(value=ov.get())", inspect.getsource(ovquick))
        self.assertIn('text="Clock settings"', inspect.getsource(tracker_page))


if __name__ == "__main__":
    unittest.main()
