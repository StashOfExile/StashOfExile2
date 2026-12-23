"""Join our Discord on the status bar: Discord's own symbol, unchanged, beside Report a bug, opening the one invite."""
import hashlib
import os
import sys
import tkinter as tk
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import about_page, feedback_page as F  # noqa: E402
from soe2.core import notices  # noqa: E402
from soe2.ui import discordmark as D  # noqa: E402


class Symbol(unittest.TestCase):
    def test_the_outline_is_discords_own(self):
        self.assertEqual(hashlib.sha256(D.SYMBOL.encode()).hexdigest(), "74dafab44093d61b6ef4642c80abc81d680bd6e6bc8eed84b277df0fb41ab699")

    def test_shape_and_holes(self):
        im = D.image(48)
        self.assertEqual(im.size, (64, 48))
        a = im.getchannel("A")
        self.assertEqual(a.getpixel((21, 26)), 0, "the left eye is a hole")
        self.assertEqual(a.getpixel((42, 26)), 0, "the right eye is a hole")
        self.assertEqual(a.getpixel((32, 26)), 255)
        self.assertEqual(a.getpixel((0, 0)), 0)
        self.assertEqual(im.getpixel((32, 26))[:3], (255, 255, 255), "white, as Discord allows")


class Bar(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        self.addCleanup(self.root.destroy)

    def bar(self):
        right = tk.Frame(self.root)
        right.pack()
        h = type("H", (F.FeedbackPage,), {"quiet_update_check": lambda self: None})()
        h.root, h.shell = self.root, SimpleNamespace(task_right=right)
        h.league_chip = tk.Label(right, text="League", padx=8, pady=4, highlightthickness=1, font=("Segoe UI", 9, "bold"))
        h.league_chip.pack(side="left", padx=4)
        h.build_feedback()
        self.root.update()
        return h

    def test_right_after_report_a_bug_and_as_tall(self):
        h = self.bar()
        self.assertEqual(h.shell.task_right.pack_slaves(), [h.idea_btn, h.bug_btn, h.discord_btn, h.league_chip])
        self.assertLessEqual(abs(h.discord_btn.winfo_height() - h.bug_btn.winfo_height()), 1)

    def test_a_click_opens_the_one_invite(self):
        h = self.bar()
        with mock.patch.object(about_page.webbrowser, "open") as web:
            h.discord_btn.event_generate("<Button-1>")
            self.root.update()
        web.assert_called_once_with(notices.DISCORD_INVITE)

    def test_the_tip_and_the_colors_in_every_theme(self):
        from soe2 import themes
        h = self.bar()
        self.assertEqual(h.discord_btn._tip.text, "Join our Discord")
        self.assertIn(D.BLURPLE.lower(), themes.KEEP)
        self.assertIn(D.HOVER.lower(), themes.KEEP)
        self.assertEqual((D.BLURPLE, D.HOVER), (about_page.DISCORD, about_page.DISCORD_HOVER))

    def test_at_the_screens_bottom_the_tip_opens_above(self):
        """Over the button it would take the mouse and close itself."""
        b = self.bar().discord_btn
        self.root.overrideredirect(True)
        for y, above in ((0, False), (self.root.winfo_screenheight() - self.root.winfo_height(), True)):
            self.root.geometry(f"+100+{y}")
            self.root.update()
            spot = (b.winfo_rootx() + 5, b.winfo_rooty() + 5)
            with mock.patch.object(b, "winfo_pointerxy", lambda: spot):
                b._tip.show()
            self.root.update()
            top, tall = b._tip.win.winfo_rooty(), b._tip.win.winfo_height()
            if above:
                self.assertLessEqual(top + tall, b.winfo_rooty())
            else:
                self.assertGreaterEqual(top, b.winfo_rooty() + b.winfo_height())
            b._tip._leave()

    def test_the_clear_space_around_it(self):
        b = self.bar().discord_btn
        self.assertGreaterEqual((b.winfo_width() - b.symbol.width()) / 2, b.symbol.width() / 3 - 1)


class Notice(unittest.TestCase):
    def test_discord_is_named_as_the_owner(self):
        with open(os.path.join(ROOT, "THIRD_PARTY_NOTICES.txt"), encoding="utf-8") as f:
            self.assertIn("trademarks of Discord Inc.", f.read())


if __name__ == "__main__":
    unittest.main()
