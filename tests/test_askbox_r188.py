"""r188 owner: an ask sits in the middle of the app's window.

    DISPLAY=:88 python3.12 -m unittest tests.test_askbox_r188"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class AskBox(unittest.TestCase):
    def test_centered_and_answers(self):
        from soe2.ui import askbox
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.geometry("800x600+100+100")
        root.update()
        got = []
        w = askbox.ask(root, "Continue where you left off?", [("Continue", lambda: got.append("go")),
                                                              ("Start over", lambda: got.append("over"))])
        root.update()
        cx = w.winfo_rootx() + w.winfo_width() // 2
        cy = w.winfo_rooty() + w.winfo_height() // 2
        rx = root.winfo_rootx() + root.winfo_width() // 2
        ry = root.winfo_rooty() + root.winfo_height() // 2
        self.assertLess(abs(cx - rx), 60)
        self.assertLess(abs(cy - ry), 60)
        btns = [c for f in w.winfo_children() for g in f.winfo_children() for h in g.winfo_children()
                for c in ([h] + list(h.winfo_children())) if c.winfo_class() == "TButton"]
        self.assertEqual([b.cget("text") for b in btns], ["Continue", "Start over"])
        btns[0].invoke()
        self.assertEqual(got, ["go"])
        self.assertFalse(w.winfo_exists())

    def test_esc_closes_with_no_answer(self):
        from soe2.ui import askbox
        root = tk.Tk()
        self.addCleanup(root.destroy)
        got = []
        w = askbox.ask(root, "Q?", [("Yes", lambda: got.append(1))])
        w.focus_force()
        root.update()
        w.event_generate("<Escape>")
        root.update()
        self.assertEqual(got, [])
        self.assertFalse(w.winfo_exists())


if __name__ == "__main__":
    unittest.main()
