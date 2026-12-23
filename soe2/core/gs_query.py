"""What the Game Search box understands, r225 and r227. No tkinter; soe2/gamesearch.py runs it on its rows.

    fire cold                    every word must match
    -cold                        leaves out what has the word; any filter or group below can be left out the same way
    "cast speed"                 a phrase; "or" in quotes is the word
    fire OR cold                 either one; or in any case, or |
    fire OR cold kind:notable    OR joins only the parts beside it, as on Google: fire or cold, and a notable
    (fire cold) OR lightning     brackets group
    fire*                        * stands for any letters inside one word
    kind:keystone                the kind tag; kind:"small passive" in quotes; kind: keystone reads the same
    tag:atlas                    the row's tags
    name:fire                    the name only
    mod:fire                     the stat and mod lines only
    level>=60                    a number the row lists: level, limit, tier and the like; >= <= > < =
    level:60..70                 a number from 60 to 70
    level>60=unique              a broken compare keeps its good part, level>60, and the rest is a word

    q = parse(text) -> Query: .words the words to light up, .neg the left-out terms, .any()
    q.match(facts) -> True when the row matches
facts: an object with hay() the lower-case text, name() and mods() lower-case text, kinds() and tags() lists of
lower-case words, number(name) a float or None."""
import re

FIELDS = ("kind", "tag", "name", "mod")
OPS = {">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, "<": lambda a, b: a < b,
       "=": lambda a, b: a == b}
_TOKEN = re.compile(r'(-?)\(|\)|(-?)(\w+):"([^"]*)"|(-?)"([^"]+)"|(-?)([^\s()"]+)')
_NUM = re.compile(r"([a-z][a-z ]*?)(>=|<=|>|<|=)(\d+(?:\.\d+)?)(.*)$")
_RANGE = re.compile(r"([a-z][a-z ]*?):(\d+(?:\.\d+)?)\.\.(\d+(?:\.\d+)?)$")
OR = ("or", "|")
# A134 owner: "kind: notable", a space after the colon or round a compare, reads the same as without it
_LOOSE_NUM = re.compile(r"([A-Za-z]\w*)\s*(>=|<=|>|<|=)\s*(\d)")
_LOOSE_RANGE = re.compile(r"([A-Za-z]\w*):\s*(\d+(?:\.\d+)?)\s*\.\.\s*(\d)")


def _tight(text):
    """The text with the spaces inside level >= 60 and level: 60 .. 70 taken out; what is in quotes stays."""
    parts = (text or "").split('"')
    for i in range(0, len(parts), 2):
        parts[i] = _LOOSE_RANGE.sub(r"\1:\2..\3", _LOOSE_NUM.sub(r"\1\2\3", parts[i]))
    return '"'.join(parts)


def _finder(value):
    """-> a test of a text for value; * in it stands for any letters inside one word."""
    if "*" not in value:
        return lambda text: value in text
    rx = re.compile(r"\S*".join(re.escape(p) for p in value.split("*")))
    return lambda text: rx.search(text) is not None


class Term:
    __slots__ = ("kind", "name", "value", "op", "find")

    def __init__(self, kind, value, name="", op=""):
        self.kind, self.value, self.name, self.op = kind, value, name, op
        self.find = _finder(value) if kind != "num" else None

    @property
    def shown(self):
        """The word to light up in results: the longest part between stars."""
        return max(self.value.split("*"), key=len)

    def match(self, facts):
        if self.kind == "word":
            return self.find(facts.hay())
        if self.kind == "field":
            if self.name == "name":
                return self.find(facts.name())
            if self.name == "mod":
                return self.find(facts.mods())
            words = facts.kinds() if self.name == "kind" else facts.tags()
            return any(self.find(w) for w in words)
        n = facts.number(self.name)
        if n is None:
            return False
        if self.op == "..":
            lo, hi = self.value
            return lo <= n <= hi
        return OPS[self.op](n, float(self.value))


def _terms(word, field="", quoted=False):
    """One typed word -> its terms; a broken compare gives two."""
    if field:
        return [Term("field", word.lower(), field.lower())]
    w = word.lower()
    if quoted:
        return [Term("word", w)]
    name, colon, rest = w.partition(":")
    if colon and name in FIELDS and rest:
        return [Term("field", rest, name)]
    m = _RANGE.match(w)
    if m:
        lo, hi = sorted((float(m.group(2)), float(m.group(3))))
        return [Term("num", (lo, hi), m.group(1).replace(" ", ""), "..")]
    m = _NUM.match(w)
    if m:
        tail = m.group(4).lstrip("=<>")
        return [Term("num", m.group(3), m.group(1).replace(" ", ""), m.group(2))] + \
            ([Term("word", tail)] if tail else [])
    return [Term("word", w)]


class Node:
    """All of its items, or any of them; neg leaves it out."""
    __slots__ = ("op", "items", "neg")

    def __init__(self, op, items=None, neg=False):
        self.op, self.items, self.neg = op, items or [], neg

    def match(self, facts):
        hit = (all if self.op == "and" else any)(x.match(facts) for x in self.items)
        return not hit if self.neg else hit


class Not:
    __slots__ = ("term",)

    def __init__(self, term):
        self.term = term

    def match(self, facts):
        return not self.term.match(facts)


def _tokens(text):
    held = None                                              # (field, left out) of a "kind:" waiting for its word
    for m in _TOKEN.finditer(_tight(text)):
        plain = m.group(8)
        if held and (m.group(6) is not None or (plain and plain.lower() not in OR)):
            field, neg = held
            held = None
            value = m.group(6) if m.group(6) is not None else plain
            yield ("t", neg, _terms(value, field=field))
            continue
        held = None
        if m.group(1) is not None:                       # ( or -(
            yield ("open", m.group(1) == "-")
        elif m.group(0) == ")":
            yield ("close", False)
        elif m.group(3) is not None:                     # kind:"small passive"
            f = m.group(3)
            terms = _terms(m.group(4), field=f) if f.lower() in FIELDS else _terms(f"{f}:{m.group(4)}", quoted=True)
            yield ("t", m.group(2) == "-", terms)
        elif m.group(6) is not None:                     # "a phrase"
            yield ("t", m.group(5) == "-", _terms(m.group(6), quoted=True))
        elif m.group(7) == "" and plain.lower() in OR:
            yield ("or", False)
        elif plain[-1] == ":" and plain[:-1].lower() in FIELDS:    # "kind: notable": the next word is its value
            held = (plain[:-1], m.group(7) == "-")
        else:
            yield ("t", m.group(7) == "-", _terms(plain))


class Query:
    def __init__(self, root, words, neg):
        self.root, self.words, self.neg = root, words, neg

    def any(self):
        return bool(self.root.items)

    def match(self, facts):
        return not self.root.items or self.root.match(facts)


def _part(terms, neg, out_neg, words, negs):
    """One typed word -> what it asks for, or None when it is empty. A broken compare is two terms, both needed."""
    items = []
    for term in terms:
        if not term.value or term.value == "-":
            continue
        items.append(Not(term) if neg else term)
        if neg or out_neg:
            negs.append(term)
        elif term.kind == "word" or term.name in ("name", "mod"):
            words.append(term.shown)
    return items[0] if len(items) == 1 else Node("and", items) if items else None


def _parse(toks, i, words, negs, inner, out_neg=False):
    """-> (all-of node, next index), up to a ) or the end. Worm, 22 Dec 2026, "like Google": OR joins the part before
    it and the part after it, no more. An OR with nothing on one side is skipped. An unclosed ( closes at the end; a
    stray ) at the top is skipped."""
    parts, join = [], False                                  # parts: any-of nodes, all needed
    while i < len(toks):
        t = toks[i]
        i += 1
        if t[0] == "close":
            if inner:
                break
            continue
        if t[0] == "or":
            join = bool(parts)
            continue
        if t[0] == "open":
            got, i = _parse(toks, i, words, negs, True, out_neg or t[1])
            got.neg = t[1]
            got = got if got.items else None
        else:
            got = _part(t[2], t[1], out_neg, words, negs)
        if got is None:
            continue
        if join:
            parts[-1].items.append(got)
        else:
            parts.append(Node("or", [got]))
        join = False
    return Node("and", parts), i


def parse(text):
    words, negs = [], []
    root, _i = _parse(list(_tokens(text)), 0, words, negs, False)
    return Query(root, [w for w in words if w], negs)
