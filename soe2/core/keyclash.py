"""B-3: may a key changed in Settings › Keybinds be saved? A key another feature already has is not: one press
does one thing, and the feature checked first would take the press from the other with no word.

  problem(kid, text, rows, parse, mouse_vks) -> the one line saying why not, or None

No tkinter here: Settings passes the app's key parser in."""

COPY = "Ctrl+Alt+C"
COPY_KEY = (0x43, True, True, False)
PC_KID = "checks:pc_key"
# the words: CLASH is the Read Key's own line for the same refusal
CLASH = "{key} is already \"{what}\" - pick a key only for this."
PC_MOUSE = "A mouse button can't be the price check key - a click is not a key press."


def _parsed(text, parse):
    if not text:
        return None
    return COPY_KEY if text == COPY else parse(text)


def problem(kid, text, rows, parse, mouse_vks=(), label=str):
    """kid: the row's key id; text: its new key; rows: [(what, key text, kid)], every key as it is about to be saved,
    the Ctrl+Alt+C row with kid None. -> why it can't be saved, or None."""
    k = _parsed((text or "").strip(), parse)
    if not k:
        return None
    if kid == PC_KID and k[0] in mouse_vks:
        return PC_MOUSE
    for what, key, other in rows:
        if other != kid and _parsed((key or "").strip(), parse) == k:
            return CLASH.format(key=label(text), what=what)
    return None
