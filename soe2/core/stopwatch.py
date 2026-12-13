"""The Overlay's Stopwatch: start, stop, carry on, reset. No tkinter; the window is soe2/helpers/stopwatch_ov.py."""
import time


class Stopwatch:
    """Time adds up only while it runs. clock: a function giving seconds, time.monotonic by default."""

    def __init__(self, clock=None):
        self.clock = clock or time.monotonic
        self.total, self.since = 0.0, None

    @property
    def running(self):
        return self.since is not None

    def elapsed(self):
        run = max(0.0, self.clock() - self.since) if self.running else 0.0
        return self.total + run

    def toggle(self):
        """Start when stopped, stop when running. -> running now."""
        if self.running:
            self.total, self.since = self.elapsed(), None
        else:
            self.since = self.clock()
        return self.running

    def reset(self):
        self.total, self.since = 0.0, None


def fmt(secs):
    """0:12.5, 12:03.0, 1:01:02.3: tenths always, hours only past one."""
    try:
        tenths = max(0, int(float(secs) * 10))
    except (TypeError, ValueError):
        tenths = 0
    s, t = divmod(tenths, 10)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}.{t}" if h else f"{m}:{s:02d}.{t}"
