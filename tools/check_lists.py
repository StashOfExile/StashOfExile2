"""Every table sorts and every dropdown is the one dropdown (sorting plan step 5; owner, 6 Dec 2026).

Two counts per file under soe2/, each held to tools/lists_baseline.txt, which only shrinks:
  * tables: a ttk.Treeview with headings in a file that neither calls sortable( nor gives a heading a command=
  * dropdowns: ttk.Combobox( made outside soe2/ui/dropdown.py
A file over its baseline fails. A file under it fails too, until its line is lowered: the list only shrinks.
Run: python tools/check_lists.py [--write]   (--write records today's counts; use it only to lower lines)."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "tools", "lists_baseline.txt")
SKIP = {os.path.join("soe2", "ui", "dropdown.py"), os.path.join("soe2", "ui", "sortable.py")}
TREE = re.compile(r"ttk\.Treeview\(")
COMBO = re.compile(r"ttk\.Combobox\(")
SORTED = re.compile(r"\bsortable\(|\.heading\([^)]*command\s*=")


def code_of(text):
    """The text without comments, so a comment naming a widget isn't counted."""
    return "\n".join(line.split("#", 1)[0] for line in text.splitlines())


def counts(root=ROOT):
    out = {}
    for d, _dirs, files in os.walk(os.path.join(root, "soe2")):
        for fn in files:
            if not fn.endswith(".py"):
                continue
            path = os.path.join(d, fn)
            rel = os.path.relpath(path, root)
            if rel in SKIP:
                continue
            with open(path, encoding="utf-8") as f:
                code = code_of(f.read())
            tables = 0 if SORTED.search(code) else len(TREE.findall(code))
            combos = len(COMBO.findall(code))
            if tables or combos:
                out[rel.replace(os.sep, "/")] = (tables, combos)
    return out


def read_base(path=BASE):
    base = {}
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            parts = line.split()
            if len(parts) == 3 and not line.startswith("#"):
                base[parts[0]] = (int(parts[1]), int(parts[2]))
    return base


def write_base(now, path=BASE):
    with open(path, "w", encoding="utf-8") as f:
        f.write("# file  tables-without-sort  raw-dropdowns   (only shrinks: tools/check_lists.py)\n")
        for rel in sorted(now):
            f.write(f"{rel} {now[rel][0]} {now[rel][1]}\n")


def problems(now, base):
    out = []
    for rel in sorted(set(now) | set(base)):
        t, c = now.get(rel, (0, 0))
        bt, bc = base.get(rel, (0, 0))
        if t > bt:
            out.append(f"{rel}: a table with headings that don't sort - use ui/sortable.sortable(tree, kinds)")
        if c > bc:
            out.append(f"{rel}: a dropdown made by hand - use ui/dropdown.dropdown(...)")
        if t <= bt and c <= bc and (t, c) != (bt, bc):
            out.append(f"{rel}: fewer than its baseline line ({t} {c} < {bt} {bc}) - lower it: --write")
    return out


def main(argv):
    now = counts()
    if "--write" in argv:
        base = read_base()
        grow = [r for r in now if now[r][0] > base.get(r, (0, 0))[0] or now[r][1] > base.get(r, (0, 0))[1]]
        if base and grow:
            print("check_lists: --write only lowers lines; these grew:", ", ".join(grow))
            return 1
        write_base(now)
        print(f"check_lists: baseline written, {len(now)} files")
        return 0
    bad = problems(now, read_base())
    for b in bad:
        print(b)
    tables = sum(t for t, _c in now.values())
    combos = sum(c for _t, c in now.values())
    print(f"check_lists: {tables} tables without sort, {combos} hand-made dropdowns, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
