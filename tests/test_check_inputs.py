"""tools/check_inputs.py finds every box the app makes and fails on one with no URL or no-links mark.

    python3.12 -m unittest tests.test_check_inputs"""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_inputs as CI  # noqa: E402  the path is set first

PLANTED = '''
import tkinter as tk
from tkinter import ttk
from .ui import fieldmark

def page(p, v, ok):
    a = ttk.Entry(p, textvariable=v)
    b = fieldmark.nolinks(tk.Entry(p))
    c = fieldmark.url(ttk.Entry(p), "event")
    d = fieldmark.shown(tk.Text(p))
    e = fieldmark.field(tk.Text(p), None)
    f = ttk.Combobox(p, state="readonly")
    g = ttk.Combobox(p, values=[])
    h = fieldmark.nolinks(tk.Entry(p) if ok else ttk.Entry(p))
    tk.Text(p).pack()
    ttk.Spinbox(p, from_=1, to=5)
    fieldmark.nolinks(p)
    print(tk.Entry(p))
'''


class Finds(unittest.TestCase):
    def test_unmarked_boxes_are_found_and_marked_ones_pass(self):
        hits = CI.unmarked(PLANTED)
        self.assertEqual([b for _l, b in hits], ["Entry", "Combobox", "Text", "Spinbox", "Entry"])
        self.assertEqual([lc for lc, _b in hits], [7, 13, 15, 16, 18])

    def test_a_comment_or_a_string_naming_a_box_is_not_a_box(self):
        self.assertEqual(CI.unmarked('# tk.Entry(p)\nx = "ttk.Entry(p)"\n'), [])


class Runs(unittest.TestCase):
    def tree(self, body, base=None):
        d = tempfile.mkdtemp(prefix="check_inputs_")
        os.makedirs(os.path.join(d, "soe2"))
        os.makedirs(os.path.join(d, "tools"))
        with open(os.path.join(d, "soe2", "page.py"), "w", encoding="utf-8") as f:
            f.write(body)
        if base is not None:
            with open(os.path.join(d, "tools", "inputs_baseline.txt"), "w", encoding="utf-8") as f:
                f.write(base)
        return d

    def run_check(self, d):
        return subprocess.run([sys.executable, os.path.join(ROOT, "tools", "check_inputs.py"), "--root", d],
                              capture_output=True, text=True)

    def test_a_planted_unmarked_entry_fails(self):
        r = self.run_check(self.tree("import tkinter as tk\nbox = tk.Entry(None)\n"))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("soe2/page.py:2: Entry with no mark", r.stdout)

    def test_a_marked_entry_passes(self):
        r = self.run_check(self.tree("import tkinter as tk\nbox = fieldmark.nolinks(tk.Entry(None))\n"))
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_the_baseline_holds_a_file_and_only_shrinks(self):
        body = "import tkinter as tk\nbox = tk.Entry(None)\n"
        self.assertEqual(self.run_check(self.tree(body, "soe2/page.py 1\n")).returncode, 0)
        self.assertEqual(self.run_check(self.tree(body + "two = tk.Text(None)\n", "soe2/page.py 1\n")).returncode, 1)
        under = self.run_check(self.tree("x = 1\n", "soe2/page.py 1\n"))
        self.assertEqual(under.returncode, 1, "a fixed file must lower its line")
        self.assertIn("lower it with --write", under.stdout)

    def test_write_never_raises_a_line_or_adds_a_file(self):
        d = self.tree("import tkinter as tk\na = tk.Entry(None)\nb = tk.Entry(None)\n", "soe2/page.py 1\n")
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "check_inputs.py"), "--root", d, "--write"],
                       capture_output=True, text=True)
        with open(os.path.join(d, "tools", "inputs_baseline.txt"), encoding="utf-8") as f:
            self.assertIn("soe2/page.py 1", f.read())

    def test_the_app_passes_today(self):
        self.assertEqual(self.run_check(ROOT).returncode, 0)


if __name__ == "__main__":
    unittest.main()
