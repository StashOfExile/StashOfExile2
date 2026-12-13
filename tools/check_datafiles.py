"""One data loader (A54 part 4, R-A44 plan step 9): no module outside soe2/core/ opens a game data file itself.

A module "opens" one when its code names a game data file (soe2/core/datafiles.GAME_DATA) and also reads a file
itself (open(, json.load or load_json). Such a module goes through soe2/core/datafiles.py instead.

Modules that did this before the loader came are listed in tools/datafiles_baseline.txt. The list only shrinks: a
module on it that no longer opens a data file must come off it, and a new module that does fails.
Run: python tools/check_datafiles.py   (exit 1 names each place)"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE = os.path.join(ROOT, "tools", "datafiles_baseline.txt")
READS = ("open", "load_json")


def game_files():
    tree = ast.parse(open(os.path.join(ROOT, "soe2", "core", "datafiles.py"), encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "GAME_DATA":
            return {e.value for e in node.value.elts}
    raise SystemExit("check_datafiles: GAME_DATA not found in soe2/core/datafiles.py")


def opens_data(src, names):
    """True when the code (not its comments or docstrings) names a data file and reads a file itself."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return False
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docs.add(id(first.value))
    named = reads = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
            if node.value in names:
                named = True
        elif isinstance(node, ast.Call):
            f = node.func
            fname = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else "")
            if fname in READS or (fname == "load" and isinstance(f, ast.Attribute)
                                  and getattr(f.value, "id", "") == "json"):
                reads = True
    return named and reads


def offenders(names=None):
    names = names or game_files()
    out = []
    base = os.path.join(ROOT, "soe2")
    for folder, _dirs, files in os.walk(base):
        rel_dir = os.path.relpath(folder, ROOT).replace(os.sep, "/")
        if rel_dir.startswith("soe2/core") or "__pycache__" in rel_dir:
            continue
        for f in sorted(files):
            if f.endswith(".py"):
                rel = f"{rel_dir}/{f}"
                if opens_data(open(os.path.join(folder, f), encoding="utf-8").read(), names):
                    out.append(rel)
    return sorted(out)


def baseline():
    try:
        return sorted(x.strip() for x in open(BASELINE, encoding="utf-8") if x.strip() and not x.startswith("#"))
    except FileNotFoundError:
        return []


def main():
    now, base = offenders(), baseline()
    new = [f for f in now if f not in base]
    done = [f for f in base if f not in now]
    for f in new:
        print(f"{f}: opens a game data file itself - use soe2/core/datafiles.py")
    for f in done:
        print(f"{f}: no longer opens a data file - take it off tools/datafiles_baseline.txt")
    print(f"check_datafiles: {len(now)} modules still load their own data file, {len(new) + len(done)} to fix")
    return 1 if new or done else 0


if __name__ == "__main__":
    sys.exit(main())
