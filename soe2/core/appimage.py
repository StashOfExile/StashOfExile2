"""The Linux AppImage: which file is running, and swapping in a downloaded update.

An AppImage's runtime mounts the app read-only under a new /tmp/.mount_* folder at each start and sets two
variables: APPIMAGE, the full path of the .AppImage file, and APPDIR, the mount point. sys.executable then lies in
the mount, so anything that must outlive this run or be written uses the .AppImage file and its folder instead.

  running_file(frozen, exe, env)   -> the .AppImage file's path, or None when this run is not from one
  install(new, target)             -> None when the new file replaced target, else the OSError's text

No tkinter here."""
import os
import stat
import sys

ASSET_END = "-x86_64.appimage"         # the release file's name ends this way, compared in lower case
NEW_END = ".new"                       # the download sits next to the .AppImage file until it is swapped in


def running_file(frozen=None, exe=None, env=None):
    """The .AppImage file this run started from. Only for the built app, and only when sys.executable sits inside
    the APPDIR mount: an APPIMAGE variable left over from another AppImage that started us never counts."""
    frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    env = os.environ if env is None else env
    exe = exe or sys.executable
    path, mount = env.get("APPIMAGE") or "", env.get("APPDIR") or ""
    if not (frozen and path and mount and os.path.isfile(path)):
        return None
    mount = os.path.abspath(mount)
    try:
        inside = os.path.commonpath([mount, os.path.abspath(exe)]) == mount
    except ValueError:
        return None
    if not inside:
        return None
    return os.path.abspath(path)


def download_path(target):
    """Where the update downloads to: next to the .AppImage file, so the swap is a rename on the same disk."""
    return target + NEW_END


def install(new, target):
    """Mark the downloaded file runnable, then rename it over the .AppImage file. The running copy keeps working:
    its mount holds the old file open until the app closes."""
    try:
        mode = os.stat(new).st_mode
        os.chmod(new, mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        os.replace(new, target)
    except OSError as e:
        return f"{type(e).__name__}: {e.strerror or e}"
    return None
