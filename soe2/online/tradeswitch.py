"""One switch for every install: the board can turn trade site requests off without a release (owner, 8 Dec 2026).

The trade site's search isn't a documented GGG API. If GGG ever asks tools to stop, the owner sets TRADE_OFF on the
board, and each app obeys the next time it hears from the board: the board says "off" or "on" in a header on answers
the app already asks for (prices from poe.ninja, the Calendar's events, patch notes). No new request, no new address.

What the app does with it:
  * off heard  -> net.call refuses every trade site request until "on" is heard. poe.ninja prices keep working.
  * on heard   -> requests work again.
  * nothing heard (the board can't be reached, an older board) -> nothing changes; a fresh start begins as on.
"""
import threading

HEADER = "X-SOE2-Trade"
OFF_TEXT = "Trade searches are switched off for now. poe.ninja prices still work."
_lock = threading.Lock()
_state = {"off": False, "heard": False}


def heard(headers):
    """A board answer's headers: take its word if it says one. Anything else is no word at all."""
    try:
        word = str((headers or {}).get(HEADER) or "").strip().lower()
    except (AttributeError, TypeError):
        return
    if word in ("off", "on"):
        with _lock:
            _state["off"], _state["heard"] = word == "off", True


def off():
    with _lock:
        return _state["off"]


def reset():
    """Back to the start-up state (tests)."""
    with _lock:
        _state["off"], _state["heard"] = False, False
