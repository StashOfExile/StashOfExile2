"""r211, owner: Bulk Pricing's "Same item again?" asked about different Prospero's Coins. Two copies are the same item
only when the whole copy matches: name, base, every mod line with its roll, and the item level. Copies saved without
their text fall back to name, base, mods and item level."""
import re

_SPACE = re.compile(r"\s+")


def copy_key(text):
    """A copy's text -> its lines with spacing and line endings evened out, case kept as the game wrote it."""
    lines = (_SPACE.sub(" ", ln).strip() for ln in str(text or "").splitlines())
    return tuple(ln for ln in lines if ln)


def same_copy(a, b):
    """True when two copied texts are the same item."""
    return bool(a and b) and copy_key(a) == copy_key(b)


def same_item(new_raw, new_item, old_raw, old_item, sig):
    """A new copy against a row already in the list. With both copies' text, the whole copy decides; else sig, the
    name, base and mods, plus the item level."""
    if new_raw and old_raw:
        return same_copy(new_raw, old_raw)
    return sig(new_item) == sig(old_item) and new_item.get("ilvl") == old_item.get("ilvl")


# r212 owner: a question about one item held back copies of other items. Only the item being asked about waits on it.
# Draft words, waiting on the owner's OK.
ASK_IN_GAME = "{name}: copy it again to add another, or skip it in Bulk Pricing"
ANSWERED_LOG = "Bulk Pricing - added again, the answer to 'Same item again?'"


def route(new_raw, new_item, asked, has_same, sig):
    """Where a Bulk Pricing copy goes. asked: the open question's (text, item) or None; has_same: the copy matches a
    row in the list. -> "answer" when it is the asked item again, which adds it; "ask" when it matches a row and no
    question is open; "add" for every other copy, also while a question about another item is open."""
    if asked is not None:
        return "answer" if same_item(new_raw, new_item, asked[0], asked[1], sig) else "add"
    return "ask" if has_same else "add"
