"""A121: the Expedition reward book's text check, for readgate.decide when the parchment color scores under its need.
It looks only at text already read from the press's one picture. No tkinter."""
from .. import remnant as RM


def title_checkable():
    """True when the title picture test can run. Without OpenCV, remnant.has_title always says yes, so a title is
    not proof of a book there."""
    try:
        import cv2  # noqa: F401 - only checks that OpenCV is present
        import numpy  # noqa: F401 - the same, for numpy
    except ImportError:
        return False
    return True


def text_book(rows, lines, titled):
    """rows: priced rows; lines: the read lines; titled: the book's title picture was found. -> why it is a book,
    or "" when the text does not show one. A book: its title with at least one row, read as a picture or as text;
    or at least remnant.UNTITLED_ROWS rows with an amount, such as "1x Vorana's Saga". A row known only by its
    name does not count here: map ground shows item names too."""
    if rows and titled:
        return f"title seen, {len(rows)} rows"
    if rows and RM.title_text(lines):
        return f"title read, {len(rows)} rows"
    amounts = sum(1 for r in rows if RM.explicit_qty(str(r.get("text") or "")))
    if amounts >= RM.UNTITLED_ROWS:
        return f"{amounts} reward rows"
    return ""
