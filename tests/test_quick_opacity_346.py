"""3.4.6 owner, 1 Dec: Quick settings has the opacity slider; it and Overlay › Appearance's are one setting."""
import inspect
import tkinter as tk
import unittest
from unittest import mock

from soe2 import ovquick, settings_page as SP, tracker_page


class OneOpacity(unittest.TestCase):
    def test_either_slider_moves_both(self):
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
                self.ov_op_vars = {"all": tk.IntVar(value=255)}
                self.ov_op_pct = {"all": tk.Label(root)}
                self.ovq_op_var = tk.IntVar(value=255)
                self.ovq_op_pct = tk.Label(root)
                self.overlay = mock.Mock(cfg={})

            def tracker_cfg(self):
                return saved

            def tracker_save(self):
                pass
        h = Host()
        with mock.patch("soe2.overlaywin.set_all_opacity") as every:
            h.on_ov_opacity(value=191)                       # Quick settings' slider
            self.assertEqual((h.ov_op_vars["all"].get(), h.ovq_op_var.get()), (191, 191))
            self.assertEqual((h.ov_op_pct["all"].cget("text"), h.ovq_op_pct.cget("text")), ("75%", "75%"))
            h.ov_op_vars["all"].set(128)                     # Overlay › Appearance's slider
            h.on_ov_opacity()
            self.assertEqual(h.ovq_op_var.get(), 128)
            self.assertEqual(h.ovq_op_pct.cget("text"), "50%")
        self.assertEqual(saved["opacity"], 128)
        self.assertEqual([c.args[0] for c in every.call_args_list], [191, 128])

    def test_quick_settings_has_the_slider_and_clock_has_its_link(self):
        self.assertIn("self.on_ov_opacity(value=ov.get())", inspect.getsource(ovquick))
        self.assertIn('text="Clock settings"', inspect.getsource(tracker_page))


if __name__ == "__main__":
    unittest.main()
