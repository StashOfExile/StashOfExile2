"""2.102.0 Stash scan (beta) - count currency by looking at the open stash tab, instead of Ctrl+C on every stack.

Wealth › Scan stash (beta) opens a small card over the game: "Open your Currency tab" - [Start reading]. The app
takes one picture of the game, finds the stash panel, checks it's that tab, then reads each fixed slot: empty or
not, and the stack number in its top-left corner. You check the numbers before they're saved (Wealth › Counted by
hand), tab by tab.
  * Only looks: no keys, no clicks, nothing sent to the game (like the Expedition and Ritual watchers).
  * The picture stays in memory for the read and is dropped. Nothing is saved, logged or sent - counts stay on this PC
    like every Wealth number.
  * Layouts: stashlayouts.py (Currency, Abyss, Delirium, Breach › Catalysts, Expedition, Ritual, Essence, Fragments › Fragments,
    3.0.6: Socketables' five pages). Wildcard slots, shards and the crafting hole are skipped.
How it reads:
  1. The panel: the slot frames of each known tab, drawn as boxes, are matched against the picture's edges (left 60%
     of the game, at ~720 px high so every size costs the same). The best tab + spot + size wins.
  2. A slot is filled when its dark-blue backing shows (an empty slot is gray with a faint ghost icon).
  3. The number: digit shapes (GLYPHS, white with a black outline, taken from 1440p shots) are matched along the
     slot's top edge; the longest run of well-matched digits side by side, on one baseline, is the stack size.
Needs OpenCV + numpy (the app ships both for the Expedition watcher)."""
import base64

from .stashlayouts import ORDER, PANEL, TABS, tab_title

WORK_H = 720            # match the panel at this height (any game size costs the same)
SIZES = (0.94, 0.97, 1.0, 1.03, 1.06)      # UI scale wiggle around game height / 1440
FOUND_SCORE = 0.12      # a panel's edge match: real tabs ~0.2-0.28; no stash open ~0.0-0.08
OTHER_TAB_BY = 0.01     # another tab must beat the one you were asked to open by this much to say "that's X"
DIGIT_CUT, DIGIT_BASE = 0.45, 0.60      # a digit's match must reach CUT; each one adds (score - BASE) to a run
SURE = 0.2              # 2.114.2: a slot with no backing showing counts only with a number this clear (a digit 0.8+)
TIE = 0.0               # 2.114.2: a longer run this close to the best wins (a faint second digit)
DIGIT_SIZES = tuple(round(0.84 + 0.02 * i, 2) for i in range(12))   # 3.0.4: digit size against the panel's: 0.84-1.06
NEAR = (0.97, 1.0, 1.03)    # 3.0.4: each slot is read at these sizes around the tab's, the clearest run wins
FILLED_SHARE = 0.06     # share of a slot's inside that is the dark-blue backing -> it holds something

# Digit shapes at 1440p: (width, height, bytes) - a "white minus outline" map, 0..255 = -1..1. Made from the stack
# numbers of the four reference tabs (tools/stash_glyphs.py); no picture of a stash ships with the app.
GLYPHS = {
    "0": (13, 19, ("GyAgIBoWDAsLCxYPCTY7JiEgHBMNEBkpHyAsMioWAAAAAAAXOi4oJTUFAP//////AAxSMCoQAP////////8AJF8gAP//lQAA"
               "AP///wBcAL///wA7TQDm//8ALwD//5UASlAxAP//vwAA//8AQUE+TwD///8AAP//ADpARkoA////AAD//4AAQlNdAP///wAA"
               "///mAFpWUwD//5UAAP///wBOXz8A//8AXwC///+AAFMA5v//AJFBAP///wAAlf//ADVsciEA////////ACx2d1ZUNACAv78A"
               "AEF3bntWZ21aAAAAXYBpdn1rWWNoZ4R8clNucHWIhg==")),
    "1": (7, 19, ("AAAAAAAAAAAAAAABBQUAAAEZISEDABkhx///AAC///f//wADp96n//8AAwAAAP//AAUFBwD//wAJBwcA//8ADQoKAP//ABAN"
               "DQD//wASDQsA//8AFA8eAP//ABAYLAD//wAGHCgA//8QCyItAN7ebxcgMw0MDQ4VHDY6S0BREyc8QktWTg==")),
    "2": (10, 19, ("AAYGBgEAAAABCwAGBgYBAAABCwsACxYWFhYWBgsDAIv//fn//xYBBAD//9Kv6f//FAwA6ekAAAD//+gAAAAACRsA///2AA4Q"
               "ERocC///iAINDBciAIv/+QAiDRQfGA3//68AMxYeFgCe/+kALjMXGggW/+kAHjIrEQoW/+kADDwvLQ0W//8WFhYWFhsA////"
               "//////8AAOnp6enp6enpAAcLCwkKDRANCx4xSkhHRUU+S1JVPjxCSzpGSlBaZw==")),
    "3": (10, 19, ("AAABBQYFCQUTEwMFBQcHCwkIERMEBgkJCQkJDhMcBZn//v3//wkRHoD//924+v//ABd79vYAAHv//wAlAAAAEwAJ//8AJg8S"
               "Ew8J///2AC0LFgoI////BQAhEBUS3fb//4QFIRgbGAUC9v//hAAaIywwHAD///8AEicpLCwA////AB4zMjQnBf//+gAfOScs"
               "AIT//3sFJR0HCQn///YDQQYJwv//9vYFKGeQ9vb29gUIJ2NjCQkJCQkrR1BeWg==")),
    "4": (12, 19, ("CgsKCgIAAAAAAAAACgsLCgIAAAAAAAUKCgsRCgUAFBQPCx8WChQaCgoU//+/ACANDBQUDgr///+/ACcnGhQbAIn///+/ADwt"
               "HRooEv/r//+/AFIOECQA5/8A//+/AEkfExkU/+sA//+/AFMqEAD//wAA//+/AExBCxT/6wAA//+/AFNAAP//FBQU///EFBQ1"
               "C/////////////cAievr6+vr///664kKCAoKFAoA//+/AApONUI1T14A//+/AG1JKShJVGYA//+/AFAzLTVRWmwA6+uxAFlG"
               "OU9lgGQcAAAAMlxE")),
    "5": (10, 19, ("DhERCg8MEAsGCAgIDQ0RCAsUHRkGESIiIiIiIiIRAIj////////dEAC//93d3d3dBxoAyP8ADwkLCCBBAP//AC0nJEhISwD/"
               "/yIiIh8rVVMR3d3x///pIilcLhERgd3///8RQDNIOREH3f//kAAgQEA8LQD///8AFEc+Uj8A////ACE9Vl0aGf//3QwvTkxH"
               "AMj//wBJOjgUIiL//90GUScio///7t0DNWIc3d3d3W4IO2x5IQADAwEIQWByaw==")),
    "6": (12, 19, ("AAABAwAAAAAAAAAAGCMbBwD/////vwANJhkHAP///////+YAHRMA////AAAAAOYAGQD///8AHD4qIgAkEgD//5UAJiozLkA9"
               "AYD//wAAAAAAACA/AL//////////5gA6AP///+YAAP///5UAAP///wAQBQD///8AAP///wAhOgD///8AAP///wAmRgC///8A"
               "AID//wAjOQD///8AEgD///8AAAD//4AAMADm//+VAJX//wBZTCEA////////ADOGSyooAAC/vwAASGN4MzpZTxsAABdeTEhm"
               "Uz5SPT1FOSk2OD+F")),
    "7": (11, 19, ("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAIAL///////////wAAAP//////////AAAAAIC/v7///4AAAAAAAAAA"
               "AP//AA8AAAcKCgD//5UAHQcMFBQGAP//ACInChAUCgDm//8AMDEPGRIiAP//ACY7MB0PFgCA//8ALyoiERUxAP//ABAnNjEJ"
               "JRoA//8ALTpVUAooAP//lQBMZndRChAA//8ARmpeSEQbAP///wBWTEVBUSQA//8AJ087NVNRPQ4AAB9LNzc6RU4=")),
    "8": (12, 19, ("AAAAAAAAAAAACw4XAAAAgP////8AAg4QDgDm////////AAIYGAD//wAAAP///wAOAJX//wAcAL///wAjCID//78AAOb/gAAo"
               "DgD////mAP//ACYOHhAA/////+YAJi4qJB8AgP////8AAD8cHACV////////gAAvAQD//wAAv////wAxAP//lQA0AL///5UA"
               "AP//AAA+IAD//78AAP//5gAxCQD//wA8AID//4AAAP///wBMDgDm////////ADFMOTUAAL+/lQAANkw8NUE2IwAAADdocWpB"
               "OD8xMElMQjtTb01T")),
    "9": (12, 19, ("AAAAAAAAABQQHUU6AAAAAAAAECYmQVg3AAAAAAAAAAAAMFtQAAAAgP////+VADRdAQCV//+/////lQBQEAD//wAAAP///wA+"
               "AP///wAzAID//4AAAP///wBJPgD//+YAAP///wA0MwD///8AAP///wAfJwD///8AAL///5UAAAD///8AGgD///////////8A"
               "NBAAlf//lQD//78AMEAyAAAAAID//wA+OzYpUFs6AP///wAwAIAAAAAAlf//gAA3AP///7//////ADA9IQD//////5UALT5I"
               "MCQAAAAAAAA/Sj05")),
    # 2.114.2: stacks over 9,999 show as "12.2K" (the user's Expedition tab: 12,239 Verisium)
    "K": (13, 19, "AP///wAcSAD///8AAAD///8AAACA//8AAAAA////AAAA//8AAAAAAP///wAA//8AAAAAAAD///8A//8AAAAAAAAA//////8AABcAAAAAAP//////gAAXgCAAAAD///////8AAByAAAAA////gP///wATV4ANAP///wDm///mAFVbgAD///8AAP///4AAUQQA////AAAA////AAAvAP///wAAAL////8AAAD///8AAAAA/////wYAAAAAAAAAAAAAAAAAAAAAAAAAACJmNS8iSAAAAAAAAAaAdwBPgIAAAAAAAAAiU2qAZCpkAAAACABMYmaAgCQAAA=="),
    ".": (5, 19, "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAASAAAAAL44AABWkgAARhJCAM4CAgIDIgHWAgCQAAABCAP//vwAA////AAAAvwAAgFMAgICAgICAgKqAgICAioCAgIA="),
}
_G = {}


def available():
    """'' when the scan can run here, else why not."""
    try:
        import cv2  # noqa: F401
        import numpy  # noqa: F401
    except Exception:
        return "needs OpenCV: pip install opencv-python numpy"
    return ""


def _np():
    import cv2
    import numpy as np
    return cv2, np


def _glyphs():
    if not _G:
        cv2, np = _np()
        for d, (w, h, b) in GLYPHS.items():
            a = np.frombuffer(base64.b64decode(b), np.uint8).reshape(h, w).astype(np.float32)
            _G[d] = a / 127.5 - 1.0
    return _G


def feature(bgr):
    """White strokes -> +1, the dark outline -> -1, everything else ~0 (so a bright icon behind barely matters)."""
    cv2, np = _np()
    f = bgr.astype(np.float32)
    lo, hi = f.min(axis=2), f.max(axis=2)
    white = np.clip((lo - 150) / 60, 0, 1) * np.clip(1 - (hi - lo - 30) / 40, 0, 1)   # 2.114.2: neutral white only -
    return white - np.clip((110 - hi) / 60, 0, 1)            # an essence's pink / red glow behind the number isn't ink


def _outline(tab, k, w):
    """The tab's slot boxes drawn as thin outlines, at size k (game h / 1440) times work scale w."""
    cv2, np = _np()
    n = max(8, round(PANEL * k * w))
    t = np.zeros((n, n), np.float32)
    boxes = [r for _name, r in TABS[tab]["slots"]] + list(TABS[tab].get("marks") or ())   # 3.0.6: + page buttons
    for x, y, sw, sh in boxes:
        cv2.rectangle(t, (round(x * k * w), round(y * k * w)), (round((x + sw) * k * w), round((y + sh) * k * w)),
                      1.0, 1)
    return t


def _edges(bgr, w):
    cv2, np = _np()
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    if w != 1.0:
        g = cv2.resize(g, None, fx=w, fy=w, interpolation=cv2.INTER_AREA)
    e = cv2.Canny(g, 40, 120).astype(np.float32) / 255.0
    return cv2.dilate(e, np.ones((2, 2), np.uint8))


def locate(bgr, game_h, tabs=None, sizes=SIZES):
    """The stash panel in a game picture -> {"tab", "score", "scores": {tab: best}, "k", "x", "y"} or None.
    2.114.2: a tab's edge match is weighed by how many of its slots hold something at that spot - the Essence tab's
    dense grid of 82 slots matched every panel's edges a little, so the edges alone took Expedition for Essence.
    "score" stays the plain edge match (is a stash there at all); "scores" are the weighed ones (which tab)."""
    cv2, np = _np()
    w = WORK_H / float(game_h)
    left = bgr[:, :max(1, min(bgr.shape[1], int(game_h * 1.07)))]      # (the panel is at the left edge: 0.6 of a
    #                                                  16:9 width = 1.07 heights - not of an ultrawide's width)
    e = _edges(left, w)
    k0 = game_h / 1440.0
    per = {}
    for tab in (tabs or ORDER):
        for f in sizes:
            k = k0 * f
            t = _outline(tab, k, w)
            if t.shape[0] >= e.shape[0] or t.shape[1] >= e.shape[1]:
                continue
            m = cv2.matchTemplate(e, t, cv2.TM_CCORR_NORMED)
            _mn, v, _l, loc = cv2.minMaxLoc(m)
            v = float(v)
            if tab not in per or v > per[tab]["score"]:
                per[tab] = {"tab": tab, "score": v, "k": k, "x": round(loc[0] / w), "y": round(loc[1] / w)}
    if not per:
        return None
    scores = {}
    for tab, p in per.items():
        slots = TABS[tab]["slots"]
        n = sum(1 for _n, (x, y, sw, sh) in slots
                if filled(bgr, (p["x"] + round(x * p["k"]), p["y"] + round(y * p["k"]), round(sw * p["k"]),
                                round(sh * p["k"]))))
        scores[tab] = p["score"] * (0.5 + 0.5 * n / max(1, len(slots)))
    best = dict(per[max(scores, key=scores.get)])
    best["scores"], best["spots"] = scores, per
    best["weighed"] = scores[best["tab"]]
    return best


def _settle(bgr, tab, p, reach=8):
    """A160: locate() works on a small picture, so its place is up to 5 px off, and then the 1 on a single essence was cut
    and the tab "couldn't be found". The same place again, to the pixel, on the full picture round it."""
    cv2, _numpy = _np()
    t = _outline(tab, p["k"], 1.0)
    x0, y0 = max(0, p["x"] - reach), max(0, p["y"] - reach)
    e = _edges(bgr[y0:y0 + t.shape[0] + 2 * reach, x0:x0 + t.shape[1] + 2 * reach], 1.0)
    if e.shape[0] < t.shape[0] or e.shape[1] < t.shape[1]:
        return p
    at = cv2.minMaxLoc(cv2.matchTemplate(e, t, cv2.TM_CCORR_NORMED))[3]
    return dict(p, x=x0 + at[0], y=y0 + at[1])


def filled(bgr, rect):
    """Does this slot hold something? (its dark-blue backing shows)"""
    cv2, np = _np()
    x, y, w, h = rect
    p = max(2, w // 10)
    sub = bgr[y + p:y + h - p, x + p:x + w - p].astype(np.int16)
    if sub.size == 0:
        return False
    b, g, r = sub[..., 0], sub[..., 1], sub[..., 2]
    navy = (b > r + 12) & (b > g + 8) & (b < 140) & (r < 70)
    return float(navy.mean()) >= FILLED_SHARE


INK_MIN = 40            # 3.0.6: white pixels in a slot's number corner at 1440p - real stacks 46+, empty slots 0-34


def number_ink(bgr, rect):
    """How many white (number) pixels a slot's top-left corner holds - an empty slot's faint picture has none."""
    _cv2, np = _np()
    x, y, w, h = rect
    c = bgr[max(0, y):y + int(h * 0.38), max(0, x):x + int(w * 0.62)].astype(np.int16)
    if not c.size:
        return 0
    return int(((c.min(2) > 175) & ((c.max(2) - c.min(2)) < 45)).sum())


def read_number(bgr, rect, k, sure=0.0):
    """The stack number in a slot's top-left corner -> int or None. sure: the run must score at least this (2.114.2:
    for a slot whose backing doesn't show)."""
    return _value(_read_near(bgr, rect, k, sure)[1])


def _read_near(bgr, rect, k, sure=0.0):
    """The clearest run at NEAR sizes around k -> (score, text)."""
    return max((_read_run(bgr, rect, k * g, sure) for g in NEAR), key=lambda x: (x[0], len(x[1])))


def digit_scale(bgr, rects, k):
    """3.0.4 (feedback, Hyprland at ~1275 px high: 21 essences missed, 668 read as 1): away from 1440p the game
    draws stack numbers at a slightly different size than the panel. The digit size that reads this tab's numbers best
    (the sum of each slot's run score, up to 16 filled slots) -> the k to read numbers with."""
    if not rects:
        return k
    best = (-1.0, k)
    for f in DIGIT_SIZES:
        tot = sum(max(0.0, _read_near(bgr, r, k * f)[0]) for r in rects[:16])
        if tot > best[0] + 1e-6:
            best = (tot, k * f)
    return best[1]


def _read_run(bgr, rect, k, sure=0.0):
    """-> (score, text) of the best stack-number run in the slot's corner ((sure, "") when none)."""
    cv2, np = _np()
    x, y, w, _h = rect
    pad = max(2, round(4 * k))
    x0, y0 = max(0, x - pad), max(0, y - pad)
    band = feature(bgr[y0:y + round(26 * k), x0:x + round(64 * k)])
    cands, drawn = [], {}
    for d, g in _glyphs().items():
        gw, gh = max(3, round(g.shape[1] * k)), max(5, round(g.shape[0] * k))
        if gh > band.shape[0] or gw > band.shape[1]:
            return sure, ""
        t = drawn[d] = cv2.resize(g, (gw, gh), interpolation=cv2.INTER_AREA)
        m = cv2.matchTemplate(band, t, cv2.TM_CCOEFF_NORMED)
        col, ys = m.max(axis=0), m.argmax(axis=0)
        for i in range(len(col)):
            if col[i] >= DIGIT_CUT and col[i] == col[max(0, i - 2):i + 3].max():
                cands.append((i, d, float(col[i]), gw, int(ys[i]) + gh))
    cands.sort()
    first = round(14 * k) + (x - x0)
    run, step = {}, {}
    for i, (cx, d, s, gw, base) in enumerate(cands):
        here = (s - DIGIT_BASE, d) if cx <= first and _could_be(d) else None
        here_step = None
        for j in range(i):
            px, _pd, _ps, pw, pb = cands[j]
            near = pw - round(4 * k) <= cx - px <= pw + round(2 * k)
            if j in run and near and abs(pb - base) <= max(1, round(1.5 * k)) and _could_be(run[j][1] + d):
                add = s - DIGIT_BASE
                # 3.0.6 (owner's scan: 131 Orbs of Annulment read as 13): a digit drawn over white art loses its
                # outline and matches faintly. One that sits exactly where the next digit goes - the run's own
                # spacing, on its baseline - doesn't count against the run (it can't make it win alone).
                # Its strokes must be white (A157: gold art after a 23 read as 237).
                if add < 0 and j in step and abs((cx - px) - step[j]) <= max(1, round(k)) and abs(pb - base) <= 1 \
                        and _white(band, drawn[d], cx, base):
                    add = 0.0
                v = run[j][0] + add
                if here is None or v > here[0]:
                    here, here_step = (v, run[j][1] + d), cx - px
        if here:
            run[i] = here
            if here_step is not None:
                step[i] = here_step
    return best_valid(run, sure)


FAINT_WHITE = .6         # A157: a faint digit's strokes that are white: real ones .75 to 1, art .31 to .48


def _white(band, digit, x, base):
    """Is the picture white where this digit has its strokes?"""
    at = band[base - digit.shape[0]:base, x:x + digit.shape[1]]
    on = digit[:at.shape[0], :at.shape[1]] > .4
    return bool(on.any()) and float((at[on] > .3).mean()) >= FAINT_WHITE


def _could_be(txt):
    """2.114.2: can a stack size start like this? (digits, or "12.2K" on its way) - so a stray "." or "K" match
    never takes a run over."""
    import re
    return bool(re.fullmatch(r"\d+|\d{1,3}(\.\d?)?K?|\d{1,3}\.", txt))


def best_valid(run, sure=0.0):
    """The best-scoring run that reads as a stack size: digits, or (2.114.2) "12.2K" - a "." only before a K.
    -> (score, text)."""
    best = (sure, "")
    for v, txt in run.values():
        longer = len(txt) > len(best[1]) and v >= best[0] - TIE        # (about a tie: the longer one - "11"
        if (v > best[0] or longer) and _value(txt) is not None:            # whose second 1 scores just under par)
            best = (v, txt)
    return best


def _value(txt):
    """'4685' -> 4685, '12.2K' -> 12200 (the game rounds stacks over 9,999), else None."""
    import re
    if not txt:
        return None
    if re.fullmatch(r"\d+", txt):
        return int(txt)
    m = re.fullmatch(r"(\d{1,3})(?:\.(\d))?K", txt)
    if m:
        return int(m.group(1)) * 1000 + int(m.group(2) or 0) * 100
    return None


def read_tab(bgr, game_h, want, spot=None):
    """Read one tab you were asked to open. -> {"ok", "tab", "seen" (tab it looks like), "items": [(name, qty)],
    "unread": [names: filled but the number couldn't be read], "why", "placed": [(name, qty or None, its box)]}. spot: where locate() found it."""
    spot = spot or locate(bgr, game_h)
    if not spot or spot["score"] < FOUND_SCORE:
        from .core import stash_gate          # R-A122: a dim or washed-out screen, matched again evened out
        bgr, spot = stash_gate.rescue(bgr, game_h, spot)
    if not spot or spot["score"] < FOUND_SCORE:
        return {"ok": False, "tab": want, "seen": None, "items": [], "unread": [],
                "why": "Couldn't find the stash. Open it in game, on this tab, and try again."}
    mine = spot["scores"].get(want, 0.0)
    if spot["tab"] != want and spot["weighed"] - mine > OTHER_TAB_BY:
        return {"ok": False, "tab": want, "seen": spot["tab"], "items": [], "unread": [],
                "why": f"That looks like the {tab_title(spot['tab'])} tab. Open the {tab_title(want)} tab."}
    if spot["tab"] != want:                       # close call: redo the spot for the tab you named
        spot = locate(bgr, game_h, tabs=(want,), sizes=spot.get("sizes", SIZES))
    from .core import stash_gate
    bgr = stash_gate.even(bgr, spot)
    k, ox, oy = spot["k"], spot["x"], spot["y"]
    rects = [(ox + round(x * k), oy + round(y * k), round(w * k), round(h * k)) for _n, (x, y, w, h) in TABS[want]["slots"]]
    dk = digit_scale(bgr, [r for r in rects if filled(bgr, r)], k)
    items, unread, icons, pics, placed, wild_at = [], [], {}, {}, [], []
    for (name, (x, y, w, h)), r in zip(TABS[want]["slots"], rects):
        if filled(bgr, r) and w == h:              # 2.129.0: an item's look, for Favours prices (one-cell slots)
            pics[name] = bgr[r[1]:r[1] + r[3], r[0]:r[0] + r[2]].copy()
        if not filled(bgr, r):
            n = read_number(bgr, r, dk, sure=SURE)    # 2.114.2: an item that covers its whole slot (a Weathered
            if n:                                    # Crisis Fragment) hides the backing - a clear number still counts
                items.append((name, n))
                placed.append((name, n, r))
            continue
        n = read_number(bgr, r, dk)
        if n and number_ink(bgr, r) < INK_MIN / 4 * k * k:
            n = None                                 # (A157: an empty slot's faint blue rune: no white at all)
        if n:
            items.append((name, n))
        elif number_ink(bgr, r) >= INK_MIN * k * k:
            unread.append(name)
        else:
            continue                                 # 3.0.6: no number drawn at all - an empty slot's faint picture
            #                                          (Delirium, Breach, Essence tabs), not a stack to type in
        placed.append((name, n or None, r))
        icons[name] = _icon(bgr, r)
    # 2.114.3 (feedback: the 1193 divs in the wildcard slot were not counted): a wildcard slot holds anything -
    # what it holds is told by its picture, matched with the tab's own fixed slots in the same shot (Divine Orb's
    # overflow looks just like the Divine Orb slot); the rest are kept for the end of the scan (match_wild: every
    # tab read). The pictures stay in memory only.
    wild = []
    for x, y, w, h in TABS[want].get("wild") or ():
        r = (ox + round(x * k), oy + round(y * k), round(w * k), round(h * k))
        if not filled(bgr, r):
            continue
        n = read_number(bgr, r, dk)
        ic = _icon(bgr, r)
        name, _sc = _same_item(ic, icons)
        slot = bgr[r[1]:r[1] + r[3], r[0]:r[0] + r[2]].copy()
        if n and name is not None:
            items.append((name, n))
            placed.append((name, n, r))
        else:
            wild.append((n, ic, slot))
            wild_at.append(r)
    return {"ok": True, "tab": want, "seen": want, "items": items, "unread": unread, "why": "", "placed": placed, "wild_at": wild_at,
            "icons": icons, "wild": wild, "pics": pics}


def match_wild(wild, icons, keep=False, pics=None, by_pic=None):
    """Wildcard slots their own tab didn't match -> ([(name, count)], how many still unknown - or with keep, the
    unknown [(count, picture)] themselves, to be named), matched with every tab read in the scan. pics: filled with
    {name: the slot's whole picture} for each one matched (3.0.6: so Map Profit knows it in your inventory too).
    by_pic: slot picture (BGR) -> name or None - 3.0.6 (owner: any exchange item, nothing taught): Map Profit's
    picture naming (exchange icons, poe.ninja's art), for what no tab's slot looks like."""
    got, unknown = [], []
    for w in wild:
        n, ic = w[0], w[1]
        name, _sc = _same_item(ic, icons)
        if name is None and n and by_pic is not None and len(w) > 2 and w[2] is not None:
            try:
                name = by_pic(w[2])
            except Exception:
                name = None
        if n and name is not None:
            got.append((name, n))
            if pics is not None and len(w) > 2 and w[2] is not None:
                pics.setdefault(name, w[2])
        else:
            unknown.append((n, ic))
    return got, (unknown if keep else len(unknown))


ICONS_FILE = "stash_icons.json"     # 2.114.3: pictures of items you named in a wildcard slot (40 x 26, on this PC)


def learned_icons():
    """{name: picture} you've named before (Sacred Bloom ...) - an item's look, nothing about your stash. 3.1 (GGG
    ToS 7a): none ship with the app - a wildcard slot no tab's slot looks like is named by poe.ninja's picture of
    it (Map Profit's naming, stashscan_page.stash_scan_by_pic), then by you."""
    cv2, np = _np()
    from .config import load_json
    out = {}
    for name, b in (load_json(ICONS_FILE, {}) or {}).items():
        try:
            out[name] = np.frombuffer(base64.b64decode(b), np.uint8).reshape(26, 40, 3).astype(np.float32)
        except Exception:
            continue
    return out


def learn_icon(name, icon):
    """Remember what this item looks like (the wildcard you just named)."""
    if icon is None or not name:
        return
    cv2, np = _np()
    from .config import load_json, save_json
    d = load_json(ICONS_FILE, {}) or {}
    d[name] = base64.b64encode(np.clip(icon, 0, 255).astype(np.uint8).tobytes()).decode()
    save_json(ICONS_FILE, d)


WILD_MATCH = 0.75       # 2.114.3: a wildcard's picture must look this much like a fixed slot's (and clearly most)
WILD_TINT = 20          # 3.0.6: ... and be colored alike (the largest gap of the B, G, R averages; the owner's
#                         Vaal Blacksmith's Infuser vs Blacksmith's Whetstone: 31)


def _icon(bgr, rect):
    """A slot's picture without its number (the top third) - small, in color, for matching."""
    cv2, np = _np()
    x, y, w, h = rect
    sub = bgr[y + h // 3:y + h - max(2, h // 12), x + max(2, w // 12):x + w - max(2, w // 12)]
    if sub.size == 0:
        return None
    return cv2.resize(sub, (40, 26), interpolation=cv2.INTER_AREA).astype(np.float32)


def _same_item(icon, icons):
    """-> (the fixed slot's name it looks like, score) or (None, score). The other slot's middle is slid a few pixels
    over this one's picture (slots never line up to the pixel)."""
    cv2, np = _np()
    if icon is None:
        return None, 0.0
    scores = []
    tint = icon.reshape(-1, 3).mean(0)
    for name, ic in icons.items():
        if ic is None:
            continue
        if float(np.abs(ic.reshape(-1, 3).mean(0) - tint).max()) > WILD_TINT:
            continue                         # 3.0.6: same shape, other colors - a Vaal Blacksmith's Infuser isn't a
        #                                      Blacksmith's Whetstone (owner's scan: it was counted as one)
        v = float(cv2.matchTemplate(icon, ic[3:-3, 4:-4], cv2.TM_CCOEFF_NORMED).max())
        scores.append((v, name))
    if not scores:
        return None, 0.0
    scores.sort(reverse=True)
    best = scores[0]
    lead = best[0] - (scores[1][0] if len(scores) > 1 else 0.0)
    return (best[1], best[0]) if best[0] >= WILD_MATCH and lead >= 0.05 else (None, best[0])


SURE_TAB = .18                                            # (a tab's frame this alike is one: other screens reach .155)
NOT_FOUND = "Couldn't find an open stash tab. Open one in the game and press again."


def _which_tab(bgr, pics):
    """The tab with fixed slots that shows -> (the picture to read it from, its spot as locate() gives it or None, whether a
    stash shows: "" for none, "empty", "held", or "known": a tab for sure, with nothing in it known). The frames of these
    tabs look much alike (a Currency tab: 0.161, the Runes tab on the same picture: 0.161), so what lies in the slots decides: most of it
    must be what this tab keeps there."""
    from . import anytab
    seen = locate(bgr, bgr.shape[0])
    if not seen or seen["score"] < FOUND_SCORE:
        from .core import stash_gate                      # (R-A122: a dim or washed-out screen, matched again evened out)
        bgr, seen = stash_gate.rescue(bgr, bgr.shape[0], seen)
    if not seen or seen["score"] < FOUND_SCORE:
        return bgr, None, ""
    best, h = (0, None), bgr.shape[0]
    spots = {tab: _settle(bgr, tab, p) for tab, p in seen["spots"].items()}
    for tab, p in spots.items():
        k = p["k"]
        slots = [(n, (p["x"] + round(x * k), p["y"] + round(y * k), round(w * k), round(h * k)))
                 for n, (x, y, w, h) in TABS[tab]["slots"]]
        held = [(n, r) for n, r in slots if filled(bgr, r)]
        # A158: the faint picture of an empty blue slot looks filled (his Essence tab: 22, and only 2 were). A stack
        # shows its number, so those decide; none with a number (Breachstones, logbooks): every one that looks filled
        held = [(n, r) for n, r in held if number_ink(bgr, r) >= INK_MIN * (h / 1440.0) ** 2] or held
        right, of = anytab.agrees(bgr, held, pics)
        if right > best[0] and (right >= .6 * of):
            best = (right, dict(p, scores=seen["scores"], weighed=seen["scores"][tab]))
    p = spots[seen["tab"]]                               # (nothing held on the tab it looks most like: an empty one)
    held = any(filled(bgr, r) and number_ink(bgr, r) >= INK_MIN / 2 for r in (
        (p["x"] + round(x * p["k"]), p["y"] + round(y * p["k"]), round(w * p["k"]), round(h_ * p["k"]))
        for _n, (x, y, w, h_) in TABS[seen["tab"]]["slots"]))
    if (held and not best[1]) and seen["scores"][seen["tab"]] >= SURE_TAB:
        return bgr, None, "known"                        # (A160: never "no stash is open" over one that is)
    return bgr, best[1], "held" if held or best[1] else "empty"


def read_any(bgr, pics, which=None):
    """Whatever stash tab shows (owner, 25 Dec 2026): a normal or quad tab's grid (anytab), else the tab with fixed slots
    it looks like; and the inventory beside it. A stash with nothing in it is "empty": True. -> {"ok", "why", "grids": [(kind, [anytab.Found])], "tab": read_tab's
    answer or None}"""
    from . import anytab
    h = bgr.shape[0]
    if h < 1000:                                          # (a small game window: read at twice the size)
        cv2, _np_ = _np()
        k = 1440.0 / h
        out = read_any(cv2.resize(bgr, (int(round(bgr.shape[1] * k)), 1440), interpolation=cv2.INTER_CUBIC), pics, which)

        def back(box):
            return tuple(int(round(v / k)) for v in box)
        out["grids"] = [(kind, [f._replace(box=back(f.box)) for f in got]) for kind, got in out["grids"]]
        if out["tab"]:
            out["tab"]["placed"] = [(n, q, back(box)) for n, q, box in out["tab"]["placed"]]
        return out
    grids = anytab.grids(bgr)
    out = {"ok": bool(grids), "why": "" if grids else NOT_FOUND, "tab": None,
           "grids": [(g.kind, anytab.read(bgr, g, pics, which)) for g in grids]}
    if any(g.kind in ("tab", "quad") for g in grids):
        return out
    bgr, spot, there = _which_tab(bgr, pics)
    res = read_tab(bgr, bgr.shape[0], spot["tab"], spot) if spot else None
    if res:
        if res["ok"]:
            left, res["wild"] = res["wild"], []
            for w, box in zip(left, res["wild_at"]):      # a slot that holds anything: named like a grid's cell
                got = anytab.read(bgr, anytab.Grid("wild", box[0], box[1], box[2], 1, 1), pics, which)
                f = got[0] if got else None
                if f is None or f.name is None:
                    res["wild"].append(w)
                    continue
                n = w[0] or (1 if f.count is None else f.count)
                (res["items"].append((f.name, n)) if n else res["unread"].append(f.name))
                res["placed"].append((f.name, n or None, box))
            out.update(ok=True, why="", tab=res)
    known = [r for _n, _q, r in res["placed"]] + res["wild_at"] if out["tab"] else []
    more = []
    for x, y, side in anytab.slots(bgr):                  # A157: slots the layout doesn't know, or a tab it doesn't
        if not any(abs(x - r[0]) < side / 2 and abs(y - r[1]) < side / 2 for r in known):
            more += [f for f in anytab.read(bgr, anytab.Grid("tab", x, y, side, 1, 1), pics, which) if f.name]
    if out["tab"]:
        for f in more:
            n = 1 if f.count is None else f.count
            (res["items"].append((f.name, n)) if n else res["unread"].append(f.name))
            res["placed"].append((f.name, n or None, f.box))
    elif len(more) >= (1 if there else 3):
        out.update(ok=True, why="", grids=[("tab", more)] + out["grids"])
    elif there == "empty" and not anytab.slots(bgr) or there == "known":
        out.update(ok=True, why="", empty=True)
    return out


def scan(rect, pics, which=None, purpose="Scan stash"):
    """Read the tab that shows from the press's one picture of the game (screenread: a Read Key press) - kept in memory
    only, then dropped. -> read_any's answer, or None when there's no picture for this press."""
    _cv2, np = _np()
    from . import screenread as SR
    pic = SR.capture(rect, purpose)
    if pic is None:
        return None
    bgr = np.ascontiguousarray(np.asarray(pic.convert("RGB"))[:, :, ::-1])
    try:
        return read_any(bgr, pics, which)
    finally:
        del bgr
