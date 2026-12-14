"""The copied Discord message: one format, never over Discord's limit.

    python3.12 -m unittest tests.test_reportmsg          (or tests/runall.sh)"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.core import reportmsg as R                 # noqa: E402


class Message(unittest.TestCase):
    def test_title_line_then_body(self):
        m = R.message("Bug", "  Remnant  prices\ndon't show ", "**What happened**\nNo prices.")
        self.assertEqual(m, "**[Bug] Remnant prices don't show**\n\n**What happened**\nNo prices.")

    def test_idea_kind(self):
        self.assertTrue(R.message("Idea", "Cost", "x").startswith("**[Idea] Cost**\n\n"))

    def test_short_message_unchanged(self):
        self.assertEqual(R.fit("abc", 10), "abc")

    def test_long_message_fits_and_says_it_was_cut(self):
        body = "**What happened**\nIt broke.\n\n**App log**\n" + "\n".join(f"line {i} " + "x" * 40 for i in range(200))
        m = R.message("Bug", "Crash", body)
        self.assertLessEqual(len(m), R.DISCORD_LIMIT)
        self.assertTrue(m.endswith(R.MORE))
        self.assertIn("It broke.", m)                # the player's words stay; the log end goes

    def test_cut_at_a_line_end(self):
        m = R.fit("aaaa\nbbbb\ncccc", 11)
        self.assertEqual(m, "aaaa\nbbbb" + R.MORE)

    def test_one_long_line_cut_mid_line(self):
        m = R.fit("x" * 50, 10)
        self.assertEqual(len(m), 10)
        self.assertTrue(m.endswith(R.MORE))

    def test_no_tkinter(self):
        import ast
        src = open(R.__file__, encoding="utf-8").read()
        names = {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.Import, ast.ImportFrom))
                 for a in n.names} | {n.module for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom)}
        self.assertFalse(any(x and "tkinter" in x for x in names))


if __name__ == "__main__":
    unittest.main()
