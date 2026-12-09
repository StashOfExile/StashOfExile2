"""n20261201f owner: check_tooltips reads tooltips given as constants too, and a privacy ⓘ may hold one fact per
line, each line at most 15 words.

    python3.12 -m unittest tests.test_check_tooltips_consts"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import check_tooltips as CT  # noqa: E402

LONG = " ".join(["word"] * 20)


class Consts(unittest.TestCase):
    def _file(self, body, name="m.py", d=None):
        d = d or tempfile.mkdtemp(prefix="soe2-tt-")
        p = os.path.join(d, name)
        open(p, "w", encoding="utf-8").write(body)
        return p

    def test_local_constant_is_read(self):
        p = self._file(f'TIP = "{LONG}"\nTooltip(w, TIP)\n')
        got = CT.tooltips(p)
        self.assertEqual(len(got), 1)
        self.assertTrue(CT.problems(got[0][1]))

    def test_imported_constant_is_read(self):
        d = tempfile.mkdtemp(prefix="soe2-tt-")
        self._file(f'TIP = "{LONG}"\n', "words.py", d)
        p = self._file("from . import words as W\nfrom .words import TIP\nTooltip(a, W.TIP)\nTooltip(b, TIP)\n",
                       "page.py", d)
        got = CT.tooltips(p)
        self.assertEqual(len(got), 2)
        self.assertTrue(all(CT.problems(t) for _l, t in got))

    def test_one_fact_per_line(self):
        self.assertFalse(CT.problems("Ten words here, said once, then said a second time.\nShort line."))
        self.assertTrue(CT.problems("Fine line.\n" + LONG))


if __name__ == "__main__":
    unittest.main()
