"""3.4.1 (owner): the card over the game says "Rate limited", like the Price Checks page, not "The trade site asked
us to slow down".

    python3.12 -m unittest tests.test_pcpop_ratelimit          (or tests/runall.sh)"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_pcpop_typing as TY                            # noqa: E402  (sets HOME first)
from soe2 import net, ratewatch                            # noqa: E402


class RateLimited(unittest.TestCase):
    setUpClass = classmethod(TY.Typing.setUpClass.__func__)
    tearDownClass = classmethod(TY.Typing.tearDownClass.__func__)
    card = TY.Typing.card

    def texts(self, p):
        out = []

        def walk(w):
            for c in w.winfo_children():
                if isinstance(c, tk.Label):
                    out.append(str(c.cget("text")))
                walk(c)
        walk(p.pp_win)
        return out + [t for _i, t in TY.canvas_texts(p)]      # the card's own words are canvas texts

    def test_the_old_sentence_is_gone(self):
        p, rec, _took = self.card("rare_ring")
        rec.pop("est", None)
        rec["state"], rec["label"] = "error", net.SLOW_DOWN + " - try again in 240 s"
        p.pcpop_fill(rec)
        self.root.update()
        got = self.texts(p)
        self.assertFalse([t for t in got if t.startswith(net.SLOW_DOWN)], got)
        self.assertTrue([t for t in got if t.startswith(ratewatch.RL_WORD)], got)

    def test_another_error_keeps_its_own_words(self):
        p, rec, _took = self.card("rare_ring")
        rec.pop("est", None)
        rec["state"], rec["label"] = "error", "Unknown stat provided"
        p.pcpop_fill(rec)
        self.root.update()
        self.assertIn("Unknown stat provided", self.texts(p))


if __name__ == "__main__":
    unittest.main()
