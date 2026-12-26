"""3.3.0 owner: the app's one sound (soe2/sounds/app_sound.wav, made for the app by Aeske). Every place that plays a
sound plays this one; each place keeps its own on/off switch. A finished price check can play a file of yours. Never blocks: it plays in the background."""
import os
import shutil
import subprocess
import sys

from . import buglog
from .config import RESOURCE_DIR

FILE = "app_sound.wav"


def path():
    p = os.path.join(RESOURCE_DIR, "soe2", "sounds", FILE)
    if not os.path.exists(p):                            # (from source: next to this file)
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sounds", FILE)
    return p


def play_price(root=None):
    """A finished price check: your own sound where you picked one, else the app's."""
    from .core import ownsound
    play(root, ownsound.path() if ownsound.have() else None)


def play(root=None, own=None):
    """Play the sound. root: a Tk window to beep with when the file or a player is missing. own: another file."""
    p = own or path()
    try:
        if sys.platform == "win32":
            import winsound
            if os.path.exists(p):
                winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            else:
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            return
        player = next((x for x in ("paplay", "aplay", "pw-play") if shutil.which(x)), None)
        if player and os.path.exists(p):
            subprocess.Popen([player, p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif root is not None:
            root.bell()
    except Exception:
        buglog.caught()
