"""Atlas screenshots for strats (2.78.0): paste one (Ctrl+V) or pick a file in the Strat Tracker's Atlas step.

A picture is shrunk to a small JPEG (at most 1600 px wide, about 300 KB) and kept in the data folder
(strat_images/). A strat names it in "atlas_image": "l:<file>" on this PC. 3.4.1 owner (compliance): pictures never go
to the community board and none come from it - a screenshot can show names and game art; posting leaves it out.
Feedback: the screenshot idea is liked, with no planner link - keep immersion in one place."""
import io
import os
import re
import uuid

from .config import P

FOLDER = "strat_images"
MAX_W = 1600
MAX_BYTES = 300 * 1024


def folder():
    path = P(FOLDER)
    os.makedirs(path, exist_ok=True)
    return path


def jpeg(img):
    """A PIL image -> JPEG bytes, shrunk until it fits MAX_BYTES."""
    img = img.convert("RGB")
    if img.width > MAX_W:
        img = img.resize((MAX_W, round(img.height * MAX_W / img.width)))
    q = 82
    while True:
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=q, optimize=True)
        data = buf.getvalue()
        if len(data) <= MAX_BYTES or q <= 35:
            if len(data) > MAX_BYTES:                       # still too big: smaller
                img = img.resize((img.width * 3 // 4, img.height * 3 // 4))
                q = 70
                continue
            return data
        q -= 8


def keep(img):
    """A PIL image -> saved as a strat image. -> "l:<file>"."""
    name = uuid.uuid4().hex[:16] + ".jpg"
    with open(os.path.join(folder(), name), "wb") as f:
        f.write(jpeg(img))
    return "l:" + name


def from_clipboard(grab=None, event=None):
    """Ctrl+V: the picture on the clipboard (a screenshot, or a copied image file), read once for that key press
    (clipread.app_paste_image - without a key event nothing is read). -> "l:<file>" or None."""
    try:
        from PIL import Image
        from .clipread import app_paste_image
        got = grab() if grab else app_paste_image(event)
    except Exception:
        return None
    if isinstance(got, list):                            # files copied in Explorer
        for p in got:
            try:
                return keep(Image.open(p))
            except Exception:
                continue
        return None
    if got is None:
        return None
    try:
        return keep(got)
    except Exception:
        return None


def from_file(path):
    try:
        from PIL import Image
        return keep(Image.open(path))
    except Exception:
        return None


def path_of(ref):
    """"l:<file>" -> the local file, or None. (An old "b:<id>" from the board is never downloaded: None.)"""
    if not isinstance(ref, str):
        return None
    m = re.fullmatch(r"l:([A-Za-z0-9._-]{1,80})", ref)
    if m:
        p = os.path.join(folder(), m.group(1))
        return p if os.path.isfile(p) else None
    return None
