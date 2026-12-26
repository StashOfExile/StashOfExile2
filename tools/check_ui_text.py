"""No parenthesis asides in UI text: "Search it first (Enter)" or "Your session is kept (paused)" puts a detail in
brackets. The detail goes in the tooltip, or the sentence is rewritten.

Looks at every string in soe2/ and stashofexile2.py that a person may read: not docstrings, not raw strings such
as regexes, not SQL. A credit's name or license, like "Cinzel (Natanael Gama)" or "(MIT)", and a Windows path
like "Program Files (x86)" are allowed.

Strings that were there before this check came in are listed in tools/ui_text_baseline.txt and still pass. A new
one fails. Rewrite it instead of adding it to the baseline. To shrink the baseline after a rewrite, run
    python tools/check_ui_text.py --update
which drops the lines that no longer exist and never adds new ones.

3.3.0 owner, Google developer style: no hype or filler words in UI text either - "seamless", "robust",
"powerful", "simply", "just", "easily", "really", "please note". Greetings and What's New history are left as
written; "just now" and Mod Lab's "Just rated" name a time, not filler; item names like Robust Crossbow are the game's.
3.4.1 owner: no "at once" - write "immediately", or "together" for many things in one go.
14 Dec 2026 owner: no reassurance and no lines on how setup or settings work - "change it later",
"you can always", "get started", "don't worry". Say what the thing is or does, and stop.

i0502, owner d61: built strings too. The check above reads one string token at a time, so it missed an aside put
together from parts: an f-string whose aside holds a value, a part that is only the aside, such as " (" + key + ")",
and an aside that starts with a number. built_hits() reads those. The ones already there are listed in
tools/ui_text_built_baseline.txt, which only shrinks the same way.

Run: python tools/check_ui_text.py - it exits with 1 and lists each new string."""
import ast
import io
import os
import re
import sys
import tokenize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE = os.path.join(ROOT, "tools", "ui_text_baseline.txt")
BUILT_BASELINE = os.path.join(ROOT, "tools", "ui_text_built_baseline.txt")
VALUE = "{…}"                                      # a value inside an f-string, as built_hits() writes it
BUILT_ASIDE = re.compile(r"(?:^|[A-Za-z0-9.,'’%+?!…}])\s?\(([A-Za-z0-9{][^()]{0,80})\)")
ASIDE = re.compile(r"[A-Za-z0-9.,'’%+?!]\s\(([A-Za-z][^()]{0,80})\)")
# 3.3.0 owner: a keyboard shortcut after an action, "Undo (Ctrl+Z)", is how apps write it - allowed. The trade site's own option names stay word for word: "Unique (Foil)".
# 3.4.1: Windows' own language names stay word for word too: "English (United States)".
ALLOWED = re.compile(r"^(?:x86|MIT|SIL Open Font License|CC BY[^)]*|Apache[^)]*|BSD[^)]*|optional|"
                     r"(?:Ctrl|Shift|Alt)\+[^()]{1,20}|F\d{1,2}|Del|Enter|Esc|[A-Z]|Foil|United States)$")
SQL = re.compile(r"\b(?:SELECT|INSERT|UPDATE|DELETE|CREATE TABLE|WHERE)\b")
CREDIT_FILES = ("soe2/about_page.py",)
# Strict UI copy limits (owner): no narration of how a feature works or when its data comes
FILLER = re.compile(r"\b(seamless(ly)?|robust|powerful|simply|just|easily|really|please note|it is important to note|"
                    r"will appear|appears? here|shows? (up )?here|get started|at once|"
                    r"change (?:it|them|this|these|that) later|can be changed later|you can always|don'?t worry|"
                    # owner, 25 Dec 2026, on "Sound: the app's, made by Aeske": a choice named by whose it is, with a
                    # credit in it. No word in the list caught it. A choice says what it is, "Default"; credits are in About
                    r"use the app['’]?s|made by)\b|:\s*the app['’]?s(?=['\",.]|$)",
                    re.I)
# 16 Dec 2026 owner: no vague time words, say the real time or nothing; "Click to" is filler. "as soon as" names
# the moment and "too soon" is the board's own refusal word, matched as a key. REPORT_ONLY: these print but don't fail
# until the owner's rule-check cards on the strings already there are answered; then they join FILLER.
VAGUE_TIME = re.compile(r"\bright away\b|(?<!too )(?<!as )\bsoon\b", re.I)
CLICK_TO = re.compile(r"(?<![-+])\bclick to\b", re.I)
REPORT_ONLY = (("vague time word", VAGUE_TIME), ("Click to", CLICK_TO))
FILLER_OK = re.compile(r"\bjust (now|rated)\b|Robust (Crossbow|\b)", re.I)
FILLER_SKIP = ("soe2/greetings.py", "soe2/whatsnew.py", "soe2/class_icons.py", "soe2/stashlayouts.py")       # credits put a person's or a project's name in brackets after the work


def files():
    yield os.path.join(ROOT, "stashofexile2.py")
    for dp, dn, fn in os.walk(os.path.join(ROOT, "soe2")):
        dn[:] = [d for d in dn if d != "__pycache__"]
        for f in sorted(fn):
            if f.endswith(".py"):
                yield os.path.join(dp, f)


def doc_lines(tree):
    """The first lines of docstrings and of bare string statements - text for developers, not for players."""
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
            out.add(n.lineno)
    return out


def hits():
    """Every string with an aside, as a list of relative path, line and the string as written."""
    out = []
    for p in files():
        if not os.path.exists(p):
            continue
        rel = os.path.relpath(p, ROOT).replace(os.sep, "/")
        src = open(p, encoding="utf-8").read()
        try:
            docs = doc_lines(ast.parse(src))
        except SyntaxError:
            continue
        for t in tokenize.generate_tokens(io.StringIO(src).readline):
            if tokenize.tok_name[t.type] not in ("STRING", "FSTRING_MIDDLE"):
                continue
            s = t.string
            if t.start[0] in docs or re.match(r"^[rRbB]{1,2}['\"]", s) or SQL.search(s):
                continue
            if rel not in FILLER_SKIP and FILLER.search(FILLER_OK.sub("", s)):
                out.append((rel, t.start[0], s.strip()))
                continue
            for m in ASIDE.finditer(s):
                inner = m.group(1)
                if ALLOWED.match(inner) or rel in CREDIT_FILES and m.start() < 80 and "the " not in inner:
                    continue
                out.append((rel, t.start[0], s.strip()))
                break
    return out


def _unquote(tok):
    """A string token's text without its prefix and quotes."""
    body = tok.lstrip("abfruABFRU")
    q = body[:3] if body[:3] in ('"""', "'''") else body[:1]
    return body[len(q):len(body) - len(q)]


def _values(text):
    """An f-string's text with each value, nested braces included, written as VALUE; {{ and }} stay as written."""
    out, depth, i = [], 0, 0
    while i < len(text):
        c = text[i]
        if depth == 0 and text[i:i + 2] in ("{{", "}}"):
            out.append(text[i:i + 2])
            i += 2
            continue
        if c == "{":
            if depth == 0:
                out.append(VALUE)
            depth += 1
        elif c == "}" and depth:
            depth -= 1
        elif depth == 0:
            out.append(c)
        i += 1
    return "".join(out)


def _strings(src):
    """(line, text) for each string literal; an f-string as one text with each value written as VALUE."""
    toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    i = 0
    while i < len(toks):
        t, name = toks[i], tokenize.tok_name[toks[i].type]
        if name == "FSTRING_START":
            parts, depth, j = [], 0, i + 1
            while j < len(toks):
                n, v = tokenize.tok_name[toks[j].type], toks[j].string
                if n == "FSTRING_END" and depth == 0:
                    break
                if n == "FSTRING_START":
                    depth += 1
                elif n == "FSTRING_END":
                    depth -= 1
                elif n == "OP" and v == "{":
                    if depth == 0:
                        parts.append(VALUE)
                    depth += 1
                elif n == "OP" and v == "}":
                    depth -= 1
                elif n == "FSTRING_MIDDLE" and depth == 0:
                    parts.append(v)
                j += 1
            if "r" not in t.string.lower():                    # a raw f-string is a pattern, not text
                yield t.start[0], "".join(parts)
            i = j + 1
            continue
        if name == "STRING" and not re.match(r"^[rRbB]{1,2}['\"]", t.string):
            text = _unquote(t.string)
            prefix = t.string[:len(t.string) - len(t.string.lstrip("abfruABFRU"))]
            if "f" in prefix.lower():                    # Python before 3.12 gives an f-string as one STRING token
                if "r" in prefix.lower():
                    i += 1
                    continue
                text = _values(text)
            yield t.start[0], text
        i += 1


def built_hits():
    """Asides the one-token check misses: built from parts, holding a value, or starting with a number."""
    out = []
    for p in files():
        if not os.path.exists(p):
            continue
        rel = os.path.relpath(p, ROOT).replace(os.sep, "/")
        src = open(p, encoding="utf-8").read()
        try:
            docs = doc_lines(ast.parse(src))
        except SyntaxError:
            continue
        for line, s in _strings(src):
            if line in docs or SQL.search(s):
                continue
            found = re.fullmatch(r"\s?\(", s) is not None              # " (" + key + ")"
            for m in BUILT_ASIDE.finditer(s):
                inner = m.group(1)
                if ALLOWED.match(inner) or rel in CREDIT_FILES:
                    continue
                if not ASIDE.search(s) or VALUE in inner or inner[:1].isdigit() or m.start() == 0:
                    found = True
                    break
            if found:
                out.append((rel, line, s.strip() or s))
    return out


def report_hits():
    """Strings that break a REPORT_ONLY rule, as rule, relative path, line and the string."""
    out = []
    for p in files():
        rel = os.path.relpath(p, ROOT).replace(os.sep, "/")
        if rel in FILLER_SKIP or not os.path.exists(p):
            continue
        src = open(p, encoding="utf-8").read()
        try:
            docs = doc_lines(ast.parse(src))
        except SyntaxError:
            continue
        for t in tokenize.generate_tokens(io.StringIO(src).readline):
            if tokenize.tok_name[t.type] not in ("STRING", "FSTRING_MIDDLE") or t.start[0] in docs:
                continue
            if re.match(r"^[rRbB]{1,2}['\"]", t.string) or t.string.strip("'\" ") in ("too soon",):
                continue
            for name, rx in REPORT_ONLY:
                if rx.search(t.string):
                    out.append((name, rel, t.start[0], t.string.strip()))
    return out


def key(rel, s):
    return f"{rel}\t{' '.join(s.split())}"


def load(path=BASELINE):
    try:
        return {ln.rstrip("\n") for ln in open(path, encoding="utf-8") if ln.strip() and not ln.startswith("#")}
    except OSError:
        return set()


HEADS = {BASELINE: "# Strings with a parenthesis aside from before tools/check_ui_text.py. Shrink only; never add.\n",
         BUILT_BASELINE: "# Built strings with a parenthesis aside from before check_ui_text read them, i0502. Shrink "
                         "only; never add.\n"}


def main(argv):
    found, built = hits(), built_hits()
    base, built_base = load(), load(BUILT_BASELINE)
    if "--update" in argv:
        for path, rows, have in ((BASELINE, found, base), (BUILT_BASELINE, built, built_base)):
            kept = sorted(have & {key(r, s) for r, _ln, s in rows})
            with open(path, "w", encoding="utf-8") as f:
                f.write(HEADS[path])
                f.write("\n".join(kept) + "\n")
            print(f"{os.path.basename(path)}: {len(kept)} kept, {len(have) - len(kept)} gone")
        return 0
    new = [(r, ln, s) for r, ln, s in found if key(r, s) not in base]
    new += [(r, ln, s) for r, ln, s in built if key(r, s) not in built_base and key(r, s) not in base]
    if new:
        print("UI text with a parenthesis aside or a filler word - say it plainly, detail in the tooltip:")
        for r, ln, s in new:
            print(f"  {r}:{ln}: {s[:140]}")
        return 1
    rep = report_hits()
    if rep:
        print(f"Report only, waiting on the owner's rule-check cards: {len(rep)} strings")
        for name, r, ln, s in rep:
            print(f"  {name}: {r}:{ln}: {s[:120]}")
    print(f"UI text: no new parenthesis asides ({len(base)} older ones and {len(built_base)} built ones in the "
          "baselines to rewrite)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
