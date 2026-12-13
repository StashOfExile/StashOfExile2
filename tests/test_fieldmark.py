"""Every input field is a URL field or a no-links field (owner, 9 Dec 2026). A no-links box refuses a link when its
value is taken: on leaving it, on Enter, on a save that asks ok(). The text stays for the player to fix, a short line
says why, and typing is never blocked.

    DISPLAY=:88 tests/runall.sh test_fieldmark"""
import os
import sys
import types
import tkinter as tk
from tkinter import ttk
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import cleanguard  # noqa: E402  the path is set first
from soe2.core import fieldrule  # noqa: E402
from soe2.ui import fieldmark as FM  # noqa: E402


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Boxes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.geometry("400x300+10+10")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        self.frame = tk.Frame(self.root)
        self.frame.pack()
        cleanguard.hide()

    def tearDown(self):
        cleanguard.hide()
        self.frame.destroy()
        sys.modules.pop("soe2.core.links", None)

    def entry(self, text, how=FM.nolinks, cls=ttk.Entry):
        e = how(cls(self.frame))
        e.pack()
        e.insert(0, text)
        self.root.update()
        return e

    def test_marking_returns_the_widget_and_records_its_kind(self):
        e = ttk.Entry(self.frame)
        self.assertIs(FM.nolinks(e), e)
        self.assertEqual(FM.kind(e), FM.NOLINKS)
        self.assertEqual(e.bindtags()[0], FM.TAG)
        t = FM.shown(tk.Text(self.frame))
        self.assertEqual(FM.kind(t), FM.SHOWN)
        self.assertNotIn(FM.TAG, t.bindtags())

    def test_a_link_is_refused_on_save_and_stays_in_the_box(self):
        e = self.entry("buy at www.example.com")
        self.assertFalse(FM.ok(e))
        self.assertEqual(e.get(), "buy at www.example.com")
        self.assertIsNotNone(cleanguard._tip[0], "a short line says why")
        self.assertEqual(FM.reason(e), fieldrule.MESSAGE)

    def test_numbers_and_item_text_pass(self):
        for t in ("1.5", "0.000 div", "+10% to Fire", "3:45", "app_log.txt"):
            e = self.entry(t)
            self.assertTrue(FM.ok(e), t)
        self.assertIsNone(cleanguard._tip[0])

    def test_enter_with_a_link_never_reaches_the_page(self):
        got = []
        e = self.entry("name.gg")
        e.bind("<Return>", lambda _e: got.append(e.get()))
        e.focus_force()
        self.root.update()
        e.event_generate("<Return>")
        self.root.update()
        self.assertEqual(got, [], "the page's Enter does not run")
        e.delete(0, "end")
        e.insert(0, "Breach 1.5 div")
        e.event_generate("<Return>")
        self.root.update()
        self.assertEqual(got, ["Breach 1.5 div"], "plain text goes through")

    def test_typing_a_link_is_never_blocked(self):
        e = self.entry("")
        e.focus_force()
        self.root.update()
        for ch in "www.example.com":
            e.event_generate("<KeyPress>", keysym=ch if ch.isalnum() else "period")
        self.root.update()
        self.assertEqual(e.get(), "www.example.com")

    def test_leaving_the_box_shows_the_line_and_keeps_the_text(self):
        e = self.entry("see example.org")
        other = ttk.Entry(self.frame)
        other.pack()
        e.focus_force()
        self.root.update()
        other.focus_force()
        self.root.update()
        self.root.after(120)
        self.root.update()
        self.assertIsNotNone(cleanguard._tip[0])
        self.assertEqual(e.get(), "see example.org")

    def test_a_dialog_opened_over_the_page_is_not_leaving_the_box(self):
        """r191 step 21: New group opened over Favorites showed the Add box's Use https:// line."""
        e = self.entry("example.com", how=lambda w: FM.url(w, "trade"))
        self.assertIsNotNone(FM.reason(e), "the Add box's own value is still judged when it is taken")
        e.focus_force()
        self.root.update()
        dlg = tk.Toplevel(self.root)
        name = ttk.Entry(dlg)
        name.pack()
        name.focus_force()
        self.root.update()
        self.root.after(120)
        self.root.update()
        self.assertIsNone(cleanguard._tip[0], "no line under the page's box while the dialog asks")
        dlg.destroy()

    def test_a_text_box_takes_new_lines_and_is_judged_on_save(self):
        t = FM.nolinks(tk.Text(self.frame, height=3))
        t.pack()
        t.insert("1.0", "line www.example.com")
        t.focus_force()
        self.root.update()
        t.event_generate("<Return>")
        self.root.update()
        self.assertIn("\n", t.get("1.0", "end-1c"), "Enter makes a new line")
        self.assertFalse(FM.ok(t))

    def test_ok_in_finds_boxes_inside_a_dialog(self):
        inner = tk.Frame(self.frame)
        inner.pack()
        FM.nolinks(ttk.Entry(inner)).pack()
        bad = FM.nolinks(tk.Entry(inner))
        bad.pack()
        bad.insert(0, "https://example.com")
        self.assertEqual(len(FM.boxes_in(self.frame)), 2)
        self.assertFalse(FM.ok_in(self.frame))
        bad.delete(0, "end")
        self.assertTrue(FM.ok_in(self.frame))

    def test_read_only_and_shown_boxes_are_left_alone(self):
        cb = FM.nolinks(ttk.Combobox(self.frame, values=["www.example.com"], state="readonly"))
        cb.current(0)
        self.assertTrue(FM.ok(cb))
        t = FM.shown(tk.Text(self.frame))
        t.insert("1.0", "https://example.com")
        self.assertTrue(FM.ok(t))

    def test_a_url_box_uses_the_one_link_check_for_its_field(self):
        e = self.entry("http://example.com", how=lambda w: FM.url(w, "event"))
        self.assertFalse(FM.ok(e))
        self.assertEqual(FM.reason(e), "Use https://")
        e.delete(0, "end")
        e.insert(0, "https://example.com/race")
        self.assertTrue(FM.ok(e))
        t = self.entry("https://evil.example/trade2/search/poe2/S/x", how=lambda w: FM.url(w, "trade"))
        self.assertEqual(FM.reason(t), "Site not allowed here")

    def test_a_source_box_checks_every_link_in_the_line(self):
        s = self.entry("https://www.youtube.com/watch?v=abc GimmickNL's guide", how=lambda w: FM.url(w, "source"))
        self.assertTrue(FM.ok(s), "an allowed link with the author's name")
        s.delete(0, "end")
        s.insert(0, "GimmickNL's guide")
        self.assertTrue(FM.ok(s), "the author's name alone")
        s.delete(0, "end")
        s.insert(0, "https://www.youtube.com/watch?v=abc and https://evil.example/x")
        self.assertEqual(FM.reason(s), "Only links from known Path of Exile sites or YouTube.")
        s.delete(0, "end")
        s.insert(0, "see evil.example/free")
        self.assertFalse(FM.ok(s), "a bare site in the line")
        s.delete(0, "end")
        self.assertIsNone(FM.reason(s), "an empty URL box is not asked about")


class AskedNames(unittest.TestCase):
    def test_an_answer_with_a_link_is_asked_for_again_and_kept(self):
        answers, asked = ["www.example.com", "My group"], []

        def ask(title, prompt, **kw):
            asked.append((prompt, kw.get("initialvalue")))
            return answers.pop(0)
        wrapped = FM.links_answer(ask)
        self.assertEqual(wrapped("New group", "Name:"), "My group")
        self.assertEqual(asked[1][1], "www.example.com", "the answer stays for the player to fix")
        self.assertIn(fieldrule.MESSAGE, asked[1][0])

    def test_cancel_and_plain_answers_pass(self):
        self.assertIsNone(FM.links_answer(lambda t, p, **k: None)("x", "y"))
        self.assertEqual(FM.links_answer(lambda t, p, **k: "Tab 1.5")("x", "y"), "Tab 1.5")

    def test_install_wraps_once(self):
        from tkinter import simpledialog
        old = simpledialog.askstring
        try:
            FM.install()
            FM.install()
            self.assertTrue(getattr(simpledialog.askstring, "_soe2_links", False))
        finally:
            simpledialog.askstring = old


if __name__ == "__main__":
    unittest.main()
