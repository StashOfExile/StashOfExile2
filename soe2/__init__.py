"""StashOfExile2 - the app's code, one module per part (see the launcher for the version history)."""
import os as _os

__version__ = "3.4.14"
# A160, before numpy loads: one thread for its matrices. With one a core they wait on each other while the game runs: a
# guild tab took a minute and every core was busy. On a free PC one thread is as fast.
_os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
