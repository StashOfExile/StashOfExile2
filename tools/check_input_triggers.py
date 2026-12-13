"""GGG macro rule, Nov 2026 wording: input to the game is only ever started by the player's own key press. A timer,
a line in Client.txt or a file change may never start it.

The check builds a call graph of soe2/ and stashofexile2.py by function name and walks it from every start that
is not a key press:
  - timers: the function given to .after, .after_idle or threading.Timer
  - Client.txt handlers: any function that reads the game's log through a LogReader's poll or gamelog's parse
  - file watchers: any function that looks at a file's change time, or a watchdog handler
If one of them can reach a function that sends input to the game, the check fails and prints the path.

  py tools/check_input_triggers.py        exit 1 if any

A name stands for every function of that name, so a path can only be wider than the real one, never narrower.
An event put on ui_q as a tuple starting with its name runs as ev_<name> on the window thread; the check follows
that too."""
import ast
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Functions that send keys or other input to the game. Any function that calls one of the Windows input calls
# below is added to this list when the check runs.
SINKS = {"_send_keys", "_send_keys_linux", "send_copy", "release_alt", "type_chat", "paste_text"}
RAW_INPUT = {"SendInput", "keybd_event", "mouse_event", "SetCursorPos"}

TIMER_CALLS = {"after": 1, "after_idle": 0, "Timer": 1}     # call name: index of the callback argument
LOG_READS = {"poll"}                                         # a LogReader's poll on an attribute named *reader*
LOG_PARSE = {"parse", "LogReader"}                           # gamelog.parse, or parse imported from gamelog
FILE_TIMES = {"getmtime", "st_mtime"}
WATCHDOG = {"on_modified", "on_created", "on_moved", "dispatch"}


def files(root):
    out = sorted(glob.glob(os.path.join(root, "soe2", "**", "*.py"), recursive=True))
    main = os.path.join(root, "stashofexile2.py")
    return out + ([main] if os.path.isfile(main) else [])


def _name(node):
    """A call's or reference's function name: foo, self.foo, mod.foo -> foo."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _owner(node):
    """The name the attribute hangs from: self.tk_reader.poll -> tk_reader, gamelog.parse -> gamelog."""
    if isinstance(node, ast.Attribute):
        v = node.value
        if isinstance(v, ast.Attribute):
            return v.attr
        if isinstance(v, ast.Name):
            return v.id
    return ""


class Graph:
    """name -> set of names it calls or hands on, plus the start points found while reading."""

    def __init__(self):
        self.edges = {}
        self.where = {}
        self.sinks = set(SINKS)
        self.starts = {}
        self.from_log = set()

    def _start(self, name, why):
        self.starts.setdefault(name, []).append(why)

    def add_tree(self, path, tree):
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
        self.from_log = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                         and (n.module or "").split(".")[-1] == "gamelog" for a in n.names}
        self._walk_defs(rel, tree, "")
        self._read_starts(rel, tree)

    def _walk_defs(self, rel, node, outer):
        """Each def once. A def inside another def is keyed outer.inner: only its own outer function reaches it."""
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                key = f"{outer}.{child.name}" if outer else child.name
                self._read_function(rel, child, key)
                self._walk_defs(rel, child, key)
            else:
                self._walk_defs(rel, child, outer)

    def _read_function(self, rel, fn, key):
        out = self.edges.setdefault(key, set())
        self.where.setdefault(key, f"{rel}:{fn.lineno}")
        inner = {c.name for c in ast.walk(fn) if c is not fn and isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef))}

        def ref(node):
            """A plain name of a def inside this one means that def; anything else means every def of the name."""
            n = _name(node)
            if n and isinstance(node, ast.Name) and n in inner:
                return f"{key}.{n}"
            return n
        for node in self._own_nodes(fn):
            if isinstance(node, ast.Call):
                n = _name(node.func)
                if n:
                    out.add(ref(node.func))
                    if n in RAW_INPUT:
                        self.sinks.add(key)
                    if n in LOG_READS and "reader" in _owner(node.func).lower():
                        self._start(key, f"Client.txt handler at {rel}:{fn.lineno}")
                    if n in LOG_PARSE and ("log" in _owner(node.func).lower() or
                                           isinstance(node.func, ast.Name) and n in self.from_log):
                        self._start(key, f"Client.txt handler at {rel}:{fn.lineno}")
                    if n in FILE_TIMES:
                        self._start(key, f"file watcher at {rel}:{fn.lineno}")
                    if n in TIMER_CALLS:
                        for name in self._callback_names(self._callback(node), ref):
                            self._start(name, f"timer at {rel}:{node.lineno}")
                if n == "put" and _owner(node.func) == "ui_q" and node.args and isinstance(node.args[0], ast.Tuple) \
                        and node.args[0].elts and isinstance(node.args[0].elts[0], ast.Constant):
                    out.add("ev_" + str(node.args[0].elts[0].value))   # app.py runs ui_q events as self.ev_<name>
                for a in list(node.args) + [k.value for k in node.keywords]:
                    r = ref(a)
                    if r:
                        out.add(r)
            elif isinstance(node, ast.Attribute) and node.attr in FILE_TIMES:
                self._start(key, f"file watcher at {rel}:{fn.lineno}")

    @staticmethod
    def _own_nodes(fn):
        """The nodes of fn, without the bodies of defs inside it: those are read as their own functions."""
        todo = list(ast.iter_child_nodes(fn))
        while todo:
            n = todo.pop()
            yield n
            if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                todo.extend(ast.iter_child_nodes(n))

    def _read_starts(self, rel, tree):
        """Watchdog handlers, and timers set in code outside any def."""
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name in WATCHDOG and \
                            any(_name(b) == "FileSystemEventHandler" for b in node.bases):
                        self._start(item.name, f"file watcher at {rel}:{item.lineno}")
        for node in self._own_nodes(tree):
            if isinstance(node, ast.Call) and _name(node.func) in TIMER_CALLS:
                for name in self._callback_names(self._callback(node), _name):
                    self._start(name, f"timer at {rel}:{node.lineno}")

    @staticmethod
    def _callback(node):
        i = TIMER_CALLS[_name(node.func)]
        if len(node.args) > i:
            return node.args[i]
        return next((k.value for k in node.keywords if k.arg in ("function", "func", "callback")), None)

    @staticmethod
    def _callback_names(cb, ref):
        if cb is None:
            return []
        if isinstance(cb, ast.Lambda):
            names = []
            for sub in ast.walk(cb.body):
                if isinstance(sub, ast.Call):
                    names += [r for r in [ref(sub.func)] + [ref(a) for a in sub.args] if r]
            return names
        n = ref(cb)
        return [n] if n else []


_BASE = {}


def _copy(g):
    c = Graph()
    c.edges = {k: set(v) for k, v in g.edges.items()}
    c.where = dict(g.where)
    c.sinks = set(g.sinks)
    c.starts = {k: list(v) for k, v in g.starts.items()}
    return c


def build(root=ROOT, extra=None):
    """-> Graph of the repo, plus any {path: source} in extra, as tests plant. The repo's own graph is read once
    per change of its files."""
    stamp = tuple((p, os.path.getmtime(p)) for p in files(root))
    if stamp not in _BASE:
        g = Graph()
        for p in files(root):
            with open(p, encoding="utf-8") as f:
                g.add_tree(p, ast.parse(f.read(), p))
        _BASE.clear()
        _BASE[stamp] = g
    g = _copy(_BASE[stamp])
    for p, src in (extra or {}).items():
        g.add_tree(os.path.join(root, p), ast.parse(src, p))
    return g


def paths(g):
    """-> [start description, [names from the start to a sink]] for every start that reaches a sink."""
    back = {}
    for name, outs in g.edges.items():
        for o in outs:
            back.setdefault(o, set()).add(name)
    reach = set(g.sinks)
    todo = list(g.sinks)
    while todo:
        cur = todo.pop()
        for prev in back.get(cur, ()):
            if prev not in reach:
                reach.add(prev)
                todo.append(prev)
    found = []
    for start, whys in sorted(g.starts.items()):
        if start in reach:
            found.append((whys[0], _chain(g, start)))
    return found


def _chain(g, start):
    """The shortest path of names from start to an input function."""
    prev = {start: None}
    todo = [start]
    while todo:
        cur = todo.pop(0)
        if cur in g.sinks:
            out = []
            while cur is not None:
                out.append(cur)
                cur = prev[cur]
            return out[::-1]
        for nxt in sorted(g.edges.get(cur, ())):
            if nxt not in prev:
                prev[nxt] = cur
                todo.append(nxt)
    return [start]


def main():
    g = build()
    bad = paths(g)
    for why, chain in bad:
        print(f"Input to the game reachable from a {why}: " + " -> ".join(chain))
    if bad:
        print("GGG macro rule: input to the game starts only from the player's own key press.")
        return 1
    kinds = {}
    for whys in g.starts.values():
        for k in {w.split(" at ")[0] for w in whys}:
            kinds[k] = kinds.get(k, 0) + 1
    print(f"check_input_triggers: OK, {len(g.sinks)} input functions, " +
          ", ".join(f"{v} {k}s" for k, v in sorted(kinds.items())) + " checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
