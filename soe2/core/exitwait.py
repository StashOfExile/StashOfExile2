"""The app's last step after its window closes. Owner, 14 Dec 2026: 3.4.6 stayed running for 15 hours after Quit.

Python ends a program only when every thread it didn't mark daemon has ended. The tray icon's library, pystray, runs
its message loop on such a thread: pystray 0.19.5, _win32.py line 131. On 11 Dec that loop was still waiting after
"app closed normally": the window was gone, the process stayed, and the hang report wrote every minute.

finish() first runs the last saves, then gives those threads, and any thread named in must, WAIT seconds to end on
their own, then ends the process either way. Owner, 14 Dec: settings, the log and the board batch are saved before
the process ends. A board batch that didn't finish in time keeps its data on this PC and goes with the next start.

  lingering(threads)        -> names of the live non-daemon threads, the main thread left out
  finish(wait, saves, must, exit_, note) -> the names still alive when it gave up; then exit_(0)

No tkinter here."""
import os
import sys
import threading
import time

WAIT = 3.0                       # seconds the app's own threads get to end after the window closes


def lingering(threads=None):
    main = threading.main_thread()
    got = threading.enumerate() if threads is None else threads
    return [t.name for t in got if t is not main and t.is_alive() and not t.daemon]


def _alive(threads, must):
    names = lingering(threads)
    names += [t.name for t in must if t is not None and t.is_alive() and t.name not in names]
    return names


def finish(wait=WAIT, threads=None, exit_=os._exit, note=None, saves=(), must=()):
    """saves: calls run first, in order; one that fails doesn't stop the rest. must: threads waited for even when
    they are daemon threads, such as the board batch. note(names): told which threads were still running."""
    for save in saves:
        try:
            save()
        except Exception:                    # the next save still runs, and the process still ends
            pass
    end = time.monotonic() + wait
    left = _alive(threads, must)
    while left and time.monotonic() < end:
        time.sleep(0.05)
        left = _alive(threads, must)
    if left and note is not None:
        try:
            note(left)
        except Exception:                    # the log is a nice-to-have here; ending the process is not
            pass
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream is not None:
                stream.flush()
        except (OSError, ValueError):
            pass
    exit_(0)
    return left
