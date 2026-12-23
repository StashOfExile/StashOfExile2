"""R-A122 step 3: the Well of Souls window's gate for the Desecration Helper. The title plate's parchment color is a
hint: when it scores under wellsouls.PARCH at both places the window opens, the option rows, read from the same
press's picture, decide. Nothing here takes a picture. No tkinter."""
from .. import wellsouls as W
from . import readgate

NAME = "Desecration"
KNOWN_ROWS = 2                 # option rows with a known desecration mod that prove the window


def text_window(texts):
    """The option box's row texts, rows_from_lines' shape -> why they are the window, or "" when they are not. The
    window: at least KNOWN_ROWS rows that are known desecration mods, and no row of other text. An item tooltip
    over the box puts several lines in a row, and those do not read as one mod."""
    shown = [t for t in texts if t]
    if any(W.resolve(t)[0] is None for t in shown):
        return ""
    return f"{len(shown)} known options" if len(shown) >= KNOWN_ROWS else ""


def rescue(rect, score, xs, cut, ocr):
    """No title plate passed. -> (center x or None, the box picture, its OCR lines, why). xs: where the window can
    open; cut(x): the option box there, cut from the press's one picture; ocr(picture) reads it. The first place
    whose rows prove the window wins. why: the verdict's log line with its numbers."""
    box_h = W.BOX[3] - W.BOX[1]
    found = {}

    def anchor():
        for x in xs:
            img = cut(x)
            if img is None:
                continue
            lines = list(ocr(img) or [])
            said = text_window(W.rows_from_lines(lines, box_h * (rect[3] - rect[1])))
            found.setdefault("light", readgate.light(img))
            if said:
                found.update(x=x, img=img, lines=lines)
                return said
        return ""
    verdict, why = readgate.decide(NAME, score, W.PARCH, anchor)
    why = f"{why}; light {found.get('light', 0)}"
    if verdict != "read":
        return None, None, [], why
    return found["x"], found["img"], found["lines"], why
