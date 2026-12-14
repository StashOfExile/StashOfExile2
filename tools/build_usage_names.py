"""Usage Statistics: the page and tool names the board takes, read from the app's code.

Writes board/src/usage_names.json: every page name in soe2/names.py PAGES and every tool in soe2/core/usagestats.py
TOOLS. The board drops any other name a report sends, so made-up names can't fill its table.
tools/check_usage_names.py fails while the file is out of date. Read with ast: nothing here imports the app.
Run: python tools/build_usage_names.py"""
import ast
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "board", "src", "usage_names.json")


def _assigned(path, name):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise SystemExit(f"{name} not found in {path}")


def names():
    pages = sorted(set(_assigned("soe2/names.py", "PAGES").values()))
    tools = sorted(set(_assigned("soe2/core/usagestats.py", "TOOLS")))
    return {"about": "Made by tools/build_usage_names.py from the app's code. Don't edit by hand.",
            "pages": pages, "tools": tools}


def text():
    return json.dumps(names(), indent=1, ensure_ascii=False) + "\n"


def main():
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text())
    print(f"wrote {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
