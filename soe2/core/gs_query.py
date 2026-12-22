"""What the Game Search box understands, r225. No tkinter; soe2/gamesearch.py runs it on its rows.

    fire cold        every word must match
    -cold            leaves out what has the word; any filter below can be left out the same way
    "cast speed"     a phrase
    fire OR cold     either side; OR in capitals or |, so a lowercase "or" stays a word of the game's text
    kind:keystone    the kind tag; kind:"small passive" in quotes
    tag:atlas        the row's tags
    level>=60        a number the row lists: level, limit, tier and the like; >= <= > < =

    q = parse(text) -> Query: .groups [[Term]], .neg [Term], .words (for the highlight), .any()
    q.match(facts) -> True when one group's terms all match and no left-out term does
facts: an object with hay() the lower-case text, kinds() and tags() lists of lower-case words, number(name) a float
or None."""
import re

FIELDS = ("kind", "tag")
OPS = {">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, "<": lambda a, b: a < b,
       "=": lambda a, b: a == b}
_TOKEN = re.compile(r'(-?)(\w+):"([^"]*)"|(-?)"([^"]+)"|(-?)(\S+)')
_NUM = re.compile(r"([a-z][a-z ]*?)(>=|<=|>|<|=)(\d+(?:\.\d+)?)$")
OR = ("OR", "|")


class Term:
    __slots__ = ("kind", "name", "value", "op")

    def __init__(self, kind, value, name="", op=""):
        self.kind, self.value, self.name, self.op = kind, value, name, op

    def match(self, facts):
        if self.kind == "word":
            return self.value in facts.hay()
        if self.kind == "field":
            words = facts.kinds() if self.name == "kind" else facts.tags()
            return any(self.value in w for w in words)
        n = facts.number(self.name)
        return n is not None and OPS[self.op](n, float(self.value))


def _term(word, field="", quoted=False):
    if field:
        return Term("field", word.lower(), field.lower())
    w = word.lower()
    if not quoted:
        name, colon, rest = w.partition(":")
        if colon and name in FIELDS and rest:
            return Term("field", rest, name)
        m = _NUM.match(w)
        if m:
            return Term("num", m.group(3), m.group(1).replace(" ", ""), m.group(2))
    return Term("word", w)


class Query:
    def __init__(self):
        self.groups, self.neg = [[]], []

    @property
    def words(self):
        return [t.value for g in self.groups for t in g if t.kind == "word"]

    def any(self):
        return bool(self.neg or any(self.groups))

    def match(self, facts):
        if any(t.match(facts) for t in self.neg):
            return False
        return any(g and all(t.match(facts) for t in g) for g in self.groups) or not any(self.groups)


def parse(text):
    q = Query()
    for m in _TOKEN.finditer(text or ""):
        if m.group(2) is not None:                       # kind:"small passive"
            neg, term = m.group(1), _term(m.group(3), field=m.group(2)) if m.group(2).lower() in FIELDS else \
                _term(f'{m.group(2)}:{m.group(3)}', quoted=True)
        elif m.group(5) is not None:                     # "a phrase"
            neg, term = m.group(4), _term(m.group(5), quoted=True)
        else:
            raw = m.group(7)
            if m.group(6) == "" and raw in OR:
                q.groups.append([])
                continue
            neg, term = m.group(6), _term(raw)
        if not term.value or term.value == "-":
            continue
        (q.neg if neg == "-" else q.groups[-1]).append(term)
    q.groups = [g for g in q.groups if g] or [[]]
    return q
