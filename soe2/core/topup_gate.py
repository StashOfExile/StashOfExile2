"""R-A122 step 3: the inventory's gate for Top Up and Map profit. The learned Inventory title, matched at the top
right, is a hint; under topup.BANNER_MIN the title word, looked for along the whole top of the same press's picture,
decides, and the grid moves with it. Every verdict logs its numbers. Nothing here takes a picture. No tkinter."""
from .. import buglog, topup as TU
from . import readgate


def grid(name, game, ban, top):
    """ban: the top right, cut from the press's picture; top(): the whole top, cut from it too. -> the grid's
    rect on screen, or None when the inventory is not open."""
    gh = game[3]
    rect = TU.grid_rect(game)
    score = TU.open_score(ban, gh)
    if score >= TU.BANNER_MIN:
        return rect
    # 3.2.0, bug report: always "nothing found" on a 1440p screen. The whole top of the game is looked at too: the
    # panel found away from the right edge moves the grid with it; not found, the log says what was read
    found = {}

    def anchor():
        pic = top()
        mid = TU.find_title(pic, gh) if pic is not None else None
        found["d"] = TU.title_shift(mid, game) if mid is not None else None
        return "title along the top" if mid is not None else ""
    verdict, why = readgate.decide(name, score, TU.BANNER_MIN, anchor)
    buglog.record("read", name, f"{why}; light {readgate.light(ban)}")
    TU.note_miss(game, ban, found.get("d"))
    return TU.shifted(rect, found["d"]) if verdict == "read" else None
