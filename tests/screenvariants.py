"""R-A122 step 3: test frames for the screen read gates. Each reader's window, real or drawn from its own known title
and rows, is pasted into map ground at each game size, then given a screen look: dim, high gamma, a cool tint or low
color, and, since r238, too bright. OCR is stubbed in the tests that use this, so the drawn words only need to sit where the reader looks."""
from PIL import Image, ImageDraw, ImageEnhance

FRAMES = ((1920, 1080), (2560, 1440), (3840, 2160), (3440, 1440), (5120, 1440))


def _gamma(img, g):
    return img.point([min(255, int(255 * (v / 255.0) ** g)) for v in range(256)] * 3)


def _tint(img, k):
    return Image.merge("RGB", [c.point(lambda v, m=m: min(255, int(v * m))) for c, m in zip(img.split(), k)])


LOOKS = {
    "as is": lambda i: i,
    "brightness 0.5": lambda i: ImageEnhance.Brightness(i).enhance(0.5),
    "brightness 0.7": lambda i: ImageEnhance.Brightness(i).enhance(0.7),
    "gamma 1.4": lambda i: _gamma(i, 1.4),
    "cool tint": lambda i: _tint(i, (0.9, 1.0, 1.12)),
    "color 0.4": lambda i: ImageEnhance.Color(i).enhance(0.4),
    # r238: a player's very bright screen, whose Kalguuran Runes tab was called the Runes tab
    "brightness 1.6": lambda i: ImageEnhance.Brightness(i).enhance(1.6),
    "gamma 0.55": lambda i: _gamma(i, 0.55),
    "HDR wash": lambda i: _gamma(i, 0.8).point(lambda v: min(255, 38 + int(v * .95))),
}
BRIGHT = ("brightness 1.6", "gamma 0.55", "HDR wash")


def ground(size, seed=7):
    """Dark, uneven map ground: low-frequency brown and green noise, the same for a seed."""
    import numpy as np
    w, h = size
    rng = np.random.default_rng(seed)
    small = rng.integers(18, 70, size=(max(2, h // 60), max(2, w // 60), 3)).astype("uint8")
    small[..., 2] = (small[..., 2] * 0.7).astype("uint8")
    return Image.fromarray(small, "RGB").resize(size, Image.BICUBIC)


def panel(size, fill, lines, ink=(40, 30, 20), bands=()):
    """A drawn window: fill color, optional (y0, y1, color) bands in shares of its height, then lines of
    (text, (x, y) in shares of its size)."""
    w, h = size
    img = Image.new("RGB", (max(1, int(w)), max(1, int(h))), fill)
    d = ImageDraw.Draw(img)
    for y0, y1, col in bands:
        d.rectangle((0, int(y0 * h), w, int(y1 * h)), fill=col)
    for text, (x, y) in lines:
        d.text((int(x * w), int(y * h)), text, fill=ink)
    return img


def frame(size, look, window=None, at=(0, 0), seed=7):
    """A game frame of this size: map ground, the window pasted at `at` in pixels, then the screen look."""
    out = ground(size, seed)
    if window is not None:
        out.paste(window, (int(at[0]), int(at[1])))
    return LOOKS[look](out)


def grid():
    """Every look at every size, the bright ones at two: [(look, size)]."""
    return [(look, size) for look in LOOKS for size in FRAMES if look not in BRIGHT or size in FRAMES[::3]]
