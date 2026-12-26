"""Checking GitHub Releases for a new version and downloading it.

Part of StashOfExile2. Split out of the single-file app in 1.37 (see the launcher's VERSION HISTORY)."""

import os
import re
import requests
import sys

from . import buglog
from .config import APP_UA


# ------------------------------------------------------------------ updates (GitHub Releases)
REPO = "StashOfExile/StashOfExile2"


RELEASE_URL = f"https://api.github.com/repos/{REPO}/releases/latest"      # GitHub's "latest": full releases only


FROZEN = bool(getattr(sys, "frozen", False))       # True when running as the built .exe
# The Linux build: 3.0.5 on, its StashOfExile2-<version>-linux.tar.gz is on the same full release as the Windows exe
# (release.yml builds both). Before that it had its own pre-releases, v<version>-linux-preview - still read, so a
# Linux build from then finds the first full release. The Windows app reads releases/latest and takes the .exe.
LINUX_TAG = "-linux-preview"
LINUX_URL = f"https://api.github.com/repos/{REPO}/releases?per_page=30"


def linux_build():
    return FROZEN and sys.platform.startswith("linux")


_VER = re.compile(r"^\s*[vV]?\s*(\d+)(?:\.(\d+))?(?:\.(\d+))?\s*[-_. ]?\s*"
                  r"(?:(alpha|beta|rc|pre|a|b)\s*[-_. ]?\s*(\d*))?", re.I)
_PRE_RANK = {"alpha": 0, "a": 0, "pre": 0, "beta": 1, "b": 1, "rc": 2}


def vtuple(text):
    """A version you can compare: '1.28' < '2.0.0-beta.3' < '2.0.0-beta.10' < '2.0.0-rc.1' < '2.0.0' < '2.0.1'.
    A beta sorts before the release it leads to. 2.0.0 (beta 23): every way a tag may be written is read the same -
    'v2.0.0-beta.17', '2.0-beta17', '2.0 beta 17', 'v2.0b17' - the old reader took the 17 of '2.0b17' as the patch
    number (2.0.17), so an old beta looked newer than beta 22."""
    m = _VER.match(str(text))
    if not m:
        return (0, 0, 0, 9, 0)
    nums = tuple(int(m.group(i) or 0) for i in (1, 2, 3))
    if m.group(4):
        return nums + (_PRE_RANK[m.group(4).lower()], int(m.group(5) or 0))
    return nums + (9, 0)


def is_newer(tag, current):
    """Only ever offer a version that is really newer than the one running (never go backwards)."""
    return vtuple(tag) > vtuple(current)


def pick_asset(rel, frozen=None, image=None):
    """The file to download from a release: the .exe when we are an exe, else a .py (or the .exe if none).
    On Linux, an AppImage install takes the AppImage and a tar.gz install the tar.gz."""
    frozen = FROZEN if frozen is None else frozen
    assets = [a for a in rel.get("assets", []) if a.get("browser_download_url", "").startswith(f"https://github.com/{REPO}/")]
    exe = [a for a in assets if a.get("name", "").lower().endswith(".exe")
           and "setup" not in a.get("name", "").lower()]      # 3.0.6: the installer is for people, not the updater
    if sys.platform != "win32":                      # 2.10.0: never an .exe on Linux / macOS
        exe = []
    exe.sort(key=lambda a: not a.get("name", "").lower().startswith("stashofexile2"))   # 2.0: not the Delirium helper
    py = [a for a in assets if a.get("name", "").lower().endswith(".py")]
    kit = [a for a in assets if a.get("name", "").lower().endswith(".zip")]
    order = exe + kit + py if frozen else kit + exe + py
    if sys.platform.startswith("linux") and frozen:  # the Linux build: only its own kind of file
        end = linux_end(image)
        order = [a for a in assets if a.get("name", "").lower().endswith(end)]
    return order[0] if order else None


def appimage(image=None):
    """The .AppImage file this run started from, or None. image: a test's stand-in, False for none."""
    if image is not None:
        return image or None
    from .core.appimage import running_file
    return running_file()


def linux_end(image=None):
    """How the Linux download's name ends: the AppImage for an AppImage install, else the tar.gz."""
    from .core.appimage import ASSET_END
    return ASSET_END if appimage(image) else "-linux.tar.gz"


LATER = {"on": False}             # GitHub said 403 or 429: no more update checks until the app starts again


def _later(r):
    """A 403 or 429 from GitHub is its rate limit: check again after the next app start, and say nothing."""
    if r.status_code in (403, 429):
        LATER["on"] = True
    return LATER["on"]


def latest_release():
    """-> ("ok", release dict) / ("none", msg) / ("error", msg). One small public request; nothing is sent about you.
    2.143.0: full releases only (each is built and tested locally first; no previews)."""
    if LATER["on"]:
        return "later", ""
    if linux_build():
        return latest_linux()
    try:
        r = requests.get(RELEASE_URL, headers={"Accept": "application/vnd.github+json", "User-Agent": APP_UA}, timeout=20)
    except Exception as e:
        return "error", f"Could not reach GitHub ({e}). Check your internet."
    if _later(r):
        return "later", ""
    if r.status_code == 404:
        return "none", "No release has been published yet."
    if r.status_code != 200:
        return "error", f"GitHub answered {r.status_code}."
    try:
        return "ok", r.json()
    except Exception:
        return "error", "GitHub's answer could not be read."


def _has_linux(r, image=None):
    end = linux_end(image)
    return any(str(a.get("name", "")).lower().endswith(end) for a in r.get("assets") or [])


def newest_linux(releases, image=None):
    """The newest release a Linux build can update from: a full release with the -linux.tar.gz on it (3.0.5 on), or
    an old v<version>-linux-preview - or None. Never a draft, never another pre-release."""
    rels = [r for r in releases or [] if isinstance(r, dict) and not r.get("draft")
            and ((str(r.get("tag_name", "")).endswith(LINUX_TAG) and not appimage(image))
                 or (not r.get("prerelease") and _has_linux(r, image)))]
    return max(rels, key=lambda r: vtuple(r.get("tag_name", "")), default=None)


def latest_linux():
    """The Linux build's check: the newest release with a Linux download (one small public request)."""
    if LATER["on"]:
        return "later", ""
    try:
        r = requests.get(LINUX_URL, headers={"Accept": "application/vnd.github+json", "User-Agent": APP_UA}, timeout=20)
    except Exception as e:
        return "error", f"Could not reach GitHub ({e}). Check your internet."
    if _later(r):
        return "later", ""
    if r.status_code != 200:
        return "error", f"GitHub answered {r.status_code}."
    try:
        rel = newest_linux(r.json())
    except Exception:
        return "error", "GitHub's answer could not be read."
    return ("ok", rel) if rel else ("none", "No Linux build has been published yet.")


NO_CHECKSUM = "it has no checksum to check it against"


def has_checksum(asset):
    """True when GitHub lists a sha256 digest for the file: only then is it downloaded and installed."""
    return str((asset or {}).get("digest") or "").lower().startswith("sha256:")


# n20261214k, 14 Dec: a disk too full to hold the update, or to unpack the one-file app at its next start, leaves a
# player with an app that fails before any of our code runs. The update checks first and downloads nothing when short.
# Words OK'd by the owner, 14 Dec 2026.
SPACE_SHORT = "Not enough free disk space for the update: {need} MB needed on {where}, {free} MB free. Free some space, then try again."
DOWNLOAD_ROOM = 2         # the update file and the copy over the old app, in the app's folder
UNPACK_ROOM = 3           # the one-file app unpacks itself into the temp folder at every start: about 3 times its size


def _disk_usage(path):
    import shutil
    return shutil.disk_usage(path)


def space_short(asset, dest, temp=None, usage=None):
    """None when there's room for this update, else {need, free, where} in whole MB. A disk that can't be read
    never blocks the update: the download's own checks still run."""
    import tempfile
    usage = usage or _disk_usage
    size = int((asset or {}).get("size") or 0)
    if size <= 0:
        return None
    mb = 1 << 20
    want = [(os.path.dirname(os.path.abspath(dest)), DOWNLOAD_ROOM * size)]
    if str((asset or {}).get("name") or dest).lower().endswith(".exe"):
        want.append((temp or tempfile.gettempdir(), UNPACK_ROOM * size))
    for where, need in want:
        where = os.path.normcase(os.path.abspath(where))
        try:
            free = usage(where).free
        except (OSError, ValueError):
            continue
        if free < need:
            return {"need": -(-need // mb), "free": free // mb, "where": where}
    return None


def download_asset(asset, dest, progress=None):
    """Download to dest, verify size, 'MZ' exe header and GitHub's sha256 checksum. -> (ok, message, verified)
    n20261214k: first, enough free disk space to download it and, for the exe, to unpack it at its next start."""
    import hashlib
    url = asset["browser_download_url"]
    if not url.startswith(f"https://github.com/{REPO}/"):
        return False, "The download address is not from the project's GitHub page.", False
    short = space_short(asset, dest)
    if short:
        return False, SPACE_SHORT.format(**short), False
    h, got = hashlib.sha256(), 0
    try:
        with requests.get(url, headers={"User-Agent": APP_UA}, stream=True, timeout=30) as r:
            if r.status_code != 200:
                return False, f"Download failed (GitHub answered {r.status_code}).", False
            with open(dest, "wb") as f:
                for chunk in r.iter_content(1 << 16):
                    f.write(chunk)
                    h.update(chunk)
                    got += len(chunk)
                    if progress:
                        progress(got, asset.get("size", 0))
    except Exception as e:
        return False, f"Download failed: {e}", False
    bad = None
    if asset.get("size") and got != asset["size"]:
        bad = f"incomplete download ({got} of {asset['size']} bytes)"
    digest = str(asset.get("digest") or "")
    verified = digest.lower().startswith("sha256:")
    if not bad and not verified:
        bad = NO_CHECKSUM
    if not bad and verified and digest.split(":", 1)[1].lower() != h.hexdigest():
        bad = "the file does not match GitHub's checksum"
    if not bad and dest.lower().endswith(".exe"):
        with open(dest, "rb") as f:
            if f.read(2) != b"MZ":
                bad = "it is not a Windows program"
    if not bad and str(asset.get("name") or "").lower().endswith(".appimage"):
        with open(dest, "rb") as f:
            if f.read(4) != b"\x7fELF":
                bad = "it is not a Linux program"
    if bad:
        try:
            os.remove(dest)
        except OSError:
            pass
        return False, f"The downloaded file was rejected: {bad}.", False
    return True, "ok", verified


# A117, 21 Dec: the AppImage update. Drafts, waiting for the owner's OK on the words.
APPIMAGE_HOW = "The new version will replace this AppImage file. It opens the next time the app starts."
APPIMAGE_DONE = "The new version replaced {file}. It opens the next time the app starts."
APPIMAGE_FAILED = ("The new version was downloaded to:\n{new}\n\nbut could not replace {file}: {why}.\n"
                   "Close this program and replace the old file with it yourself.")


def appimage_dest(image=None):
    """Where an AppImage install saves its update, or None for any other install."""
    from .core.appimage import download_path
    image = appimage(image)
    return download_path(image) if image else None


def selftest_line(app_dir=None, image=None):
    """--selftest on Linux: can the update be saved where it downloads, and which file would an update check pick
    from a made-up release list. No network. -> one line for the build's smoke run."""
    from .config import APP_DIR
    dest = appimage_dest(image) or os.path.join(app_dir or APP_DIR, "StashOfExile2_selftest.tmp")
    try:
        with open(dest, "wb") as f:
            f.write(b"\x7fELF")
        os.remove(dest)
        ok = True
    except OSError:
        ok = False
    url = f"https://github.com/{REPO}/releases/download/v99.0.0/"
    names = ("StashOfExile2.exe", "StashOfExile2-99.0.0-linux.tar.gz", "StashOfExile2-99.0.0-x86_64.AppImage")
    fake = [{"tag_name": "v99.0.0", "assets": [{"name": n, "browser_download_url": url + n} for n in names]}]
    rel = newest_linux(fake, image)
    got = pick_asset(rel, frozen=True, image=image) if rel else None
    return (f"selftest: update saves={ok}, AppImage install={bool(appimage(image))}, "
            f"update picks {(got or {}).get('name')}")


UPDATE_NAME = "StashOfExile2_update.exe"
NO_WINDOW = 0x08000000                              # CREATE_NO_WINDOW


def clean_env():
    """For starting another copy of the one-file exe: it must unpack fresh, not reuse this copy's folder."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI_", "_MEIPASS"))}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def finish_update(old, me=None, tries=240, wait=0.5, run=None, popen=None, sleep=None):
    """2.29.1: the swap, done by the NEW exe itself - started as  StashOfExile2_update.exe --finish-update <old exe>.
    It has no window and runs no console commands (2.26.3's .bat waited with ping, and started detached every ping
    and move opened a console window of its own). It waits for the old exe to close, copies itself over it, starts
    it, and ends; the started app deletes StashOfExile2_update.exe. After 15 s it ends what's left of the old exe
    (a helper's inner process could keep the file in use); after 2 minutes it gives up, writes why to
    update_log.txt and starts the new version from where it is, so you still get it. -> 0 done / 1 gave up."""
    import shutil
    import subprocess
    import time
    me = me or sys.executable
    run, popen, sleep = run or subprocess.run, popen or subprocess.Popen, sleep or time.sleep
    image = os.path.basename(old)
    for i in range(tries):
        try:
            shutil.copyfile(me, old)
            break
        except OSError:
            if i == int(15 / wait) and image.lower() != os.path.basename(me).lower() and sys.platform == "win32":
                try:
                    run(["taskkill", "/f", "/t", "/im", image], capture_output=True, timeout=10, creationflags=NO_WINDOW)
                except Exception:
                    buglog.caught()
            sleep(wait)
    else:
        try:
            from .privacy import scrub                    # 2.89.3: paths hold your Windows user name
            with open(os.path.join(os.path.dirname(old), "update_log.txt"), "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} the update could not replace {scrub(old)} (still in use) - "
                        f"running the new version from {scrub(me)}\n")
        except OSError:
            pass
        popen([me, "--after-update"], env=clean_env(), close_fds=True)
        return 1
    popen([old, "--after-update"], env=clean_env(), close_fds=True)     # (it opens put away while the game runs)
    return 0


def cleanup_update(app_dir, me=None, tries=20, sleep=None):
    """At start-up: remove what an update left behind (the downloaded exe once it's been copied, and 2.26.3's
    StashOfExile2_update.bat). The finishing copy may still be closing, so it tries for a few seconds."""
    import time
    me = os.path.abspath(me or sys.executable)
    sleep = sleep or time.sleep
    from .config import APP_VERSION
    from .core import readyupdate
    if readyupdate.waiting(app_dir, APP_VERSION):         # a checked download waits for the next start: it stays
        return True
    left = [os.path.join(app_dir, n) for n in (UPDATE_NAME, readyupdate.NOTE, "StashOfExile2_update.bat")]
    if is_newer(readyupdate.failed(app_dir) or "", APP_VERSION):        # given up: remembered, so it isn't fetched again
        left.pop(1)
    left = [p for p in left if os.path.exists(p) and os.path.abspath(p) != me]
    for _ in range(tries):
        for p in list(left):
            try:
                os.remove(p)
                left.remove(p)
            except OSError:
                pass
        if not left:
            return True
        sleep(0.5)
    return False


INSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{4A06F3CE-701E-4E4F-BA95-0CF8D0630828}_is1"


def installed(exe=None):
    """3.0.6: True when this copy came from Setup-StashOfExile2 (installer/installed.txt lies next to the exe)."""
    exe = exe or sys.executable
    return FROZEN and os.path.exists(os.path.join(os.path.dirname(os.path.abspath(exe)), "installed.txt"))


def note_installed_version(version, exe=None):
    """3.0.6: an installed copy updates itself like the portable one (it swaps its own exe), so the version shown in
    Settings > Apps is set here, once it runs - the installer's own entry, current user only. -> True when written."""
    if sys.platform != "win32" or not installed(exe):
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, INSTALL_KEY, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
            try:
                cur = winreg.QueryValueEx(k, "DisplayVersion")[0]
            except OSError:
                cur = None
            if cur != version:
                winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, version)
                winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, "StashOfExile2")
        return True
    except OSError:
        return False
    except Exception:
        buglog.caught()
        return False
