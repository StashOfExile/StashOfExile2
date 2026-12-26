"""A158, owner: "ship it all as a package, with fallbacks everywhere possible". One ladder for every mod line, on every
kind of item: which of the trade site's stats stand for it, and in what form. The next step is taken only when the one
before has nothing on the site's own list:

  1 exact   the stat the site lists under this wording for this kind of item ("... on Kill (Jewel)" on a jewel)
  2 choice  the same stat with its option ("+# to Level of all <skill> Skills")
  3 total   two mods of one stat, added up as the site adds them (gear.same_stat_totals, mods.merge_dups)
  4 pseudo  the site's own total this mod feeds
  5 count   any one of several stats with this wording: at least 1 of them
  6 none    left out; the search and Trade Site go on with the rest, and one line names what was left out

It only picks the form: a press is still one search (GGG ToS), never one search a step. No tkinter, no network."""
import re

EXACT, CHOICE, TOTAL, PSEUDO, COUNT, NONE = STEPS = ("exact", "choice", "total", "pseudo", "count", "none")
ADDED = ("fractured", "desecrated", "crafted")       # the site also lists these mods under "explicit"
# the word the site adds for a kind of item, where the item's own copy has none ("(Local)" isn't here: a weapon's or
# armour's own mod is searched under both, as the site's list doesn't say which mods are local)
WORDS = {"jewel": "jewel", "tablet": "tablets", "flask": "flask", "charm": "charm", "weapon": "weapons",
         "armour": "armour", "jewellery": "jewellery"}


def item_word(item):
    """The word the trade site adds for this item's kind, or ""."""
    cls = str(item.get("gclass") or item.get("class") or "").lower()
    if cls in WORDS:
        return WORDS[cls]
    from .. import gamedata
    return WORDS.get((gamedata.classes().get(cls) or {}).get("kind"), "")


def own_wording(key, word, groups_of):
    """key with the site's word for this kind of item, when the site lists it. groups_of(wording) -> {kind: id} or None"""
    if not word:
        return None
    for k in (key, key.replace("+#", "#")):
        got = groups_of(k + " " + "()"[0] + word + "()"[1])
        if got:
            return got
    return None


def _group(m, got):
    """This line's id among one wording's {kind: id}: its own kind, else explicit for a prefix or suffix."""
    g = str(m.get("group") or "explicit")
    if g == "explicit" or g in ADDED or m.get("kind") in ("Prefix", "Suffix", "Explicit"):
        return got.get("explicit") or next((got[x] for x in ADDED if x in got), None)
    return got.get(g)


def pseudo_of(m, valid):
    """The site's own total one mod of this kind feeds as it is ("+#% to Cold Resistance"), or None."""
    from .. import gamedata
    ref = m.get("ref")
    if not ref:
        return None
    for rule in gamedata.load().get("pseudo_rules") or ():
        feeds = [s for s in rule["stats"] if s["ref"] == ref and s.get("x", 1) == 1]
        if not feeds or not rule.get("on"):
            continue
        from ..gear import _pseudo_id
        pid = _pseudo_id(rule["pseudo"])
        if pid and pid in valid:
            return pid
    return None


def pick(m, item, valid):
    """One mod line -> (step, the ids to search it under), and the option when the site has another one for it. valid:
    every id on the site's list; empty while it isn't downloaded, when nothing can be checked."""
    from ..mods import DUPS, norm, option_live, search_sid
    from ..trade import SITE_IDS
    ids = list(m.get("ids") or ([m["sid"]] if m.get("sid") else []))
    if str(m.get("sid") or "").startswith(("equip:", "map:")) or not valid:
        return (EXACT if ids else NONE), ids, m.get("option")
    if m.get("same_stat") and any(i in valid for i in ids):
        return TOTAL, [i for i in ids if i in valid], None
    if m.get("group") == "pseudo":
        ids = [i for i in ids if i in valid]
        return (PSEUDO if ids else NONE), ids, None
    opt = m.get("option")
    key = norm(m.get("text") or "")
    own = own_wording(key, item_word(item), SITE_IDS.get)
    if own and _group(m, own):                              # B-13: the jewel's own Mana on Kill, not the gear one
        return EXACT, [_group(m, own)], opt
    if opt is not None:
        got = [i for i in ids if f"{i}|{opt}" in valid or i in valid]
        if got:
            return CHOICE, got, opt
        hit = option_live(m.get("text") or "", valid)       # (a new league can change the stat's id)
        if hit:
            return CHOICE, [hit[0]], hit[1]
    got = [i for i in ids if i in valid]
    if got:
        # (one stat under fractured or crafted too is one stat; two stats with one wording are a count)
        same = {i.split(".", 1)[-1] for i in got} | {d.split(".", 1)[-1] for i in got for d in DUPS.get(i, ())}
        if any("|" in i for i in got):
            return CHOICE, got, opt
        return (EXACT if len(same) == 1 else COUNT), got, opt
    pid = pseudo_of(m, valid)
    if pid:
        return PSEUDO, [pid], None
    only = _one_with_a_word(key)                            # "... Gold found in Map (Gold Piles)": one such wording
    if only and _group(m, only):
        return EXACT, [_group(m, only)], opt
    others = [i for k in (key, key.replace("+#", "#")) for i in (SITE_IDS.get(k) or {}).values() if i in valid]
    others += [i for i in ids for i in _elsewhere(i, valid)]
    if others:
        return COUNT, [i if "|" in i else search_sid({"option": opt, "sid": i}) for i in dict.fromkeys(others)], None
    return NONE, [], None


def _one_with_a_word(key):
    """The one wording the site lists with a word in brackets after this one -> {kind: id}, or None for none or several."""
    from ..trade import SITE_IDS
    k = key.replace("+#", "#") + " " + "()"[0]
    hits = [v for t, v in SITE_IDS.items() if t.startswith(k) and re.fullmatch(r"[a-z ]+\)", t[len(k):])]
    return hits[0] if len(hits) == 1 else None


def _elsewhere(sid, valid):
    """The same stat under another kind (implicit, enchant, rune) when its own kind isn't listed."""
    tail = str(sid).split(".", 1)[-1]
    return [f"{g}.{tail}" for g in ("explicit", "implicit", "enchant", "rune", "fractured", "desecrated", "crafted")
            if f"{g}.{tail}" in valid] if tail.startswith("stat_") else []


def only_as(m, src, valid):
    """This mod searched as fractured or desecrated only -> the ids of that kind, or [] when the site has none."""
    ids = m.get("search_ids") or m.get("ids") or [m["sid"]]
    got = [i for i in ids if str(i).startswith(src + ".")]
    return got or [i for i in dict.fromkeys(f"{src}.{str(i).split('.', 1)[-1]}" for i in ids) if i in valid]


def fit(m, item, valid):
    """pick() written on the mod: "form", "search_ids", and a note when it is left out. -> the step."""
    step, ids, opt = pick(m, item, valid)
    m["form"], m["search_ids"] = step, ids
    if opt != m.get("option") and step == CHOICE:
        m["option"] = opt
    if step == NONE:
        m["note"] = "not on the trade site's list of mods - left out of the search"
    return step


def left_out(rec):
    """The lines the last Search or link went on without -> one line for the player, or ""."""
    names = list(dict.fromkeys(rec.get("left_out") or ()))
    if not names:
        return ""
    names = [re.sub(r"\s+", " ", n).strip() for n in names]
    return "Not on the trade site, ignored: " + ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "") + "."
