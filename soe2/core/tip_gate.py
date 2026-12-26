"""r238: Map Boss' and Vaal Lens' tooltip gate. The frame of the tooltip under the mouse is found by its long level
edges; on a screen too flat for them the same cut is evened out with readgate.normalize and given a second look.
3.4.1 owner: with no frame found, Map Boss reads nothing. Nothing here takes a picture. No tkinter."""
from . import readgate


def tooltip(img, game_h, name):
    """The cut round the mouse (PIL) -> the tooltip's (x0, y0, x1, y1) in it, or None. A miss logs its light."""
    import numpy as np
    from .. import buglog
    from .. import hover_page as HP
    got = {"tip": HP.find_tooltip(np.asarray(img), game_h)}

    def anchor():
        got["tip"] = HP.find_tooltip(np.asarray(readgate.normalize(img)), game_h)
        return "evened out, frame found" if got["tip"] else ""
    if not got["tip"]:
        _verdict, why = readgate.decide(f"{name} tooltip frame", 0.0, 1.0, anchor)
        buglog.debug(name, f"{why}; light {readgate.light(img)}")
    return got["tip"]
