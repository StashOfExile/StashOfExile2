"""Speed numbers in the app's log, only while Debug mode is on (A141, plan in R-A131). Milliseconds and counts, never an
item's text, a window's title or a key. It only measures: nothing here reads the game or starts a timer that does.

  start         imports, the app built and its window shown, each from the first line of the program
  price card    from the price check key's press until the card has drawn
  resize        a drag on a window's edge: how many steps and how long each took"""
import time

from .. import buglog

_START = {}
MAX_STEPS = 2000


def start(t0):
    """t0: time.perf_counter() on the program's first line."""
    _START.clear()
    _START["t0"] = t0


def mark(what):
    """A step of the start: "imports", then "built", then "shown", which writes the line. Each counts once."""
    if "t0" not in _START or what in _START:
        return
    _START[what] = time.perf_counter() - _START["t0"]
    if what == "shown":
        buglog.debug("speed: start", ", ".join(f"{k} {round(_START[k] * 1000)} ms" for k in ("imports", "built", "shown")
                                               if k in _START))


def card_drawn(widget, pressed):
    """Once Tk has nothing left to draw: how long since the key was pressed, time.time()."""
    if buglog.debug_on():
        widget.after_idle(lambda: buglog.debug("speed: price card", f"drawn +{round((time.time() - pressed) * 1000)} ms"))


def step(times, began):
    """Keep one resize step's time in the list a window holds for its drag."""
    if len(times) < MAX_STEPS:
        times.append(time.perf_counter() - began)


def resized(times, mode):
    """The drag ended: one line, and the list starts empty again."""
    if len(times) > 1:
        t = sorted(x * 1000 for x in times)
        buglog.debug("speed: resize", f"{len(t)} steps, middle {t[len(t) // 2]:.0f} ms, slowest 5% "
                                      f"{t[int(len(t) * .95)]:.0f} ms, longest {t[-1]:.0f} ms, mode {mode}")
    times.clear()
