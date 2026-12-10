"""The Drawer key brings the app in front of the game on Windows.

Owner, 9 Dec: Ctrl+Shift+Space moved the Drawer's handle to the middle of the screen, the app only blinked in the
taskbar and stayed behind the game. Windows refuses SetForegroundWindow to a program that didn't get the last key
press; the key reaches the app through a low-level keyboard hook, so Tk's own focus_force was refused.

user32 and kernel32 are fakes here: every call is recorded, so the order, the paired attach and detach, and the
absence of any input call are checked on Linux."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import drawer as D

INPUT_CALLS = {"SendInput", "keybd_event", "mouse_event", "SetCursorPos", "PostMessageW", "SendMessageW"}
APP, GAME, ME, THEM = 0x1000, 0x2000, 11, 22


class FakeWin:
    """user32 and kernel32 in one: records each call by name and arguments."""

    def __init__(self, fg=GAME, refuse=1, iconic=False, attach_ok=True, raise_in=None):
        self.calls, self.fg, self.refuse, self.iconic = [], fg, refuse, iconic
        self.attach_ok, self.raise_in, self.attached = attach_ok, raise_in, False

    def __getattr__(self, name):
        def call(*args):
            self.calls.append((name,) + args)
            if name == self.raise_in:
                raise OSError("fake failure")
            own = type(self).__dict__.get("_" + name)
            return own(self, *args) if own else 1
        return call

    def _GetForegroundWindow(self):
        return self.fg

    def _IsIconic(self, h):
        return self.iconic

    def _ShowWindow(self, h, cmd):
        if cmd == 9:
            self.iconic = False
        return 1

    def _SetForegroundWindow(self, h):
        if self.attached or self.refuse <= 0:
            self.fg = h
            return 1
        self.refuse -= 1
        return 0

    def _GetWindowThreadProcessId(self, h, pid):
        return THEM if h == GAME else ME

    def _GetCurrentThreadId(self):
        return ME

    def _AttachThreadInput(self, a, b, on):
        if not self.attach_ok:
            return 0
        self.attached = bool(on)
        return 1


def names(fake):
    return [c[0] for c in fake.calls]


class ForceForeground(unittest.TestCase):
    def run_with(self, fake, hwnd=APP):
        old = D._U[0], D._K[0]
        D._U[0], D._K[0] = fake, fake
        try:
            return D.force_foreground(hwnd)
        finally:
            D._U[0], D._K[0] = old

    def assert_no_input(self, fake):
        sent = INPUT_CALLS & set(names(fake))
        self.assertFalse(sent, f"input sent: {sent}")

    def assert_paired(self, fake):
        att = [c for c in fake.calls if c[0] == "AttachThreadInput"]
        ons = [c for c in att if c[3]]
        offs = [c for c in att if not c[3]]
        self.assertEqual(len(ons), len(offs), f"attach and detach unpaired: {att}")
        for on, off in zip(ons, offs):
            self.assertEqual(on[1:3], off[1:3], "detach undoes the same attach")

    def test_refused_then_attached(self):
        f = FakeWin(refuse=1)
        self.assertTrue(self.run_with(f))
        n = names(f)
        i = n.index("AttachThreadInput")
        self.assertEqual(f.calls[i][1:], (ME, THEM, True), "our thread attaches to the game's thread")
        tail = [x for x in n[i:] if x in ("AttachThreadInput", "BringWindowToTop", "SetForegroundWindow",
                                          "SetActiveWindow")]
        self.assertEqual(tail, ["AttachThreadInput", "BringWindowToTop", "SetForegroundWindow", "SetActiveWindow",
                                "AttachThreadInput"])
        self.assertEqual(f.calls[n.index("AttachThreadInput", i + 1)][1:], (ME, THEM, False))
        self.assert_paired(f)
        self.assert_no_input(f)

    def test_first_try_works_no_attach(self):
        f = FakeWin(refuse=0)
        self.assertTrue(self.run_with(f))
        self.assertNotIn("AttachThreadInput", names(f))
        self.assert_no_input(f)

    def test_already_in_front(self):
        f = FakeWin(fg=APP)
        self.assertTrue(self.run_with(f))
        self.assertNotIn("SetForegroundWindow", names(f))
        self.assert_no_input(f)

    def test_iconic_restored_first(self):
        f = FakeWin(refuse=0, iconic=True)
        self.assertTrue(self.run_with(f))
        n = names(f)
        self.assertIn(("ShowWindow", APP, 9), f.calls, "SW_RESTORE")
        self.assertLess(n.index("ShowWindow"), n.index("SetForegroundWindow"))
        self.assert_no_input(f)

    def test_detach_even_when_a_call_fails(self):
        f = FakeWin(refuse=1, raise_in="BringWindowToTop")
        self.assertFalse(self.run_with(f))
        self.assert_paired(f)
        self.assertEqual(sum(1 for c in f.calls if c[0] == "AttachThreadInput"), 2)
        self.assert_no_input(f)

    def test_no_detach_when_attach_refused(self):
        f = FakeWin(refuse=5, attach_ok=False)
        self.assertFalse(self.run_with(f))
        att = [c for c in f.calls if c[0] == "AttachThreadInput"]
        self.assertEqual(len(att), 1, "a refused attach is never detached")
        self.assertNotIn("BringWindowToTop", names(f))
        self.assert_no_input(f)

    def test_no_window(self):
        f = FakeWin()
        self.assertFalse(self.run_with(f, hwnd=None))
        self.assertEqual(f.calls, [])

    def test_source_sends_no_input(self):
        with open(D.__file__, encoding="utf-8") as fh:
            src = fh.read()
        for bad in ("SendInput", "keybd_event", "mouse_event", "SetCursorPos"):
            self.assertNotIn(bad, src, f"{bad} in drawer.py")


class FakeRoot:
    def __init__(self, st="iconic"):
        self.st, self.calls = st, []

    def state(self, s=None):
        if s is None:
            return self.st
        self.st = s

    def deiconify(self):
        self.calls.append("deiconify")
        self.st = "normal"

    def lift(self):
        self.calls.append("lift")

    def focus_force(self):
        self.calls.append("focus_force")

    def wm_geometry(self, g=None):
        return ""


class ShowFocused(unittest.TestCase):
    def test_key_show_forces_front_after_deiconify(self):
        """Win32.show_focused: Tk's deiconify, then force_foreground, then lift and focus_force."""
        root = FakeRoot()
        seen = []
        ad = D.Win32(root, lambda: APP)
        ad.disable_transitions = lambda: None
        old = D.force_foreground
        D.force_foreground = lambda h: (seen.append(("force", h, list(root.calls))), True)[1]
        try:
            ad.show_focused(None)
        finally:
            D.force_foreground = old
        self.assertEqual(len(seen), 1, "force_foreground called once")
        self.assertEqual(seen[0][1], APP)
        self.assertEqual(seen[0][2], ["deiconify"], "forced after deiconify, before lift and focus_force")
        self.assertEqual(root.calls, ["deiconify", "lift", "focus_force"])

    def test_tk_only_never_calls_win32(self):
        """Linux and other systems: Tk's own calls only."""
        root = FakeRoot()
        ad = D.TkOnly(root, lambda: None)
        old = D.force_foreground
        D.force_foreground = lambda h: self.fail("force_foreground on TkOnly")
        try:
            ad.show_focused(None)
        finally:
            D.force_foreground = old
        self.assertEqual(root.calls, ["deiconify", "lift", "focus_force"])


class CheckShown(unittest.TestCase):
    """300 ms after the Drawer key showed it: still behind the game -> one more try, else put away again, so its
    handle goes back to the game's edge instead of the middle of the screen."""

    def host(self, front, forced, win=True):
        from types import SimpleNamespace
        from soe2.drawer_page import DrawerHost
        st = D.DrawerState("drawer")
        st.show("key")
        log = []
        h = SimpleNamespace(drawer_st=st, root=FakeRoot("normal"), log=log)
        h.drawer_ad = SimpleNamespace(win=win, hwnd=lambda: APP)
        h.drawer_app_front = lambda: front
        h._drawer_away_now = lambda why: log.append(("away", why))
        old = D.force_foreground
        D.force_foreground = lambda hw: (log.append(("force", hw)), forced)[1]
        try:
            DrawerHost._drawer_check_shown(h, True, None, "key")
        finally:
            D.force_foreground = old
        return h

    def test_in_front_nothing_to_do(self):
        h = self.host(front=True, forced=True)
        self.assertEqual(h.log, [])
        self.assertEqual(h.drawer_st.visible, D.SHOWN)

    def test_behind_then_forced(self):
        h = self.host(front=False, forced=True)
        self.assertEqual(h.log, [("force", APP)])
        self.assertEqual(h.drawer_st.visible, D.SHOWN)

    def test_still_behind_put_away(self):
        h = self.host(front=False, forced=False)
        self.assertEqual(h.log, [("force", APP), ("away", "refused")])
        self.assertEqual(h.drawer_st.visible, D.AWAY, "the next press shows it again")

    def test_linux_untouched(self):
        h = self.host(front=False, forced=False, win=False)
        self.assertEqual(h.log, [])
        self.assertEqual(h.drawer_st.visible, D.SHOWN)


if __name__ == "__main__":
    unittest.main()
