"""3.3.0 owner: Craft Cost Tracker (BETA, under Craft Helper) - log a craft step by step and see what it cost.

craftcost.json: {"crafts": [{"id", "ts", "base", "ilvl", "base_cost", "steps": [{"used": [{"name", "qty"}],
"result"}], "before": {name: qty} or None}], "open": id}. Costs are worked out when shown, from poe.ninja's
prices (wealth.WPRICES), so an old craft shows today's prices. Each currency's price is one hover away."""
import time

from .config import load_json, save_json

FILE = "craftcost.json"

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
    d.setdefault("crafts", [])
    return d


def save(d):
    save_json(FILE, {"crafts": d.get("crafts", [])[-200:], "open": d.get("open")})


def new_craft(d, base="", ilvl=None, base_cost=None):
    c = {"id": int(time.time() * 1000), "ts": time.time(), "base": base, "ilvl": ilvl, "base_cost": base_cost,
         "steps": [], "before": None}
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
    parts = [(u["name"], u["qty"], each(u["name"], price_of)) for u in step.get("used") or []]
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


def used_between(before, now):
    """Stash counts before and after a craft -> [{"name", "qty"}]: what went down, largest first."""
    out = [{"name": n, "qty": int(q - (now.get(n) or 0))} for n, q in (before or {}).items()
           if q - (now.get(n) or 0) > 0]
    return sorted(out, key=lambda u: -u["qty"])
