"""Why a Search press found no price without searching, in one line. Owner, 25 Dec 2026: "it feels like some annoying
hard stop and I have no idea why it won't proceed": no Search button may do nothing in silence.

  why(rec)      -> the line, or "" when the item was searched
  picked(rec)   -> did you set a flag, a property or the rarity yourself? Then there is something to search for

No tkinter, no network."""
NOTHING = "Nothing is ticked. Search looks for this item type."
NOT_LISTED = "The trade site doesn't list any mod on this item."
KEEP = ("status", "currency", "listed", "collapse", "base", "age", "widened")      # how to search, not for what
WIDENED = ("quality", "ilvl")                                     # Broaden Search sets these, not you


def _set(v):
    return any(x not in (None, "") for x in v.values()) if isinstance(v, dict) else v not in (None, "", "any")


def picked(rec):
    o = rec.get("opts") or {}
    return any(k not in KEEP and not (o.get("widened") and k in WIDENED) and _set(v) for k, v in o.items())


def why(rec):
    if rec.get("state") != "done" or rec.get("qid"):
        return ""
    label = str(rec.get("label") or "")
    if rec.get("manual_why"):
        return "Check by hand: " + rec["manual_why"] + "."
    if label.startswith("nothing ticked") or label.startswith("only low-impact"):
        return NOTHING
    if label.startswith("no searchable"):
        return NOT_LISTED
    return ""
