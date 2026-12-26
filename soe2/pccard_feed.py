"""3.4.1: what the Compact price check card (pccard.CardView) shows, made from a Price Checks record.

The overlay's own data (the record, its item and the trade site's listings) in the plain dicts CardView draws.
Main stats come from the copied item text (record["raw"]): a weapon's DPS, else its first properties (Armour,
Evasion Rating, Energy Shield, a waystone's numbers). Nothing here reads the game or the network."""
import re

SEP = "--------"
SKIP = {"Quality", "Requires", "Item Level", "Sockets", "Item Class", "Rarity"}
# "41-132", and 3.4.1 (Skysliver: "Rolls only the minimum or maximum"): "1 or 99" - half the hits each, the same average
_RANGE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:-|\bor\b)\s*(\d+(?:\.\d+)?)")
ELEMENTS = ("Fire Damage", "Cold Damage", "Lightning Damage", "Elemental Damage")
KEEP_KINDS = ("implicit", "enchant", "rune", "fractured", "desecrated", "crafted")
KIND = {"Implicit": "implicit", "Enchant": "enchant", "Rune": "rune"}
SHORT = {"Evasion Rating": "Evasion", "Energy Shield": "Energy Shield", "Armour": "Armour"}


def props(raw):
    """The item's properties block (the part after the name): [(name, value)], "(augmented)" dropped."""
    parts = [p for p in str(raw or "").split(SEP)]
    if len(parts) < 2:
        return []
    out = []
    for line in parts[1].splitlines():
        line = line.strip()
        if ":" not in line:
            continue
        k, v = (x.strip() for x in line.split(":", 1))
        v = re.sub(r"\s*\((augmented|unmet)\)", "", v).strip()
        if k and v and k not in SKIP:
            out.append((k, v))
    return out


def _avg(v):
    """The average of every "a-b" in a value ("41-132, 12-20" -> both added)."""
    return sum((float(a) + float(b)) / 2 for a, b in _RANGE.findall(v))


def dps(pp):
    """(total, physical, elemental) DPS, or None when the item has no attacks per second."""
    d = dict(pp)
    try:
        aps = float(str(d.get("Attacks per Second", "")).split()[0])
    except (ValueError, IndexError):
        return None
    phys = _avg(d.get("Physical Damage", "")) * aps
    ele = sum(_avg(d.get(k, "")) for k in ELEMENTS) * aps
    return round(phys + ele), round(phys), round(ele)


def head(raw, it):
    """Up to three (value, name) boxes for the card's top line."""
    pp = props(raw)
    w = dps(pp)
    if w:
        total, phys, ele = w
        out = [(str(total), "Total DPS")]
        if phys:
            out.append((str(phys), "Physical DPS"))
        if ele:
            out.append((str(ele), "Elemental DPS"))
        return out
    out = [(v, SHORT.get(k, k)) for k, v in pp if any(ch.isdigit() for ch in v)][:3]
    if not out and it.get("ilvl"):
        out = [(str(it["ilvl"]), "Item Level")]
    return out


def top_line(it):
    bits = [f"{it.get('rarity') or ''} {it.get('class') or ''}".strip()]
    if it.get("ilvl"):
        bits.append(f"ilvl {it['ilvl']}")
    if it.get("quality"):
        bits.append(f"Quality +{it['quality']}%")
    if it.get("sockets"):
        bits.append(f"{it['sockets']} socket" + ("s" if it["sockets"] != 1 else ""))
    return " · ".join(b for b in bits if b)


def mod_kind(m):
    flags = m.get("flags") or set()
    sid = str(m.get("sid") or "")
    for k in ("fractured", "desecrated", "crafted"):
        if k in flags or sid.startswith(k + "."):
            return k
    return KIND.get(m.get("kind") or "", "explicit")


def tier(t):
    """3 -> "T3", as the card lab shows a tier."""
    return f"T{t}" if str(t or "").isdigit() else str(t or "")


def type_line(it):
    """(the base type under the name, "" when the name says it, ["Item Level: 82", "Quality: +20%"])"""
    base = it.get("base") if it.get("name") and it.get("base") and it["base"] not in it["name"] else ""
    return base, [f"{word}{it[key]}{end}" for word, key, end in
                  (("Quality: +", "quality", "%"), ("Item Level: ", "ilvl", "")) if it.get(key)]


def requires(raw):
    """"Requires: Level 75": the item's level requirement, as its copied text says it."""
    m = re.search(r"^Requires:?\s*Level:?\s*(\d+)|^Requirements:\s*\n\s*Level:\s*(\d+)", str(raw or "").replace("\r", ""), re.M)
    return f"Requires: Level {m.group(1) or m.group(2)}" if m else ""


def item(rec, mods, ticked, price, basis, flags, rarity_col=None, pic=None):
    """The card's item dict. mods: the record's mods shown (no runes); ticked: ids of the searched ones.
    rarity_col: the name's color; pic: the item's picture (a PhotoImage) for the Card layout, or None."""
    it = rec.get("item") or {}
    tl, meta = type_line(it)
    from .core.modifiable import mod_count, verdict
    meta = "\n".join(x for x in meta + [requires(rec.get("raw")), mod_count(mods)] if x)        # card C: "6 mods, 1 crafted"
    return {"modifiable": verdict(flags, it.get("gclass"), rec.get("raw")), "gclass": it.get("gclass") or "",
            "id": rec.get("id"), "top": top_line(it), "head": head(rec.get("raw"), it), "mod_count": len(mods),
            "name": it.get("name") or it.get("base") or "Item", "rarity_col": rarity_col, "pic": pic,
            "type_line": tl, "type_meta": meta,
            "mods": [{"text": m.get("shown") or m.get("text") or "", "kind": mod_kind(m), "on": id(m) in ticked,
                      "tier": tier(m.get("tier"))} for m in mods],
            "flags": tuple(sorted(flags or ())), "price": price, "basis": basis}


def listing(f, mine, n_mine, price_text, when):
    """One listing (pricecheck_page.listing_facts) as a card row. mine: your mods for youritem.mark_mods, or None."""
    from .listingcard import game_order
    rows = game_order([m for m in f.get("mods") or [] if m[2] != "rune"])     # owner, 5 Dec: prefixes, then suffixes
    if mine:
        from .youritem import mark_mods
        marked, _miss, shared = mark_mods(rows, mine)
    else:
        marked, shared = [(t, x, k) for t, x, k in rows], 0
    mods = []
    for tier_, text, kind in marked:
        hit = text.startswith("✓ ")
        # (3.4.1 owner: a fractured, desecrated or crafted mod keeps its color - "explicit" here lost it)
        from .listingcard import tier_tag
        mods.append((text[2:] if hit else text, hit, kind if kind in KEEP_KINDS else "explicit",
                     tier_tag(tier_, kind)))                          # (a crafted mod: "C", as in the app)
    stats = " · ".join(f"{n} {v}" for n, v, *_r in (f.get("parts") or []) if v)
    # r137 owner: the Card layout draws each listing as the trade site does - the item, its lines, its mods in order
    q = next((v for n, v, *_r in (f.get("parts") or []) if str(n).startswith("Quality") and v), "")
    return {"price": price_text, "when": when, "match": shared, "of": n_mine, "stats": stats, "mods": mods,
            "ilvl": f.get("ilvl") or "", "quality": q,
            "flags": tuple(f.get("flags") or ()), "name": f.get("name") or "", "base": f.get("base") or "",
            "rarity": f.get("rarity") or "", "props": list(f.get("props") or []), "req": f.get("req") or ""}
