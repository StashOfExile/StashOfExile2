"""R-A122 step 3: the Uncharted Waters card's gate for Island Rumors. The light parchment patch is a hint: when it
scores under rumours.MIN_AREA, the card's own heading and rumor rows, read from the same press's picture, decide.
Nothing here takes a picture. No tkinter."""
from .. import rumours as RU
from . import readgate

NAME = "Island Rumors"
ROWS_ALONE = 2                 # rumor rows that prove the card without its heading


def patch_share(img, game_h):
    """The card's largest parchment patch as a share of the game height squared, the number find_card tests."""
    n, _box = RU.largest_patch(img)
    return n * RU.SCALE * RU.SCALE / float(max(1, game_h * game_h))


def text_card(lines):
    """OCR lines -> why they are the card, or "" when they are not. The card: its heading, logbook or Requires line
    with at least one rumor row, or ROWS_ALONE rumor rows each matched on its own line. Map ground and other windows
    show neither."""
    alone = {hit[1] for hit in (RU.match(t) for t, _b in lines) if hit}
    if RU.is_card(lines):
        rows = RU.rows(lines)
        if rows:
            return f"heading read, {len(rows)} rumors"
    if len(alone) >= ROWS_ALONE:
        return f"{len(alone)} rumors"
    return ""


def rescue(img, game_h, ocr):
    """The press's picture after find_card found no patch -> (rows, lines, why). ocr(picture) reads the whole picture
    once, only when the patch scores under the need. rows: [(rumor, island, box)] in the picture's pixels, [] on a
    miss. why: the verdict's log line with its numbers."""
    got = []

    def anchor():
        got.extend(ocr(img) or [])
        return text_card(got)
    verdict, why = readgate.decide(NAME, patch_share(img, game_h), RU.MIN_AREA, anchor)
    why = f"{why}; light {readgate.light(img)}"
    if verdict != "read":
        return [], got, why
    return RU.rows(got), got, why


def edge(rows):
    """Rows found by text -> the tag panel's edge, right of the rows, in the picture's pixels."""
    if not rows:
        return None
    x1 = max(b[2] for _r, _i, b in rows)
    return x1, min(b[1] for _r, _i, b in rows), x1, max(b[3] for _r, _i, b in rows)
