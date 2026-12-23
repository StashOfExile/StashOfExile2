"""Helpers tools/build_gamedb.py and its parts share: reading the repo's files, ids, mod line keys and ranges, and
the one shape of a gamedb.json row. Split out of build_gamedb.py, A125, to keep each file under 600 lines."""
import ast
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import gamedata, mods  # noqa: E402 - after the path setup above
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above

def read_json(root, name):
    with open(repo_file(root, name), encoding="utf-8-sig") as f:
        return json.load(f)


def py_const(root, rel, name):
    """The literal value of NAME = ... in a module (read from the source, so nothing is imported or run)."""
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(f"{name} not found in {rel}")


def slug(text, limit=110):
    t = re.sub(r"[^a-z0-9]+", "-", str(text).lower().replace("&", " and ").replace("'", "")).strip("-")
    return t[:limit].strip("-")


def pairs(line):
    """[(min, max)] for every (a—b) range in a modlists line (reversed ranges like (30—20) become (20, 30))."""
    out = []
    for m in re.finditer(r"\((-?\d+(?:\.\d+)?)\s*[—–-]\s*(-?\d+(?:\.\d+)?)\)", line):
        a, b = float(m.group(1)), float(m.group(2))
        out.append((min(a, b), max(a, b)))
    return out


COPY_ROLL = re.compile(r"[+-]?\d+(?:\.\d+)?\(-?\d+(?:\.\d+)?-\d+(?:\.\d+)?\)")      # "17(15-19)" on a copied item


def line_key(line):
    """One key for a mod line from any source (modlists "(10—15)%", regexdata "#%", a copied item's "17(15-19)%"):
    every number or range -> #, markup and signs gone, lower case."""
    t = mods._RANGE.sub("#", COPY_ROLL.sub("#", line))
    return gamedata.norm_mod(t).replace("-#", "#")


def fmt(n):
    return str(int(n)) if float(n) == int(n) else str(n)


def rng(a, b):
    return fmt(a) if a == b else f"{fmt(a)}–{fmt(b)}"


def make_row(id_, name, group, cls, tags, parts, source, version):
    """One gamedb.json row. parts: a str is a line of game text or effect; a label and value pair is a property.
    Game Search draws the properties as a label and value list and the lines one each; "text" is all of it as one
    string, for search."""
    props = [list(p) for p in parts if isinstance(p, tuple) and p[1]]
    lines = [p for p in parts if isinstance(p, str) and p]
    text = " | ".join(p if isinstance(p, str) else f"{p[0]}: {p[1]}" for p in parts if p and (isinstance(p, str) or p[1]))
    return {"id": id_, "name": name, "group": group, "class": cls, "tags": tags, "text": text,
            "props": props, "lines": lines, "source": source, "version": version}
