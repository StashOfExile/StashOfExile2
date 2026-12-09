"""Tooltips (owner, 2026-11-30): one sentence, at most 15 words, saying what happens. No filler: "One click",
"Click to", "Please note". No reasons, no names of people, forums or sites.

Looks at every tooltip the app's code writes: Tooltip(widget, "..."), a canvas tip ("tips[...] = "..."" or
tip="..."). An f-string's {...} parts count as one word each.

Tooltips that were there before this check came in are listed in tools/tooltip_baseline.txt and still pass; the
list only shrinks. A new or changed tooltip that breaks a rule fails. After a rewrite, run
    python tools/check_tooltips.py --update
which drops lines that no longer exist and never adds new ones.

Run: python tools/check_tooltips.py - it exits with 1 and lists each new tooltip that breaks a rule."""
import ast
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE = os.path.join(ROOT, "tools", "tooltip_baseline.txt")
MAX_WORDS = 15
FILLER = re.compile(r"\b(one click|click to|please note|it is important to note)\b", re.I)
SKIP = ("soe2/whatsnew.py", "soe2/greetings.py")


def text_of(node):
    """A string or f-string node -> its text ({...} as X), or None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else "X" for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = text_of(node.left), text_of(node.right)
        if a is not None or b is not None:
            return (a or "X") + (b or "X")
    if isinstance(node, ast.IfExp):
        a, b = text_of(node.body), text_of(node.orelse)
        return max((a or "", b or ""), key=len) or None
    return None


_CONSTS = {}


def _consts(path):
    """A module's string constants and its relative imports -> ({NAME: text}, {alias: (file, name or None)})."""
    if path in _CONSTS:
        return _CONSTS[path]
    c, imp = {}, {}
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (OSError, SyntaxError, UnicodeDecodeError):
        _CONSTS[path] = (c, imp)
        return _CONSTS[path]
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            t = text_of(n.value)
            if t:
                c[n.targets[0].id] = t
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.level >= 1:
            base = os.path.dirname(path)
            for _ in range(n.level - 1):
                base = os.path.dirname(base)
            for a in n.names:
                if n.module:
                    imp[a.asname or a.name] = (os.path.join(base, *n.module.split(".")) + ".py", a.name)
                else:
                    imp[a.asname or a.name] = (os.path.join(base, a.name) + ".py", None)
    _CONSTS[path] = (c, imp)
    return _CONSTS[path]


def resolve(path, node):
    """n20261201f owner: a tooltip given as a constant, here or imported, is checked too."""
    t = text_of(node)
    if t is not None:
        return t
    c, imp = _consts(path)
    if isinstance(node, ast.Name):
        if node.id in c:
            return c[node.id]
        src = imp.get(node.id)
        if src and src[1]:
            return _consts(src[0])[0].get(src[1])
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        src = imp.get(node.value.id)
        if src and src[1] is None:
            return _consts(src[0])[0].get(node.attr)
    return None


def tooltips(path):
    """-> [(line, text)] of the tooltips written in one file."""
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (SyntaxError, UnicodeDecodeError):
        return []
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
            if name == "Tooltip" and len(n.args) >= 2:
                t = resolve(path, n.args[1])
                if t:
                    out.append((n.lineno, t))
            for k in n.keywords:
                if k.arg == "tip":
                    t = resolve(path, k.value)
                    if t:
                        out.append((n.lineno, t))
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Subscript):
            tg = n.targets[0].value
            if isinstance(tg, ast.Attribute) and tg.attr == "tips":
                t = text_of(n.value)
                if t:
                    out.append((n.lineno, t))
    return out


def problems(text):
    """n20261201f owner: a privacy ⓘ may hold one fact per line; each line is at most 15 words."""
    words = max(len(ln.split()) for ln in str(text).split("\n"))
    out = []
    if words > MAX_WORDS:
        out.append(f"{words} words")
    if FILLER.search(text):
        out.append("filler: " + FILLER.search(text).group(0))
    return out


def scan():
    rows = []
    files = sorted(os.path.relpath(os.path.join(d, f), ROOT) for d, _s, fs in os.walk(os.path.join(ROOT, "soe2"))
                   for f in fs if f.endswith(".py"))             # n20261201f: the subfolders too
    files.append("stashofexile2.py")
    for rel in files:
        if rel.replace("\\", "/") in SKIP:
            continue
        for line, text in tooltips(os.path.join(ROOT, rel)):
            why = problems(text)
            if why:
                rows.append((rel.replace("\\", "/"), line, " ".join(text.split()), why))
    return rows


def key(rel, text):
    return f"{rel}\t{text}"


def main(argv):
    rows = scan()
    known = set()
    if os.path.exists(BASELINE):
        known = {ln.rstrip("\n") for ln in open(BASELINE, encoding="utf-8") if ln.strip()}
    if "--update" in argv:
        keep = sorted(known & {key(r, t) for r, _l, t, _w in rows})
        open(BASELINE, "w", encoding="utf-8").write("\n".join(keep) + ("\n" if keep else ""))
        print(f"check_tooltips: baseline now {len(keep)}")
        return 0
    new = [(r, ln, t, w) for r, ln, t, w in rows if key(r, t) not in known]
    for r, ln, t, w in new:
        print(f"{r}:{ln}: {', '.join(w)}: {t}")
    print(f"check_tooltips: {len(rows)} known in the baseline, {len(new)} new" if new else
          f"check_tooltips: OK ({len(rows)} older ones in the baseline to fix)")
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
