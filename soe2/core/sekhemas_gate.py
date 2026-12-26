"""r238: the Trial of the Sekhemas' gate. The map's frame parts are matched by shape on the press's picture; with too
few of them, on an evened-out copy; and a hovered affliction or boon is read either way, so a frame that isn't
recognized never hides its card. Nothing here takes a picture. No tkinter."""
from . import readgate

NAME = "Sekhemas"


def look(pic, skip, names):
    """pic: the press's picture; names(): the afflictions and boons read under the mouse -> (map_check's answer, names)."""
    from .. import buglog, sekhemas as SK
    seen = SK.map_check(pic, skip)
    if not seen["open"]:
        even = SK.map_check(readgate.normalize(pic), skip)
        if even["parts"] > seen["parts"]:
            seen = even
    read = names()
    if not seen["open"]:
        need = max(SK.LEAST, min(SK.NEED, seen["of"] - 1))
        _verdict, why = readgate.decide(NAME, seen["parts"] / 9.0, need / 9.0, lambda: ", ".join(e["name"] for _k, e in read))
        buglog.debug(NAME, f"{why}; light {readgate.light(pic)}")
    return seen, read
