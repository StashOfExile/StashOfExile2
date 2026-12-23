"""R-A122 step 3: Scan stash's gate. The stash panel's edge match is a hint: on a dim or washed-out screen Canny finds
too few edges and the match scores under stashread.FOUND_SCORE. Then the same press's picture is evened out with
readgate.normalize and matched again at a wider range of UI scales. The stash reader reads no text, so the second
look is its anchor. Nothing here takes a picture. No tkinter."""
from . import readgate

NAME = "Scan stash"
WIDE = tuple(round(0.85 + 0.03 * i, 2) for i in range(11))      # UI scales 0.85 to 1.15


def rescue(bgr, game_h, spot):
    """The picture as BGR and its first spot, under the need -> (the BGR picture to read, its spot). A spot found
    on the evened-out copy comes with that copy, so the slots and numbers are read where the edges were found."""
    import numpy as np
    from PIL import Image
    from .. import stashread as S
    raw = spot["score"] if spot else 0.0
    pic = Image.fromarray(np.ascontiguousarray(bgr[:, :, ::-1]))
    norm = np.ascontiguousarray(np.asarray(readgate.normalize(pic))[:, :, ::-1])
    got = {}

    def anchor():
        s2 = S.locate(norm, game_h, sizes=WIDE)
        got["spot"] = s2
        sc = s2["score"] if s2 else 0.0
        return f"evened out {sc:.0%}" if sc >= S.FOUND_SCORE else ""
    verdict, why = readgate.decide(NAME, raw, S.FOUND_SCORE, anchor)
    if verdict != "read" and got.get("spot") is not None:
        why = why.replace("text check no", f"evened out {got['spot']['score']:.0%}")
    why = why.replace("text check ", "")
    from .. import buglog
    buglog.record("read", NAME, f"{why}; light {readgate.light(pic)}")
    if verdict != "read":
        return bgr, spot
    return norm, dict(got["spot"], sizes=WIDE)
