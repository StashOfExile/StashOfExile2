"""Expedition Remnant Price Checker (2.37.0): prices the reward list a remnant shows you, right next to each line.

How (GGG policy, Nov 2026: once per press of your Read Key - a key just for it): the app looks at the spot where the
reward book opens (AREA, scaled to the game window) in the press's one picture (screenread.py). Only when that spot
looks like the book's parchment is its text read with Windows' own OCR
(Windows.Media.Ocr - part of Windows, nothing to install); the lines that are items (a name, often with an amount like
"Orb of Alchemy x3") get a price tag from poe.ninja (the same prices as Wealth), the best one marked ★. The tags stay until
your next press or a new area. Nothing is sent to the game. The game's log (Client.txt) says
nothing when a remnant is opened, so the screen is the only way - read when you press the key.

Credit: the idea comes from PoE Ancients Price Helper by Pedro Quitério
(https://github.com/pedro-quiterio/PoeAncientsPriceHelper). That project isn't open source, so none of its code, text
or images are used here - this is our own implementation of the idea.

ToS (TOS.md): this only LOOKS at the screen (a capture, like a screenshot) and SHOWS something; it never presses,
clicks, types or sends anything to the game, and never reads the game's memory or traffic."""
import difflib
import os
import re
import sys
import threading
import time
from . import buglog

CREDIT_NAME = "PoE Ancients Price Helper (Pedro Quitério)"
CREDIT_URL = "https://github.com/pedro-quiterio/PoeAncientsPriceHelper"
SHOW_SECS = 12                    # 2.56.2 (feedback: on screen too long): was 30
MATCH = 0.84                      # how close an OCR'd line must be to an item name (difflib ratio)
LAST_WORD = 0.75                  # ... and its last word to the name's last word (2.40.0)

QTY = re.compile(r"(?:^|\s)(?:[x×х]\s?(\d{1,4})|(\d{1,4})\s?[x×х])(?=\s|$)", re.I)
JUNK = re.compile(r"[^\w' ()\-:,.]+")


# ================================================================ runeshape tips (2.40.0)
# A small cheat sheet shown next to the price tags while a remnant's book is open. Runeshapes are SYMBOLS in game
# (their names only show when you hover one), so the app can't tell which ones a remnant has - this lists how players
# rate them for loot. Sources gathered Nov 2026:
#   epoe.io Expedition guide (Larky's farming priorities: S Opulent, Oath, Power; A Death, Soul, Time; skip Bond;
#   "danger" runes Moon, Toxic, Bloodletting; arena hazards Earth; Life flagged for poor loot; Protective awkward),
#   (timesaver.gg credit removed 2026-11-17: its guides are a currency-seller blog with "Buy now" boxes.)
# Effect lines are the game's own rune text (RePoE poe2 export, keywords.json).
# 2026-11-18 (owner): a player tier list the owner found, confirmed by a friend who farms it (its reasons are left out:
# screen clutter). SS Opulent; S Power, Death, Bond, Oath; A Time, Rebirth; B the other purple runes; C the remaining
# blue runes. Purple = poe2db's "RemnantRareRune..." ids (https://poe2db.tw/Power_Rune), blue = "RemnantRune...".
# 0.5.5: Oath no longer makes its monster immune - it gains more Ward instead. No D tier any more.
RUNE_TIPS_UPDATED = "Nov 2026"
RUNE_TIERS = [   # (C in alphabetical order - SS-B stay in the players' order)
    ("SS", "Opulent", "increased monster rarity"),
    ("S", "Power", "runic mods become empowered"),
    ("S", "Death", "slain monsters may merge, stronger"),
    ("S", "Bond", "rares may transfer a mod"),
    ("S", "Oath", "a monster summons allies, more Ward"),
    ("A", "Time", "slain monsters may respawn rarer"),
    ("A", "Rebirth", "chance to rebirth on death"),
    ("B", "Soul", "union of souls"),
    ("B", "Life", "shared life"),
    ("B", "Ward", "protected by runic ward"),
    ("B", "Earth", "conjures earthly spires"),
    ("B", "Sky", "conjures elemental tornados"),
    ("C", "Adaptive", "adaptation"),
    ("C", "Arcane", "extra energy shield, stunning nova"),
    ("C", "Bloodletting", "life leech, corrupted blood on hit"),
    ("C", "Celestial", "fire / cold / lightning explosion on death"),
    ("C", "Cold", "extra cold damage"),
    ("C", "Cyclonic", "exposure, armour break, wither on hit"),
    ("C", "Electrocuting", "extra lightning, electrocutes, shocked ground"),
    ("C", "Fire", "extra fire damage"),
    ("C", "Lightning", "extra lightning damage"),
    ("C", "Momentum", "faster, cannot be slowed"),
    ("C", "Moon", "conjures moon beams"),
    ("C", "Prismatic", "all damage can shock / chill / ignite, more resists"),
    ("C", "Protective", "periodic Verisium shields"),
    ("C", "Rage", "periodically enrage"),
    ("C", "Stone", "armoured, stun threshold, earthly prison"),
    ("C", "Tempest", "immune to shock / chill, more of both"),
    ("C", "Tidal", "conjures tidal waves"),
    ("C", "Toxic", "poison, toxic volatiles on death"),
    ("C", "Vision", "reflect curses, shock, chill"),
    ("C", "Volcanic", "extra fire, can ignite, ignited ground"),
    ("C", "Wisdom", "increased experience"),
]
TIER_ORDER = ("SS", "S", "A", "B", "C")
TIER_LOOK = {"SS": ("#3a2c06", "#fff0a0"), "S": ("#2a2108", "#ffd25a"), "A": ("#16213a", "#9fc2ff"), "B": ("#13241a", "#7fd9a0"),
             "C": ("#1c1c24", "#b4bccb"), "D": ("#2a1012", "#ff8a80")}


class OcrUnavailable(Exception):
    pass


class OcrStuck(Exception):
    """2.138.3: a read took too long, or another read held the reader too long (nothing waits forever)."""


# ================================================================ reading lines (pure: tested offline)
ONE_X = re.compile(r"^[lI|i!]\s?[x×х](?=\s)")     # 2.129.0 (its log: 3 of 5 lines unread): OCR reads "1x" as "lx"
# 2.130.4 (feedback: 10x Divine Orb was not read - its log: 'IOX Divine Orb'): a count whose digits OCR read as
# letters (I/l/| for 1, O/o for 0), at the start of a line before x
QTY_LETTERS = re.compile(r"^([0-9IlOo|]{2,4})\s?[xX×х](?=\s)")


# 3.0.6 (its log: 'fly lx Warding Rune of Armature' - a few stray letters before the count): up to 8 characters of
# noise in front of a count that starts the line's real text
QTY_AFTER_NOISE = re.compile(r"^.{1,8}?\s([0-9IlOo|]{1,4})\s?[xX×х](?=\s)")


def _fix_qty(t):
    m = QTY_LETTERS.match(t)
    if not m:
        n = QTY_AFTER_NOISE.match(t)
        if n and re.search(r"[0-9Il|]", n.group(1)[0]) and not re.search(r"[A-Za-z]{4}", t[:n.start(1)]):
            t = ONE_X.sub("1x", t[n.start(1):])
            m = QTY_LETTERS.match(t)
            if not m:
                return t
    if not m or not re.search(r"[0-9Il|]", m.group(1)[0]):
        return t
    digits = m.group(1).translate(str.maketrans("IlOo|", "11001"))
    return digits + "x" + t[m.end():]


def split_qty(text):
    """'Orb of Alchemy x3' / '3x Orb of Alchemy' / 'Orb of Alchemy' -> ('Orb of Alchemy', 3 / 1)."""
    t = _fix_qty(ONE_X.sub("1x", " ".join(str(text).split())))
    m = QTY.search(t)
    qty = 1
    if m:
        qty = int(m.group(1) or m.group(2))
        t = (t[:m.start()] + " " + t[m.end():]).strip()
    t = JUNK.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip(" -:,.")
    return t, max(1, qty)


class Names:
    """The item names poe.ninja prices, for matching what OCR read (lower case -> as written)."""

    def __init__(self, names):
        self.exact = {n.lower(): n for n in names if n}
        self.keys = list(self.exact)
        self.by_first = {}
        for k in self.keys:
            self.by_first.setdefault(k[:1], []).append(k)

    def match(self, text, cut_ok=False):
        """cut_ok (3.0.6, a line with an amount - a reward - cut short by the book's edge: "2x Exalted"): the line may
        be the start of exactly one name, whole words only."""
        low = text.lower()
        if len(low) < 4:
            return None
        if low in self.exact:
            return self.exact[low]
        pool = self.by_first.get(low[:1], []) or self.keys       # OCR rarely gets the first letter wrong
        hits = difflib.get_close_matches(low, pool, n=5, cutoff=MATCH)
        if not hits and pool is not self.keys:
            hits = difflib.get_close_matches(low, self.keys, n=5, cutoff=MATCH)
        for h in hits:
            if same_ending(low, h):
                return self.exact[h]
        if cut_ok and len(low) >= 7:
            starts = [k for k in self.keys if k.startswith(low + " ")]
            if len(starts) == 1:
                return self.exact[starts[0]]
        return None


def same_ending(a, b):
    """2.40.0: the last word must match too. Many names share a long start ("Warding Rune of ..."), so the whole
    name scores high even when the part that matters differs: "Warding Rune of Obsession" vs "... of Protection"
    is 0.82 overall. An OCR slip in the last word is still fine (Alchemv / Alchemy)."""
    wa, wb = a.split()[-1:], b.split()[-1:]
    if not wa or not wb:
        return False
    return difflib.SequenceMatcher(None, wa[0], wb[0]).ratio() >= LAST_WORD


def explicit_qty(text):
    """The line has an amount ("6x ...", "... x3") - remnant reward lines always do."""
    return bool(QTY.search(_fix_qty(ONE_X.sub("1x", " ".join(str(text).split())))))


def reward_rows(rows):
    """3.4.1 owner (r121: "Nothing found here." on an open book, its rows read and priced): how many rows are reward
    lines - an amount as the reader gives it ("1x", "lx", "1X"), or an item the app knows and priced."""
    return sum(1 for r in rows if explicit_qty(str(r.get("text") or "")) or
               (r.get("total") is not None and not r.get("unknown")))


BOOK_TITLE = "runeshape combinations"
TITLE_LIKE = 0.6                  # r123 owner log: the script title reads as "Ruweshape Cobbimüou", 0.68 alike


def title_text(lines):
    """r123 owner, remnant_log.txt: one-line books showed 46-49% parchment, under SOLO_PARCHMENT, while the reader
    returned the book's title in its own misspelt way every time. True when a read line is close enough to the title."""
    from difflib import SequenceMatcher
    for t, _b in lines or ():
        t = str(t).strip().lower()
        if 12 <= len(t) <= 30 and SequenceMatcher(None, t, BOOK_TITLE).ratio() >= TITLE_LIKE:
            return True
    return False


def is_book(rows, share, lines=None):
    """r122 owner: two books with a single reward line were "Nothing found here.". A book: its title's text was read
    and it has a row, or enough reward lines stand in for the title: two, or one on a page of parchment."""
    qty = reward_rows(rows)
    if rows and title_text(lines):                # r128 owner: a book of only Unique Ring / Belt / Amulet rows has no
        return True                               # amount on any line; its read title proves it is a book
    return qty >= UNTITLED_ROWS or (qty == 1 and share >= SOLO_PARCHMENT)


GEM_LINE = re.compile(r"^(Skill|Support|Spirit)(?:\s+Level\s+(\d+))?\s*:\s*(.{3,})$", re.I)
# 2.130.4 (its log: 'Level 20: POWered by Verisium' - the word Skill hidden under the runeshapes): a level with no kind
LEVEL_LINE = re.compile(r"^Level\s+(\d+)\s*:\s*(.{3,})$", re.I)
# 3.0.6 (its log: 'S ill Level 20: Rain of Blades', "' JUå@Skill Level 20: Rain of Blad" - the kind word broken or with
# stray marks before it): a level with its colon, after up to two short fragments or a few stray marks
LEVEL_AFTER_NOISE = re.compile(r"^(?:\W*[^\W\d_]{1,5}\s+){1,2}Level\s+(\d+)\s*:\s*(.{3,})$|^.{1,8}?(?:Skill|Support|Spirit)"
                               r"\s+Level\s+(\d+)\s*:\s*(.{3,})$", re.I)


def gem_line(text):
    """2.130.0 (feedback: gems in a remnant's book showed nothing): "Skill Level 20: Repulsion" / "Support: Concussive
    Runes" -> ("skill" | "support" | "spirit", level or None, gem name), or None."""
    t = " ".join(str(text).split())
    m = GEM_LINE.match(t)
    if not m:
        lv = LEVEL_LINE.match(t)
        if lv:
            return ("skill", int(lv.group(1)), fix_case(lv.group(2).strip()))
        nz = LEVEL_AFTER_NOISE.match(t)
        if nz:
            lvl, nm = (nz.group(1), nz.group(2)) if nz.group(1) else (nz.group(3), nz.group(4))
            return ("skill", int(lvl), fix_case(nm.strip()))
        return None
    return m.group(1).lower(), (int(m.group(2)) if m.group(2) else None), fix_case(m.group(3).strip())


def snap_gem(name, vocab):
    """3.0.6 (its log: gem names read "Rain of Blade", "Wardbound Minion", "Skyfall ill", "Animus Exchan e"): a gem name
    -> the name the trade site lists (vocab: its names), when one is a clear match - the same name in other letters
    case, or (0.9 close, with a lead over the next) a near one, also without a short stray word at the end or with a
    split last word joined. Otherwise the name as read (a search for it just finds nothing)."""
    if not vocab or not name:
        return name
    by_low = {str(v).casefold(): v for v in vocab}
    words = name.split()
    tries = [name]
    if len(words) > 1 and len(words[-1]) <= 3:
        tries.append(" ".join(words[:-1]))
        if len(words) > 2:
            tries.append(" ".join(words[:-2] + [words[-2] + words[-1]]))
    for t in tries:
        low = t.casefold()
        if low in by_low:
            return by_low[low]
        if len(low) < 6:
            continue
        sc = sorted(((difflib.SequenceMatcher(None, low, k).ratio(), k) for k in by_low), reverse=True)[:2]
        if sc and sc[0][0] >= 0.9 and (len(sc) < 2 or sc[0][0] - sc[1][0] >= 0.04):
            return by_low[sc[0][1]]
    return name


def fix_case(name):
    """'POWered by Verisium' -> 'Powered by Verisium': OCR's odd capitals on a word (the trade site needs the name)."""
    small = {"of", "the", "by", "and", "in", "on", "to", "a"}
    out = []
    for n, w in enumerate(name.split()):
        if sum(c.isupper() for c in w) > 1 and not w.isupper() or (w.isupper() and len(w) > 3):
            w = w.lower() if (n and w.lower() in small) else w.capitalize()
        out.append(w)
    return " ".join(out)


UNIQUE_LINE = re.compile(r"^Unique\s+([A-Za-z][A-Za-z ]{2,30})$")


def unique_line(text):
    """2.130.0 (feedback: a "Unique Ring" line showed nothing): "Unique Ring" -> "ring" (the kind of item), or None."""
    m = UNIQUE_LINE.match(" ".join(str(text).split()))
    return m.group(1).strip().lower() if m else None


def price_lines(lines, names, value_of, gem_value=None, unique_pool=None, gem_vocab=None):
    """[(text, box)] from OCR -> [{"text", "name", "qty", "each", "total", "box"}] for the lines that are items
    (value_of(name) -> divines each, or None when poe.ninja has no price). A reward line poe.ninja doesn't know at
    all is kept too, with "unknown": True and no price. 2.130.0: a gem line ("Skill Level 20: Repulsion") is priced
    on the trade site - gem_value(kind, level, name) -> (divines or None, still looking)."""
    out = []
    for text, box in lines:
        ul = unique_line(text) if unique_pool else None
        if ul:                                        # 2.130.0: a random unique of a kind - which ones it could be
            pool = unique_pool(ul)
            out.append({"text": text, "name": text, "qty": 1, "each": None, "total": None, "box": box,
                        "could_be": pool, "unknown": not pool})
            continue
        gl = gem_line(text) if gem_value else None
        if gl:
            gl = (gl[0], gl[1], snap_gem(gl[2], gem_vocab))
            each, pending = gem_value(*gl)
            out.append({"text": text, "name": gl[2] + (f" (level {gl[1]})" if gl[1] else ""), "qty": 1,
                        "each": each, "total": each, "box": box, "gem": True, "pending": pending,
                        "unknown": each is None and not pending})
            continue
        base, qty = split_qty(text)
        name = names.match(base, cut_ok=explicit_qty(text))
        if not name:
            # 2.40.0: a reward line poe.ninja doesn't list (e.g. Warding Rune of Obsession) - still tagged, as
            # "no price", so you can see it was read (only lines with an amount: junk never has one)
            if explicit_qty(text) and len(base) >= 6 and len(base.split()) >= 2 and re.search(r"[a-z]{3}", base):
                out.append({"text": text, "name": base, "qty": qty, "each": None, "total": None, "box": box,
                            "unknown": True})
            continue
        each = value_of(name)
        out.append({"text": text, "name": name, "qty": qty, "each": each,
                    "total": each * qty if each is not None else None, "box": box})
    best = max((r for r in out if r["total"] is not None), key=lambda r: r["total"], default=None)
    for r in out:
        r["best"] = r is best
    return out


REREAD_MOST = 8                   # 3.0.6: the most unmatched lines of one book read again on their own


def reread_lines(img, lines, names, ocr=None, most=REREAD_MOST):
    """3.0.6 (reader.py): the book's lines (in img's pixels) -> the same, with each reward line that matched no item
    read again on its own, enlarged and made clean - its new text kept only when it is an item with an amount
    (a reward line always has one) and the old one wasn't. Gem and unique lines are left as they were."""
    from . import reader as R
    out, tries = list(lines), 0
    for k, (text, box) in enumerate(lines):
        if tries >= most:
            break
        if not box or len(str(text).strip()) < 4 or gem_line(text) or unique_line(text):
            continue
        base, _q = split_qty(text)
        if names.match(base, cut_ok=explicit_qty(text)):
            continue
        tries += 1
        pad = max(2, int((box[3] - box[1]) * 0.3))

        def priced(t):
            return explicit_qty(t) and bool(names.match(split_qty(t)[0], cut_ok=True))
        t, _tb, _how = R.read_one(img, (box[0] - pad, box[1] - pad, box[2] + pad * 4, box[3] + pad), kind="book-line",
                                  want=priced, ocr=ocr)
        if t and priced(t):
            out[k] = (t, box)
    return out


# ================================================================ where the list is
# The remnant's reward book opens at the left of the game (seen on a 2000x1125 screenshot, Nov 2026:
# reward lines at x 44-560, y 110-740). The game scales its UI with the window's HEIGHT and anchors this panel to the
# left, so the area is kept in units of the game's height from its top-left corner - right for any resolution or
# aspect ratio (16:9, 21:9 ...), the same way the Delirium and Ritual watchers find their spot.
AREA = (0.02, 0.10, 0.53, 0.66)   # x0, y0, x1, y1 in game heights
PARCHMENT = 0.35                  # share of the area that must look like the book's light parchment before reading
UNTITLED_ROWS = 2                 # 3.3.0: reward lines ("1x Swift Alloy") that stand in for a title OCR can't read
SOLO_PARCHMENT = 0.55             # r122 owner: "1x Divine Orb" alone was not read. A book with one reward line
#                                   counts when the parchment fills most of the area, as an open book does
TITLE_MIN = 0.65                  # 2.129.0: the "Runeshape Combinations" title's match (the book 1.0, other screens <0.45)
TITLE_AREA = (0.05, 0.04, 0.55, 0.22)   # 2.129.1: where the title is looked for (game heights from the top-left) - its
#                                         own place: a learned reading area may start inside the title (the log)


TITLE_KEY = "remnant_title"              # gameart.screen_look: the book's title as this PC's screen showed it


def has_title(img, game_h):
    """2.129.0 (feedback: a map's sandy ground showed the runeshape list): the book's own title, "Runeshape
    Combinations", is in the picture (PIL, TITLE_AREA's grab). 3.1 (no game pictures ship): learned on this PC - the
    first time OCR reads "Runeshape" there, that piece of your screen is kept (gameart.screen_look). No OpenCV: True
    (as before - the parchment alone decides)."""
    return title_score(img, game_h) >= TITLE_MIN


def title_score(img, game_h):
    """How well the learned title matches anywhere in the picture (0 .. 1; 1.0 = no OpenCV). Not learned yet: OCR
    looks for the word and, found, keeps it (1.0)."""
    try:
        import cv2
        import numpy as np
        from . import gameart as GA
    except Exception:
        return 1.0
    try:
        a = cv2.cvtColor(np.asarray(img.convert("RGB")), cv2.COLOR_RGB2GRAY)
        if GA.screen_look(TITLE_KEY) is not None:
            return GA.match_look(a, TITLE_KEY, game_h)[0]
        box = GA.find_word(img, ("runeshape", "combinations", "runeshap", "combinat"))   # (script font: part of a word)
        if box is None:
            return 0.0
        p = max(2, int(round(4 * game_h / 1440.0)))
        GA.keep_screen_look(TITLE_KEY, a[max(0, box[1] - p):box[3] + p, max(0, box[0] - p):box[2] + p], game_h)
        return 1.0
    except Exception:
        buglog.caught()
        return 0.0


def reading_area(learned):
    """2.130.0 (feedback: no price on Greater Charging Rune or Greater Ward Rune - the book's last two lines): an
    area learned by the old key (before 2.119.0) can be shorter than a long book - the area read is now the learned
    one and AREA together, so every line of the book is read."""
    if not learned or len(learned) != 4:
        return AREA
    return (min(learned[0], AREA[0]), min(learned[1], AREA[1]), max(learned[2], AREA[2]), max(learned[3], AREA[3]))


def area_rect(area, rect):
    """Area in game heights from the top-left -> screen pixels (left, top, right, bottom), kept inside the game."""
    l_, t, r, b = rect
    h = b - t
    return (int(l_ + area[0] * h), int(t + area[1] * h), min(r, int(l_ + area[2] * h)), min(b, int(t + area[3] * h)))


def shift(lines, dx, dy):
    """OCR lines of a cut-out -> the same lines in the whole game window's pixels."""
    return [(t, (b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy)) for t, b in lines]


def parchment_share(img):
    """How much of the area looks like the reward book's light, warm parchment (0-1), from a tiny thumbnail - cheap
    enough to check every look, so text is only read when the book is likely open."""
    px = list(img.convert("RGB").resize((40, 40)).getdata())
    hit = sum(1 for r, g, b in px if (r > 150 and g > 135 and b > 100 and 0 <= r - b < 80) or dim_parchment(r, g, b))
    return hit / len(px)


def dim_parchment(r, g, b):
    """r221 owner, A121: a book whose parchment is a dim, gray brown, its middle pixel 109, 100, 82 in red, green, blue, was 19-26%
    parchment by the light test and never read. Warm, red over green over blue, a little warmer than gray stone.
    Its screen: 70-81% with this; the map ground beside it and the sekhemas screens: 18% at most."""
    return r >= 95 and g >= 85 and b >= 65 and r >= g >= b and 15 <= r - b < 60


def thumb(img):
    return img.convert("L").resize((48, 32)).tobytes()


def changed(a, b, tol=6.0):
    """Two small gray thumbnails (bytes) differ enough to read again."""
    if a is None or b is None or len(a) != len(b):
        return True
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a) > tol


# ================================================================ the picture and the OCR (Windows)
def ocr_available():
    """'' when Windows' OCR can be used, else why not. Linux: Tesseract (ocrengine.py decides the engine)."""
    if sys.platform != "win32":
        from . import ocrengine
        return ocrengine.problem()
    try:
        from winrt.windows.media.ocr import OcrEngine  # noqa: F401
    except Exception:
        return "Windows' OCR text reader isn't part of this build"
    try:
        return "" if _engine() is not None else "no OCR language: add English in Windows Settings > Language"
    except Exception as e:
        return f"Windows' text reader didn't start ({e.__class__.__name__})"


_ENGINE = [None]
# 3.4.1 owner: True once a reader was made without English (Windows had no English text reader, so the app fell back to
# the Windows language and reads the game's English text poorly). The app shows the steps to add English (app.py).
NOT_ENGLISH = [False]

# 2.128.1 (feedback: the tags should show in screenshots, screen share and streams, like the overlay): the tags and
# the runeshape list are no longer left out of captures, so the watchers would see them - they paint over where
# their own windows are before reading. OWN[key] = [(left, top, right, bottom) on screen] (set by the app's thread).
OWN = {}


def mask_own(img, origin, keys=("remnant",)):
    """A PIL picture of the screen whose top-left is `origin` -> the same with the helper's own windows painted over
    in the picture's middle color (so they read as nothing: no text, the parchment's share about the same)."""
    from . import screenread as SR
    rects = [SR.to_screen(r) for k in keys for r in list(OWN.get(k) or ())]   # (the app's pixels -> the picture's)
    if not rects:
        return img
    from PIL import ImageDraw, ImageStat
    img = img.copy()
    col = tuple(int(v) for v in ImageStat.Stat(img.convert("RGB")).median)
    d = ImageDraw.Draw(img)
    ox, oy = origin
    for l_, t, r, b in rects:
        if r > ox and b > oy and l_ < ox + img.width and t < oy + img.height:
            d.rectangle((l_ - ox - 2, t - oy - 2, r - ox + 2, b - oy + 2), fill=col)
    return img


def log(line):
    """2.127.0 (feedback: tags 10 s late, twice): the watcher's own log - when a book shows, each read (how long,
    how many lines and priced rewards) and when the tags go up - in remnant/remnant_log.txt in the data folder.
    Only what's on the reward list; nothing about you."""
    try:
        from .config import P
        d = P("remnant")
        os.makedirs(d, exist_ok=True)
        f = os.path.join(d, "remnant_log.txt")
        if os.path.exists(f) and os.path.getsize(f) > 300_000:
            os.replace(f, os.path.join(d, "remnant_log.old.txt"))
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {line}\n")
    except Exception:
        buglog.caught()


def _engine():
    if _ENGINE[0] is not None:                  # 2.127.0: made once (it was made for every read)
        return _ENGINE[0]
    _ENGINE[0] = _engine_new()
    return _ENGINE[0]


def _engine_new():
    from winrt.windows.media.ocr import OcrEngine
    try:
        from winrt.windows.globalization import Language
        eng = OcrEngine.try_create_from_language(Language("en-US"))
        if eng is not None:
            return eng
    except Exception:
        buglog.caught()
    eng = OcrEngine.try_create_from_user_profile_languages()
    if eng is not None:
        NOT_ENGLISH[0] = True
    return eng


_OCR_LOCK = threading.Lock()
_OCR_ERRS = set()
# 2.138.3 (feedback: a ritual gave no alert while the altar's tooltip was on screen, and the Fast
# Beacon Read missed crystals): one read that never came back stopped every later look in that map. A read now gives up
# after READ_SECS (its reader is dropped, a new one is made next time) and waiting for the reader after WAIT_SECS.
READ_SECS = 8.0
WAIT_SECS = 10.0


def ocr(img):
    """PIL image -> [(line text, (x0, y0, x1, y1) in the image's pixels)] with Windows.Media.Ocr.
    2.136.2 (feedback: the crystal count never changed - its log: an OSError in the Temple Console read): one read at
    a time (two readers on two threads shared one engine), and a failed read is tried once more with a fresh engine."""
    if sys.platform != "win32":
        return _ocr_linux(img)
    eng, lock = _ENGINE, _OCR_LOCK
    if not lock.acquire(timeout=WAIT_SECS):
        _said("busy", "another read held the text reader over %d s - this look skipped" % WAIT_SECS)
        raise OcrStuck("busy")
    try:
        try:
            return _ocr(img, eng)
        except OcrStuck:
            eng[0] = None                                # (a fresh reader next time)
            _said("slow", "a read took over %d s - a new reader is made" % READ_SECS)
            raise
        except OSError as e:
            code = getattr(e, "winerror", None) or getattr(e, "errno", None)
            if code not in _OCR_ERRS:                    # the error's number only (no text: it could hold anything)
                _OCR_ERRS.add(code)
                buglog.debug("OCR", f"read failed (error {code}) - trying again with a new reader")
            eng[0] = None
            return _ocr(img, eng)
    finally:
        lock.release()


def _ocr_linux(img):
    """Linux: the same, with Tesseract (ocrengine.py) - one read at a time, given up after READ_SECS."""
    from . import ocrengine
    why = ocrengine.problem()
    if why:
        raise OcrUnavailable(why)
    if not _OCR_LOCK.acquire(timeout=WAIT_SECS):
        _said("busy", "another read held the text reader over %d s - this look skipped" % WAIT_SECS)
        raise OcrStuck("busy")
    try:
        return ocrengine.tesseract(img, timeout=READ_SECS)
    except ocrengine.Slow:
        _said("slow", "a read took over %d s" % READ_SECS)
        raise OcrStuck("slow")
    except OSError as e:
        code = getattr(e, "errno", None)
        if code not in _OCR_ERRS:
            _OCR_ERRS.add(code)
            buglog.debug("OCR", f"tesseract failed (error {code})")
        return []
    finally:
        _OCR_LOCK.release()


_SAID = {}


def _said(key, text, every=300):
    """Debug mode: one line, at most every few minutes."""
    now = time.time()
    if now - _SAID.get(key, 0.0) > every:
        _SAID[key] = now
        buglog.debug("OCR", text)


def _ocr(img, slot=None):
    try:
        import asyncio
        from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
        from winrt.windows.media.ocr import OcrEngine
        from winrt.windows.storage.streams import DataWriter
    except Exception as e:
        raise OcrUnavailable(f"Windows' text reader isn't part of this build ({e.__class__.__name__})")
    if slot is None or slot is _ENGINE:
        eng = _engine()
    else:
        if slot[0] is None:
            slot[0] = _engine_new()
        eng = slot[0]
    if eng is None:
        raise OcrUnavailable("no OCR language: add English in Windows Settings > Language")
    # game text is small and light on dark: bigger reads better, within what the engine takes
    try:
        cap = int(OcrEngine.max_image_dimension)
    except Exception:
        cap = 2600
    scale = min(2.0, cap / max(img.size))
    if abs(scale - 1) > 0.05:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))))
    r, g, b = img.convert("RGB").split()
    from PIL import Image
    bgra = Image.merge("RGBA", (b, g, r, Image.new("L", img.size, 255))).tobytes()
    dw = DataWriter()
    dw.write_bytes(bgra)
    bmp = SoftwareBitmap.create_copy_from_buffer(dw.detach_buffer(), BitmapPixelFormat.BGRA8, img.width, img.height,
                                                 BitmapAlphaMode.PREMULTIPLIED)

    async def read():
        return await eng.recognize_async(bmp)

    async def run():
        try:
            return await asyncio.wait_for(read(), READ_SECS)
        except asyncio.TimeoutError:
            raise OcrStuck("slow")
    res = asyncio.run(run())
    out = []
    for line in res.lines:
        rects = [w.bounding_rect for w in line.words]
        if not rects:
            continue
        x0, y0 = min(q.x for q in rects), min(q.y for q in rects)
        x1, y1 = max(q.x + q.width for q in rects), max(q.y + q.height for q in rects)
        out.append((line.text, tuple(int(v / scale) for v in (x0, y0, x1, y1))))
    return out


def selftest():
    """For CI on Windows: draw a line of text, read it back. -> what was read (or why it couldn't)."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (900, 120), (12, 10, 8))
    try:
        font = ImageFont.truetype("arial.ttf", 40)
    except Exception:
        font = ImageFont.load_default()
    ImageDraw.Draw(img).text((20, 30), "Orb of Alchemy x3", fill=(220, 210, 190), font=font)
    try:
        return " | ".join(t for t, _b in ocr(img))
    except OcrUnavailable as e:
        return f"unavailable: {e}"

