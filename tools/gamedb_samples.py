"""The owner's real tablet and waystone copies, checked against the rows tools/build_gamedb.py builds, and the
command that refreshes them from the test build's data folder. Split out of build_gamedb.py, A125.

    load(bd)                    -> the copies in bd.samples, or tests/fixtures/gamedb_samples.txt under bd.root
    check(bd)                   every mod line on a copy matches a row and rolls inside its range; a miss is bd.bad()
    refresh_samples(folder, to) only item text, no ids, names, prices or accounts"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import mods  # noqa: E402 - after the path setup above
from gamedb_parts import line_key, rng  # noqa: E402 - after the path setup above

SAMPLES = os.path.join("tests", "fixtures", "gamedb_samples.txt")


def load(bd):
    p = bd.samples or os.path.join(bd.root, SAMPLES)
    if not os.path.isfile(p):
        bd.notes.append(f"no samples file ({p}): real-game copies not checked")
        return []
    with open(p, encoding="utf-8") as f:
        return [s.strip("\n") for s in re.split(r"\n={5,}\n", f.read()) if s.strip()]

def check(bd):
    items = load(bd)
    bd.n_samples = len(items)
    wmods = {}
    for m in bd.rx["types"]["waystone"]["mods"]:
        for i, ln in enumerate(m["lines"]):
            wmods[line_key(ln)] = (m, i)
    tipl = {t["implicit"].lower(): w for w, t in bd.tablet_types.items()}
    for n, text in enumerate(items, 1):
        lines = text.splitlines()
        cls = next((l.split(":", 1)[1].strip() for l in lines if l.startswith("Item Class:")), "")
        where = f"sample {n} ({cls})"
        tb = mods.TABLET_BASE.search(next((l for l in lines[2:6] if "Tablet" in l), ""))
        wb = re.search(r"Waystone \(Tier \d+\)", text)
        base = tb.group(1) if tb and cls.startswith("Tablet") else (wb.group(0) if wb else None)
        if base is None:
            bd.bad(f"{where}: no tablet / waystone base found")
            continue
        if base not in bd.names:
            bd.bad(f"{where}: base '{base}' is not in gamedata.json")
        rarity = next((l.split(":", 1)[1].strip() for l in lines if l.startswith("Rarity:")), "")
        if rarity == "Unique":
            nm = lines[2].strip()
            if nm not in bd.gd["uniques"]:
                bd.bad(f"{where}: unique '{nm}' is not in gamedata.json uniques")
        word = base.rsplit(" ", 1)[0] if cls.startswith("Tablet") else None
        kind = None
        for i, l in enumerate(lines):
            if l.startswith("{"):
                kind = "implicit" if "Implicit" in l else "unique" if "Unique" in l else "prefix" if "Prefix" in l \
                    else "suffix" if "Suffix" in l else "other"
                continue
            if l.startswith("--------"):
                kind = None
                continue
            if not kind or kind in ("unique", "other") or not l.strip():
                continue
            if kind == "implicit":
                if re.match(r"^\d+ uses? remaining$", l.strip()):
                    continue
                if word and tipl.get(l.strip().lower()) != word:
                    bd.bad(f"{where}: implicit '{l.strip()}' is not {word}'s implicit in the data")
                continue
            k = line_key(l)
            nums = re.findall(r"(-?\d+(?:\.\d+)?)\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)", l)
            if word:
                e = bd.tablet_pool.get(k)
                if not e:
                    bd.bad(f"{where}: mod line '{l.strip()}' matches no tablet mod row")
                    continue
                if word not in e["types"]:
                    bd.bad(f"{where}: '{l.strip()}' is on a {word} Tablet but the data says it rolls on {sorted(e['types'])}")
                if kind.capitalize() not in e["sides"]:
                    bd.bad(f"{where}: '{l.strip()}' is a {kind} on the copy but {sorted(e['sides'])} in the data")
                pr = e["pairs"].get(word) or []
                for (v, a, b), (lo, hi) in zip(nums, pr):
                    if not (lo <= float(a) and float(b) <= hi and lo <= float(v) <= hi):
                        bd.bad(f"{where}: '{l.strip()}' roll range {a}-{b} is outside the row's {rng(lo, hi)}")
            else:
                hit = wmods.get(k)
                if not hit:
                    bd.bad(f"{where}: mod line '{l.strip()}' matches no waystone mod row")
                    continue
                m, idx = hit
                if m["side"] != kind:
                    bd.bad(f"{where}: '{l.strip()}' is a {kind} on the copy but {m['side']} in the data")
                if len(m["lines"]) == 1:
                    for v, a, b in nums:
                        if not (m["min"] <= float(a) and float(b) <= m["max"]):
                            bd.bad(f"{where}: '{l.strip()}' roll range {a}-{b} is outside the row's "
                                     f"{rng(m['min'], m['max'])}")


def refresh_samples(folder, dest):
    """Only the tablet / waystone item text from session.json (records' "raw") and unpriced_items.txt."""
    texts = []
    p = os.path.join(folder, "session.json")
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            for r in json.load(f).get("records", []):
                raw = r.get("raw") or ""
                texts.append("\n".join(raw) if isinstance(raw, list) else raw)
    p = os.path.join(folder, "unpriced_items.txt")
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            for chunk in re.split(r"^===== .*$", f.read(), flags=re.M):
                texts.append(chunk)
    out, seen = [], set()
    for t in texts:
        t = t.strip("\n")
        if re.match(r"Item Class: (Tablets?|Waystones?)\b", t) and t not in seen:
            seen.add(t)
            out.append(t)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n=====\n".join(out) + "\n")
    return len(out)
