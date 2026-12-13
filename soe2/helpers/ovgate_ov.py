"""The Overlay waits for the game after a launch: soe2/core/ovgate.py decides, this side looks for the game's
window every few seconds and hands the answer to the windows on the Overlay.
GGG ToS: window titles and Client.txt only; nothing is read from the screen or sent to the game."""
import time

from .. import buglog
from ..core.ovgate import Gate

EVERY = 3                          # seconds between looks for the game's window


class OverlayGate:
    """Mixed into App. breach_tick calls ovgate_tick each second and ovgate_line for each Client.txt line."""

    def ovgate(self):
        g = getattr(self, "_ovgate", None)
        if g is None:
            g = self._ovgate = Gate()
        return g

    def ovgate_tick(self, is_open=None, now=None):
        now = time.time() if now is None else now
        if is_open is None:
            if now - getattr(self, "_ovgate_at", 0) < EVERY:
                return None
            self._ovgate_at = now
            from .. import overlay as OV
            is_open = OV.game_open(self.overlay.cfg.get("poe_title") or OV.POE_TITLE)
        if self.ovgate().game(is_open, log=getattr(self, "br_reader", None) is not None, now=now):
            buglog.debug("overlay", "waits for the game")
        self._ovgate_apply()
        return self.ovgate().open

    def ovgate_line(self, kind):
        if self.ovgate().line(kind):
            buglog.debug("overlay", f"shows: {kind}")
            self._ovgate_apply()

    def ovgate_release(self):
        """Client.txt is no longer followed: the Overlay never waits on it."""
        self.ovgate().open = True
        self._ovgate_apply()

    def _ovgate_apply(self):
        from .. import overlaywin as OW
        OW.GATE[0] = self.ovgate().open
