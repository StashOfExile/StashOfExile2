"""3.4.0 owner: on the overlay Bar in a map, no text runs past a divider. The map part keeps room for its label with
the map's rating and for the map's timer, and SESSION always shows, in every style, at 1920 x 1080 and 2560 x 1440,
with the tools as icons (Windows) or as words. On the narrowest Bars (16:10, 720p) a SESSION that can't fit shows in
its own window; the Session timer on its own switch puts it there too.

    DISPLAY=:99 python3.12 -m unittest tests.test_overlay_bar_dividers"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk  # noqa: E402

import test_split_layout as T  # noqa: E402  (its FakeApp: the overlay's drawing parts with the rest stubbed)
from soe2 import hudart, merged_page as MP, ova8 as OV8, ovlight as OL, themes as TH  # noqa: E402
from soe2.overlaywin import OverlayFrame, _seed, pal  # noqa: E402

SCREENS = ((1920, 1080), (2560, 1440))
NARROWEST = ((1680, 1050), (1280, 720))                 # (16:10: the Bar is narrowest for its height; 720p: smallest)
WIDE_FONTS = ("DejaVu Sans", "DejaVu Serif", "DejaVu Sans Mono")     # (on every Linux runner: fonts-dejavu-core)
NAME = "Cemetery of the Eternals"
WANT = {"bar": True, "timer": True, "helpers": False, "notes": False}
VALUES = {"session": "14:47:43", "profit": "+12.5 chaos"}

STYLES = [k for k in OL.STYLES if k not in OL.FRAMED]     # Bloodsteel and Ledger draw their own Bar: test_ovframed


class _Session:
    ended = paused_at = None
    where = {"kind": "map"}
    maps = []


def bar(root, style, gw, gh, rank, timer, icons=False, own=False):
    """Build the Bar of `style` for a gw x gh game, in a map, filled the way the app fills it. icons: the tools drawn
    as icons, as on Windows (a font with the glyphs' width), else as words. own: Session timer on its own.
    -> (app, canvas, [divider x], right edge of the left side or None)."""
    a = T.FakeApp(root, style, layout="xpbar")
    a.cfg["ses_own"] = own
    if icons:
        a._mg_icon_family = lambda: "DejaVu Sans"
    a._hud_k = MP.hud_k(gh)
    a.tk_session, a._mr_in = _Session(), NAME
    a.rank_text = lambda where: rank
    seen = {"seps": [], "right": None}
    draw = a.a8_bar

    def a8_bar(w, cv, P, want, x0, right, mid, sep, **kw):
        seen["right"] = right
        seen["seps"].clear()                                # (Micro may draw its left side twice: the last one shows)

        def mark(x, *r):
            seen["seps"].append(x)
            return sep(x, *r)
        return draw(w, cv, P, want, x0, right, mid, mark, **kw)
    a.a8_bar = a8_bar
    W = int(gw - 2 * MP.HUD_SPOTS["xpbar"][0][0] * gh)      # (the Bar is as wide as the game's XP bar)
    H = max(26, int(MP.HUD_SPOTS["xpbar"][0][3] * gh)) - 2
    P = hudart.palette(pal()) if style == "classic" else OL.palette(style, OL.DEFAULT_COLORS)
    _seed(TH, P)
    a.mg_P = P
    f = OverlayFrame(root, P)
    cv = f.canvas_body()
    if style == "classic":
        a._hud_ends = ("gold", "gold")
        a._hud_row(f, cv, P, WANT, W - 2, H)
    else:
        kind = "ornate" if style in OL.ORNATE else style
        getattr(a, f"_lt_{kind}_bar")(f, cv, P, WANT, (0, 0, W, H), "all")
    texts = a.a8_texts({"map": timer, "where": NAME}, True)
    for k, lab in a.tk_ov_lbls.items():
        lab.config(text=texts.get(k, VALUES.get(k, "")))
    cv.update_idletasks()
    return a, f, cv, seen["seps"], seen["right"]


class BarDividers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        T._fresh_caches()
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        T._fresh_caches()

    def each(self, screens=SCREENS):
        for style in STYLES:
            for gw, gh in screens:
                for icons in (True, False):
                    for rank, timer in (("★ Avoid", "12:34"), ("★ (B)", "1:02:03")):
                        with self.subTest(style=style, screen=(gw, gh), icons=icons, rank=rank, timer=timer):
                            a, f, cv, seps, right = bar(self.root, style, gw, gh, rank, timer, icons)
                            try:
                                yield style, a, cv, seps, right
                            finally:
                                f.destroy()

    def test_session_always_on_the_bar(self):
        # (the owner's 2560 x 1440 Bar had LAST MAP'S PROFIT and no SESSION)
        for style, a, cv, seps, right in self.each():
            self.assertIn("session", a.tk_ov_lbls, style)
            self.assertIs(cv, a.tk_ov_lbls["session"].canvas, style)
            self.assertEqual(cv.itemcget(a.tk_ov_lbls["session"].item, "text"), VALUES["session"], style)
            self.assertFalse(a._a8_ses_away, style)

    def test_all_three_at_2560_with_icons(self):
        for style in STYLES:
            with self.subTest(style=style):
                a, f, cv, seps, right = bar(self.root, style, 2560, 1440, "★ (B)", "0:29", icons=True)
                try:
                    for key in ("a8_place", "a8_timer", "session", "profit"):
                        self.assertIn(key, a.tk_ov_lbls, (style, key))
                finally:
                    f.destroy()

    def test_profit_stays_in_a_wide_font(self):
        """3.4.1 (owner: a Linux PC has no Palatino; GitHub's runner fell back to DejaVu and the profit left the Bar):
        in the widest fonts the Bar can fall back to, at 2560 x 1440 with the tools as icons, LAST MAP'S PROFIT shortens
        to PROFIT instead of leaving - and no text crosses a divider at any size."""
        orig = hudart.palette
        try:
            for fam in WIDE_FONTS:
                hudart.palette = lambda p, fam=fam: dict(orig(p), font=fam)
                for style in STYLES:
                    for gw, gh in SCREENS:
                        for icons in (True, False):
                            with self.subTest(font=fam, style=style, screen=(gw, gh), icons=icons):
                                a, f, cv, seps, right = bar(self.root, style, gw, gh, "★ (B)", "0:29", icons)
                                try:
                                    if gw == 2560 and icons:         # (tools as words take more room: the profit may go)
                                        self.assertIn("profit", a.tk_ov_lbls, (fam, style))
                                    self.assertFalse(a._a8_ses_away and gw == 2560, (fam, style))
                                    box = cv.bbox(a.tk_ov_lbls["profit"].item) if "profit" in a.tk_ov_lbls else None
                                    if box and seps:
                                        self.assertFalse([x for x in seps if box[0] < x < box[2]], (fam, style, box, seps))
                                finally:
                                    f.destroy()
        finally:
            hudart.palette = orig

    def test_narrowest_session_never_hidden(self):
        for style, a, cv, seps, right in self.each(NARROWEST):
            on_bar = "session" in a.tk_ov_lbls
            self.assertNotEqual(on_bar, a._a8_ses_away, style)          # on the Bar, or in its own window
            if not on_bar:
                a.tk_overlay = object()
                self.assertTrue(a.ses_piece_wanted(), style)

    def test_narrowest_no_text_crosses_a_divider(self):
        self._no_crossing(self.each(NARROWEST))

    def test_on_its_own_leaves_the_bar(self):
        a, f, cv, seps, right = bar(self.root, "slate", 2560, 1440, "★ (B)", "0:29", icons=True, own=True)
        try:
            self.assertNotIn("session", a.tk_ov_lbls)
            self.assertTrue(a._a8_ses_away)
            a.tk_overlay = object()
            self.assertTrue(a.ses_piece_wanted())
        finally:
            f.destroy()

    def test_the_panel_ignores_on_its_own(self):
        a = T.FakeApp(self.root, "slate", layout="panel")
        a.cfg["ses_own"] = True
        self.assertFalse(a.ses_own_on())

    def test_no_text_crosses_a_divider(self):
        self._no_crossing(self.each())

    def _no_crossing(self, bars):
        for style, a, cv, seps, right in bars:
            for i in cv.find_all():
                text = cv.itemcget(i, "text").strip() if cv.type(i) == "text" else ""
                if text in ("", "·"):                       # (Hairline's divider is a "·")
                    continue
                b = cv.bbox(i)
                for sx in seps:
                    self.assertFalse(b[0] + 1 < sx < b[2] - 1, (style, text, b, sx))

    def test_the_left_side_ends_before_the_tools(self):
        for style, a, cv, seps, right in self.each():
            if right is None:                               # (Micro is as wide as it needs)
                continue
            for key, lab in a.tk_ov_lbls.items():
                if key.startswith("a8_") or key in VALUES:
                    b = cv.bbox(lab.item)
                    if b:
                        self.assertLessEqual(b[2], right + 1, (style, key, b, right))

    def test_the_rating_and_the_timer_are_shown(self):
        for style, a, cv, seps, right in self.each():
            label = cv.itemcget(a.tk_ov_lbls["a8_label"].item, "text")
            timer = cv.itemcget(a.tk_ov_lbls["a8_timer"].item, "text")
            self.assertIn(a.rank_text(None), label, style)
            self.assertIn(timer, ("12:34", "1:02:03"), style)
            self.assertTrue(cv.itemcget(a.tk_ov_lbls["a8_place"].item, "text"), style)


class SessionWindow(unittest.TestCase):
    """The Session timer in its own window: a title, the overlay's one lock and ✕, as Music Controls has."""

    @classmethod
    def setUpClass(cls):
        T._fresh_caches()
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        T._fresh_caches()

    def app(self, own=True):
        a = T.FakeApp(self.root, "slate", layout="xpbar")
        a.cfg["ses_own"] = own
        a._hud_k = 1.0
        a.ov_game_rect = lambda: (0, 0, 1920, 1080)
        a.overlay_lock = lambda on: None
        a.ov_tip = lambda *r, **k: None
        a.built = 0

        def rebuild():
            a.built += 1
        a.merged_build = rebuild
        return a

    def test_built_with_its_time(self):
        a = self.app()
        w = a.ses_piece_build()
        try:
            self.assertEqual(w._title, "SESSION")
            t = a.tk_ov_lbls["session"]
            t.config(text="1:02:03")
            self.assertEqual(t.canvas.itemcget(t.item, "text"), "1:02:03")
            x, y = a.ses_piece_spot()
            self.assertTrue(0 <= x < 1920 and 0 < y < 1080)
        finally:
            a.ses_piece_close()

    def test_340_title_and_time_centered_and_clear_of_the_buttons(self):
        # (3.4.0 owner: the lock sat behind SESSION TIME) - every style, at the smallest scale and larger
        from soe2 import overlaywin as OW
        keep = OW.OV_PAL[0]
        try:
            for style in STYLES:
                for k in (MP.hud_k(1), 1.0, MP.hud_k(1440)):            # (hud_k(1): the smallest scale, 0.6)
                    with self.subTest(style=style, k=k):
                        a = self.app()
                        a.cfg["look"], a._hud_k = style, k
                        OW.OV_PAL[0] = a.ov_palette
                        w = a.ses_piece_build()
                        try:
                            w.deiconify()
                            w.update_idletasks()
                            self.check_window(w, a)
                        finally:
                            a.ses_piece_close()
        finally:
            OW.OV_PAL[0] = keep

    def check_window(self, w, a):
        bar = w.bar
        bw = bar.winfo_width()
        title = [i for i in bar.find_withtag("title") if bar.type(i) == "text"]
        self.assertEqual(len(title), 1)
        self.assertEqual(bar.itemcget(title[0], "text").upper(), "SESSION")
        tx0, _ty0, tx1, _ty1 = bar.bbox(title[0])
        self.assertLessEqual(abs((tx0 + tx1) / 2 - bw / 2), 2)
        self.assertGreaterEqual(tx0, 0)
        for b in w._btns:                                     # (the lock and ✕: never on the title)
            bx0, _by0, bx1, _by1 = bar.bbox(b)
            self.assertTrue(bx1 <= tx0 or bx0 >= tx1, (bar.itemcget(b, "text"), (bx0, bx1), (tx0, tx1)))
        t = a.tk_ov_lbls["session"]
        t.config(text="12:34:56")
        cv = t.canvas
        cv.update_idletasks()
        cw = cv.winfo_width()
        self.assertLessEqual(abs(cw - bw), 1)                 # (one middle for the title bar and the body)
        for it in cv.find_all():
            if cv.type(it) != "text":
                continue
            x0, _y0, x1, _y1 = cv.bbox(it)
            self.assertLessEqual(abs((x0 + x1) / 2 - cw / 2), 2, cv.itemcget(it, "text"))
            self.assertTrue(0 <= x0 and x1 <= cw, cv.itemcget(it, "text"))

    def quick(self, own):
        """Quick settings opened over the game, with Overlay › On the Overlay's box made as the page makes it."""
        class App(T.FakeApp):
            def __getattr__(self, n):                       # (the app's other parts: off / nothing)
                if n.startswith(("_", "tk_", "ovq_")) or n in ("ov_quick_win", "ses_win"):
                    raise AttributeError(n)
                return lambda *r, **k: False
        a = App(self.root, "slate", layout="xpbar")
        a.cfg["ses_own"] = own
        a._hud_k = 1.0
        a.ov_game_rect = lambda: (0, 0, 1920, 1080)
        a.ov_tip = lambda *r, **k: None
        a.ov_spots = lambda: {"bottom": "Bottom"}
        a.look_key_text = lambda: "Ctrl+Shift+R"
        a.alert_states, a.ovr_cfg, a.bar_cfg = (lambda: {}), (lambda: {"on": False}), (lambda: {})
        a.built = 0

        def rebuild():
            a.built += 1
        a.merged_build = rebuild
        a.tk_ses_own_var = tk.BooleanVar(master=self.root, value=own)
        a.ov_quick_show()
        every, todo = [], [a.ov_quick_win]
        while todo:
            todo += todo[0].winfo_children()
            every.append(todo.pop(0))
        box = [c for c in every if isinstance(c, tk.Checkbutton) and c.cget("text") == OV8.SES_OWN]
        self.assertEqual(len(box), 1)
        return a, box[0]

    def test_340_quick_settings_has_session_timer_on_its_own(self):
        from soe2 import ovquick
        for own in (False, True):
            a, box = self.quick(own)
            try:
                self.assertEqual(a.ovq_vars[OV8.SES_OWN].get(), own)
                tip = ovquick.QUICK_TIPS[OV8.SES_OWN]
                self.assertLessEqual(len(tip.split()), 15)
                self.assertNotIn("(", tip)
            finally:
                a.ov_quick_close()

    def test_quick_settings_has_the_capture_switch(self):
        """Owner, 3 Dec: Hide all overlay information from screen captures, beside Click-through."""
        from soe2.ovquick import HIDECAP
        a, _box = self.quick(False)
        try:
            every, todo = [], [a.ov_quick_win]
            while todo:
                todo += todo[0].winfo_children()
                every.append(todo.pop(0))
            texts = [c.cget("text") for c in every if isinstance(c, tk.Checkbutton)]
            self.assertIn(HIDECAP, texts)
            self.assertEqual(texts.index(HIDECAP), texts.index("Click-through") + 1)
            self.assertIs(a.ovq_vars[HIDECAP], a.ovq_hidecap)
        finally:
            a.ov_quick_close()

    def test_340_quick_settings_and_the_overlay_page_agree(self):
        a, box = self.quick(False)
        try:
            qv, pv = a.ovq_vars[OV8.SES_OWN], a.tk_ses_own_var
            box.invoke()                                    # (Quick settings: on)
            self.assertTrue(a.cfg["ses_own"])
            self.assertTrue(pv.get())
            self.assertEqual(a.built, 1)
            pv.set(False)                                   # (Overlay › On the Overlay: off)
            a.ses_own_switch()
            self.assertFalse(a.cfg["ses_own"])
            self.assertFalse(qv.get())
            box.invoke()                                    # (on again, then ✕ on its window)
            a.ses_win = a.ses_piece_build()
            a.ses_piece_x()
            self.assertFalse(a.cfg["ses_own"])
            self.assertFalse(qv.get())
            self.assertFalse(pv.get())
        finally:
            a.ses_piece_close()
            a.ov_quick_close()

    def test_a_dragged_place_is_kept(self):
        a = self.app()
        a.cfg["ses_xy"] = [700, 300]
        self.assertEqual(a.ses_piece_spot(), (700, 300))

    def test_x_turns_the_switch_off(self):
        a = self.app()
        a.ses_win = a.ses_piece_build()
        a.ses_piece_x()
        self.assertFalse(a.cfg["ses_own"])
        self.assertEqual(a.built, 1)
        self.assertTrue(a._ses_piece_shut)
        a.ses_piece_close()

    def test_the_switch_on_again_opens_it(self):
        a = self.app(own=False)
        a._ses_piece_shut = True
        a.ses_own_switch(True)
        self.assertTrue(a.cfg["ses_own"])
        self.assertFalse(a._ses_piece_shut)
        self.assertEqual(a.built, 1)


if __name__ == "__main__":
    unittest.main()
