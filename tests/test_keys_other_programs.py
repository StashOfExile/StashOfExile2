"""Keys pressed in another program go through untouched (3.4.0, owner: Ctrl+C in a web browser stopped working).

  * with a browser in front, no key is kept: Ctrl+C, Ctrl+Alt+C, the price check key, the Drawer key
  * the Drawer key still shows the app while the game is closed, but the browser gets the key too
  * a waiting key box takes no key from another program (it would have set your hotkey to Ctrl+C)
  * in the game, the app's own keys are kept as before; the game's own Ctrl+C and Ctrl+Alt+C never are
  * Linux's watchers only listen: the answer there is unchanged

    python3.12 -m unittest tests.test_keys_other_programs          (or tests/runall.sh)"""
import os
import queue
import sys
import tempfile
import tkinter as tk
import types
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-otherkeys-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import clipread, drawer as D, style as ST, utilities_page as UP   # noqa: E402
from soe2.config import SETTINGS                                           # noqa: E402

CTRL_C = (0x43, True, False, False)
CTRL_ALT_C = (0x43, True, True, False)
CTRL_D = (0x44, True, False, False)
DRAWER = (0x20, True, False, True)                    # Ctrl+Shift+Space


class FakeBox:
    def __init__(self):
        self.got = []

    def take(self, *key):
        self.got.append(key)


class OtherPrograms(unittest.TestCase):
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
        a = App.__new__(App)
        a.root, a.ui_q, a._app_hwnd = self.root, queue.Queue(), None
        a.keys = types.SimpleNamespace(pc_time=0)
        a.overlay = types.SimpleNamespace(cfg={}, on_key=lambda *k: False)
        a._drawer_key = DRAWER
        a.clip_granted = lambda gid: None
        self.app = a
        from soe2.winsys import KeyWatch
        self.kw = KeyWatch()                            # the hook's own answer: feed() -> True = the key is kept
        self.kw.listener, self.kw.keep_ok = a.on_any_key, a.keys_ours
        self.sent = []
        clipread.reset()
        self.pc_key = SETTINGS.get("pc_key")
        SETTINGS["pc_key"] = "Ctrl+D"                   # (the default)
        self.patches = [mock.patch.object(UP, "KEEP_GATE", [True]),
                        mock.patch("soe2.overlay.send_copy", lambda *a: self.sent.append("copy")),
                        mock.patch("soe2.overlay.release_alt", lambda *a: None),
                        mock.patch.object(clipread, "WRITER", [lambda t: True])]
        for p in self.patches:
            p.start()
        self.front("browser")
        self.was_open = D.GAME_OPEN[0]

    def tearDown(self):
        mock.patch.stopall()
        ST.CAPTURING[0] = None
        D.GAME_OPEN[0] = self.was_open
        clipread.reset()
        if self.pc_key is None:
            SETTINGS.pop("pc_key", None)
        else:
            SETTINGS["pc_key"] = self.pc_key

    def front(self, who):
        """who has the keyboard: "browser", "game" or "app"."""
        ours, game = who == "app", who == "game"
        for p in getattr(self, "_front", []):
            p.stop()
        self._front = [mock.patch.object(D, "fg_state", lambda *a: (ours, game)),
                       mock.patch("soe2.overlay.game_active", lambda *a, **k: game)]
        for p in self._front:
            p.start()

    def press(self, vk, ctrl, alt, shift):
        """The key's down through KeyWatch, modifiers first, then everything let go. -> was the down kept."""
        mods = [m for m, on in ((0xA2, ctrl), (0xA4, alt), (0xA0, shift)) if on]
        for m in mods:
            self.kw.feed(m, True, False)
        kept = self.kw.feed(vk, True, False)
        up_kept = self.kw.feed(vk, False, True)
        self.assertEqual(kept, up_kept, "a kept key's release is kept too, and only then")
        for m in mods:
            self.kw.feed(m, False, True)
        clipread.release(vk)
        return kept

    def queued(self):
        out = []
        while not self.app.ui_q.empty():
            out.append(self.app.ui_q.get_nowait())
        return out

    def test_browser_keys_go_through(self):
        D.GAME_OPEN[0] = True
        for key in (CTRL_C, CTRL_ALT_C, CTRL_D, DRAWER):
            self.assertFalse(self.press(*key), key)
        self.assertEqual(self.sent, [], "nothing is pressed for you outside the game")
        self.assertEqual(clipread.COUNT["grants"], 0, "nothing may be read for a key in another program")

    def test_every_key_goes_through_in_a_browser(self):
        D.GAME_OPEN[0] = False                          # (the Drawer key acts anywhere while the game is closed)
        for vk in range(0x08, 0xFF):
            for mods in ((False, False, False), (True, False, False), (True, True, False), (True, False, True),
                         (False, True, False), (False, False, True)):
                self.assertFalse(self.press(vk, *mods), (hex(vk), mods))

    def test_drawer_key_acts_but_is_not_kept_while_game_closed(self):
        D.GAME_OPEN[0] = False
        self.assertFalse(self.press(*DRAWER))
        self.assertIn(("drawer", "key"), self.queued())

    def test_key_box_takes_nothing_from_another_program(self):
        box = ST.CAPTURING[0] = FakeBox()
        self.assertFalse(self.press(*CTRL_C))
        self.assertNotIn(("keycap",) + CTRL_C, self.queued())
        self.assertIs(ST.CAPTURING[0], box, "the box keeps waiting for a key pressed in the app")

    def test_key_box_takes_a_key_pressed_in_the_app(self):
        ST.CAPTURING[0] = FakeBox()
        self.front("app")
        self.assertTrue(self.press(*CTRL_C))
        self.assertIn(("keycap",) + CTRL_C, self.queued())

    def test_in_game_the_apps_keys_are_kept(self):
        D.GAME_OPEN[0] = True
        self.front("game")
        self.assertTrue(self.press(*DRAWER))
        with mock.patch("threading.Thread") as th:      # (the price check's copy runs on its own thread)
            self.assertTrue(self.press(*CTRL_D))
            self.assertTrue(th.called)

    def test_in_game_the_games_copy_keys_are_never_kept(self):
        self.front("game")
        self.assertFalse(self.press(*CTRL_C))
        clipread.release(0x43)
        self.assertFalse(self.press(*CTRL_ALT_C))
        self.assertGreaterEqual(clipread.COUNT["grants"], 1, "Bulk Pricing still hears your Ctrl+Alt+C in game")

    def test_linux_answer_unchanged(self):
        UP.KEEP_GATE[0] = False
        D.GAME_OPEN[0] = False
        self.assertTrue(self.press(*DRAWER))


if __name__ == "__main__":
    unittest.main()
