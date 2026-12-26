"""A121, R-A122 step 1: one gate for every screen reader. A color, light or edge test only hints that a screen is
open; it never says no by itself. Players' screens differ in brightness, gamma, HDR, night light and color filters,
so a fixed color test that passed on one PC failed on another and the reader never looked at the text.

On a Read Key press a reader:
  1. scores its own test with hint(), on the picture as it is and on normalize()'s copy, the higher counting;
  2. calls decide(): a score at or over the need reads; under it, anchor(), a text check on the same picture, decides.
Nothing here takes a picture: every check works on the press's one picture, already in memory. No tkinter."""
from .. import buglog

LOW, HIGH = 2.0, 98.0          # the percentiles the contrast stretch maps to black and white
MID = 0.5                      # where the mid-tone gamma puts the median light
WHITE = 190.0                  # where level() puts the picture's light end
GAMMA_MIN, GAMMA_MAX = 0.35, 3.0


def _np():
    import numpy as np
    return np


def normalize(img):
    """A PIL picture -> a new RGB picture with the screen's look taken out: a gray-world white balance, a contrast
    stretch over the 2nd to 98th percentile, then a gamma that moves the median light to mid-gray."""
    np = _np()
    from PIL import Image
    a = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    a = _gray_world(np, a)
    a = _stretch(np, a)
    a = _mid_gamma(np, a)
    return Image.fromarray(np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB")


def _gray_world(np, a):
    """Each channel scaled so the three means meet: a tint from the monitor, HDR or a night filter goes."""
    means = a.reshape(-1, 3).mean(axis=0)
    gray = float(means.mean())
    if gray <= 1e-4:
        return a
    gain = np.where(means > 1e-4, gray / np.maximum(means, 1e-4), 1.0)
    return np.clip(a * gain, 0.0, 1.0)


def _stretch(np, a):
    lo, hi = np.percentile(a, (LOW, HIGH))
    if hi - lo < 1e-3:
        return a
    return np.clip((a - lo) / (hi - lo), 0.0, 1.0)


def _mid_gamma(np, a):
    med = float(np.median(a.mean(axis=2)))
    if not 0.01 < med < 0.99:
        return a
    g = min(GAMMA_MAX, max(GAMMA_MIN, float(np.log(MID) / np.log(med))))
    return np.power(a, g)


def level(img):
    """A PIL picture -> a new RGB picture with its dark end at black and its light end at WHITE, the three colors moved
    alike. For a test that needs the color itself, such as Vaal Lens' gold frames: normalize's white balance grays it."""
    np = _np()
    from PIL import Image
    a = np.asarray(img.convert("RGB"), dtype=np.float32)
    lo, hi = np.percentile(a.mean(axis=2), (1.0, 99.7))
    return Image.fromarray(np.clip((a - lo) / max(1.0, hi - lo) * WHITE, 0, 255).astype(np.uint8), "RGB")


def hint(test, img):
    """test(picture) -> a score. The higher of the score on the picture as it is and on its normalized copy. A copy
    that fails keeps the first score."""
    raw = test(img)
    try:
        norm = test(normalize(img))
    except Exception:
        buglog.caught()
        return raw
    return max(raw, norm)


def _num(v):
    return f"{v:.0%}" if 0.0 <= v <= 1.0 else f"{v:.2f}"


def decide(name, score, need, anchor=None):
    """-> (verdict, reason). verdict "read" when score >= need; otherwise anchor(), a text check on the same picture,
    decides: truthy is "read", falsy, missing or failed is "miss". reason is one line for the reader's log, with the
    numbers and what the text check said."""
    s, n = _num(score), _num(need)
    if score >= need:
        return "read", f"{name}: {s} of {n} needed, read"
    if anchor is None:
        return "miss", f"{name}: {s} under {n}, no text check, miss"
    try:
        said = anchor()
    except Exception:
        buglog.caught()
        return "miss", f"{name}: {s} under {n}, text check failed, miss"
    text = said if isinstance(said, str) and said else ("yes" if said else "no")
    return ("read" if said else "miss"), f"{name}: {s} under {n}, text check {text}, {'read' if said else 'miss'}"


def light(img):
    """The picture's mean light, 0 to 255, for the log."""
    from PIL import ImageStat
    return int(round(ImageStat.Stat(img.convert("L")).mean[0]))
