"""A timer left by a closed window never runs another callback (found in the r238 full run: Setup's Next went back)."""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import soft  # noqa: E402


class Names(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as e:
            self.skipTest(f"no display: {e}")
        self.addCleanup(self.root.destroy)
        soft._own_names()

    def test_no_name_is_used_twice(self):
        names = []
        for _ in range(300):
            f = tk.Frame(self.root)
            names.append(str(self.root.tk.call("after", "info", f.after(60000, lambda: None))[0]))
            f.destroy()                                   # (the timer still waits, its callback is gone)
        self.assertEqual(len(set(names)), 300)

    def test_callbacks_still_work(self):
        got = []
        b = tk.Button(self.root, command=lambda: got.append("click"))
        b.pack()
        self.root.update()
        b.invoke()
        b.bind("<<Own>>", lambda e: got.append(e.widget is b))
        b.event_generate("<<Own>>")
        left = b.bind("<<Two>>", lambda _e: got.append("gone"))
        b.unbind("<<Two>>", left)
        b.event_generate("<<Two>>")
        job = b.after(1, got.append, "never")
        b.after_cancel(job)
        b.after(1, got.append, "timer")
        self.root.after(40, self.root.quit)
        self.root.mainloop()
        self.assertEqual(got, ["click", True, "timer"])


if __name__ == "__main__":
    unittest.main()
