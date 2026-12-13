"""The calculator's Windows-style keys as edits of the typed sum: CE, backspace, 1/x, x², √x, +/- and the memory.

Each works on the last entry, the number or bracket group at the end of the sum, like Windows Standard's current
entry. Nothing here runs code: the sum is still worked out by calc.evaluate. No tkinter."""
import re

_NUM = re.compile(r"(\d+(?:\.\d*)?|\.\d+)\s*[kKmM%]?$")


# Calculator brackets, kept as constants: they are the sum's own syntax, not text for players.
OPEN, CLOSE = "()"


def _start(t):
    """Where the number or bracket group that t ends with starts, or None."""
    if t.endswith(CLOSE):
        depth = 0
        for i in range(len(t) - 1, -1, -1):
            depth += {CLOSE: 1, OPEN: -1}.get(t[i], 0)
            if depth == 0:
                while i > 0 and t[i - 1].isalpha():           # sqrt( and the like belong to the group
                    i -= 1
                return i
        return None
    m = _NUM.search(t)
    return m.start() if m else None


def last_entry(text):
    """(start, entry): the number or bracket group the sum ends with, with its own minus sign, a power after it
    and a 1/ before it, as this file's keys write them; (len(text), "") when it ends with neither."""
    t = (text or "").rstrip()
    start = _start(t)
    if start is None:
        return len(t), ""
    if start > 0 and t[start - 1] == "^":                 # x² and other powers: the base belongs to the entry
        base = _start(t[:start - 1])
        if base is not None:
            start = base
    if t[:start].endswith("1/") and (start == 2 or t[start - 3] in "(+-*/×÷^ "):
        start -= 2                                        # 1/x's own 1/
    if start > 0 and t[start - 1] == "-" and (start == 1 or t[start - 2] in "(+-*/×÷^ "):
        start -= 1                                        # a minus sign that belongs to the entry
    return start, t[start:]


def _group(e):
    """e itself when it's one bracket group, else e in brackets: so 1/x and x² never double the brackets."""
    if e.startswith(OPEN) and e.endswith(CLOSE):
        depth = 0
        for i, ch in enumerate(e):
            depth += {OPEN: 1, CLOSE: -1}.get(ch, 0)
            if depth == 0 and i < len(e) - 1:
                return OPEN + e + CLOSE
        return e
    return OPEN + e + CLOSE


def _wrap(text, make):
    start, entry = last_entry(text)
    if not entry:
        return text
    return text.rstrip()[:start] + make(entry)


def clear_entry(text):
    """CE: the last entry goes, the rest of the sum stays."""
    start, entry = last_entry(text)
    return text.rstrip()[:start] if entry else text


def backspace(text):
    return (text or "")[:-1]


def reciprocal(text):
    return _wrap(text, lambda e: "1/" + _group(e))


def square(text):
    return _wrap(text, lambda e: _group(e) + "^2")


def root(text):
    return _wrap(text, lambda e: "sqrt" + _group(e))


def negate(text):
    """+/-: the last entry's sign flips; flipping twice gives the same sum back."""
    return _wrap(text, lambda e: e[1:] if e.startswith("-") else "-" + e)


def memory(mem, key, value=None):
    """The memory list after a key, newest first like Windows. MS adds value as a new entry; M+ and M- change the
    newest one, or start the list; MC clears it all."""
    mem = list(mem or [])
    if key == "MC":
        return []
    if value is None:
        return mem
    if key == "MS":
        return [value] + mem
    sign = 1 if key == "M+" else -1 if key == "M-" else 0
    if not sign:
        return mem
    return [sign * value] if not mem else [mem[0] + sign * value] + mem[1:]


def recall(mem):
    """MR: the newest memory value, or None."""
    return mem[0] if mem else None
