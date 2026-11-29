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
    def _bar(self):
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
        o._a8_chip = lambda cv, P, x, mid, h, longest=None: 60
        o._a8_pin = lambda cv, P, x, y: 10
        o._a8_label = lambda cv, P, x, y, text, key=None, anchor="w": _Text()
        o.mp_on = lambda: True
        o.mp_bar_bind = lambda cv, item: None
        o.ov_tip = lambda *a, **k: None
        o.a8_session_tip = None
        o.tk_ov_cv = None

        class Cv:
            def addtag_withtag(self, *a):
                pass
        o.a8_bar(None, Cv(), {"big": "#fff", "muted": "#888", "font": "x"}, {"timer": True}, 0, 1200, 20, lambda x: None)
        return sizes

    def test_map_name_matches_the_values(self):
        sizes = self._bar()
        self.assertIn("a8_place", sizes)
        self.assertEqual(sizes["a8_place"], sizes["session"])
        self.assertEqual(sizes["a8_place"], sizes["profit"])
        self.assertEqual(sizes["a8_timer"], sizes["a8_place"])

    def test_the_size_is_ten(self):
        from soe2.ova8 import BAR_VALUE
        self.assertEqual(BAR_VALUE, 10)
        self.assertEqual(self._bar()["a8_place"], 10)


if __name__ == "__main__":
    unittest.main()
