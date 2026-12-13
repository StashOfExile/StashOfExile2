"""i0502 item 12: check_ui_text reads built strings too: an f-string aside with a value, an aside part on its own,
an aside that starts with a number. A shortcut after an action stays allowed."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_ui_text as C   # noqa: E402


def found(src):
    texts = [s for _l, s in C._strings(src)]
    return [s for s in texts if any(C.BUILT_ASIDE.finditer(s)) or s.strip() == "("]


class Built(unittest.TestCase):
    def test_reassembles_fstrings(self):
        self.assertEqual([s for _l, s in C._strings('x = f"Guide pack {a} (revision {b})"\n')],
                         ["Guide pack {…} (revision {…})"])

    def test_misses_are_caught_now(self):
        for src in ('x = f"Press it ({k})"\n', 'x = "Read Key" + " (" + k + ")"\n', 'x = "12-hour (3:45 PM)"\n',
                    'x = " (F6 shows or hides it)"\n'):
            self.assertTrue(found(src), src)

    def test_plain_text_and_allowed_shortcuts_pass(self):
        self.assertEqual(found('x = f"{n} items priced"\n'), [])
        self.assertTrue(all(C.ALLOWED.match(m.group(1)) for s in found('x = "Undo (Ctrl+Z)"\n')
                            for m in C.BUILT_ASIDE.finditer(s)))

    def test_the_built_baseline_only_lists_real_strings(self):
        now = {C.key(r, s) for r, _l, s in C.built_hits()}
        self.assertLessEqual(C.load(C.BUILT_BASELINE), now | C.load(), "run --update to drop fixed ones")


if __name__ == "__main__":
    unittest.main()
