"""3.3.0 owner: Craft Cost Tracker (BETA, under Craft Helper) - log a craft step by step and see what it cost.

craftcost.json: {"v": 2, "crafts": [{"id", "ts", "base", "ilvl", "base_cost", "steps": [{"used": [{"name", "qty"}],
"result"}], "before": {name: qty} or None, "mods": [{"text", "side"}]}], "open": id}. Costs are worked out when shown, from poe.ninja's
prices (wealth.WPRICES). r74 (Worm): each step keeps the prices of the day it was logged ("here's what it cost me
then"), so an old craft shows what it cost then. Each currency's price is one hover away."""
import time

from . import buglog
from .config import load_json, save_json

FILE = "craftcost.json"
VERSION = 2                     # 2: each craft keeps "mods", the mods its base was copied in with (r188)

# The currency a craft step usually spends - the Add step box offers these first; any other name works too.
CURRENCY = ("Orb of Transmutation", "Orb of Augmentation", "Regal Orb", "Exalted Orb", "Chaos Orb", "Orb of Annulment",
            "Divine Orb", "Orb of Alchemy", "Vaal Orb", "Fracturing Orb", "Essence", "Omen of Sinistral Exaltation",
            "Omen of Dextral Exaltation", "Omen of Greater Exaltation", "Omen of Sinistral Annulment",
            "Omen of Dextral Annulment", "Omen of Whittling", "Omen of Homogenising Exaltation",
            "Astrid's Creativity", "Serle's Triumph", "Perfect Exalted Orb", "Greater Exalted Orb",
            "Perfect Chaos Orb", "Greater Chaos Orb", "Perfect Regal Orb", "Greater Regal Orb",
            "Perfect Orb of Augmentation", "Greater Orb of Augmentation", "Perfect Orb of Transmutation",
            "Greater Orb of Transmutation", "Artificer's Orb", "Gnawed Jawbone", "Preserved Jawbone",
            "Ancient Jawbone", "Gnawed Rib", "Preserved Rib", "Ancient Rib", "Gnawed Collarbone",
            "Preserved Collarbone", "Ancient Collarbone")


def load():
    d = load_json(FILE, {})
    if not isinstance(d, dict):
        buglog.record("debug", "craftcost.json: not a craft list", type(d).__name__)
        d = {}
    migrate_item_mods(d)
    return d


def migrate_item_mods(d):
    """Migration 2, r188: every craft gets "mods" - [{"text", "side"}], the mods its base had when copied in. A
    craft saved before has none. Fails soft: a crafts dict becomes a list, an entry that isn't a craft is left out
    and logged. Safe to run again."""
    crafts = d.get("crafts")
    if isinstance(crafts, dict):
        crafts = list(crafts.values())
        buglog.record("debug", "craftcost.json: crafts was a dict", "read as a list")
    if not isinstance(crafts, list):
        if crafts is not None:
            buglog.record("debug", "craftcost.json: crafts was not a list", type(crafts).__name__)
        crafts = []
    good = [c for c in crafts if isinstance(c, dict) and "id" in c]
    if len(good) != len(crafts):
        buglog.record("debug", "craftcost.json: entries that are not crafts left out", str(len(crafts) - len(good)))
    for c in good:
        if not isinstance(c.get("mods"), list):
            c["mods"] = []
        if not isinstance(c.get("steps"), list):
            c["steps"] = []
        c.setdefault("ts", 0)
    d["crafts"] = good
    d["v"] = VERSION
    return d


def save(d):
    save_json(FILE, {"v": VERSION, "crafts": d.get("crafts", [])[-200:], "open": d.get("open")})


def fill_from_copy(craft, base, ilvl, mods, name=""):
    """A copied base -> this craft starts over from it: name, base, item level and starting mods, each the copy's
    own line with its side; no base cost yet. The caller only does this to a craft with no steps."""
    craft["name"] = name or ""
    craft["base"] = base
    craft["ilvl"] = int(ilvl) if ilvl else None
    craft["base_cost"] = None
    craft["mods"] = [{"text": m.get("copied") or m.get("text") or "", "side": m["side"]} for m in mods
                     if m.get("side") in ("Prefix", "Suffix")]
    return craft


def new_craft(d, base="", ilvl=None, base_cost=None):
    from .config import SETTINGS
    c = {"id": int(time.time() * 1000), "ts": time.time(), "base": base, "ilvl": ilvl, "base_cost": base_cost,
         "steps": [], "before": None, "league": SETTINGS.get("league") or "", "mods": []}
    d["crafts"].append(c)
    d["open"] = c["id"]
    return c


def current(d):
    return next((c for c in d["crafts"] if c["id"] == d.get("open")), None) or (d["crafts"][-1] if d["crafts"]
                                                                                else None)


def each(name, price_of=None):
    """Divines for one of this currency today, or None."""
    if price_of is None:
        from .wealth import WPRICES
        price_of = WPRICES.named
    try:
        return price_of(name)
    except Exception:
        return None


def step_cost(step, price_of=None):
    """-> (divines or None, [(name, qty, each or None)]); None when any currency has no price."""
    then = step.get("each") or {}                  # (the prices on the day it was logged)
    parts = [(u["name"], u["qty"], then[u["name"]] if then.get(u["name"]) is not None else each(u["name"], price_of))
             for u in step.get("used") or []]
    if any(p is None for _n, _q, p in parts):
        return None, parts
    return sum(q * p for _n, q, p in parts), parts


def total(craft, price_of=None):
    """-> (divines, steps with no price): the base plus every step that has a price."""
    tot, missing = float(craft.get("base_cost") or 0), 0
    for s in craft.get("steps") or []:
        c, _ = step_cost(s, price_of)
        if c is None:
            missing += 1
        else:
            tot += c
    return tot, missing


def stamp(step, price_of=None):
    """Keeps today's price of each currency in the step: what it cost on the day."""
    step["each"] = {u["name"]: each(u["name"], price_of) for u in step.get("used") or []}
    step["ts"] = time.time()
    return step


def league_total(d, league=None, price_of=None):
    """r74 (a friend's ask): every craft of this league added up -> (divines, crafts)."""
    tot, n = 0.0, 0
    for c in d.get("crafts") or []:
        if league and c.get("league") and c["league"] != league:
            continue
        t, _m = total(c, price_of)
        if c.get("steps"):
            tot += t
            n += 1
    return tot, n


def delete(d, cid):
    d["crafts"] = [c for c in d.get("crafts") or [] if c["id"] != cid]
    if d.get("open") == cid:
        d["open"] = d["crafts"][-1]["id"] if d["crafts"] else None


def used_between(before, now):
    """Stash counts before and after a craft -> [{"name", "qty"}]: what went down, largest first."""
    out = [{"name": n, "qty": int(q - (now.get(n) or 0))} for n, q in (before or {}).items()
           if q - (now.get(n) or 0) > 0]
    return sorted(out, key=lambda u: -u["qty"])
