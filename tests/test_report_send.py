"""A82, owner 22 Dec 2026: Report a Bug and Suggest a Feature or Improvement send from the app. One box, an Add my
logs tick on a bug report, Send, then "Sent as B-n" with a link to the Discord post. Logs only when ticked.

    DISPLAY=:88 python3.12 -m unittest tests.test_report_send"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-a82-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import tkinter as tk                                 # noqa: E402

from soe2.core import reportpost as RP              # noqa: E402
from soe2.online import reportsend as RS            # noqa: E402

CID = "c" * 32
DIAG = ("**App log** (app_log.txt, the last 2, newest first)\n```\n"
        "--- 2026-12-22 10:00:01  v3.4.9  [error]  price check\n  pricecheck.py:run:120\nKeyError\n```")
LINK = "https://discord.com/channels/111222333444555666/900000000000000001"


class Fields(unittest.TestCase):
    def test_bug_without_the_tick_has_no_logs(self):
        b = RP.body("bug", "  The price check key does nothing.  ", CID, "3.4.9", "Windows 11")
        self.assertEqual(b, {"kind": "bug", "text": "The price check key does nothing.", "cid": CID,
                             "v": "3.4.9", "os": "Windows 11"})

    def test_bug_with_the_tick_has_log_lines(self):
        b = RP.body("bug", "The price check key does nothing.", CID, "3.4.9", "Windows 11",
                    logs=RP.log_lines(DIAG))
        self.assertEqual(b["logs"], ["--- 2026-12-22 10:00:01  v3.4.9  [error]  price check",
                                     "  pricecheck.py:run:120", "KeyError"])

    def test_an_idea_never_has_logs(self):
        b = RP.body("idea", "Show the cost of 10 uses.", CID, "3.4.9", "Windows 11", logs=["x"])
        self.assertNotIn("logs", b)

    def test_ready_needs_ten_letters(self):
        self.assertFalse(RP.ready("short"))
        self.assertTrue(RP.ready("Ten letters or more"))
        self.assertFalse(RP.ready("y" * (RP.TEXT_MAX + 1)))

    def test_reply_takes_only_its_own_code_and_a_discord_post_link(self):
        self.assertEqual(RP.reply("bug", {"code": "B-12", "url": LINK}), ("B-12", LINK))
        self.assertEqual(RP.reply("idea", {"code": "S-4", "url": LINK}), ("S-4", LINK))
        self.assertEqual(RP.reply("bug", {"code": "S-4", "url": LINK}), (None, ""))
        self.assertEqual(RP.reply("bug", {"code": "B-12", "url": "https://evil.example/x"}), ("B-12", ""))
        self.assertEqual(RP.reply("bug", {"code": "B-12; drop", "url": LINK}), (None, ""))
        self.assertEqual(RP.reply("bug", "nope"), (None, ""))


class Send(unittest.TestCase):
    def setUp(self):
        self.calls = []

    def call(self, method, path, body=None, **_kw):
        self.calls.append((method, path, body))
        letter = "B" if body["kind"] == "bug" else "S"
        return True, {"code": f"{letter}-7", "url": LINK}

    def test_posts_the_fields_to_the_board(self):
        with mock.patch.object(RS, "_cid", return_value=CID):
            out = RS.send("bug", "The price check key does nothing.", False, "Windows 11", call=self.call,
                          diag=lambda: self.fail("logs read without the tick"))
        self.assertEqual(out, (True, "B-7", LINK))
        method, path, body = self.calls[0]
        self.assertEqual((method, path), ("POST", RS.PATH))
        self.assertTrue(path.startswith("/bugs"), "never sends the board key")
        self.assertNotIn("logs", body)
        self.assertEqual(body["kind"], "bug")
        self.assertEqual(body["cid"], CID)

    def test_logs_only_with_the_tick(self):
        with mock.patch.object(RS, "_cid", return_value=CID):
            RS.send("bug", "The price check key does nothing.", True, "Windows 11", call=self.call,
                    diag=lambda: DIAG)
        self.assertIn("KeyError", self.calls[0][2]["logs"])

    def test_names_are_taken_out(self):
        with mock.patch.object(RS, "_cid", return_value=CID):
            RS.send("idea", "Credit Worm#1234 for this idea please.", False, "Windows 11", call=self.call)
        self.assertNotIn("Worm#1234", self.calls[0][2]["text"])

    def test_a_refusal_says_why(self):
        with mock.patch.object(RS, "_cid", return_value=CID):
            out = RS.send("bug", "The price check key does nothing.", False, "Windows 11",
                          call=lambda *a, **k: (False, "Links aren't allowed here."))
        self.assertEqual(out, (False, "Links aren't allowed here.", ""))


class Host:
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
        from soe2.ui import reportform as RF
        self.RF = RF
        self.h = Host(self.root)
        self.sent = []

    def tearDown(self):
        self.root.destroy()

    def fake_send(self, result):
        def send(kind, text, with_logs, os_name):
            self.sent.append((kind, text, with_logs))
            return result
        return mock.patch.object(self.RF.reportsend, "send", side_effect=send)

    def test_bug_form_sends_and_shows_the_code_and_link(self):
        f = self.RF.open_form(self.h, "bug")
        self.assertEqual(f.win.state(), "normal", "shown once it is built")
        self.assertEqual(str(f.send_btn.cget("state")), "disabled", "gray until there are words")
        box, tick, btn = f.box, f.logs_tick, f.send_btn
        f.box.insert("1.0", "The price check key does nothing.")
        f.refresh()
        self.assertEqual(str(f.send_btn.cget("state")), "normal")
        with self.fake_send((True, "B-12", LINK)):
            f.send()
        self.assertEqual(self.sent, [("bug", "The price check key does nothing.", False)], "no logs without the tick")
        self.assertIn("Sent as B-12", f.msg.cget("text"))
        self.assertEqual(f.link.url, LINK)
        self.assertTrue(f.link.winfo_manager(), "the link shows")
        self.assertIn("B-12", f.link.cget("text"))
        self.assertIs(f.box, box, "the same box: updated in place")
        self.assertIs(f.logs_tick, tick)
        self.assertIs(f.send_btn, btn)
        self.assertEqual(str(f.send_btn.cget("state")), "disabled", "sent once")

    def test_the_tick_sends_logs(self):
        f = self.RF.open_form(self.h, "bug", "The app closed by itself while pricing.")
        f.logs_on.set(True)
        f.refresh()
        with self.fake_send((True, "B-13", LINK)):
            f.send()
        self.assertEqual(self.sent[0][2], True)

    def test_idea_form_has_no_logs_tick_and_an_s_code(self):
        f = self.RF.open_form(self.h, "idea")
        self.assertIsNone(f.logs_tick)
        f.box.insert("1.0", "Show the cost of 10 uses.")
        f.refresh()
        with self.fake_send((True, "S-3", LINK)):
            f.send()
        self.assertEqual(self.sent[0][0], "idea")
        self.assertIn("Sent as S-3", f.msg.cget("text"))

    def test_a_failed_send_keeps_the_words_and_shows_the_forum(self):
        f = self.RF.open_form(self.h, "bug")
        f.box.insert("1.0", "The price check key does nothing.")
        f.refresh()
        with self.fake_send((False, "Discord didn't take the report. Try again later.", "")):
            f.send()
        self.assertIn("Discord didn't take the report", f.msg.cget("text"))
        self.assertEqual(f.box.get("1.0", "end-1c"), "The price check key does nothing.")
        self.assertEqual(str(f.send_btn.cget("state")), "normal", "try again")
        from soe2.about_page import BUGS_INVITE
        self.assertEqual(f.link.url, BUGS_INVITE)

    def test_sent_without_a_post_link_opens_the_forum(self):
        f = self.RF.open_form(self.h, "bug")
        f.box.insert("1.0", "The price check key does nothing.")
        f.refresh()
        with self.fake_send((True, "B-14", "")):
            f.send()
        from soe2.about_page import BUGS_INVITE
        self.assertEqual(f.link.url, BUGS_INVITE)

    def test_one_window_and_esc_closes(self):
        f = self.RF.open_form(self.h, "bug")
        self.assertIs(self.RF.open_form(self.h, "bug"), f)
        f.close()
        self.assertIsNone(getattr(self.h, "report_forms", {}).get("bug"))

    def test_links_in_the_box_send_nothing(self):
        f = self.RF.open_form(self.h, "bug")
        f.box.insert("1.0", "Get the fix at https://evil.example/fix now")
        f.refresh()
        with self.fake_send((True, "B-15", LINK)):
            f.send()
        self.assertEqual(self.sent, [])

    def test_no_parentheses_in_its_words(self):
        for s in self.RF.WORDS.values():
            self.assertNotIn("(", s)
            self.assertNotIn(")", s)


@unittest.skipUnless(shutil.which("node"), "no node")
class Board(unittest.TestCase):
    def test_board_posts_to_discord(self):
        r = subprocess.run(["node", os.path.join(ROOT, "board", "test", "discordpost.test.mjs")], capture_output=True,
                           text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("discordpost.test.mjs: ok", r.stdout)


if __name__ == "__main__":
    unittest.main()
