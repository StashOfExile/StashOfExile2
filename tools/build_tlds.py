"""Build soe2/core/tlds.py, the list of real top level domains Link Catcher checks a site name against.

Source: IANA's list of top level domains, https://data.iana.org/TLD/tlds-alpha-by-domain.txt
Download it, then run:

    py tools/build_tlds.py tlds-alpha-by-domain.txt

The file is one top level domain per line, upper case, with a "# Version ..." line first. The version line goes in
the module's docstring so a later rebuild shows what changed. Regenerate, never hand-edit soe2/core/tlds.py."""
import os
import sys

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "soe2", "core", "tlds.py")
WIDTH = 118


def read(path):
    """-> (the version line, the sorted lowercase top level domains)."""
    version, names = "", set()
    with open(path, encoding="utf-8") as f:
        for line in f:
            t = line.strip()
            if not t:
                continue
            if t.startswith("#"):
                version = version or t.lstrip("# ").strip()
                continue
            if not all(c.isalnum() or c == "-" for c in t) or not t.isascii():
                raise SystemExit(f"Not a top level domain line: {t!r}")
            names.add(t.lower())
    if len(names) < 1000:
        raise SystemExit(f"Only {len(names)} top level domains: is this the IANA file?")
    return version, sorted(names)


def render(version, names):
    lines = ['"""Every top level domain on IANA\'s list, lowercase, for Link Catcher in soe2/core/linkcatch.py.',
             "",
             "Source: IANA's file data.iana.org/TLD/tlds-alpha-by-domain.txt, downloaded by hand. The app never",
             "fetches it: the list ships in this module.",
             f"IANA's {version or 'version unknown'}",
             f"Count: {len(names)}",
             "Made by tools/build_tlds.py: regenerate it from a new download, never hand-edit."
             '"""', "", "TLDS = frozenset(("]
    row = "   "
    for n in names:
        part = f' "{n}",'
        if len(row) + len(part) > WIDTH:
            lines.append(row)
            row = "   "
        row += part
    if row.strip():
        lines.append(row)
    lines.append("))")
    return "\n".join(lines) + "\n"


def main(argv):
    if len(argv) != 1:
        raise SystemExit(__doc__)
    version, names = read(argv[0])
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(render(version, names))
    print(f"Wrote {len(names)} top level domains to {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
