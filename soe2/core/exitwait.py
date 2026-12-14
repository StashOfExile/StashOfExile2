"""The app's last step after its window closes (owner, 14 Dec 2026: 3.4.6 stayed running for 15 hours after Quit).

Python ends a program only when every thread it didn't mark daemon has ended. The tray icon's library, pystray, runs
its message loop on such a thread (pystray 0.19.5 _win32.py line 131). On 11 Dec that loop was still waiting after
"app closed normally": the window was gone, the process stayed, and the hang report wrote every minute.

finish() gives those threads WAIT seconds to end on their own, then ends the process either way.

  lingering(threads)        -> names of the live non-daemon threads, the main thread left out
  finish(wait, now, exit_)  -> the names still alive when it gave up; then exit_(0)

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


def finish(wait=WAIT, threads=None, exit_=os._exit, note=None):
    """note(names): told which threads were still running, for the app's log."""
    end = time.monotonic() + wait
    left = lingering(threads)
    while left and time.monotonic() < end:
        time.sleep(0.05)
        left = lingering(threads)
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
