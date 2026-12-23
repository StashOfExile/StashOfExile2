"""B-3: the price check key after a change in Settings › Keybinds.

  * a new price check key works on the next press, with no restart, and the old key stops
  * a key another feature already uses is not saved: the old key stays and one line says why
  * a mouse button is not saved as the price check key: a click is never a price check
  * Include logs' app log block is newest first, as its heading says

    python3.12 -m unittest tests.test_b3_pc_key          (or tests/runall.sh)"""
import os
import queue
import shutil
import sys
import tempfile
import tkinter as tk
import types
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-b3-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import buglog, clipread, drawer as D, settings_page as SP, utilities_page as UP   # noqa: E402
from soe2.config import SETTINGS                                           # noqa: E402
from soe2.core import keyclash                                             # noqa: E402

F1, F2 = (0x70, False, False, False), (0x71, False, False, False)
CTRL_D = (0x44, True, False, False)
KEYS = ("pc_key", "look_key", "drawer_key")


class Msg:
    def __init__(self):
        self.text = ""

    def config(self, text="", **_k):
        self.text = text


class PcKeyChange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        from soe2.app import App
        self.was = {k: SETTINGS.get(k) for k in KEYS}
        SETTINGS.update(pc_key="Ctrl+D", look_key="F1", drawer_key="Ctrl+Shift+Space")
        a = App.__new__(App)
        a.root, a.ui_q, a._app_hwnd = self.root, queue.Queue(), None
        a.keys = types.SimpleNamespace(pc_time=0)
        a.overlay = types.SimpleNamespace(cfg={}, on_key=lambda *k: False, rebind=lambda: None,
                                          save_settings=lambda: None)
        a._drawer_key = (0x20, True, False, True)
        a.clip_granted = lambda gid: None
        a.hk_msg = Msg()
        a.fill_hotkeys = lambda: None
        a.all_hotkeys = lambda: [("Show/Hide App", SETTINGS["drawer_key"], "App", "checks:drawer_key"),
                                 ("Price Check", SETTINGS["pc_key"], "Price Checks", "checks:pc_key"),
                                 ("Add to Bulk Pricing", "Ctrl+Alt+C", "Bulk Pricing", None),
                                 ("Read Key", a.look_key(), "Overlay", "checks:look_key")]
        a.hk_vars = {kid: tk.StringVar(value=key) for _w, key, _g, kid in a.all_hotkeys() if kid}
        self.app = a
        from soe2.winsys import KeyWatch
        self.kw = KeyWatch()
        self.kw.listener, self.kw.keep_ok = a.on_any_key, a.keys_ours
        self.sent = []
        clipread.reset()
        for p in (mock.patch.object(UP, "KEEP_GATE", [True]),
                  mock.patch("soe2.overlay.send_copy", lambda *a: self.sent.append("copy")),
                  mock.patch.object(clipread, "WRITER", [lambda t: True]),
                  mock.patch.object(SP, "save_json", lambda *a, **k: None),
                  mock.patch("soe2.look_page.SR.grant", lambda *a, **k: False),
                  mock.patch.object(D, "fg_state", lambda *a: (False, True)),
                  mock.patch("soe2.overlay.game_active", lambda *a, **k: True),
                  mock.patch("threading.Thread", self._now)):
            p.start()

    @staticmethod
    def _now(target=None, args=(), kwargs=None, **_k):
        return types.SimpleNamespace(start=lambda: target(*args, **(kwargs or {})))

    def tearDown(self):
        mock.patch.stopall()
        clipread.reset()
        for k, v in self.was.items():
            if v is None:
                SETTINGS.pop(k, None)
            else:
                SETTINGS[k] = v

    def press(self, vk, ctrl, alt, shift):
        """One press in the game through the key watcher -> did the price check copy the item."""
        self.sent.clear()
        mods = [m for m, on in ((0xA2, ctrl), (0xA4, alt), (0xA0, shift)) if on]
        for m in mods:
            self.kw.feed(m, True, False)
        self.kw.feed(vk, True, False)
        self.kw.feed(vk, False, True)
        for m in mods:
            self.kw.feed(m, False, True)
        clipread.release(vk)
        return self.sent == ["copy"]

    def change(self, kid, text):
        self.app.hk_vars[kid].set(text)
        self.app.save_hotkeys()

    def test_new_key_works_without_a_restart_and_the_old_key_stops(self):
        self.assertTrue(self.press(*CTRL_D))
        self.change("checks:pc_key", "F2")
        self.assertEqual(SETTINGS["pc_key"], "F2")
        self.assertTrue(self.press(*F2), "the new key prices on its next press")
        self.assertFalse(self.press(*CTRL_D), "the old key does nothing more")

    def test_the_read_key_is_not_saved_as_the_price_check_key(self):
        self.change("checks:pc_key", "F1")
        self.assertEqual(SETTINGS["pc_key"], "Ctrl+D", "the old key stays")
        self.assertEqual(self.app.hk_vars["checks:pc_key"].get(), "Ctrl+D", "the box shows the key in use")
        self.assertIn('F1 is already "Read Key"', self.app.hk_msg.text)
        self.assertFalse(self.press(*F1), "one press is one action: F1 stays the Read Key only")
        self.assertTrue(self.press(*CTRL_D))

    def test_the_drawer_key_is_not_saved_as_the_price_check_key(self):
        self.change("checks:drawer_key", "Ctrl+D")
        self.assertEqual(SETTINGS["drawer_key"], "Ctrl+Shift+Space")
        self.assertIn('Ctrl+D is already "Price Check"', self.app.hk_msg.text)
        self.assertTrue(self.press(*CTRL_D), "the price check key still prices")

    def test_bulk_pricing_copy_is_not_saved_as_the_price_check_key(self):
        self.change("checks:pc_key", "Ctrl+Alt+C")
        self.assertEqual(SETTINGS["pc_key"], "Ctrl+D")

    def test_a_mouse_button_is_not_saved_as_the_price_check_key(self):
        self.change("checks:pc_key", "XButton1")
        self.assertEqual(SETTINGS["pc_key"], "Ctrl+D")
        self.assertIn(keyclash.PC_MOUSE, self.app.hk_msg.text)

    def test_defaults_save_without_a_false_clash(self):
        SETTINGS.update(pc_key="F3", drawer_key="Ctrl+D")     # two keys swap places in one save
        self.app.hk_vars["checks:drawer_key"].set("Ctrl+Shift+Space")
        self.app.hk_vars["checks:pc_key"].set("Ctrl+D")
        self.app.save_hotkeys()
        self.assertEqual((SETTINGS["pc_key"], SETTINGS["drawer_key"]), ("Ctrl+D", "Ctrl+Shift+Space"))


class LogOrder(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="b3log")
        self.addCleanup(shutil.rmtree, self.dir, True)
        p = mock.patch.object(buglog, "_p", lambda name: os.path.join(self.dir, name))
        p.start()
        self.addCleanup(p.stop)

    def test_app_log_block_is_newest_first(self):
        lines = ["--- 2026-12-12 10:00:00  v3.4.11  [error]  old error",
                 "--- 2026-12-14 10:00:00  v3.4.11  [error]  newer error",
                 "--- 2026-12-22 10:00:00  v3.4.11  [read]  F1 pressed: read the screen once",
                 "--- 2026-12-22 10:00:05  v3.4.11  [read]  Inventory not found"]
        with open(os.path.join(self.dir, "app_log.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        text = buglog.diagnostics()
        self.assertIn("newest first", text)
        days = [text.index(d) for d in ("12-22 10:00:05", "12-22 10:00:00", "12-14", "12-12")]
        self.assertEqual(days, sorted(days), "the newest line is at the top, the oldest at the bottom")

    def test_errors_still_win_the_room(self):
        lines = ["--- 2026-12-12 10:00:00  v3.4.11  [error]  the one error"]
        lines += [f"--- 2026-12-22 10:{i // 60:02d}:{i % 60:02d}  v3.4.11  [read]  " + "x" * 80 for i in range(400)]
        with open(os.path.join(self.dir, "app_log.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        self.assertIn("the one error", buglog.diagnostics())


if __name__ == "__main__":
    unittest.main()
