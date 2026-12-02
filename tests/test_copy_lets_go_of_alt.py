"""3.3.0 owner: the game's item window stayed up after a price check, as if Alt were still held. 3.4.1 (outside
audits, owner): no key is sent after a wait; Alt is let go again when you release your price check key, and
tools/check_tos.py fails on keys, a wait, then more keys in a thread."""
import ast
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2 import overlay as O  # noqa: E402

ALT, LALT, CTRL, C = 0x12, 0xA4, 0x11, 0x43


class Copy(unittest.TestCase):
    def sent(self):
        out = []
        O.send_copy(sender=out.extend)
        return out

    def test_copy_ends_with_every_key_up(self):
        down = set()
        for vk, _ch, up in self.sent():
            down.discard(vk) if up else down.add(vk)
        self.assertEqual(down, set())
        self.assertIn((C, None, False), self.sent())

    def test_release_alt_only_lets_go(self):
        out = []
        O.release_alt(sender=out.extend)
        self.assertEqual(out, [(ALT, None, True), (LALT, None, True)])

    def test_alt_goes_on_your_key_release_not_a_timer(self):
        """r117 (owner): the extra release in the copy's burst brought the stuck Alt back; it comes when you let go of
        your price check key."""
        import inspect
        from soe2 import utilities_page as U
        src = inspect.getsource(U.UtilitiesPage.on_any_key_up) if hasattr(U, "UtilitiesPage") else inspect.getsource(U)
        self.assertIn("release_alt", src)
        self.assertFalse(hasattr(O, "ALT_AGAIN"))


class KeyUp(unittest.TestCase):
    def test_release_of_your_key_lets_go_of_alt_once(self):
        import types
        from unittest import mock
        from soe2 import utilities_page as U
        started = []
        app = types.SimpleNamespace(pc_key_held=0x44, pc_alt_due=True, pc_timing=None)
        with mock.patch("soe2.clipread.release", lambda vk: None), mock.patch("soe2.screenread.release", lambda vk: None), \
                mock.patch.object(U.threading, "Thread", lambda target, daemon: types.SimpleNamespace(
                    start=lambda: started.append(target.__name__))):
            U.UtilitiesPage.on_any_key_up(app, 0x41)          # another key: nothing
            self.assertEqual(started, [])
            U.UtilitiesPage.on_any_key_up(app, 0x44)          # your price check key: Alt is let go once
            U.UtilitiesPage.on_any_key_up(app, 0x44)
        self.assertEqual(started, ["release_alt"])


class Checker(unittest.TestCase):
    def find(self, src):
        import check_tos as CT
        return CT.thread_senders([("x.py", ast.parse(src))])

    def test_flags_a_key_after_a_sleep_in_a_thread(self):
        src = ("import threading, time\n"
               "def go():\n    send_copy()\n    time.sleep(0.1)\n    send_copy()\n"
               "threading.Thread(target=go).start()\n")
        self.assertEqual(len(self.find(src)), 1)

    def test_one_burst_in_a_thread_is_fine(self):
        src = "import threading\ndef go():\n    send_copy()\nthreading.Thread(target=go).start()\n"
        self.assertEqual(self.find(src), [])

    def test_a_wait_before_the_one_burst_is_fine(self):          # (the Regex key: 0.05 s, then Ctrl+V)
        src = ("import threading, time\ndef go():\n    time.sleep(0.05)\n    (None or _send_keys)([1])\n"
               "threading.Thread(target=go).start()\n")
        self.assertEqual(self.find(src), [])

    def test_a_wait_after_the_one_burst_is_fine(self):           # (a chat command: then the clipboard goes back)
        src = ("import threading\ndef go(sleep=None):\n    send = None or _send_keys\n    send([1])\n    sleep(0.15)\n"
               "threading.Thread(target=go).start()\n")
        self.assertEqual(self.find(src), [])

    def test_a_key_in_a_loop_with_a_wait_fails(self):
        src = ("import threading, time\ndef go():\n    for t in (1, 2):\n        time.sleep(t)\n        send_copy()\n"
               "threading.Thread(target=go).start()\n")
        self.assertTrue(self.find(src))

    def test_the_app_passes(self):
        import check_tos as CT
        self.assertEqual([b for b in CT.check() if "after a wait" in b or "loop with a wait" in b], [])


if __name__ == "__main__":
    unittest.main()
