"""A new install starts with the Overlay and its helpers on. An older install keeps its switches. Nothing reads the
screen or the clipboard until a key is pressed."""
import os
import sys
import tempfile
import time
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-new-install-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402
offline.on()                                            # the whole app starts here: as on a PC with no internet

from soe2 import clipread, config, features, screenread, temple  # noqa: E402


class OlderInstall(unittest.TestCase):
    def kept(self, saved):
        return config.keep_old_place({**config.DEFAULTS, **saved}, saved, new=False)["map_boss"]["on"]

    def test_map_boss_stays_as_it_was(self):
        self.assertFalse(self.kept({"league": "Standard"}), "never saved: it was off")
        self.assertFalse(self.kept({"map_boss": {"on": False}}))
        self.assertTrue(self.kept({"map_boss": {"on": True}}))
        self.assertFalse(self.kept({"map_boss": None}))


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class NewInstall(unittest.TestCase):
    def test_overlay_and_helpers_on_and_nothing_read(self):
        try:
            root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        self.addCleanup(root.destroy)
        from soe2.app import App
        with mock.patch.object(screenread, "_grab", side_effect=AssertionError("screen read")) as grab, \
                mock.patch.object(clipread, "_raw", side_effect=AssertionError("clipboard read")) as clip:
            app = App(root)
            end = time.time() + 3
            while time.time() < end:
                root.update()
                time.sleep(0.02)
            self.assertFalse(grab.called or clip.called, "no key was pressed")
        self.assertTrue(app.ov_enabled())
        self.assertIsNotNone(app.mg_win, "the Overlay's window is there from the first start")
        off = {k for _g, ks in app.HELPER_GROUPS for k in ks if not app.helper_switch_on(k)}
        want = set(features.OPT_IN_HELPERS) | ({"temple"} if temple.TEMPLE_LOCKED else set())
        self.assertEqual(off, want, "only the opt-in helpers and a locked one start off")


if __name__ == "__main__":
    unittest.main()
