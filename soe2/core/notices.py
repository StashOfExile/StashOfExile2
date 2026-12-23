"""App notices: short news from the project, and the oldest version it still supports. No tkinter.

The file is data/notices.json on the project's main branch, with data/notices.json.sig beside it: an Ed25519
signature over the exact file bytes, written as hex. soe2/datasync.py fetches both in its once-a-day run and keeps
them only when the signature checks out with one of the two public keys below. Home and About read the kept copy at
the next start.

The file is data only: its keys are checked against a fixed list, a notice is plain text of at most 280 characters,
and its one optional link goes only to the project's GitHub or Discord, with a label the app picks. Anything else in
it means that notice, or the whole file, shows nothing; the miss is logged with its code place and error type only.

Signing is done on the owner's PC with tools/sign_notice.py. The private key never comes near the repo."""
import datetime
import json
import os
import re

from .. import buglog

# The owner's public keys, 64 hex characters each: the main one and an offline backup for rotation.
# tools/notice_keys.py makes the pairs on his PC and fills these in. Empty ones verify nothing, so nothing
# shows.
MAIN_KEY = "327da4b92e3c6cbdcd2f395adad3ac751aac703b6728fc7775d104a58e42d76f"
BACKUP_KEY = "61044a8a3036724a2400a0772fc12f4c69af1891d5c846301c245ca054bcc0e1"
PUBLIC_KEYS = (MAIN_KEY, BACKUP_KEY)

NAME, SIG = "notices.json", "notices.json.sig"
REMOTE = "data/" + NAME                                  # the path on main, read through datasync.RAW
MAX_BYTES = 16 * 1024
MAX_NOTICES = 3
MAX_TEXT = 280
TOP_KEYS = {"min_version", "notices"}
NOTICE_KEYS = {"id", "posted", "expires", "versions_below", "text", "link"}
GITHUB_PREFIX = "https://github.com/StashOfExile/StashOfExile2/"
DISCORD_INVITE = "https://discord.gg/VjghC8qVjJ"         # the permanent invite, the one place it is written in the app
DISCORD_LINKS = (DISCORD_INVITE,)
SEEN_KEY = "notices_seen"
SEEN_MAX = 50

_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_VERSION = re.compile(r"^\d{1,4}(?:\.\d{1,4}){0,3}$")
_MARKUP = re.compile(r"<\s*[a-zA-Z/!]|\*\S|\[[^\]]*\]\(")
_LINKY = re.compile(r"(?i)\b[a-z][a-z0-9+.\-]*://|\bwww\.|\b(?:javascript|data|file):")
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069]")
_cache = {}


class NoticeError(ValueError):
    """A notices file or one notice that is not the shape the app takes."""


def verify(blob, sig_text, keys=None):
    """True when sig_text, 128 hex characters, is a good signature of blob by one of the keys."""
    from nacl.exceptions import BadSignatureError
    from nacl.signing import VerifyKey
    try:
        sig = bytes.fromhex((sig_text.decode("ascii") if isinstance(sig_text, bytes) else str(sig_text)).strip())
    except (ValueError, UnicodeDecodeError) as e:
        raise NoticeError("signature is not hex") from e
    if len(sig) != 64:
        raise NoticeError("signature length")
    for key in (PUBLIC_KEYS if keys is None else keys):
        if not key or len(key) != 64:
            continue                                     # an empty placeholder never verifies
        try:
            VerifyKey(bytes.fromhex(key)).verify(blob, sig)
            return True
        except (BadSignatureError, ValueError):
            continue
    return False


def link_label(url):
    """The app's own label for a link it takes, or None for a link it doesn't."""
    if not isinstance(url, str) or len(url) > 300 or any(c.isspace() for c in url):
        return None
    if url.startswith(GITHUB_PREFIX) and ".." not in url and "@" not in url:
        return "GitHub"
    if url in DISCORD_LINKS:
        return "Discord"
    return None


def clean_text(text):
    """-> the plain text to show, or NoticeError. Control characters are dropped; an over-long text is refused,
    never cut."""
    if not isinstance(text, str):
        raise NoticeError("text type")
    if "\n" in text or "\r" in text:
        raise NoticeError("text has a new line")
    out = _CONTROL.sub("", text).strip()
    if not out:
        raise NoticeError("text empty")
    if len(out) > MAX_TEXT:
        raise NoticeError("text too long")
    if _MARKUP.search(out) or _LINKY.search(out):
        raise NoticeError("text has markup or a link")
    return out


def _day(value, key):
    if not isinstance(value, str) or not _DAY.match(value):
        raise NoticeError(key)
    try:
        return datetime.date.fromisoformat(value)
    except ValueError as e:
        raise NoticeError(key) from e


def _version(value, key):
    if not isinstance(value, str) or not _VERSION.match(value):
        raise NoticeError(key)
    return value


def older(version, than):
    """True when version is older than than."""
    from ..updates import vtuple
    return vtuple(version) < vtuple(than)


def clean_notice(n, version, today):
    """One notice as the app shows it: {id, posted, text, link, label}. None when it is not for this version or has
    expired. NoticeError when its shape is wrong."""
    if not isinstance(n, dict) or not set(n) <= NOTICE_KEYS:
        raise NoticeError("notice keys")
    nid = n.get("id")
    if not isinstance(nid, str) or not _ID.match(nid):
        raise NoticeError("id")
    posted = _day(n.get("posted"), "posted")
    expires = _day(n["expires"], "expires") if n.get("expires") is not None else None
    below = _version(n["versions_below"], "versions_below") if n.get("versions_below") is not None else None
    text = clean_text(n.get("text"))
    link, label = n.get("link"), None
    if link is not None:
        label = link_label(link)
        if label is None:
            raise NoticeError("link not allowed")
    if expires is not None and today > expires:
        return None
    if below is not None and not older(version, below):
        return None
    return {"id": nid, "posted": posted, "text": text, "link": link or "", "label": label or ""}


def parse(blob, version, today):
    """-> {"min_version": str or "", "notices": [clean notices]}. NoticeError when the file's shape is wrong; one bad
    notice is left out and logged, the rest still show."""
    if not isinstance(blob, (bytes, bytearray)) or len(blob) > MAX_BYTES:
        raise NoticeError("file size")
    try:
        data = json.loads(bytes(blob).decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise NoticeError("not json") from e
    if not isinstance(data, dict) or not set(data) <= TOP_KEYS:
        raise NoticeError("file keys")
    minv = _version(data["min_version"], "min_version") if data.get("min_version") is not None else ""
    raw = data.get("notices") or []
    if not isinstance(raw, list) or len(raw) > MAX_NOTICES:
        raise NoticeError("notices list")
    out, ids = [], set()
    for n in raw:
        try:
            c = clean_notice(n, version, today)
        except NoticeError:
            buglog.caught()
            continue
        if c and c["id"] not in ids:
            ids.add(c["id"])
            out.append(c)
    return {"min_version": minv, "notices": out}


EMPTY = {"min_version": "", "notices": []}


def read(blob, sig_text, keys=None, version=None, today=None):
    """The whole check: signature first, then shape. Never raises: any miss is logged and shows nothing."""
    from ..config import APP_VERSION
    try:
        if not blob or not sig_text or not verify(blob, sig_text, keys):
            raise NoticeError("signature")
        return parse(blob, version or APP_VERSION, today or datetime.date.today())
    except Exception:
        buglog.caught()
        return dict(EMPTY, notices=[])


def needs_update(board, version=None):
    """The oldest supported version, when this one is older than it; else ""."""
    from ..config import APP_VERSION
    minv = (board or {}).get("min_version") or ""
    try:
        return minv if minv and older(version or APP_VERSION, minv) else ""
    except Exception:
        buglog.caught()
        return ""


def unseen(board, settings):
    seen = set(settings.get(SEEN_KEY) or [])
    return [n for n in (board or {}).get("notices") or [] if n["id"] not in seen]


def mark_seen(nid, settings):
    seen = [s for s in (settings.get(SEEN_KEY) or []) if isinstance(s, str) and s != nid]
    settings[SEEN_KEY] = (seen + [nid])[-SEEN_MAX:]


def _paths():
    from ..config import P
    return P(NAME), P(SIG)


def take(blob, sig_text, keys=None):
    """Keep a downloaded file on this PC, only when it verifies and reads. -> True when kept."""
    if not blob or not sig_text or len(blob) > MAX_BYTES:
        return False
    try:
        if not verify(blob, sig_text, keys):
            return False
        json.loads(blob.decode("utf-8"))
    except Exception:
        buglog.caught()
        return False
    path, sig_path = _paths()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for p, data in ((sig_path, sig_text if isinstance(sig_text, bytes) else str(sig_text).encode("ascii")),
                    (path, blob)):
        with open(p + ".part", "wb") as f:
            f.write(data)
        os.replace(p + ".part", p)
    return True


def saved(keys=None):
    """The kept copy, read and checked once per run: a new file shows from the next start."""
    if "board" in _cache:
        return _cache["board"]
    board = dict(EMPTY, notices=[])
    path, sig_path = _paths()
    try:
        if os.path.isfile(path) and os.path.isfile(sig_path):
            with open(path, "rb") as f:
                blob = f.read(MAX_BYTES + 1)
            with open(sig_path, "rb") as f:
                sig = f.read(200)
            board = read(blob, sig, keys)
    except OSError:
        buglog.caught()
    _cache["board"] = board
    return board
