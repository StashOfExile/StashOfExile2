"""A downloaded update waits here until the app starts. Owner, 24 Dec 2026: "caused two players to die during mapping
because it updated, restart, and then blocked them": nothing installs while the app runs, only at its next start, before
its window opens, or when the player presses Restart to update.

  save(folder, name, tag)          the checked download, noted with its own checksum
  waiting(folder, version)         -> its tag, or None: no file, an older version, or a file that changed
  start(folder, version, old, ...) at the app's start: hands over to the new version -> True, and the caller ends
  drop(folder)                     forgets it and deletes the file
  swapping(folder)                 -> is the new version taking this copy's place right now?
  failed(folder)                   -> the tag that was given up: only the player's own click fetches it again
  others(name)                     -> how many other copies of the app run: with one open, nothing installs

No tkinter, no network."""
import hashlib
import json
import os
import sys
import time

NOTE = "StashOfExile2_update.json"
TRIES = 2                                     # an update that didn't take twice is given up, never tried for ever
SWAP_SECS = 150                               # updates.finish_update is done or has given up by then


def _sum(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def _read(folder):
    try:
        with open(os.path.join(folder, NOTE), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or os.path.basename(str(d.get("file") or "")) != d.get("file") or not d.get("tag"):
        return None
    return d


def _write(folder, d):
    tmp = os.path.join(folder, NOTE + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(tmp, os.path.join(folder, NOTE))


def save(folder, name, tag):
    _write(folder, {"file": name, "tag": str(tag), "sha256": _sum(os.path.join(folder, name)), "tries": 0})


def drop(folder):
    d = _read(folder)
    for name in ([d["file"]] if d else []) + [NOTE]:
        try:
            os.remove(os.path.join(folder, name))
        except OSError:
            pass


def waiting(folder, version, check=True):
    from ..updates import is_newer
    d = _read(folder)
    if d is None or not is_newer(d["tag"], version):
        return None
    path = os.path.join(folder, d["file"])
    try:
        if not os.path.isfile(path) or check and _sum(path) != d.get("sha256"):
            return None
    except OSError:
        return None
    return d["tag"]


def failed(folder):
    return (_read(folder) or {}).get("failed")


def swapping(folder, running=None):
    """A second start while the new version swaps itself in must not open: the swap would end it as a leftover, and
    the app would come back over the game."""
    d = _read(folder) or {}
    age = time.time() - float(d.get("at") or 0)
    if not 0 <= age < SWAP_SECS:
        return False
    return age < 5 or bool(others(d["file"]) if running is None else running)


def begin(folder):
    """Noted just before the new version is started: one more try, and when."""
    d = _read(folder)
    if d:
        _write(folder, dict(d, tries=int(d.get("tries") or 0) + 1, at=time.time()))


def start(folder, version, old, popen=None, others_now=None, running=None):
    """The new version takes this copy's place and starts it again: updates.finish_update."""
    d = _read(folder)
    if d is None or d.get("failed"):
        return False
    if swapping(folder, running):
        return True                           # the first start is doing it; it opens the app
    if (others(os.path.basename(old)) if others_now is None else others_now):
        return False                          # a copy is open, over the game maybe: it is left alone, and so is the file
    if waiting(folder, version) is None:
        drop(folder)
        return False
    if int(d.get("tries") or 0) >= TRIES:
        drop(folder)
        _write(folder, {"file": d["file"], "tag": d["tag"], "failed": d["tag"]})
        return False
    import subprocess
    from ..updates import clean_env
    try:
        begin(folder)
        (popen or subprocess.Popen)([os.path.join(folder, d["file"]), "--finish-update", old], close_fds=True, env=clean_env())
    except OSError:                           # the virus scanner still holds it, or the folder can't be written
        try:
            _write(folder, d)                 # (nothing started, so the next start is no second one)
        except OSError:
            pass
        return False
    return True


def others(name):
    """The one-file app is two processes, a small one that starts the real one: neither counts."""
    if sys.platform != "win32":
        return 0
    import ctypes
    from ctypes import wintypes

    class ProcessRow(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
                    ("szExeFile", wintypes.WCHAR * 260)]
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    for fn in (k.Process32FirstW, k.Process32NextW):
        fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessRow)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    snap = k.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == wintypes.HANDLE(-1).value:
        return 0
    e, seen = ProcessRow(), []
    e.dwSize = ctypes.sizeof(ProcessRow)
    try:
        more = k.Process32FirstW(snap, ctypes.byref(e))
        while more:
            seen.append((e.th32ProcessID, e.th32ParentProcessID, e.szExeFile))
            more = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return count(seen, name, os.getpid())


def count(seen, name, me):
    """seen: (id, parent id, exe name) of every process. -> the copies of name that aren't this one or its starter."""
    mine = {me} | {p for i, p, _n in seen if i == me}
    return sum(1 for i, _p, n in seen if n.lower() == name.lower() and i not in mine)
