"""The SoE2 Roadmap's Map: every page of the app and each page's features, read from the code.

Writes tools/feature_map.json, which the Roadmap artifact's Map tab and its item editor load. Run it at every deploy;
tools/check_roadmap_counts.py fails while the file is out of date or a page has no features.

Where each part comes from, all read with ast, so nothing here imports the app or tkinter:
  pages          soe2/modules/*.py: key, title, parent, hidden, beta; the group from soe2/sidebar.py GROUPS
  child pages    a module whose parent is a page is a feature of that page
  headings       the page's own view file: chrome section titles, SectionBar and PanelHead titles, and the
                 upper-case accent headings inside a panel
  Settings       soe2/settings_page.py: each section of each Settings tab
  helpers        soe2/features.py HELPER_SWITCHES: one feature of the Overlay each
  Roadmap keys   ROADMAP_KEYS below: the feature keys Roadmap items carry, each tied to its page and to a word the
                 code must hold; in_code says whether the word was found
Testing marks: --audit FILE reads a testing audit table and keeps the ids of items that passed a checklist. Marks in
the file already written are kept, so a run without --audit loses none.

Run: python tools/build_feature_map.py [--audit TESTING_AUDIT.md ...] [--check]"""
import argparse
import ast
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOE2 = os.path.join(ROOT, "soe2")
OUT = os.path.join(ROOT, "tools", "feature_map.json")

# Roadmap feature key -> page key, its name, a file under soe2/ and a word that file must hold.
# A key named as a page's self is the page itself: its items sit on the page's circle.
ROADMAP_KEYS = {
    "glance": ("dashboard", "At a Glance", "dashboard_page.py", "At a Glance"),
    "cal": ("dashboard", "Calendar", "modules/calendar.py", "Calendar"),
    "movers": ("dashboard", "Top Movers", "names.py", "Top Movers"),
    "spot": ("dashboard", "Feature Spotlight", "names.py", "Feature Spotlight"),
    "pnotes": ("dashboard", "Patch Notes", "names.py", "Patch Notes"),
    "pickup": ("dashboard", "Pick up where you left off", "dashboard_page.py", "Pick up where you left off"),
    "wnew": ("dashboard", "What's New", "whatsnew.py", "lead"),
    "newmark": ("dashboard", "New marks on unopened pages", "newchip.py", "NEW"),
    "session": ("tracker", "Session timer", "names.py", "Session timer"),
    "ovpc": ("tracker", "Price check overlay", "overlay.py", "price"),
    "read": ("tracker", "Read Key", "names.py", "Read Key"),
    "mapboss": ("tracker", "Map Boss", "features.py", "Map Boss"),
    "calc": ("tracker", "Calculator", "calc.py", "Calc"),
    "notes": ("tracker", "Notes", "modules/notes.py", "Notes"),
    "ovrates": ("tracker", "Rates on the overlay", "ovrates.py", "Rates"),
    "chat": ("tracker", "Chat commands", "settings_page.py", "Chat commands"),
    "breaks": ("tracker", "Break reminders", "features.py", "Break reminders"),
    "topup": ("tracker", "Top Up Reminders", "features.py", "Top Up Reminders"),
    "music": ("tracker", "Music Controls", "features.py", "Music Controls"),
    "camp": ("tracker", "Campaign Helper", "names.py", "Campaign Helper"),
    "alerts": ("tracker", "Alerts", "alerts_page.py", "Alert"),
    "remnant": ("tracker", "Remnant price tags", "remnant.py", "Remnant"),
    "pc": ("pricecheck", "Price Checks", "names.py", "Price Checks"),
    "fav": ("pricecheck", "Favorites", "favorites_page.py", "Favorites"),
    "whisper": ("pricecheck", "Trade Whisper Watcher", "names.py", "Trade Whisper Watcher"),
    "bulk": ("checks", "Bulk Pricing", "names.py", "Bulk Pricing"),
    "rates": ("rates", "Exchange Rates", "names.py", "Exchange Rates"),
    "insights": ("insights", "Market Insights", "names.py", "Market Insights"),
    "craft": ("crafthelper", "The Forge", "names.py", "The Forge"),
    "forge": ("crafthelper", "Make an Item", "names.py", "Make an Item"),
    "theory": ("crafthelper", "Theorycraft", "names.py", "Theorycraft"),
    "wealth": ("wealth", "Wealth", "names.py", "Wealth"),
    "play": ("stats", "Play Time", "names.py", "Play Time"),
    "regex": ("regex", "Regex", "names.py", "Regex"),
    "plan": ("plan", "League Plan", "names.py", "League Plan"),
    "mp": ("stats", "Map Profit", "names.py", "Map Profit"),
    "strats": ("money", "Farming Strategies", "names.py", "Farming Strategies"),
    "lb": ("leaderboards", "Leaderboards", "names.py", "Leaderboards"),
    "gs": ("search", "Game Search", "names.py", "Game Search"),
    "bosses": ("search", "Boss list", "bosses.py", "boss"),
    "modlab": ("ratemods", "Mod Lab", "names.py", "Mod Lab"),
    "weights": ("ratemods", "Mod weights", "makeitem.py", "weightdata"),
    "maps": ("maps", "Map Library", "names.py", "Map Library"),
    "hood": ("library", "Under the Hood", "names.py", "Under the Hood"),
    "engine": ("library", "Pricing engine", "engine.py", "def "),
    "log": ("library", "Client.txt reader", "gamelog.py", "Client.txt"),
    "trade": ("library", "Trade site", "net.py", "trade"),
    "ninja": ("library", "poe.ninja via the board", "ninja.py", "ninja"),
    "board": ("library", "Community board", "board.py", "board"),
    "gdata": ("library", "Game data from GitHub", "datasync.py", "GitHub"),
    "screen": ("library", "Your screen", "screenread.py", "screen"),
    "modbook": ("library", "Mod Book", "names.py", "Mod Book"),
    "ledger": ("bossledger", "Boss Ledger", "names.py", "Boss Ledger"),
    "stats": ("stats", "My Stats", "names.py", "My Stats"),
    "setup": ("settings", "Setup", "names.py", "Setup"),
    "sound": ("settings", "Sound by Aeske", "sound.py", "sound"),
    "labs": ("settings", "Beta features", "features.py", "BETA"),
    "about": ("settings", "About", "settings_page.py", "About"),
}
# the Roadmap key that is the page itself, where there is one
PAGE_SELF = {"pricecheck": "pc", "checks": "bulk", "rates": "rates", "insights": "insights", "crafthelper": "craft",
             "wealth": "wealth", "regex": "regex", "plan": "plan", "stats": "stats", "money": "strats",
             "leaderboards": "lb", "search": "gs", "ratemods": "modlab", "maps": "maps", "library": "hood",
             "bossledger": "ledger"}
# Other keys Roadmap items carry for a feature already on the map: each points at the map's own key. A page's module
# key, such as settings or mapprofit, points at the page without being listed here.
# Older keys for a place the code names itself point at that place: a Settings section, or a page's tab.
ALIASES = {"overlay": "tracker", "helpers": "tracker.helpers", "price_checks": "pc",
           "drawer": "settings.general.window", "look": "settings.appearance.theme",
           "theme": "settings.appearance.theme", "themes": "settings.appearance.theme",
           "hotkeys": "settings.keybinds.hotkeys", "keys": "settings.keybinds.hotkeys",
           "window": "settings.general.window", "updates": "settings.general.updates",
           "bug": "settings.advanced.problems", "strat": "money.strat-tracker",
           "mapprofit": "mp", "playtime": "play"}     # A54: their pages are Stats tabs
# Overlay parts and Roadmap keys that sit under one tab of their page: key -> the tab's feature key. Settings
# sections get their tab from the code; these are the parts the code builds inside one tab's view.
PARENTS = {
    "tracker.helpers": ["topup", "breaks", "tracker.mapprofit", "tracker.temple", "music", "tracker.sekhemas", "mapboss",
                        "read", "alerts", "remnant", "camp", "tracker.linkcatch"],
    "tracker.on-the-overlay": ["tracker.numbers", "tracker.tools", "calc", "notes", "ovrates", "chat"],
    "tracker.sessions": ["session", "tracker.session", "tracker.leaderboard", "tracker.maps-per-day-last-14-days"],
    "settings.features": ["setup", "labs"],
    "settings.price-checking": ["sound"],
}
# keys for work on the whole project, no page: tooling and compliance. Their items sit in their status branch only.
NO_PAGE = ["tests", "tos"]
# sidebar groups as the Map colors them: the sidebar's unnamed first group is Home, Settings has its own
HOME, SETTINGS_GROUP = "Home", "Settings"
HEAD_CALLS = {"section", "chrome_section", "SectionBar", "PanelHead"}


def _read(rel):
    p = os.path.join(SOE2, rel)
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


def _const(node, names=None):
    if isinstance(node, ast.Constant) and isinstance(node.value, (str, bool)) or \
            isinstance(node, ast.Constant) and node.value is None:
        return node.value
    if isinstance(node, ast.Name) and names and node.id in names:
        return names[node.id]
    return None


def modules():
    """Every page module: {key: {t, parent, hidden, beta, advanced, file, builds}}."""
    consts = {"PAGE_CHECKS": "Bulk Pricing", "PAGE_PC": "Price Checks"}
    out = {}
    folder = os.path.join(SOE2, "modules")
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".py") or f == "__init__.py":
            continue
        src = open(os.path.join(folder, f), encoding="utf-8").read()
        for cls in ast.walk(ast.parse(src)):
            if isinstance(cls, ast.ClassDef):
                out.update(_module_class(cls, consts, f, src))
    return out


def _module_class(cls, consts, f, src):
    m = {"parent": None, "hidden": False, "beta": False, "advanced": False, "file": f}
    for st in cls.body:
        if not isinstance(st, ast.Assign):
            continue
        tgt = st.targets[0]
        if isinstance(tgt, ast.Tuple) and isinstance(st.value, ast.Tuple):
            for n, v in zip(tgt.elts, st.value.elts):
                if isinstance(n, ast.Name):
                    m[n.id] = _const(v, consts)
        elif isinstance(tgt, ast.Name):
            m[tgt.id] = _const(st.value, consts)
    if not m.get("key"):
        return {}
    m["builds"] = re.findall(r"self\.app\.(\w+)\(", src)
    m["imports"] = re.findall(r"from \.\.([\w.]+) import", src)
    return {m["key"]: m}


def sidebar_groups():
    """Label and keys of each group in soe2/sidebar.py, and the label of the group that takes pages named in none."""
    tree = ast.parse(_read("sidebar.py"))
    last, groups = "Codex", []
    for st in tree.body:
        if isinstance(st, ast.Assign) and isinstance(st.targets[0], ast.Name):
            name = st.targets[0].id
            if name == "LAST":
                last = st.value.value
            elif name == "GROUPS":
                for g in st.value.elts:
                    lab = g.elts[0]
                    label = last if isinstance(lab, ast.Name) else lab.value
                    groups.append((label, [e.value for e in g.elts[1].elts]))
    return groups, last


def _def_file(method):
    """The file under soe2/ that defines the method, and its source."""
    for rel in sorted(os.listdir(SOE2)) + ["pages/" + x for x in sorted(os.listdir(os.path.join(SOE2, "pages")))]:
        if rel.endswith(".py") and re.search(rf"def {method}\(", _read(rel)):
            return rel, _read(rel)
    return None, ""


def method_reach(src, method, depth=2):
    """The source of `method` and of the self.methods it calls in the same file, `depth` calls deep: one page's
    part of a file that builds several pages."""
    defs = {n.name: n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef)}
    seen, todo, parts = set(), [(method, 0)], []
    while todo:
        name, d = todo.pop()
        if name in seen or name not in defs:
            continue
        seen.add(name)
        seg = ast.get_source_segment(src, defs[name]) or ""
        parts.append(seg)
        if d < depth:
            todo.extend((c, d + 1) for c in re.findall(r"self\.(\w+)\(", seg))
    return "\n".join(parts)


# A54: a page whose tabs are views built in other files - Stats holds Map Profit, Play Time and the Boss Ledger
VIEW_ALSO = {"stats": {"files": ["playtime_page.py"], "builds": ["build_map_profit"]}}


def view_sources(m, shared=()):
    """File and source of the page's own view code: what its module builds from. A file in `shared`, or app.py, builds
    more than one page: only the build method's reach in it counts."""
    out = []
    also = VIEW_ALSO.get(m.get("key"), {})
    for rel in also.get("files", ()):
        out.append((rel, _read(rel)))
    for imp in m["imports"]:
        rel = imp.replace(".", "/") + ".py"
        if rel not in ("config.py", "style.py") and _read(rel):
            out.append((rel, _read(rel)))
    for meth in list(m["builds"]) + list(also.get("builds", ())):
        if meth.startswith("build_") or meth.startswith("mm_build"):
            rel, src = _def_file(meth)
            if rel:
                out.append((rel, method_reach(src, meth) if rel in shared or rel == "app.py" else src))
    return out


def shared_files(mods):
    """View files that two or more pages build from."""
    seen, shared = set(), set()
    for m in mods.values():
        for meth in m["builds"]:
            rel, _src = _def_file(meth) if meth.startswith(("build_", "mm_build")) else (None, "")
            if rel in seen:
                shared.add(rel)
            if rel:
                seen.add(rel)
    return shared


def headings(src):
    """Section titles and panel headings in one view file, in file order."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return []
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
        if fn in HEAD_CALLS:
            strs = [a.value for a in node.args[:2] if isinstance(a, ast.Constant) and isinstance(a.value, str)]
            if strs:
                out.append((node.lineno, strs[-1]))
        elif fn == "Label":
            out.extend(_accent_label(node))
    return [t for _, t in sorted(out)]


def _accent_label(node):
    kw = {k.arg: k.value for k in node.keywords}
    t = kw.get("text")
    if not (isinstance(t, ast.Constant) and isinstance(t.value, str)):
        return []
    s = t.value.strip()
    fg = ast.unparse(kw["fg"]) if "fg" in kw else ""
    if len(s) > 3 and s.upper() == s and re.search(r"[A-Z]", s) and "accent" in fg:
        return [(node.lineno, s)]
    return []


def nice(t):
    """An upper-case heading as a name: BOSS INFO -> Boss info."""
    t = re.sub(r"\s+", " ", t).strip(" :·")
    if not t:
        return ""
    return t[0] + t[1:].lower() if t.upper() == t else t


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:40]


def sub_views(src):
    """Module and name of each view under soe2/pages/ that a page's view file builds on, named by the start of its
    docstring: "Map Library's side panel, approved mockup ..." -> Map Library's side panel."""
    out = []
    for mod in re.findall(r"from \.{1,2}pages\.(\w+) import", src):
        doc = ast.get_docstring(ast.parse(_read(f"pages/{mod}.py"))) or ""
        head = re.split(r"[,:(.]", doc.split("\n")[0].split("›")[-1])[0].strip()
        if head and (mod, head) not in out:
            out.append((mod, head))
    return out


def _str_of(node, src):
    """A string constant, or a module constant named as ALIAS.NAME where `from . import mod as ALIAS`."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        m = re.search(rf"from \.{{1,2}} import (\w+) as {node.value.id}\b", src)
        if m:
            got = re.search(rf"^{node.attr} = \"([^\"]+)\"", _read(m.group(1) + ".py"), re.M)
            return got.group(1) if got else None
    return None


def _names_tuple(name, src):
    """The strings of the tuple assigned to NAME anywhere in src."""
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets) \
                and isinstance(node.value, (ast.Tuple, ast.List)):
            return [x for x in (_str_of(e, src) for e in node.value.elts) if x]
    return []


def page_tabs(key, part, whole):
    """The page's tabs, read where it hands its tab bar to the sidebar with shell.register_tabs, where the bar
    is a SegBar made from a list of titles or from a tuple constant."""
    m = re.search(rf"register_tabs\(\"{key}\", (?:self\.)?(\w+)", part) or \
        re.search(rf"register_tabs\(\"{key}\", (?:self\.)?(\w+)", whole)
    if not m:
        return []
    bar = m.group(1)
    for node in ast.walk(ast.parse(whole)):
        if not (isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)):
            continue
        tgt = node.targets[0]
        if (getattr(tgt, "attr", None) or getattr(tgt, "id", None)) != bar or len(node.value.args) < 2:
            continue
        arg = node.value.args[1]
        if isinstance(arg, ast.List):
            return [x for x in (_str_of(e, whole) for e in arg.elts) if x]
        if isinstance(arg, ast.Call) and arg.args:
            inner = arg.args[0]
            name = getattr(inner, "attr", None) or getattr(inner, "id", None)
            return _names_tuple(name, whole) if name else []
    return []


def settings_tabs():
    """Settings' tabs in order: the tuple of names in soe2/settings_page.py that holds General and Advanced."""
    for node in ast.walk(ast.parse(_read("settings_page.py"))):
        if isinstance(node, ast.Tuple):
            vals = [e.value for e in node.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            if "General" in vals and "Advanced" in vals:
                return vals
    return []


def settings_sections():
    """Tab and title of each section of each Settings tab, from soe2/settings_page.py."""
    tree = ast.parse(_read("settings_page.py"))
    tabs = set(settings_tabs())
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "section" and len(node.args) >= 2:
            a, b = node.args[0], node.args[1]
            if all(isinstance(x, ast.Constant) and isinstance(x.value, str) for x in (a, b)) and a.value in tabs:
                out.append((node.lineno, a.value, b.value))
    return [(tab, t) for _, tab, t in sorted(out)]


def helper_switches():
    """Key and name of each helper in soe2/features.py HELPER_SWITCHES."""
    for st in ast.parse(_read("features.py")).body:
        if isinstance(st, ast.Assign) and getattr(st.targets[0], "id", "") == "HELPER_SWITCHES":
            return [(k.value, v.elts[2].value) for k, v in zip(st.value.keys, st.value.values)]
    return []


def read_audit(paths):
    """Ids of items marked passed in testing audit tables: rows `id | item | passed ... | status`."""
    ids = set()
    for p in paths:
        for line in open(p, encoding="utf-8"):
            cells = [c.strip() for c in line.split("|")]
            if len(cells) >= 4 and re.fullmatch(r"[a-z0-9]+", cells[0]) and cells[2].startswith("passed"):
                ids.add(cells[0])
    return ids


def _feature(key, t, src, in_code=True):
    return {"key": key, "t": t, "src": src, "in_code": bool(in_code)}


def _add(page, f):
    """Add a feature unless the page already has one of that name; a Roadmap key takes over a found one."""
    for i, have in enumerate(page["features"]):
        if have["t"].lower() == f["t"].lower():
            if f["src"] == "roadmap" and have["src"] != "roadmap":
                page["features"][i] = dict(f, src="roadmap+" + have["src"])
            elif have["src"].startswith("roadmap") and f["src"] not in have["src"]:
                have["src"] += "+" + f["src"]
                have["in_code"] = True
            return
    page["features"].append(f)


def _set_parents(pages):
    """Mark each part listed in PARENTS with its tab, when both sit on the same page."""
    for p in pages.values():
        have = {f["key"] for f in p["features"]}
        for tab, keys in PARENTS.items():
            if tab not in have:
                continue
            for f in p["features"]:
                if f["key"] in keys:
                    f["parent"] = tab


def build(audit=()):
    """The whole map as one dict, in the sidebar's order."""
    mods = modules()
    groups, last = sidebar_groups()
    named = [k for _, keys in groups for k in keys]
    order = named + sorted(k for k, m in mods.items() if k not in named and not m["parent"] and not m["hidden"])
    group = {k: (label or HOME) for label, keys in groups for k in keys}
    pages = {}
    for k in order:
        m = mods.get(k)
        if not m or m["parent"] or m["hidden"]:
            continue
        g = SETTINGS_GROUP if k == "settings" else group.get(k, last)
        pages[k] = {"key": k, "t": m["title"], "g": g, "beta": bool(m.get("beta")), "self": PAGE_SELF.get(k, k),
                    "features": []}
    for k, (pk, t, rel, word) in ROADMAP_KEYS.items():
        if pk in pages and PAGE_SELF.get(pk) != k:
            _add(pages[pk], _feature(k, t, "roadmap", word in _read(rel)))
    for k, m in mods.items():
        top = m["parent"] if m["parent"] in pages else ("tracker" if m["hidden"] and k == "notes" else None)
        if top:
            _add(pages[top], _feature(f"{top}.{k}", m["title"], "child page"))
    for hk, name in helper_switches():
        _add(pages["tracker"], _feature(f"tracker.{hk}", name, "helper"))
    for tab in settings_tabs():
        _add(pages["settings"], _feature(f"settings.{slug(tab)}", tab, "settings tab"))
    for tab, t in settings_sections():
        _add(pages["settings"], dict(_feature(f"settings.{slug(tab)}.{slug(t)}", f"{tab} › {t}", "settings"),
                                     parent=f"settings.{slug(tab)}"))
    shared = shared_files(mods)
    for k, p in pages.items():
        if k == "settings":
            continue
        for rel, src in view_sources(mods[k], shared):
            for t in page_tabs(k, src, _read(rel)):
                if t.lower() != p["t"].lower():
                    _add(p, _feature(f"{k}.{slug(t)}", t, "tab"))
            for sub, t in sub_views(src):
                _add(p, _feature(f"{k}.{sub}", t, "sub view"))
            for h in headings(src):
                t = nice(h)
                if t and t.lower() != p["t"].lower() and not t.startswith("No "):
                    _add(p, _feature(f"{k}.{slug(t)}", t, "heading"))
    _set_parents(pages)
    old = {}
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT, encoding="utf-8"))
        except ValueError as e:
            print(f"build_feature_map: {OUT} unreadable, {type(e).__name__}; marks start empty")
    tested = sorted(set(old.get("tested", [])) | set(audit))
    aliases = {k: p["self"] for k, p in pages.items() if p["self"] != k}
    aliases.update(ALIASES)
    return {"about": "Made by tools/build_feature_map.py from the app's code. Don't edit by hand.",
            "pages": list(pages.values()), "aliases": dict(sorted(aliases.items())), "no_page": NO_PAGE,
            "tested": tested}


def dump(m):
    return json.dumps(m, indent=1, ensure_ascii=False) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit", nargs="*", default=[], help="testing audit files with passed rows")
    ap.add_argument("--check", action="store_true", help="exit 1 if the written file is out of date")
    a = ap.parse_args(argv)
    m = build(read_audit(a.audit))
    text = dump(m)
    have = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
    if a.check:
        if have != text:
            print("tools/feature_map.json is out of date: run python tools/build_feature_map.py")
            return 1
        return 0
    if have != text:
        with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    n = sum(len(p["features"]) for p in m["pages"])
    print(f"feature_map.json: {len(m['pages'])} pages, {n} features, {len(m['tested'])} tested marks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
