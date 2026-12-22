"""Words the owner never wants anywhere: app text, code comments, docs, tests and data the repo writes.

3.4.1 owner: never "at once" - write "immediately", or "at the same time" for many things together.
Owner, 6 Dec: never "like <a site>" - the app never compares itself to another tool.
Owner, 6 Dec: never "over the game" in text a player reads - write "on the Overlay". Checked in the app's strings,
docstrings and comments left out, and in README.md, CREDITS.md and docs/. "over the Game bar" is a name and passes.

    python tools/check_words.py      (exit 1 and a list when one turns up)

Game data copied from outside sources (searchdata.json and the other bundled exports) is left alone: it isn't ours."""
import ast
import os
import re
import subprocess
import sys

BANNED = [(re.compile(r"\bat once\b", re.I), 'write "immediately", or "at the same time" for many things together'),
          (re.compile(r"\blike [\w-]+\.(?:re|com|net|io|gg|tw|org|ninja|app|dev)\b", re.I),
           'say what it does; never compare the app to another tool or site')]
SKIP = {"searchdata.json", "gamedata.json", "gamedb.json", "uniquedata.json", "regexdata.json", "anointdata.json",
        "bossdata.json", "weightdata.json", "atlasmasters.json", "passivedata.json", "atlasdata.json", "mapmoddata.json", "socketdata.json", "gamedb_hide.json", "modlists.json",
        "tools/check_words.py", "tools/check_ui_text.py"}
OVER_GAME = re.compile(r"\bover the game\b(?!\s+bar)", re.I)
OVER_GAME_FIX = 'write "on the Overlay" in text a player reads'
PLAYER_DOCS = ("README.md", "CREDITS.md")
TEXT = (".py", ".md", ".txt", ".js", ".mjs", ".json", ".toml", ".yml", ".yaml", ".bat", ".sh", ".iss", ".spec", ".html")


def tracked(root):
    out = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True, text=True).stdout.split("\n")
    return [f for f in out if f and f.endswith(TEXT) and os.path.basename(f) not in SKIP and f not in SKIP]


def _doc_ids(tree):
    """Docstrings are for developers: the ids of their string nodes."""
    ids = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            for st in n.body:
                v = getattr(st, "value", None)
                if isinstance(st, ast.Expr) and isinstance(v, ast.Constant) and isinstance(v.value, str):
                    ids.add(id(v))
    return ids


def over_game_in_code(src, name):
    """Lines of the app's string literals that say over the game; adjacent literals count as one string."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return []
    skip = _doc_ids(tree)
    return [f"{name}:{n.lineno}: {OVER_GAME_FIX}" for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip
            and OVER_GAME.search(n.value)]


def over_game(root, files):
    bad = []
    for f in files:
        app = f.endswith(".py") and (f.startswith("soe2/") or f == "stashofexile2.py")
        doc = f in PLAYER_DOCS or (f.startswith("docs/") and f.endswith(".md"))
        if not (app or doc):
            continue
        try:
            with open(os.path.join(root, f), encoding="utf-8") as fh:
                src = fh.read()
        except (OSError, UnicodeDecodeError):
            continue
        if app:
            bad += over_game_in_code(src, f)
        else:
            bad += [f"{f}:{n}: {OVER_GAME_FIX}" for n, line in enumerate(src.split("\n"), 1) if OVER_GAME.search(line)]
    return bad


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    bad = []
    files = tracked(root)
    for f in files:
        try:
            with open(os.path.join(root, f), encoding="utf-8") as fh:
                for n, line in enumerate(fh, 1):
                    for rx, fix in BANNED:
                        if rx.search(line):
                            bad.append(f"{f}:{n}: {fix}")
        except (OSError, UnicodeDecodeError):
            continue
    bad += over_game(root, files)
    for b in bad:
        print(b)
    print(f"check_words: {len(bad)} banned word{'s' if len(bad) != 1 else ''}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
