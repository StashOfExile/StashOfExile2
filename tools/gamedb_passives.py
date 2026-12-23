"""Game Search rows for the passive tree, A125: data/passivedata.json, from tools/build_passivedata.py, into five
categories of gamedb.json. tools/build_gamedb.py calls rows().

- Small passives with the same name, stats and way in fold into one row that says how many are on the tree; so do
  an ascendancy's small passives, which repeat the same way.
- Each notable, keystone, campaign node and ascendancy start or notable is its own row, id passive/<node id>.
- A class variant is a row of its own for that class; each option of a choice node is a row under its node.
- Oracle's hidden nodes stay in their kind's category and carry Hidden: Yes and the node that reveals them.

WORDS and REACH hold every word a card shows; the owner approves them."""
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import names  # noqa: E402 - after the path setup above
from gamedb_parts import make_row, slug  # noqa: E402 - after the path setup above

GROUPS = names.PASSIVE_GROUPS
GROUP = {"passive": GROUPS[0], "notable": GROUPS[1], "keystone": GROUPS[2], "asc_start": GROUPS[3],
         "asc_notable": GROUPS[3], "asc_passive": GROUPS[3], "campaign": GROUPS[4]}
KIND = {"passive": "Passive", "notable": "Notable", "keystone": "Keystone", "campaign": "Campaign Passive",
        "asc_start": "Ascendancy Start", "asc_notable": "Ascendancy Notable", "asc_passive": "Ascendancy Passive"}
FOLD = ("passive", "asc_passive")                     # small passives of one name, stats and way are one row
RANK = {"Ascendancy Start": 0, "Ascendancy Notable": 1, "Ascendancy Passive": 2}
WORDS = {"kind": "Kind", "class": "Class", "asc": "Ascendancy", "hidden": "Hidden", "yes": "Yes",
         "reached": "Reached by", "recipe": "Anoint recipe", "count": "On the tree", "flavor": "Flavor",
         "choices": "Choices", "reveals": "Reveals", "nodes": "{n} nodes"}
REACH = {"hidden": "Allocate {node} as {asc}", "needs": "Needs one of: {nodes}", "pick": "Pick {option} at {node}",
         "campaign": "Campaign reward", "choice": "One choice of: {node}", "variant": "Replaces {name} for {who}"}


def reach(rec):
    """The ways a node is reached, in words."""
    out = []
    h = rec.get("hidden")
    if h:
        out.append(REACH["hidden"].format(node=h["node"], asc=h["asc"]))
    if rec.get("needs"):
        out.append(REACH["needs"].format(nodes=", ".join(rec["needs"])))
    if rec.get("pick"):
        out.append(REACH["pick"].format(option=rec["pick"][0], node=rec["pick"][1]))
    if rec.get("choice_of"):
        out.append(REACH["choice"].format(node=rec["choice_of"]))
    if rec["kind"] == "campaign":
        out.append(REACH["campaign"])
    return out


class Rows:
    def __init__(self, pd):
        self.pd, self.out, self.folds = pd, [], {}
        self.asc_class = {a: c for c, ascs in (pd.get("classes") or {}).items() for a in ascs}
        self.src, self.ver = pd.get("source") or "passivedata.json", pd.get("game_version") or "?"

    def who(self, rec):
        """-> class, ascendancy text, the class field."""
        h = rec.get("hidden") or {}
        cls = rec.get("class") or h.get("class") or ""
        asc = ", ".join([rec["asc"]] + list(rec.get("asc_also") or ())) if rec.get("asc") else h.get("asc", "")
        field = f"{rec['class']} | {rec['asc']}" if rec.get("asc") else KIND[rec["kind"]]
        return cls, asc, field

    def tags(self, rec, cls, asc, extra=()):
        h = rec.get("hidden") or {}
        t = ["passive", KIND[rec["kind"]].lower(), cls.lower(), asc.lower()] + [x.lower() for x in extra]
        if h:
            t += ["hidden", h["node"].lower()]
        return ", ".join(x for x in dict.fromkeys(t) if x)

    def parts(self, rec, name, stats, cls, asc, ways, count=None, own=True):
        h = rec.get("hidden")
        p = list(stats) + [(WORDS["kind"], KIND[rec["kind"]]), (WORDS["class"], cls), (WORDS["asc"], asc),
                           (WORDS["hidden"], WORDS["yes"] if h else ""), (WORDS["reached"], "; ".join(ways))]
        if own:
            p += [(WORDS["recipe"], ", ".join(rec.get("recipe") or ())),
                  (WORDS["choices"], ", ".join([o["name"] for o in rec.get("options") or ()] + list(rec.get("choices") or ()))),
                  (WORDS["reveals"], WORDS["nodes"].format(n=rec["reveals"]) if rec.get("reveals") else ""),
                  (WORDS["flavor"], rec.get("flavor") or "")]
        if count is not None:
            p.append((WORDS["count"], str(count)))
        return p

    def put(self, rec, id_, name, stats, cls, asc, field, ways, own=True, extra=()):
        """One row, or one more node on a folded small passive row."""
        if rec["kind"] in FOLD:
            key = json.dumps([rec["kind"], name, stats, cls, asc, ways], ensure_ascii=False)
            f = self.folds.get(key)
            if f is None:
                f = self.folds[key] = {"rec": rec, "name": name, "stats": stats, "cls": cls, "asc": asc,
                                       "field": field, "ways": ways, "n": 0, "extra": extra, "own": own, "ids": [],
                                       "id": f"passive/small/{slug(name, 60)}/{hashlib.md5(key.encode()).hexdigest()[:8]}"}
                self.out.append(f)
            f["n"] += 1
            f["ids"].append(rec["id"])
            return
        self.out.append(make_row(id_, name, GROUP[rec["kind"]], field, self.tags(rec, cls, asc, extra),
                                 self.parts(rec, name, stats, cls, asc, ways, own=own), self.src, self.ver))

    def node(self, rec):
        cls, asc, field = self.who(rec)
        ways = reach(rec)
        self.put(rec, f"passive/{rec['id']}", rec["name"], rec["stats"], cls, asc, field, ways)
        for who, v in sorted((rec.get("variants") or {}).items()):
            if v["name"] == rec["name"] and v["stats"] == rec["stats"]:
                continue                                    # the same node for that class: nothing to add
            vcls = self.asc_class.get(who, who)
            vasc = who if who in self.asc_class else asc
            vfield = f"{vcls} | {who}" if who in self.asc_class else (who if not rec.get("asc") else field)
            self.put(rec, f"passive/{rec['id']}/{slug(who)}", v["name"], v["stats"], vcls, vasc, vfield,
                     ways + [REACH["variant"].format(name=rec["name"], who=who)], own=False, extra=(rec["name"],))
        seen = {}
        for o in rec.get("options") or ():
            sid = slug(o["name"])
            seen[sid] = seen.get(sid, 0) + 1                # options can share a name: Goddess of Justice
            sid += f"-{seen[sid]}" if seen[sid] > 1 else ""
            self.put(rec, f"passive/{rec['id']}/{sid}", o["name"], o["stats"], cls, asc, field,
                     ways + [REACH["choice"].format(node=rec["name"])], own=False, extra=(rec["name"],))

    def finish(self):
        rows = []
        for r in self.out:
            if "rec" not in r:
                rows.append(r)
                continue
            rec = r["rec"]
            rows.append(make_row(r["id"], r["name"], GROUP[rec["kind"]], r["field"],
                                 self.tags(rec, r["cls"], r["asc"], r["extra"]),
                                 self.parts(rec, r["name"], r["stats"], r["cls"], r["asc"], r["ways"], count=r["n"],
                                            own=r["own"]), self.src, self.ver))
        main = [r for r in rows if r["group"] != GROUPS[3]]
        main.sort(key=lambda r: (GROUPS.index(r["group"]), r["name"].lower(), r["id"]))
        asc = sorted((r for r in rows if r["group"] == GROUPS[3]), key=asc_sort_key)
        return main + asc


def asc_sort_key(row):
    """Ascendancy rows: by class, then ascendancy, then the start, notables, small ones; then name."""
    cls, _s, asc = row["class"].partition(" | ")
    kind = dict(row["props"]).get(WORDS["kind"], "")
    return cls, asc, RANK.get(kind, 3), row["name"].lower(), row["id"]


def fold_ids(pd):
    """{small passive row id: [the tree node ids it folds]}, for tools/build_passhist.py."""
    b = Rows(pd)
    for rec in pd.get("nodes") or ():
        b.node(rec)
    return {r["id"]: list(r["ids"]) for r in b.out if "rec" in r}


def rows(pd):
    """passivedata.json's data -> gamedb.json rows for the five passive categories."""
    b = Rows(pd)
    for rec in pd.get("nodes") or ():
        b.node(rec)
    return b.finish()
