"""A142: the app notices' keys are made by one tool on the owner's PC; only the public halves leave it. The whole way is
run here with keys made for the test: make, patch, sign, the app's own check."""
import contextlib
import io
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
import notice_keys as K  # noqa: E402
from soe2.core import notices as N  # noqa: E402


def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        K.main(list(args))
    return out.getvalue()


class Keys(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = t.name
        self.keys = os.path.join(self.d, "keys")

    def read(self, name):
        with open(os.path.join(self.keys, name), encoding="ascii") as f:
            return f.read().strip()

    def test_the_whole_way(self):
        py, data, pub = (os.path.join(self.d, x) for x in ("notices.py", "data", "public.txt"))
        with open(os.path.join(ROOT, "soe2", "core", "notices.py"), encoding="utf-8") as f:
            src = re.sub(r'^(MAIN_KEY|BACKUP_KEY) = "[0-9a-f]*"$', r'\1 = ""', f.read(), flags=re.M)
        with open(py, "w", encoding="utf-8") as f:
            f.write(src)
        said = run("--keys", self.keys, "--public-out", pub, "--patch", py, "--test-notice", data)
        with open(py, encoding="utf-8") as f:
            new = f.read()
        got = re.findall(r'^(?:MAIN_KEY|BACKUP_KEY) = "([0-9a-f]{64})"$', new, re.M)
        self.assertEqual(len(set(got)), 2)
        with open(pub, encoding="ascii") as f:
            self.assertEqual(re.findall(r"[0-9a-f]{64}", f.read()), got)
        for name in K.NAMES:
            for where in (said, new):
                self.assertNotIn(self.read(name), where, "a private key is never shown or written elsewhere")
        with open(os.path.join(data, N.NAME), "rb") as f, open(os.path.join(data, N.SIG), "rb") as g:
            blob, sig = f.read(), g.read()
        self.assertEqual([n["text"] for n in N.read(blob, sig, keys=got)["notices"]], [K.TEST_TEXT])
        self.assertEqual(N.read(blob, sig, keys=got[1:])["notices"], [], "signed with the main key")

    def test_a_key_is_never_written_over(self):
        first = run("--keys", self.keys)
        was = [self.read(n) for n in K.NAMES]
        self.assertEqual(run("--keys", self.keys), first)
        self.assertEqual([self.read(n) for n in K.NAMES], was)

    def test_never_inside_the_checkout_and_never_over_another_key(self):
        with self.assertRaises(SystemExit):
            K.make(os.path.join(ROOT, "keys"))
        self.assertFalse(os.path.exists(os.path.join(ROOT, "keys")))
        py = os.path.join(self.d, "n.py")
        with open(py, "w", encoding="utf-8") as f:
            f.write(f'MAIN_KEY = "{"a" * 64}"\nBACKUP_KEY = ""\n')
        with self.assertRaises(SystemExit):
            K.patch(py, ["b" * 64, "c" * 64])


if __name__ == "__main__":
    unittest.main()
