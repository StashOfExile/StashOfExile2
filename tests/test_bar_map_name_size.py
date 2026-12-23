"""The overlay Bar's map name is the same size as the SESSION and LAST MAP'S PROFIT values beside it
(INBOX: the LAST MAP name text was bigger than before)."""
import unittest


class _Fm:
    def measure(self, text):
        return 7 * len(text)


class _Text:
    def __init__(self):
        self.item = 1


class BarMapNameSize(unittest.TestCase):
    def _bar(self, right=1200):
        from soe2.ova8 import OverlayA8
        o = OverlayA8.__new__(OverlayA8)
        sizes = {}

        def lt_text(cv, P, x, y, text, size, fill, anchor="w", bold=False, key=None, cls=None, tags=()):
            sizes[key] = size
            return _Text()
        o._lt_text = lt_text
        o._lt_fm = lambda cv, P, size, bold=False, family=None: _Fm()
        o._u = lambda n: n
        o._hf = lambda n: n
        o.ov_lines = lambda: {"map": True, "where": True, "session": True}
        o.ov_camp_mode = lambda: False
        o.ses_own_on = lambda: False
        o._a8_chip = lambda cv, P, x, mid, h, longest=None: 60
        o._a8_pin = lambda cv, P, x, y: 10
        labels = {}

        def a8_label(cv, P, x, y, text, key=None, anchor="w"):
            labels[key or text] = t = _Text()
            return t
        o._a8_label = a8_label
        clicks = self.clicks = []
        o._rank_click = lambda cv, t: clicks.append(t)
        self.labels = labels
        o.mp_on = lambda: True
        o.mp_bar_bind = lambda cv, item: None
        o.ov_tip = lambda *a, **k: None
        o.a8_session_tip = None
        o.tk_ov_cv = None

        class Cv:
            def addtag_withtag(self, *a):
                pass
        o.a8_bar(None, Cv(), {"big": "#fff", "muted": "#888", "font": "x"}, {"timer": True}, 0, right, 20, lambda x: None)
        return sizes

    def test_map_name_matches_the_values(self):
        sizes = self._bar()
        self.assertIn("a8_place", sizes)
        self.assertEqual(sizes["a8_place"], sizes["session"])
        self.assertEqual(sizes["a8_place"], sizes["profit"])
        self.assertEqual(sizes["a8_timer"], sizes["a8_place"])

    def test_r191_the_this_map_label_with_its_star_ranks_the_map(self):
        # r191 step 40, owner: "clicking the star does nothing" - the ★ rank sits in the THIS MAP label
        self._bar()
        self.assertIn(self.labels["a8_label"], self.clicks)

    def test_the_size_is_ten(self):
        from soe2.ova8 import BAR_VALUE
        self.assertEqual(BAR_VALUE, 10)
        self.assertEqual(self._bar()["a8_place"], 10)


    def test_r92_session_stays_while_the_name_can_shorten(self):
        sizes = self._bar(right=410)                       # 105 px left for the map part: it shortens, SESSION stays
        self.assertIn("session", sizes)
        self.assertIn("a8_place", sizes)

    def test_340_profit_leaves_before_session(self):
        # (3.4.0 owner: SESSION had gone and LAST MAP'S PROFIT stayed - SESSION always stays)
        sizes = self._bar(right=340)                       # (SESSION and the map part fit; the profit doesn't)
        self.assertIn("session", sizes)
        self.assertIn("a8_place", sizes)
        self.assertNotIn("profit", sizes)

    def test_341_profit_shortens_before_it_leaves(self):
        # (3.4.1 owner: a wider fallback font made the profit leave on Linux - it shortens to PROFIT first)
        sizes = self._bar(right=380)
        self.assertIn("profit", sizes)
        self.assertIn("session", sizes)
        self.assertIn("a8_place", sizes)

    def test_340_profit_leaves_before_the_map_part(self):
        sizes = self._bar(right=320)
        self.assertNotIn("profit", sizes)
        self.assertIn("a8_timer", sizes)


class PanelMapNameSize(unittest.TestCase):
    def test_r92_the_panels_map_name_is_the_size_of_session(self):
        import inspect
        from soe2 import ova8
        src = inspect.getsource(ova8.OverlayA8.a8_panel)
        self.assertEqual(ova8.PANEL_VALUE, 11)
        self.assertIn("self._a8_session(cv, P, pad, ly, vy, PANEL_VALUE)", src)      # (its own function since A140)
        lines = src.splitlines()
        for key in ("a8_place", "a8_timer", "profit"):
            i = [n for n, ln in enumerate(lines) if f'key="{key}"' in ln][0]
            self.assertIn("PANEL_VALUE", lines[i - 1] + lines[i], key)    # (a call can wrap onto a second line)


if __name__ == "__main__":
    unittest.main()
