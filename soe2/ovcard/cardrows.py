"""What card C's mod and property rows say and how they look, as plain dicts. The canvas card draws them.

Moved here from pcpop's drawing code, unchanged in what it shows: one dict per row with its tick, tier, text,
colors, range, Min and Max values and the Fractured or Desecrated only tick."""
from ..style import C, MOD_COL


def mod_rows(app, rec, mods, P):
    """[row] for MODS SEARCHED, in card C's strip order, and whether any row has Min and Max."""
    from .. import pcpop as PC
    from ..core.modifiable import value_range
    from ..mods import norm
    from ..trade import mod_impact
    ticked = {id(m) for m in app.pc_ticked(rec)}
    if not ticked:
        ticked = {id(m) for m in mods if m.get("sid") and mod_impact(rec, m) != "ignore"}
    vals = any(m.get("sid") and app._card_has_vals(rec, m) for m in mods)
    order = [m for g in range(len(PC.MOD_STRIPS)) for m in mods if PC.strip_of(m) == g]
    out = []
    for i, m in enumerate(order):
        on, can = id(m) in ticked, bool(m.get("sid"))
        col = MOD_COL.get(PC.KIND_COL.get(m.get("kind"), "explicit"), P["text"])
        flags = set(m.get("flags") or ())
        sid = str(m.get("sid") or "")
        flags |= {k for k in ("fractured", "desecrated", "crafted") if sid.startswith(k + ".")}
        if "fractured" in flags:
            col = MOD_COL["fractured"]
        elif "desecrated" in flags:
            col = MOD_COL["desecrated"]
        elif "crafted" in flags:
            col = MOD_COL["crafted"]
        if P.get("mod_ink") and not flags & {"fractured", "desecrated", "crafted"} and m.get("kind") != "Enchant":
            col = P["mod_ink"]                        # owner, 5 Dec: one mod color in the Card look
        word = "" if PC.strip_of(m) == 0 and m.get("kind") != "Rune" else PC.KIND_WORD.get(m.get("kind") or "")
        shown = m.get("shown") or m["text"]
        at = PC.affix_tier(m) if P.get("look") == "card" else ""
        tcol = MOD_COL["crafted"] if at == "C" else PC.ink(C["red"], P["bg"]) if at.startswith("P") else \
            PC.ink(C["blue"], P["bg"]) if at.startswith("S") else P.get("tier", P["head"])   # owner: P red, S blue
        src = next((x for x in ("fractured", "desecrated") if x in flags or sid.startswith(x + ".")), None)
        only = None
        if src and can:
            only = {"src": src, "on": bool((rec.get("only") or {}).get(norm(m["text"]))),
                    "col": PC.ink(MOD_COL[src], P["bg"]), "word": f"{src.capitalize()} only"}
        out.append({"key": f"m{i}", "added": bool(m.get("added")), "augment": m.get("kind") == "Rune",
                    "g": PC.strip_of(m), "mod": m, "on": on, "can": can, "tier": at,
                    "tier_col": tcol, "text": f"{word} · {shown}" if word else shown,
                    "on_fg": PC.ink(col, P["bg"]), "off_fg": P["muted"], "range": value_range(m),
                    "vals": can and app._card_has_vals(rec, m), "only": only})
    return out, vals


FLAG_NEXT = {"any": "yes", "yes": "no", "no": "any"}
FLAG_SHORT = {"cultivated": "Cultivated"}


def flag_rows(rec, it, keys):
    """The item flags inside Base, Properties, and Flags -> ([row], how many are searched). keys: app._card_misc_keys.
    A flag has three states: any, only these, none of these. The word changes with the box."""
    from ..searchopts_page import default_opts
    cur = {**default_opts(it), **(rec.get("opts") or {})}
    rows = []
    for key, label in keys:
        now = cur.get(key) if cur.get(key) in ("yes", "no") else "any"
        word = FLAG_SHORT.get(key, label)
        text = {"any": word, "yes": f"{word} only", "no": f"Not {word.lower()}"}[now]
        rows.append({"key": "f." + key, "flag": key, "on": now != "any", "state": now, "next": FLAG_NEXT[now],
                     "text": text, "vals": False})
    return rows, sum(1 for r in rows if r["on"])


def mod_box_values(m):
    """(min, max, typed) a mod's Min and Max show: what you typed, else what the search uses."""
    from ..mods import vfilter
    saved = m.pop("uval", None)
    try:
        auto = vfilter(m) or {}
    finally:
        if saved is not None:
            m["uval"] = saved
    cur = m.get("uval") if m.get("uval") is not None else auto
    return cur.get("min"), cur.get("max"), m.get("uval") is not None, auto


def prop_rows(rec, it):
    """BASE AND PROPERTIES: [row] for Base type, then Item level, Quality and Sockets with Min and Max."""
    from .. import pcpop as PC
    from ..searchopts_page import default_opts
    cur = {**default_opts(it), **(rec.get("opts") or {})}
    same = cur.get("base") == "same"
    rows = [{"key": "p.base", "on": same, "texts": (f"Base type: {it['base']}", f"Any {it.get('class') or 'base'}"),
             "text": f"Base type: {it['base']}" if same else f"Any {it.get('class') or 'base'}", "vals": False}]
    have = []
    if it.get("ilvl"):
        have.append(("ilvl", f"Item level: {it['ilvl']}", it["ilvl"]))
    if it.get("quality"):
        have.append(("quality", f"Quality: +{it['quality']}%", it["quality"]))
    if it.get("sockets"):
        have.append(("sockets", f"Sockets: {it['sockets']}" + PC.socket_words(it), it["sockets"]))
    for key, label, val in have:
        v = cur.get(key)
        lo, hi = (v.get("min"), v.get("max")) if isinstance(v, dict) else (v, None)
        on = v not in (None, "", 0, {})
        rows.append({"key": "p." + key, "prop": key, "on": on, "text": label, "have": val, "vals": True,
                     "min": lo if on else val, "max": hi if on else None})
    n = sum(1 for k in ("ilvl", "quality", "sockets") if cur.get(k)) + same
    return rows, n
