"""Owner, 23 Dec 2026: things that were built before broke, and nobody saw that their tests had gone. Every test's name
is on tests/tests_known.txt. A name on that list that is no longer in the code fails the run, unless
tests/tests_removed.txt names it and says why. A test that is not on the list yet fails too, so none starts unguarded.

    python3 tests/test_no_test_lost.py --write        adds the new names; it never takes one out"""
import ast
import glob
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KNOWN, REMOVED = os.path.join(HERE, "tests_known.txt"), os.path.join(HERE, "tests_removed.txt")


def in_code(folder=HERE):
    """{"module.test_name"} of every test in tests/test_*.py."""
    out = set()
    for f in glob.glob(os.path.join(folder, "test_*.py")):
        with open(f, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        out |= {f"{os.path.basename(f)[:-3]}.{n.name}" for n in ast.walk(tree)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test")}
    return out


def lines(path):
    with open(path, encoding="utf-8") as fh:
        return [x.strip() for x in fh if x.strip() and not x.startswith("#")]


def reasons(rows):
    """"module.test_name: why" -> {name: why}"""
    return {a.strip(): b.strip() for a, _s, b in (r.partition(":") for r in rows)}


def problems(code, known, removed):
    """-> the lines to show; none when every test that ever was is here or has its reason."""
    out = [f"{n} is gone. Bring it back, or name it in tests/tests_removed.txt with why."
           for n in sorted(set(known) - code - set(removed))]
    out += [f"{n} has no reason in tests/tests_removed.txt." for n, why in sorted(removed.items()) if len(why.split()) < 3]
    out += [f"{n} is in tests/tests_removed.txt and in the code: take that line out." for n in sorted(set(removed) & code)]
    out += [f"{n} is new: run python3 tests/test_no_test_lost.py --write" for n in sorted(code - set(known))]
    return out


class NoTestLost(unittest.TestCase):
    def test_every_test_is_here_or_has_its_reason(self):
        self.assertEqual(problems(in_code(), lines(KNOWN), reasons(lines(REMOVED))), [])

    def test_it_catches_a_lost_one(self):
        self.assertEqual(problems({"a.test_x"}, ["a.test_x"], {}), [])
        self.assertIn("a.test_y is gone", problems({"a.test_x"}, ["a.test_x", "a.test_y"], {})[0])
        self.assertEqual(problems({"a.test_x"}, ["a.test_x", "a.test_y"], {"a.test_y": "the page it tested is gone"}), [])
        self.assertIn("no reason", problems({"a.test_x"}, ["a.test_x", "a.test_y"], {"a.test_y": ""})[0])
        self.assertIn("take that line out", problems({"a.test_x"}, ["a.test_x"], {"a.test_x": "it was never needed"})[0])
        self.assertIn("is new", problems({"a.test_x"}, [], {})[0])


if __name__ == "__main__":
    if "--write" in sys.argv:
        have = sorted(set(lines(KNOWN) if os.path.exists(KNOWN) else []) | in_code())
        with open(KNOWN, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(have) + "\n")
        print(len(have), "tests")
    else:
        unittest.main()
