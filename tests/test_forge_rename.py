"""Owner, 8 Dec 2026: Craft Helper is The Forge. One name, from soe2/names.py, and the old name still opens it."""
import os
import unittest

from soe2 import features, names, packcheck

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Forge(unittest.TestCase):
    def test_the_name(self):
        self.assertEqual(names.PAGES["crafthelper"], "The Forge")
        self.assertEqual(next(f["name"] for f in features.ALL if f["key"] == "crafthelper"), "The Forge")
        self.assertTrue(packcheck.CRAFT_TIP.startswith("The Forge's data:"))

    def test_the_old_name_still_opens_the_page(self):
        self.assertEqual(names.PAGE_WAS["Craft Helper"], "crafthelper")
        with open(os.path.join(ROOT, "soe2", "app.py"), encoding="utf-8") as f:
            self.assertIn("for old, key in PAGE_WAS.items():", f.read())

    def test_no_player_text_says_the_old_name(self):
        """Code comments and the version history may; a string a player reads may not."""
        import ast
        bad = []
        for folder, _d, files in os.walk(os.path.join(ROOT, "soe2")):
            for fn in files:
                if not fn.endswith(".py") or fn in ("names.py", "whatsnew.py"):
                    continue
                p = os.path.join(folder, fn)
                with open(p, encoding="utf-8") as f:
                    tree = ast.parse(f.read())
                docs = {id(n.body[0].value) for n in ast.walk(tree)
                        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef)) and n.body
                        and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
                for n in ast.walk(tree):
                    if isinstance(n, ast.Constant) and isinstance(n.value, str) and "Craft Helper" in n.value and \
                            id(n) not in docs:
                        bad.append(f"{os.path.relpath(p, ROOT)}:{n.lineno}")
        self.assertEqual(bad, [])

    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("- The Forge", text)
        self.assertNotIn("Craft Helper", text)


if __name__ == "__main__":
    unittest.main()
