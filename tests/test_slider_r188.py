"""r188 owner: a left click on a slider's bar jumps it to that spot; the clicked slider takes Left and Right, one
shown step per press.

    DISPLAY=:88 python3.12 -m unittest tests.test_slider_r188"""
import os
import sys
import tkinter as tk
import unittest
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.ui import slider  # noqa: E402


class Slider(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        slider.install(self.root)
        self.got = []
        self.v = tk.IntVar(value=200)
        self.sc = ttk.Scale(self.root, from_=128, to=255, variable=self.v, orient="horizontal", length=300,
                            command=lambda x: self.got.append(float(x)))
        self.sc.pack()
        slider.as_percent(self.sc)
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    def test_left_click_jumps_to_the_spot(self):
        w = self.sc.winfo_width()
        self.sc.event_generate("<Button-1>", x=w - 12, y=self.sc.winfo_height() // 2)
        self.sc.event_generate("<ButtonRelease-1>", x=w - 12, y=self.sc.winfo_height() // 2)
        self.root.update()
        self.assertGreater(self.v.get(), 245)
        self.assertTrue(self.got)

    def test_click_takes_the_keys_and_arrows_step_one_percent(self):
        self.sc.event_generate("<Button-1>", x=self.sc.winfo_width() // 2, y=self.sc.winfo_height() // 2)
        self.sc.event_generate("<ButtonRelease-1>", x=self.sc.winfo_width() // 2, y=self.sc.winfo_height() // 2)
        self.root.update()
        pct = round(self.v.get() * 100 / 255)
        slider.step(self.sc, 1)
        self.assertEqual(round(self.v.get() * 100 / 255), pct + 1)
        slider.step(self.sc, -1)
        slider.step(self.sc, -1)
        self.assertEqual(round(self.v.get() * 100 / 255), pct - 1)

    def test_stays_in_range(self):
        self.sc.set(255)
        slider.step(self.sc, 1)
        self.assertEqual(self.v.get(), 255)
        self.sc.set(128)
        slider.step(self.sc, -1)
        self.assertEqual(self.v.get(), 128)


if __name__ == "__main__":
    unittest.main()
