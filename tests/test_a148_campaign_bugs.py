"""Owner, 23 Dec 2026, three bugs: the Campaign list stayed pushed down with a blank gap at the top after scrolling up;
hovering campaign steps left small empty boxes on screen; and a new install started with the Notes window open.

    DISPLAY=:88 python3.12 -m unittest tests.test_a148_campaign_bugs"""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import campaign as CP  # noqa: E402
from soe2.campaign_ui import CampaignUI  # noqa: E402
from soe2.merged_page import MergedOverlay  # noqa: E402
from soe2.style import ScrollArea  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        self.root.geometry("300x400+0+0")
        self.addCleanup(self.root.destroy)


class NoGapAtTheTop(Base):
    def setUp(self):
        super().setUp()
        self.area = ScrollArea(self.root, bg="black")
        self.area.pack(fill="both", expand=True)
        self.page = tk.Frame(self.area.inner, width=100, height=1000)
        self.page.pack()
        self.root.update()

    def up(self):
        cmd = self.area.sb.cget("command")
        for how in ("scroll -1 units", "scroll -1 pages", "moveto -0.3", "moveto 0.0"):
            self.root.tk.eval(f"{cmd} {how}")
        self.root.update()
        return self.area.canvas.canvasy(0)

    def test_scrolling_up_stops_at_the_top(self):
        self.area.canvas.yview_moveto(1)
        for h in (1000, 420, 399, 360, 40):
            self.page.config(height=h)
            self.root.update()
            self.assertEqual(self.up(), 0, f"a page {h} high in a window 400 high")

    def test_a_short_page_after_a_long_one_scrolled_down(self):
        self.area.canvas.yview_moveto(1)
        self.page.config(height=360)
        self.root.update()
        self.assertEqual(self.area.canvas.canvasy(0), 0)
        self.root.geometry("300x700+0+0")
        self.root.update()
        self.assertEqual(self.up(), 0, "and in a taller window")

    def test_a_long_page_still_scrolls_to_its_end(self):
        self.area.canvas.yview_moveto(1)
        self.root.update()
        self.assertEqual(self.area.canvas.canvasy(0), 600)


class Overlay(CampaignUI, MergedOverlay):
    def __init__(self, root):
        self.root = root


class NoEmptyBoxes(Base):
    def setUp(self):
        super().setUp()
        self.o = Overlay(self.root)
        self.cv = tk.Canvas(self.root, width=300, height=60)
        self.cv.pack()
        self.tip = "Kill the boss for the reward."
        p = mock.patch.object(CP, "line", lambda *a, **k: {"tip": self.tip})
        p.start()
        self.addCleanup(p.stop)
        self.draw("8 / 16  ⓘ")

    def draw(self, step):
        self.cv.delete("camp")
        f = ("Segoe UI", 10)
        self.o.camp_draw_lines(self.cv, {"head": "#fff", "muted": "#888", "text": "#fff"}, [[(step, f, "step")]], 5, 290, 20, 18,
                               ("mg", "camp"))
        self.root.update()

    def hover(self):
        bb = self.cv.bbox("campstep")
        self.o._ov_zone_move(self.cv, mock.Mock(x=bb[0] + 4, y=bb[1] + 4, x_root=100, y_root=100))

    def boxes(self):
        self.root.update()
        return [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)]

    def test_a_step_without_a_tip_opens_no_box(self):
        self.hover()
        self.assertEqual(len(self.boxes()), 1, "a step with a tip shows it")
        self.o._ov_zone_off(self.cv)
        self.tip = ""
        self.draw("9 / 16")
        self.hover()
        self.assertEqual(self.boxes(), [])

    def test_the_tip_goes_when_the_line_is_drawn_again_or_closed(self):
        self.hover()
        self.cv.delete("camp")                               # the line went, the mouse didn't move
        self.o._ov_tip_watch(self.cv, self.o._ov_tip_win)
        self.assertEqual(self.boxes(), [])
        self.draw("8 / 16  ⓘ")
        self.hover()
        self.assertEqual(len(self.boxes()), 1)
        self.cv.destroy()                                    # the overlay is built again
        self.assertEqual(self.boxes(), [])


class ThemePictures(Base):
    def test_no_theme_shows_the_missing_color(self):
        """Midnight Steel's picture had pink text in its picked row: the pack names no color for it."""
        from soe2 import style as ST, themepick, themes as TH
        ST.apply_look("emberforge", self.root)
        for t in TH.ordered():
            for shape in ("full", "drawer"):
                cv = tk.Canvas(self.root, width=themepick.W, height=themepick.H)
                themepick.draw(cv, t, shape=shape)
                for i in cv.find_all():
                    if cv.type(i) in ("text", "rectangle", "polygon", "oval", "line"):
                        self.assertNotEqual(cv.itemcget(i, "fill").lower(), "#ff00ff", f"{t.name}, {shape}")
                cv.destroy()


class NotesStartHidden(unittest.TestCase):
    def test_a_new_install_has_no_notes_window(self):
        from soe2 import overlay as OV
        self.assertFalse(OV.DEFAULTS["notes_visible"])
        self.assertTrue(OV.DEFAULTS["notes_enabled"], "its button stays on the Overlay")


if __name__ == "__main__":
    unittest.main()
