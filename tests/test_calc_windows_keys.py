"""Calculator: the keys of Windows Calculator's Standard view, owner 12 Dec 2026, A60 part 7."""
import tkinter as tk
import unittest

from soe2.calc import CalcOverlay, evaluate
from soe2.core import calcedit as E


class Edits(unittest.TestCase):
    def test_clear_entry_keeps_the_rest(self):
        self.assertEqual(E.clear_entry("12+3k"), "12+")
        self.assertEqual(E.clear_entry("2*(3+4)"), "2*")
        self.assertEqual(E.clear_entry("5"), "")

    def test_backspace(self):
        self.assertEqual(E.backspace("123"), "12")
        self.assertEqual(E.backspace(""), "")

    def test_reciprocal_square_root(self):
        self.assertAlmostEqual(evaluate(E.reciprocal("12+4")), 12.25)
        self.assertEqual(evaluate(E.square("2*(3+4)")), 98)
        self.assertEqual(evaluate(E.root("1+9")), 4)
        self.assertEqual(E.square("2*(3+4)"), "2*(3+4)^2", "no doubled brackets")

    def test_negate_twice_gives_the_sum_back(self):
        for t in ("12+3", "12+3k", "2*(3+4)", "5", "-5", "10+-5", "sqrt(9)"):
            self.assertEqual(E.negate(E.negate(t)), t, t)
        self.assertEqual(evaluate(E.negate("10+5")), 5)

    def test_nothing_to_change(self):
        for f in (E.clear_entry, E.reciprocal, E.square, E.root, E.negate):
            self.assertEqual(f("12+"), "12+")

    def test_memory(self):
        m = E.memory([], "MS", 5)
        self.assertEqual(m, [5])
        self.assertEqual(E.memory(m, "M+", 2), [7])
        self.assertEqual(E.memory(m, "M-", 2), [3])
        self.assertEqual(E.memory(m, "MS", 9), [9, 5])
        self.assertEqual(E.memory([], "M-", 4), [-4])
        self.assertEqual(E.memory(m, "MC"), [])
        self.assertEqual(E.recall([9, 5]), 9)
        self.assertIsNone(E.recall([]))


class Percent(unittest.TestCase):
    def test_after_plus_or_minus_it_is_a_share_of_the_sum_before(self):
        self.assertEqual(evaluate("100+5%"), 105)
        self.assertEqual(evaluate("100-5%"), 95)
        self.assertEqual(evaluate("12k+10%"), 13200)

    def test_anywhere_else_it_is_a_hundredth(self):
        self.assertEqual(evaluate("200*5%"), 10)
        self.assertEqual(evaluate("10/50%"), 20)
        self.assertEqual(evaluate("5%"), 0.05)


class Fake(CalcOverlay):
    def __init__(self, root):
        self.calc_var = tk.StringVar(root)
        self.calc_entry = tk.Entry(root, textvariable=self.calc_var)
        self.calc_msg = tk.Label(root)
        self.calc_mem_line = tk.Label(root)
        self.calc_win = None
        self.calc_last = None

    def calc_keyboard(self):
        pass


class Keys(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.f = Fake(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_every_key_has_a_job(self):
        known = set("0123456789.()") | {"÷", "×", "-", "+", "%", "k", "ans", "C", "=", "MC", "MR", "M+", "M-", "MS"}
        for row in CalcOverlay.KEYS:
            for k in row:
                self.assertTrue(k in known or k in CalcOverlay.EDITS, k)

    def test_edit_keys_change_the_box(self):
        self.f.calc_var.set("12+4")
        self.f.calc_key("1/x")
        self.assertEqual(self.f.calc_var.get(), "12+1/(4)")
        self.f.calc_key("CE")
        self.assertEqual(self.f.calc_var.get(), "12+")
        self.f.calc_key("⌫")
        self.assertEqual(self.f.calc_var.get(), "12")

    def test_memory_keys_and_the_line(self):
        self.f.calc_var.set("12k")
        self.f.calc_key("MS")
        self.f.calc_var.set("")
        self.f.calc_last = 500
        self.f.calc_key("M+")
        self.assertEqual(self.f.calc_mem, [12500])
        self.assertIn("12,500", self.f.calc_mem_line.cget("text"))
        self.f.calc_key("MR")
        self.assertEqual(self.f.calc_var.get(), "12500")
        self.f.calc_key("MC")
        self.assertEqual(self.f.calc_mem_line.cget("text"), "")

    def test_keyboard_keys_are_windows_ones(self):
        self.assertEqual(CalcOverlay.KEYBOARD["<Control-m>"], "MS")
        self.assertEqual(CalcOverlay.KEYBOARD["<F9>"], "+/-")


if __name__ == "__main__":
    unittest.main()
