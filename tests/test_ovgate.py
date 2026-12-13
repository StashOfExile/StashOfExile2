"""Roadmap n20261203f: after the game starts, the Overlay stays hidden until the first "You have joined global chat
channel" line in Client.txt, or the first zone change if that line never comes. The channel, its language and later
channel switches don't matter. Client.txt only."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import gamelog as GL  # noqa: E402
from soe2.core import ovgate as G  # noqa: E402

JOIN = "2026/12/09 10:00:01 123 abc [INFO Client 1234] : You have joined global chat channel 1 English."


class Parse(unittest.TestCase):
    def test_the_join_line_any_channel_or_language(self):
        self.assertEqual(GL.parse(JOIN)[0], "chat_join")
        other = JOIN.replace("1 English", "820 Deutsch")
        self.assertEqual(GL.parse(other)[0], "chat_join")

    def test_chat_that_quotes_it_is_not_the_line(self):
        said = JOIN.replace("] : You have", "] #Someone: You have")
        self.assertNotEqual((GL.parse(said) or ("",))[0], "chat_join")


class Gate(unittest.TestCase):
    def test_game_already_running_when_the_app_starts_stays_open(self):
        g = G.Gate()
        g.game(True)
        self.assertTrue(g.open)

    def test_a_launch_closes_it_until_the_join_line(self):
        g = G.Gate()
        g.game(False)
        g.game(True)
        self.assertFalse(g.open)
        self.assertFalse(g.line("login"))
        self.assertFalse(g.open)
        self.assertTrue(g.line("chat_join"))
        self.assertTrue(g.open)

    def test_the_first_zone_change_opens_it_too(self):
        g = G.Gate()
        g.game(False)
        g.game(True)
        self.assertTrue(g.line("area"))
        self.assertTrue(g.open)

    def test_later_lines_change_nothing(self):
        g = G.Gate()
        g.game(False)
        g.game(True)
        g.line("chat_join")
        self.assertFalse(g.line("chat_join"))
        g.game(True)
        self.assertTrue(g.open, "still running: no new launch")

    def test_the_game_closing_opens_it_and_the_next_launch_closes_it(self):
        g = G.Gate()
        g.game(False)
        g.game(True)
        g.game(False)
        self.assertTrue(g.open)
        g.game(True)
        self.assertFalse(g.open)

    def test_without_the_log_it_never_closes(self):
        g = G.Gate()
        g.game(False)
        g.game(True, log=False)
        self.assertTrue(g.open)


    def test_a_log_that_never_says_so_frees_it_after_the_limit(self):
        g = G.Gate()
        g.game(False, now=0)
        g.game(True, now=100)
        g.game(True, now=100 + G.LIMIT - 1)
        self.assertFalse(g.open)
        g.game(True, now=100 + G.LIMIT)
        self.assertTrue(g.open)

    def test_losing_the_log_frees_it(self):
        g = G.Gate()
        g.game(False)
        g.game(True)
        g.game(True, log=False)
        self.assertTrue(g.open)


class Windows(unittest.TestCase):
    def test_a_closed_gate_keeps_every_window_off(self):
        from soe2 import overlaywin as OW
        try:
            OW.GATE[0] = False
            self.assertFalse(OW.foreground_ok())
        finally:
            OW.GATE[0] = True

    def test_the_app_side_sets_it(self):
        from soe2 import overlaywin as OW
        from soe2.helpers.ovgate_ov import OverlayGate

        class App(OverlayGate):
            br_reader = object()
        a = App()
        try:
            a.ovgate_tick(is_open=False, now=0)
            a.ovgate_tick(is_open=True, now=5)
            self.assertFalse(OW.GATE[0])
            a.ovgate_line("chat_join")
            self.assertTrue(OW.GATE[0])
            a.ovgate_tick(is_open=False, now=10)
            a.ovgate_tick(is_open=True, now=15)
            self.assertFalse(OW.GATE[0])
            a.ovgate_release()
            self.assertTrue(OW.GATE[0])
        finally:
            OW.GATE[0] = True


if __name__ == "__main__":
    unittest.main()
