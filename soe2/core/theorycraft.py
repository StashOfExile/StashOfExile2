"""Theorycraft, Phase 1 (The Forge; owner OK 11 Dec 2026, scope in relay R-A53 section 5): a build notebook that
follows the five steps of the workflow by josiahyeet - core interaction, keywords, scaling vectors, validated,
defense - with every pick from Game Search's bundled data.

No tkinter, no network, no game files. The builds live in one file in the data folder, theorycraft.json; the page
loads and saves it through load() and save(). Nothing leaves the PC except a Markdown export you make yourself."""
import copy
import re
import time
import uuid

FILE = "theorycraft.json"
CREDIT = "Workflow idea by josiahyeet: https://www.youtube.com/@josiahyeeet"
# Game Search groups a pick can come from: skills, supports, spirit gems, uniques, keywords and mechanics
PICK_GROUPS = ("Skill Gems", "Support Gems", "Spirit Gems", "Unique Items", "Keywords & Mechanics")
# status key -> the word and mark shown; the order is the order they cycle in
STATUSES = (("idea", "○ Idea"), ("testing", "◐ Testing"), ("works", "✓ Works"), ("dropped", "✕ Doesn't work"))
STATUS_WORDS = dict(STATUSES)
# a gem's tags that say how it is used, not what it scales: never pulled in as keywords
NOT_KEYWORDS = {"support", "persistent", "meta", "grants active skill", "buff", "trigger", "strength", "dexterity",
                "intelligence", "attack", "spell", "minion", "totem", "warcry", "barrageable"}


def empty():
    return {"v": 1, "builds": []}


def clean(store):
    """A store read from disk, made safe: unknown shapes are dropped, never a crash."""
    out = empty()
    if not isinstance(store, dict):
        return out
    for b in store.get("builds") or []:
        if not isinstance(b, dict) or not b.get("id"):
            continue
        nb = {"id": str(b["id"]), "name": str(b.get("name") or "Build"), "created": float(b.get("created") or 0),
              "core": [p for p in b.get("core") or [] if isinstance(p, dict) and p.get("n")],
              "keywords": [str(k) for k in b.get("keywords") or [] if str(k).strip()],
              "vectors": [v for v in b.get("vectors") or [] if isinstance(v, dict) and v.get("n") and v.get("id")],
              "defense": str(b.get("defense") or "")}
        for v in nb["vectors"]:
            if v.get("status") not in STATUS_WORDS:
                v["status"] = "idea"
        out["builds"].append(nb)
    return out


# ---------------------------------------------------------------- the builds list
def _id():
    return uuid.uuid4().hex[:12]


def find(store, bid):
    return next((b for b in store["builds"] if b["id"] == bid), None)


def new_build(store, name, now=None):
    b = {"id": _id(), "name": unique_name(store, name or "New build"), "created": now or time.time(), "core": [],
         "keywords": [], "vectors": [], "defense": ""}
    store["builds"].insert(0, b)
    return b


def unique_name(store, name, skip=None):
    """name, or "name 2", "name 3" ... so two builds never share a name."""
    base = str(name).strip() or "New build"
    taken = {b["name"].lower() for b in store["builds"] if b is not skip}
    if base.lower() not in taken:
        return base
    stem = re.sub(r"\s+\d+$", "", base)
    n = 2
    while f"{stem} {n}".lower() in taken:
        n += 1
    return f"{stem} {n}"


def rename(store, bid, name):
    b = find(store, bid)
    if b is not None and str(name).strip():
        b["name"] = unique_name(store, name, skip=b)
    return b


def duplicate(store, bid, now=None):
    b = find(store, bid)
    if b is None:
        return None
    nb = copy.deepcopy(b)
    nb.update(id=_id(), name=unique_name(store, b["name"]), created=now or time.time())
    for v in nb["vectors"]:
        v["id"] = _id()
    store["builds"].insert(store["builds"].index(b) + 1, nb)
    return nb


def delete(store, bid):
    """-> (index, build) for Undo, or None."""
    b = find(store, bid)
    if b is None:
        return None
    i = store["builds"].index(b)
    store["builds"].pop(i)
    return i, b


def restore(store, gone):
    i, b = gone
    store["builds"].insert(min(i, len(store["builds"])), b)


def search_builds(store, text):
    t = str(text or "").strip().lower()
    return [b for b in store["builds"] if not t or t in b["name"].lower()
            or any(t in p["n"].lower() for p in b["core"]) or any(t in k.lower() for k in b["keywords"])]


def summary(b):
    """One line under a build's name: how far it got."""
    tried = sum(1 for v in b["vectors"] if v["status"] != "idea")
    return f"{len(validated(b))} validated · {tried} tried"


# ---------------------------------------------------------------- Game Search picks
def picks(rows, text, n=40):
    """Game Search rows a step can pick: skills, supports, spirit gems, uniques, keywords. rows: gamesearch.search
    results, best first."""
    out, seen = [], set()
    for r in rows:
        if r.get("g") not in PICK_GROUPS or r.get("gone") or r.get("chg"):
            continue
        key = (r["n"], r.get("c") or "")
        if key in seen:
            continue
        seen.add(key)
        out.append({"n": r["n"], "c": r.get("c") or r.get("g") or "", "k": r.get("k") or ""})
        if len(out) >= n:
            break
    return out


def pick_label(p):
    return f"{p['n']} · {p.get('c') or ''}".rstrip(" ·")


# ---------------------------------------------------------------- 1 Core interaction, 2 Keywords
def add_core(b, pick):
    if not any(p["n"] == pick["n"] for p in b["core"]):
        b["core"].append({"n": pick["n"], "c": pick.get("c", ""), "k": pick.get("k", "")})
        return True
    return False


def remove_core(b, name):
    b["core"] = [p for p in b["core"] if p["n"] != name]


def keyword_word(tag):
    return " ".join(w[:1].upper() + w[1:] for w in str(tag).strip().split())


def keywords_from_core(b):
    """The core picks' Game Search tags, as keywords, in the order they come; ones that say how a skill is used
    (support, attack, buff ...) are left out."""
    out = []
    for p in b["core"]:
        if p.get("c") == "Keyword":
            out.append(keyword_word(p["n"]))
        for t in str(p.get("k") or "").split(","):
            t = t.strip().lower()
            if t and t not in NOT_KEYWORDS:
                out.append(keyword_word(t))
    return list(dict.fromkeys(out))


def add_keywords(b, words):
    """-> how many were new."""
    have = {k.lower() for k in b["keywords"]}
    n = 0
    for w in words:
        w = keyword_word(w)
        if w and w.lower() not in have:
            b["keywords"].append(w)
            have.add(w.lower())
            n += 1
    return n


def remove_keyword(b, word):
    """The keyword goes; its scaling vectors stay, under Other, so nothing tried is lost."""
    b["keywords"] = [k for k in b["keywords"] if k.lower() != str(word).lower()]


# ---------------------------------------------------------------- 3 Scaling vectors, 4 Validated
OTHER = "Other"


def add_vector(b, keyword, pick):
    """A pick under a keyword, as an Idea. The same name twice under one keyword is one row."""
    kw = keyword_word(keyword) or OTHER
    for v in b["vectors"]:
        if v["n"] == pick["n"] and v["kw"].lower() == kw.lower():
            return None
    v = {"id": _id(), "n": pick["n"], "c": pick.get("c", ""), "kw": kw, "status": "idea", "note": "", "reason": "",
         "order": 0}
    b["vectors"].append(v)
    return v


def vector(b, vid):
    return next((v for v in b["vectors"] if v["id"] == vid), None)


def set_status(b, vid, status):
    v = vector(b, vid)
    if v is None or status not in STATUS_WORDS:
        return None
    if status == "works" and v["status"] != "works":
        v["order"] = max([x.get("order", 0) for x in b["vectors"] if x["status"] == "works"] + [0]) + 1
    v["status"] = status
    return v


def next_status(status):
    keys = [k for k, _w in STATUSES]
    return keys[(keys.index(status) + 1) % len(keys)] if status in keys else "idea"


def by_keyword(b):
    """-> [(keyword, [vectors])] in the keywords' order, then Other; tried-and-dropped ones are left out."""
    kws = list(b["keywords"])
    out = {k.lower(): (k, []) for k in kws}
    for v in b["vectors"]:
        if v["status"] == "dropped":
            continue
        k = v["kw"].lower() if v["kw"].lower() in out else OTHER.lower()
        out.setdefault(k, (OTHER, []))[1].append(v)
    return [(k, vs) for k, vs in out.values() if vs or k != OTHER]


def validated(b):
    return sorted((v for v in b["vectors"] if v["status"] == "works"), key=lambda v: (v.get("order", 0), v["n"]))


def dropped(b):
    return [v for v in b["vectors"] if v["status"] == "dropped"]


def move_validated(b, vid, delta):
    """Up (-1) or down (+1) in the Validated list. -> True when it moved."""
    vs = validated(b)
    i = next((k for k, v in enumerate(vs) if v["id"] == vid), None)
    j = None if i is None else i + delta
    if i is None or j < 0 or j >= len(vs):
        return False
    vs[i], vs[j] = vs[j], vs[i]
    for n, v in enumerate(vs, 1):
        v["order"] = n
    return True


def steps_done(b):
    """The step strip's lit steps: 1 has a core pick, 2 a keyword, 3 a vector, 4 a validated one."""
    return {1: bool(b["core"]), 2: bool(b["keywords"]), 3: bool(b["vectors"]), 4: bool(validated(b))}


# ---------------------------------------------------------------- Markdown export
def _cell(s):
    return str(s or "").replace("|", "/").replace("\n", " ").strip()


def markdown(b):
    """The build as Markdown, with the workflow's credit at the end."""
    out = [f"# {b['name']}", ""]
    out += ["## 1. Core interaction", ""] + [f"- {pick_label(p)}" for p in b["core"]] + [""]
    out += ["## 2. Keywords", "", ", ".join(b["keywords"]) or "-", ""]
    out += ["## 3. Scaling vectors", ""]
    for kw, vs in by_keyword(b):
        if not vs:
            continue
        out += [f"### {kw}", "", "| Pick | Kind | Status | Note |", "| --- | --- | --- | --- |"]
        out += [f"| {_cell(v['n'])} | {_cell(v['c'])} | {STATUS_WORDS[v['status']]} | {_cell(v['note'])} |" for v in vs]
        out.append("")
    gone = dropped(b)
    if gone:
        out += ["### Tried and dropped", "", "| Pick | Why |", "| --- | --- |"]
        out += [f"| {_cell(v['n'])} | {_cell(v['note'])} |" for v in gone] + [""]
    out += ["## 4. Validated", ""]
    out += [f"{n}. {v['n']}" + (f": {v['reason']}" if v.get("reason") else "") for n, v in enumerate(validated(b), 1)]
    out += ["", "## 5. Defense and other", "", b.get("defense") or "-", "", "---", CREDIT, ""]
    return "\n".join(out)


# ---------------------------------------------------------------- the file
def load(load_json):
    return clean(load_json(FILE, empty()))


def save(save_json, store):
    save_json(FILE, store)
