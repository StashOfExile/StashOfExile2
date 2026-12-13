"""Every input field is a URL field or a no-links field (owner, 9 Dec 2026).

Finds every box made under soe2/: tk or ttk Entry, Text, Spinbox and Combobox, and ScrolledText. Each must be made
inside fieldmark.nolinks(...), fieldmark.url(..., field), fieldmark.field(..., link_field), fieldmark.shown(...) or
fieldmark.free(...), the marks in soe2/ui/fieldmark.py.
fieldmark.free marks the player's own private text, such as Overlay Notes: no link rule and no word filter, by the
owner's word on 9 Dec 2026. Only the files in FREE_FILES may use it; free anywhere else fails.
A Combobox made with state="readonly" takes no typed text and needs no mark.

Boxes in files this check can't change yet are counted per file in tools/inputs_baseline.txt, which only shrinks.
A file over its count fails. A file under it fails too, until its line is lowered with --write, which never raises
a count or adds a file.

Run: python tools/check_inputs.py [--write] [--root DIR]"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_NAME = os.path.join("tools", "inputs_baseline.txt")
BOXES = {"Entry", "Text", "Spinbox", "Combobox", "ScrolledText"}
MODULES = {"tk", "ttk", "tkinter", "scrolledtext", "st"}
MARKS = {"nolinks", "url", "field", "shown", "free"}
FREE_FILES = {"soe2/overlay.py", "soe2/temple_page.py"}      # Overlay Notes and the Temple Notepad
MARKERS = {"fieldmark", "FM"}
PASS_THROUGH = (ast.IfExp, ast.BoolOp)


def _is_box(call):
    f = call.func
    if isinstance(f, ast.Attribute) and f.attr in BOXES and isinstance(f.value, ast.Name) and f.value.id in MODULES:
        return f.attr
    if isinstance(f, ast.Name) and f.id in BOXES:
        return f.id
    return None


def _readonly(call):
    return any(k.arg == "state" and isinstance(k.value, ast.Constant) and k.value.value == "readonly"
               for k in call.keywords)


def _is_mark(call):
    f = call.func
    if isinstance(f, ast.Attribute) and f.attr in MARKS and isinstance(f.value, ast.Name) and f.value.id in MARKERS:
        return True
    return isinstance(f, ast.Name) and f.id in MARKS


def free_uses(source, name="<text>"):
    """[line] of each fieldmark.free(...) call in a module's source."""
    out = []
    for node in ast.walk(ast.parse(source, name)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "free" \
                and isinstance(node.func.value, ast.Name) and node.func.value.id in MARKERS:
            out.append(node.lineno)
    return out


def free_outside(root=ROOT):
    """[(path, line)] for each fieldmark.free outside FREE_FILES."""
    out = []
    for d, _dirs, files in os.walk(os.path.join(root, "soe2")):
        for fn in sorted(files):
            if not fn.endswith(".py"):
                continue
            path = os.path.join(d, fn)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if rel in FREE_FILES or rel == "soe2/ui/fieldmark.py":
                continue
            with open(path, encoding="utf-8") as f:
                out += [(rel, n) for n in free_uses(f.read(), path)]
    return out


def unmarked(source, name="<text>"):
    """[(line, box)] for each box in a module's source that no mark wraps."""
    tree = ast.parse(source, name)
    parent = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parent[child] = node
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        box = _is_box(node)
        if not box or box == "Combobox" and _readonly(node):
            continue
        up, child = parent.get(node), node
        while isinstance(up, PASS_THROUGH):
            up, child = parent.get(up), up
        if isinstance(up, ast.Call) and _is_mark(up) and up.args and up.args[0] is child:
            continue
        out.append((node.lineno, box))
    return sorted(out)


def scan(root=ROOT):
    """{path under root: [(line, box)]} for every file with an unmarked box."""
    found = {}
    for d, _dirs, files in os.walk(os.path.join(root, "soe2")):
        for fn in sorted(files):
            if not fn.endswith(".py"):
                continue
            path = os.path.join(d, fn)
            with open(path, encoding="utf-8") as f:
                hits = unmarked(f.read(), path)
            if hits:
                found[os.path.relpath(path, root).replace(os.sep, "/")] = hits
    return found


def read_base(root=ROOT):
    base = {}
    path = os.path.join(root, BASE_NAME)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                parts = line.split("#", 1)[0].split()
                if len(parts) == 2:
                    base[parts[0]] = int(parts[1])
    return base


def write_base(root, base, found):
    """Lower each line to today's count; never raise one or add a file."""
    lines = ["# file  boxes-without-a-mark   (only shrinks: tools/check_inputs.py)"]
    for path in sorted(base):
        n = min(base[path], len(found.get(path, ())))
        if n:
            lines.append(f"{path} {n}")
    with open(os.path.join(root, BASE_NAME), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def main(argv):
    root = ROOT
    if "--root" in argv:
        root = os.path.abspath(argv[argv.index("--root") + 1])
    found, base = scan(root), read_base(root)
    if "--write" in argv:
        write_base(root, base, found)
        base = read_base(root)
    bad = []
    for path, hits in sorted(found.items()):
        allowed = base.get(path, 0)
        if len(hits) > allowed:
            for line, box in hits:
                bad.append(f"{path}:{line}: {box} with no mark: wrap it in fieldmark.nolinks, url, field or shown")
            if allowed:
                bad.append(f"{path}: {len(hits)} unmarked, the baseline allows {allowed}")
    for path, allowed in sorted(base.items()):
        now = len(found.get(path, ()))
        if now < allowed:
            bad.append(f"{path}: {now} unmarked, the baseline says {allowed}: lower it with --write")
    for path, line in free_outside(root):
        bad.append(f"{path}:{line}: fieldmark.free is only for the player's own private text, in {sorted(FREE_FILES)}")
    for line in bad:
        print(line)
    total = sum(len(h) for h in found.values())
    if bad:
        print(f"check_inputs: FAIL, {len(bad)} problems")
        return 1
    print(f"check_inputs: ok, {total} boxes left in the baseline")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
