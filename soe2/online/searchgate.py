"""One Search press, one search: how every Search button looks while its search runs or the trade site makes it wait.

Every button or key that starts a trade search follows one rule: while that search runs, the button is gray and
says SEARCHING, and another press does nothing, so nothing is sent and nothing is queued. While the app's own pacing
holds the search back, or the trade site blocks searches, a line beside the button counts the wait down once a
second. This only stops extra presses and says why the wait is there; the rate rules stay in net.Limiter, untouched.

No tkinter here: soe2/ui/searchbtn.py paints the buttons from look()."""

import math

SEARCHING = "Searching…"
WAIT_LINE = "Please wait {n} s: the trade site allows only so many searches a minute."
WAIT_LINE_LONG = "Please wait {m}:{s:02d}: the trade site allows only so many searches a minute."


def wait_line(secs):
    """d66 A: seconds up to a minute, minutes and seconds past it, like 9:52."""
    if not secs:
        return ""
    return WAIT_LINE.format(n=secs) if secs <= 60 else WAIT_LINE_LONG.format(m=secs // 60, s=secs % 60)


def wait_secs(busy, st):
    """Whole seconds to show in the wait line, or 0. A block counts for every button; the app's own pacing only for
    a button whose search is the one waiting."""
    blocked = float(st.get("blocked") or 0)
    if blocked > 0:
        return int(math.ceil(blocked))
    wait = float(st.get("wait") or 0)
    if busy and wait > 0:
        return int(math.ceil(wait))
    return 0


def look(busy, st, word, busy_word=True):
    """busy: this button's search is waiting or running. st: net.LIMITER.state(). word: the button's usual text.
    busy_word False keeps the usual text on a second button of the same item, Broaden Search beside Search again.
    -> (text, enabled, wait line or "")."""
    secs = wait_secs(busy, st)
    text = SEARCHING if busy and busy_word else word
    enabled = not busy and float(st.get("blocked") or 0) <= 0
    return text, enabled, wait_line(secs)


def may_start(busy):
    """A press starts a search only when that item's search isn't already waiting or running."""
    return not busy
