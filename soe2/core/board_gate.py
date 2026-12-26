"""r238: Vaal Lens' board gate. The board is known by the gold frame round Atziri's tile, a color at fixed levels. On a
screen too dim or tinted for it, the same press's picture is leveled with readgate.level and read once more. Only a
picture with several more framed tiles counts then, so map ground never reads as a board. Nothing here takes a
picture. No tkinter."""
from . import readgate

NAME = "Vaal Lens board"
TILES = 4                      # framed tiles, Atziri's included, that a leveled picture needs more of


def framed(board, cells):
    return sum(1 for c in cells if (board.get(c) or {}).get("occupied"))


def read(full):
    """The press's picture of the game (PIL) -> vaallens.read's board, from the picture or its leveled copy."""
    from .. import buglog, vaallens as V
    pic = V.frame(full)
    got = {"board": V.read(pic)}
    if V.seen(got["board"]):
        return got["board"]

    def anchor():
        b = V.read(readgate.level(pic))
        n = framed(b, V.CELLS)
        if not V.seen(b) or n <= TILES:
            return ""
        got["board"] = b
        return f"leveled, {n} framed tiles"
    _verdict, why = readgate.decide(NAME, 0.0, 1.0, anchor)
    buglog.debug("Vaal Lens", f"{why}; light {readgate.light(pic)}")
    return got["board"]
