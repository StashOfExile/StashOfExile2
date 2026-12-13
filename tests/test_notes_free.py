"""Overlay Notes are the player's own (owner, 9 Dec 2026): "notepad is theirs to use how they wish, no policing the
notepad, no word filters on the notepad." A link and any word save in Notes, a note's name and the Temple Notepad.

The refused words are never written in this file: they are read from the list the board and the app share.

    DISPLAY=:88 tests/runall.sh test_notes_free"""
import json
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import cleanguard, cleantext as CT  # noqa: E402  the path is set first
from soe2.ui import fieldmark as FM  # noqa: E402

WORDS = json.load(open(os.path.join(ROOT, "soe2", "cleanwords.json"), encoding="utf-8"))
BAD = [w for w in WORDS["hate"] + WORDS["rude"] if not w.isdigit() and len(w) >= 5][0]
NOTE = f"farm at https://maxroll.gg/poe2 and www.example.com, 1.5 div\n{BAD}"


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class OverlayNotes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.geometry("400x300+10+10")
        cleanguard.install(cls.root)
        FM.install()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        cleanguard.hide()

    def overlay(self):
        from soe2 import overlay as O
        with mock.patch.object(O, "read_ahk_config", return_value=None):
            ov = O.Overlay(self.root, {}, lambda: None)
        ov._build_notes()
        self.addCleanup(lambda: ov.notes.destroy())
        return ov

    def test_the_word_is_one_the_filter_refuses(self):
        self.assertIsNotNone(CT.problem(BAD))
        self.assertTrue(FM.fieldrule.looks_like_link(NOTE))

    def test_a_link_and_any_word_save_on_the_note(self):
        ov = self.overlay()
        t = ov.notes_text
        self.assertEqual(FM.kind(t), FM.FREE)
        t.delete("1.0", "end")
        t.insert("1.0", NOTE)
        t.focus_force()
        t.event_generate("<KeyRelease>", keysym="a")
        other = tk.Entry(self.root)
        other.pack()
        other.focus_force()
        self.root.update()
        self.root.after(150)
        self.root.update()
        self.assertEqual(t.get("1.0", "end-1c"), NOTE, "nothing is taken back")
        self.assertIsNone(cleanguard._tip[0], "no line under the note")
        self.assertIsNone(FM.reason(t))
        ov._keep_text()
        self.assertEqual(ov.note_tabs()[ov.note_index()]["text"], NOTE)
        self.assertEqual(ov.cfg["notes_text"], NOTE)
        other.destroy()

    def test_a_note_name_takes_a_link(self):
        ov = self.overlay()
        ov.rename_tab(0, "maxroll.gg/poe2")
        self.assertEqual(ov.note_tabs()[0]["name"], "maxroll.gg/poe2")
        self.assertEqual(FM.kind(FM.free(tk.Entry(self.root))), FM.FREE)

    def test_the_rename_dialog_takes_a_link_and_any_word(self):
        from tkinter import simpledialog
        asked = []
        plain = mock.Mock(side_effect=lambda *a, **k: asked.append(a) or f"see example.com {BAD}")
        with mock.patch.object(simpledialog, "askstring", FM.links_answer(cleanguard.clean_answer(plain))):
            got = FM.ask_free("Rename note", "Name:")
        self.assertEqual(got, f"see example.com {BAD}")
        self.assertEqual(len(asked), 1, "asked once, never again")

    def test_a_shared_box_still_refuses_a_link(self):
        e = FM.nolinks(tk.Entry(self.root))
        e.insert(0, "www.example.com")
        self.assertFalse(FM.ok(e))
        e.destroy()


class Check(unittest.TestCase):
    def test_check_inputs_takes_free_only_in_the_notes_files(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import check_inputs as CI
        self.assertIn("free", CI.MARKS)
        src = "from .ui import fieldmark\nimport tkinter as tk\nt = fieldmark.free(tk.Text(None))\n"
        self.assertEqual(CI.unmarked(src), [])
        self.assertEqual(CI.free_uses(src), [3])
        self.assertEqual(CI.free_outside(), [], "free is only in Overlay Notes and the Temple Notepad")


if __name__ == "__main__":
    unittest.main()
