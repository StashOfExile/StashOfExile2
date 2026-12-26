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


BLACK, MIDDLE = 30, 80                 # the open panel's dark end and median light; a normal screen has 15 and 59
MIDDLE_SHARE = .16


def even(bgr, spot):
    """r238: a held slot is known by its dark-blue backing and a number by its white, both at fixed levels. A very
    bright screen lifts the blue past its level and slots were skipped. The found panel's own dark end and median say
    how far the picture is lifted, and the three colors come down alike. A normal or a dim screen stays as it is."""
    import numpy as np
    from .. import stashread as S
    k, x, y = spot["k"], max(0, spot["x"]), max(0, spot["y"])
    n = round(S.PANEL * k)
    light = bgr[y:y + n, x:x + n].mean(axis=2)
    if not light.size:
        return bgr
    lo, mid = float(np.percentile(light, 1)), float(np.median(light))
    if lo < BLACK and mid < MIDDLE:
        return bgr
    share = (mid - lo) / max(1.0, 255.0 - lo)
    g = float(np.log(MIDDLE_SHARE) / np.log(share)) if 0.0 < share < 1.0 else 1.0
    table = np.clip((np.arange(256, dtype=np.float32) - lo) / max(1.0, 255.0 - lo), 0, 1) ** max(1.0, g) * 255.0
    return table.astype(np.uint8)[bgr]
