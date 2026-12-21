"""Resize rule, owner r212: "resizing window is absolutely fucked and causes massive lag/redraw flicker/overlapping".

A window resize sends a burst of <Configure> events. A handler that redraws, rewraps or rebuilds on each one makes
the app stutter, flicker and draw parts over each other. So every new <Configure> handler goes through style.fit,
which waits until the size settles and acts once, only when the size really changed; or the line says why it is
safe with a "resize-ok:" comment, such as a handler that only stores a number or sets a scroll region.

The handlers that were there before this rule are listed in tools/resize_baseline.txt. That list only shrinks:
move one to style.fit and take its line out.

Run: python tools/check_resize.py        exit 1 lists each new handler."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "tools", "resize_baseline.txt")
BIND = re.compile(r"""\.bind\(\s*["']<Configure>["']""")


def handlers():
    """[(path, code)] for every <Configure> bind under soe2/ not marked resize-ok."""
    out = []
    for dirpath, _dirs, files in os.walk(os.path.join(ROOT, "soe2")):
        for fn in sorted(files):
            if not fn.endswith(".py"):
                continue
            path = os.path.join(dirpath, fn)
            rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if BIND.search(line) and "resize-ok:" not in line:
                        out.append((rel, line.split("#", 1)[0].strip()))
    return out


def baseline():
    if not os.path.isfile(BASE):
        return set()
    with open(BASE, encoding="utf-8") as f:
        return {ln.rstrip("\n") for ln in f if ln.strip() and not ln.startswith("#")}


def main(argv):
    found = [f"{p} | {c}" for p, c in handlers()]
    if "--write-baseline" in argv:
        with open(BASE, "w", encoding="utf-8") as f:
            f.write("# <Configure> handlers from before the resize rule, r212. Only shrinks.\n")
            f.write("\n".join(sorted(set(found))) + "\n")
        print(f"wrote {len(set(found))} lines")
        return 0
    known = baseline()
    new = [x for x in found if x not in known]
    for x in new:
        print("new <Configure> handler, use style.fit or say resize-ok: why:", x)
    print(f"check_resize: {len(found)} handlers, {len(new)} new")
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
