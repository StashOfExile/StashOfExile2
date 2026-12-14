"""3.2.0 bug reports #291 and #292: the inventory was never found on one player's 1440p screen. Report a bug can now add
the screen setup, shown word for word before it is copied; a missed inventory read logs what it saw; the whole top of the game
is searched when the title isn't at the right; a learned title that stops matching is learned again.

    DISPLAY=:99 python3.12 -m unittest tests.test_screen_setup          (or tests/runall.sh)"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-setup-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import tkinter as tk                                 # noqa: E402

from PIL import Image, ImageDraw                    # noqa: E402

from soe2 import feedback_page as F                 # noqa: E402
from soe2 import gameart as GA                      # noqa: E402
from soe2 import sysinfo as SI                      # noqa: E402
from soe2 import topup as TU                        # noqa: E402

GAME = (0, 0, 2560, 1440)


class Text(unittest.TestCase):
    def test_one_screen(self):
        t = SI.text({"screens": [{"w": 2560, "h": 1440, "hz": 240, "scale": 100, "hdr": False, "main": True}],
                     "game": {"w": 2560, "h": 1440, "cw": 2560, "ch": 1440, "screen": 1,
                              "mode": "fills the screen, no border"},
                     "reader": "en-US", "miss": ""})
        self.assertEqual(t, "**Screen setup**\nScreen: 2560×1440 · 240 Hz · scaling 100% · HDR off\n"
                            "Game window: 2560×1440 · fills the screen, no border\nText reader: en-US")

    def test_two_screens_and_a_window(self):
        t = SI.text({"screens": [{"w": 2560, "h": 1440, "hz": 165, "scale": 125, "hdr": True, "main": True},
                                 {"w": 1920, "h": 1080, "hz": 60}],
                     "game": {"w": 1936, "h": 1119, "cw": 1920, "ch": 1080, "screen": 2,
                              "mode": "windowed, with a title bar"},
                     "reader": "", "miss": "18:11: something"})
        self.assertIn("Screen 1, main: 2560×1440 · 165 Hz · scaling 125% · HDR on", t)
        self.assertIn("Screen 2: 1920×1080 · 60 Hz", t)
        self.assertIn("Game window: 1936×1119 · inside 1920×1080 · on screen 2 · windowed, with a title bar", t)
        self.assertIn("Last inventory miss: 18:11: something", t)
        self.assertNotIn("Text reader", t)

    def test_no_game(self):
        self.assertIn("Game window: not open", SI.text({"screens": [], "game": None}))
        self.assertIn("Game window: minimized", SI.text({"screens": [], "game": {"mode": "minimized"}}))

    def test_read_once_per_form(self):
        SI._CACHE.clear()
        with mock.patch.object(SI, "gather", return_value={"screens": [], "game": None}) as g:
            a = SI.report_part()
            b = SI.report_part()
        self.assertEqual(a, b)
        self.assertEqual(g.call_count, 1)
        SI._CACHE.clear()


def banner_pic(word_at=None):
    return Image.new("RGB", (648, 173), (40, 40, 40))


class Miss(unittest.TestCase):
    def setUp(self):
        TU.MISS.clear()
        self.ocr = GA.OCR[0]
        GA._LOOKS.clear()

    def tearDown(self):
        GA.OCR[0] = self.ocr
        TU.MISS.clear()
        GA._LOOKS.clear()

    def test_miss_logs_what_it_read(self):
        GA.OCR[0] = lambda pic: [("Doryani", (0, 0, 50, 10)), ("Ritual Sta", (0, 20, 60, 30))]
        self.assertFalse(TU.is_open(banner_pic(), 1440))
        with mock.patch.object(TU.buglog, "record") as rec:
            TU.note_miss(GAME, banner_pic(), None)
        t = TU.miss_text()
        self.assertIn("game window 2560×1440", t)
        self.assertIn("looked at the top right 648×173", t)
        self.assertIn("brightness 40 of 255", t)
        self.assertIn("not anywhere along the top either", t)
        self.assertIn("Doryani | Ritual Sta", t)
        self.assertEqual(rec.call_args[0][:2], ("read", "Inventory not found"))

    def test_a_black_picture_says_so(self):
        GA.OCR[0] = lambda pic: []
        TU.is_open(Image.new("RGB", (648, 173)), 1440)
        with mock.patch.object(TU.buglog, "record"):
            TU.note_miss(GAME, Image.new("RGB", (648, 173)), None)
        self.assertIn("brightness 0 of 255", TU.miss_text())
        self.assertIn("Words read there: nothing", TU.miss_text())

    def test_reader_failing_is_said(self):
        def boom(pic):
            raise OSError("x")
        GA.OCR[0] = boom
        self.assertIsNone(GA.find_word(banner_pic(), ("inventory",)))
        self.assertIn("<the text reader failed: OSError>", GA.LAST_READ)

    def test_found_elsewhere_moves_the_grid(self):
        # the title read 300 px left of and 20 px below where it's expected
        ex = 2560 - TU.TITLE_MID[0] * 1440
        ey = TU.TITLE_MID[1] * 1440
        GA.OCR[0] = lambda pic: [("INVENTORY", (int(ex - 300 - 80), int(ey + 20 - 14),
                                                int(ex - 300 + 80), int(ey + 20 + 14)))]
        with mock.patch.object(GA, "keep_screen_look"):
            mid = TU.find_title(Image.new("RGB", (2560, 173)), 1440)
        d = TU.title_shift(mid, GAME)
        self.assertLessEqual(abs(d[0] + 300), 1)
        self.assertLessEqual(abs(d[1] - 20), 1)
        r = TU.grid_rect(GAME)
        self.assertEqual(TU.shifted(r, d), (r[0] + d[0], r[1] + d[1], r[2] + d[0], r[3] + d[1]))

    def test_biggest_match_wins(self):
        GA.OCR[0] = lambda pic: [("INVENTORY", (0, 20, 100, 30)), ("INVENTORY", (300, 0, 600, 60))]
        box = GA.find_word(Image.new("RGB", (2560, 173)), ("inventory",), biggest=True)
        self.assertEqual(box, (300, 0, 600, 60))

    def test_learned_title_that_stopped_matching_is_learned_again(self):
        import numpy as np
        GA._LOOKS[GA._ck(TU.BANNER_KEY)] = (np.random.default_rng(1).integers(0, 255, (31, 172), np.uint8), 1440)
        img = Image.new("RGB", (648, 173), (20, 20, 20))
        ImageDraw.Draw(img).rectangle((200, 70, 380, 100), fill=(230, 200, 120))
        GA.OCR[0] = lambda pic: [("INVENTORY", (400, 140, 760, 200))]       # in the 2x picture
        with mock.patch.object(GA, "keep_screen_look") as keep:
            self.assertTrue(TU.is_open(img, 1440))
        self.assertEqual(keep.call_count, 1)


class Host(F.FeedbackPage):
    def __init__(self, root):
        self.root = root

    def dlg_parent(self):
        return self.root

    def run_bg(self, work, done):
        done(work())


class Form(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()
        from soe2 import style as S, themes as TH
        S.apply_look(TH.DEFAULT, self.root)
        S.setup_style(self.root)
        self.h = Host(self.root)
        SI._CACHE.clear()

    def tearDown(self):
        SI._CACHE.clear()
        self.root.destroy()

    def preview(self):
        return self.h.bug_prev.get("1.0", "end-1c")

    def test_shown_before_send_and_can_be_left_out(self):
        with mock.patch.object(SI, "gather", return_value={"screens": [{"w": 2560, "h": 1440, "hz": 240}],
                                                           "game": None, "reader": "en-US", "miss": ""}):
            self.h.bug_report_open()
        self.assertFalse(self.h.bug_setup_on.get(), "owner, 6 Dec: it starts unticked")
        self.assertNotIn("Screen setup", self.preview())
        self.h.bug_setup_on.set(True)
        self.h._bug_preview()
        self.assertIn("**Screen setup**\nScreen: 2560×1440 · 240 Hz", self.preview())
        self.h.bug_setup_on.set(False)
        self.h._bug_preview()
        self.assertNotIn("Screen setup", self.preview())

    def test_what_is_copied_is_what_is_shown(self):
        with mock.patch.object(SI, "gather", return_value={"screens": [{"w": 1920, "h": 1080}], "game": None}):
            self.h.bug_report_open()
        self.h.bug_setup_on.set(True)                     # ticked by you
        self.h.bug_vars["title"].set("Inventory not found")
        self.h.bug_vars["what"].insert("1.0", "Ctrl+Shift+R says nothing found.")
        self.h._bug_preview()
        shown = self.preview()
        with mock.patch.object(F.webbrowser, "open"):
            copied = self.h.bug_copy()
        self.assertIn("**Screen setup**\nScreen: 1920×1080", copied)
        self.assertEqual(shown, copied)
        self.assertEqual(self.root.clipboard_get(), copied)


class LogBox(Form):
    def test_log_read_once_per_form(self):
        with mock.patch.object(SI, "gather", return_value={"screens": [], "game": None}):
            self.h.bug_report_open()
        from soe2 import buglog
        with mock.patch.object(buglog, "diagnostics", return_value="**App log**\nline") as d:
            for on in (True, False, True, False, True):
                self.h.bug_log.set(on)
                self.h._bug_preview()
            self.h.bug_vars["what"].insert("1.0", "typing more text")
            self.h._bug_preview()
        self.assertEqual(d.call_count, 1, "ticking and typing don't read the log again")
        self.assertIn("**App log**\nline", self.preview())

    def fill(self):
        self.h.bug_vars["title"].set("Something broke")
        self.h.bug_vars["what"].insert("1.0", "It broke when I clicked.")

    def send(self):
        with mock.patch.object(F.webbrowser, "open") as web:
            copied = self.h.bug_copy()
        return copied, web

    def open_form(self):
        with mock.patch.object(SI, "gather", return_value={"screens": [], "game": None}):
            self.h.bug_report_open()
        self.fill()

    def test_send_waits_while_the_log_is_cleaned(self):
        self.open_form()
        with mock.patch.object(self.h, "run_bg", lambda work, done: None):     # cleaning still running
            self.h.bug_log.set(True)
            self.h._bug_preview()
            self.assertIn("**App log**\nReading it…", self.preview())
            self.assertEqual(str(self.h.bug_send_btn.cget("state")), "disabled")
            copied, web = self.send()
        self.assertIsNone(copied, "nothing is copied before the log is cleaned")
        self.assertEqual(web.call_count, 0)

    def test_failed_cleaning_leaves_the_log_out(self):
        from soe2 import buglog
        self.open_form()
        with mock.patch.object(buglog, "diagnostics", side_effect=RuntimeError("boom")), \
                mock.patch.object(buglog, "caught"):
            self.h.bug_log.set(True)
            self.h._bug_preview()
        shown = self.preview()
        copied, web = self.send()
        self.assertEqual(web.call_count, 1)
        self.assertIn("**App log**\nLeft out: it couldn't be cleaned.", copied)
        self.assertEqual(shown, copied, "what you see is what is copied")

    def test_shown_equals_sent_with_the_log(self):
        from soe2 import buglog
        self.open_form()
        with mock.patch.object(buglog, "diagnostics", return_value="**App log**\ncleaned line"):
            self.h.bug_log.set(True)
            self.h._bug_preview()
        shown = self.preview()
        copied, web = self.send()
        self.assertIn("**App log**\ncleaned line", copied)
        self.assertEqual(shown, copied)


class Discord(Form):
    """Owner, 14 Dec: one press copies the report and opens the bug-reports forum. The app sends nothing."""
    def open_filled(self):
        with mock.patch.object(SI, "gather", return_value={"screens": [], "game": None}):
            self.h.bug_report_open()
        self.h.bug_vars["title"].set("Remnant prices")
        self.h.bug_vars["what"].insert("1.0", "No prices showed on the book.")

    def test_one_press_one_copy_one_open(self):
        from soe2.about_page import BUGS_INVITE
        self.open_filled()
        with mock.patch.object(F.webbrowser, "open") as web, mock.patch("soe2.board.call") as board:
            copied = self.h.bug_copy()
        web.assert_called_once_with(BUGS_INVITE)
        self.assertEqual(board.call_count, 0, "nothing goes to the board")
        self.assertTrue(copied.startswith("**[Bug] Remnant prices**\n\n**What happened**"))
        self.assertEqual(self.h.bug_msg.cget("text"), F.BUG_COPIED)

    def test_not_ready_copies_nothing(self):
        with mock.patch.object(SI, "gather", return_value={"screens": [], "game": None}):
            self.h.bug_report_open()
        self.h.bug_vars["title"].set("ab")
        with mock.patch.object(F.webbrowser, "open") as web:
            self.assertIsNone(self.h.bug_copy())
        self.assertEqual(web.call_count, 0)
        self.assertEqual(str(self.h.bug_send_btn.cget("state")), "disabled")

    def test_a_long_log_still_fits_discord(self):
        from soe2 import buglog
        from soe2.core import reportmsg
        self.open_filled()
        with mock.patch.object(buglog, "diagnostics", return_value="**App log**\n" + "line\n" * 900):
            self.h.bug_log.set(True)
            self.h._bug_preview()
        copied, web = LogBox.send(self)
        self.assertLessEqual(len(copied), reportmsg.DISCORD_LIMIT)
        self.assertIn("No prices showed on the book.", copied)

    def test_copied_hint_stays_while_typing(self):
        self.open_filled()
        self.send_once()
        self.h.bug_vars["steps"].insert("1.0", "more")
        self.h._bug_preview()
        self.assertEqual(self.h.bug_msg.cget("text"), F.BUG_COPIED)

    def test_tick_boxes_sit_on_the_form(self):
        """Owner rule: a control takes the background of the surface it sits on; never a black box behind a switch."""
        from tkinter import ttk
        self.open_filled()
        style = ttk.Style(self.root)
        boxes = []

        def walk(w):
            for c in w.winfo_children():
                if isinstance(c, ttk.Checkbutton):
                    boxes.append(c)
                walk(c)
        walk(self.h.bug_win)
        self.assertEqual(len(boxes), 2)
        for b in boxes:
            name = str(b.cget("style")) or "TCheckbutton"
            self.assertEqual(style.lookup(name, "background"), str(b.master.cget("bg")), name)

    def send_once(self):
        with mock.patch.object(F.webbrowser, "open"):
            return self.h.bug_copy()

    def test_save_logs_writes_one_cleaned_file(self):
        """Owner, 14 Dec: Save logs makes one file to attach in Discord, with names and whispers taken out."""
        from soe2 import config as CF
        self.open_filled()
        d = tempfile.mkdtemp(prefix="soe2-logs-")
        with open(os.path.join(d, "app_log.txt"), "w", encoding="utf-8") as fh:
            fh.write("2026-12-14 10:00:00 [error] read failed\n"
                     "2026/12/14 10:00:00 1 a [INFO Client 2] @From SomeBuyer: buying your ring\n")
        out = os.path.join(tempfile.mkdtemp(), "logs.txt")
        with mock.patch.object(CF, "DATA_DIR", d):
            self.h.bug_logs_save(out)
        with open(out, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("read failed", text)
        self.assertNotIn("SomeBuyer", text)
        self.assertNotIn("buying", text)
        self.assertEqual(self.h.bug_msg.cget("text"), F.LOGS_SAVED)

    def test_save_logs_says_when_it_could_not_save(self):
        self.open_filled()
        self.h.bug_logs_save(os.path.join(tempfile.mkdtemp(), "no such folder", "logs.txt"))
        self.assertEqual(self.h.bug_msg.cget("text"), F.LOGS_NOT_SAVED)


class Save(unittest.TestCase):
    def test_a_file_held_for_a_moment_still_saves(self):
        from soe2 import config as CF
        real, n = CF.os.replace, []

        def held(a, b):
            n.append(1)
            if len(n) < 3:
                raise PermissionError(32, "used by another process")
            return real(a, b)
        with mock.patch.object(CF.os, "replace", side_effect=held), mock.patch.object(CF.time, "sleep"):
            self.assertTrue(CF.save_json("held_test.json", {"a": 1}))
        self.assertEqual(CF.load_json("held_test.json", {}), {"a": 1})
        self.assertEqual([f for f in os.listdir(os.path.dirname(CF.P("held_test.json"))) if f.endswith(".tmp")], [])

    def test_two_saves_at_once_use_their_own_tmp(self):
        import threading
        from soe2 import config as CF
        errs = []

        def save(i):
            for _ in range(30):
                if not CF.save_json("both.json", {"i": i, "pad": "x" * 20000}):
                    errs.append(i)
        ts = [threading.Thread(target=save, args=(i,)) for i in range(3)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(errs, [])
        self.assertIn(CF.load_json("both.json", {}).get("i"), (0, 1, 2))


if __name__ == "__main__":
    unittest.main()
