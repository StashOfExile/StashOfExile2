"""The Overlay waits for the game: after the game starts it stays hidden until the first "You have joined global
chat channel" line in Client.txt, or the first zone change if that line never comes. No tkinter; the app side is
soe2/helpers/ovgate_ov.py. A game already running when the app starts is left alone, and so is a PC where the
log isn't followed: the Overlay never waits on a line it can't read."""

OPENERS = ("chat_join", "area")
LIMIT = 10 * 60                    # fail soft: a log that never says so, such as the wrong Client.txt, frees it then


class Gate:
    def __init__(self):
        self.open, self.running, self.closed_at = True, None, None

    def game(self, running, log=True, now=0.0):
        """The game's window was looked for. -> True when this closed the gate: a launch, seen with the log followed."""
        was, self.running = self.running, bool(running)
        if not self.running or not log:
            self.open = True
            return False
        if was is False and self.open:
            self.open, self.closed_at = False, now
            return True
        if not self.open and self.closed_at is not None and now - self.closed_at >= LIMIT:
            self.open = True
        return False

    def line(self, kind):
        """A Client.txt line. -> True when it opened the gate."""
        if not self.open and kind in OPENERS:
            self.open = True
            return True
        return False
