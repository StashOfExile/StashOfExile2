"""A82, owner 22 Dec 2026: what Report a Bug and Suggest a Feature or Improvement send to the community board, which
posts it in our Discord forum as B-n or S-n. No tkinter here.

The board's board/src/discordpost.js checks every field again; the sizes here match it."""
import re

KINDS = {"bug": "B", "idea": "S"}
TEXT_MIN, TEXT_MAX = 10, 1500          # the board's TEXT_MIN and TEXT_MAX
LOG_LINES = 120                        # the newest lines sent; the board keeps what fits one Discord message
LOG_LINE_MAX = 160

_CODE = re.compile(r"^([BS])-(\d{1,7})$")
POST_BASE = "https://discord.com/channels/"   # the browser opens a post here, after a click
_POST = re.compile("^" + re.escape(POST_BASE) + r"\d{5,25}/\d{5,25}$")
_HEAD = re.compile(r"^--- \d{4}-\d\d-\d\d \d\d:\d\d:\d\d  v\S{1,15}  \[\w{1,10}\]")
_FRAME = re.compile(r"^\s*(?:[\w.<>-]{1,40}:[\w<>.-]{1,60}:\d{1,6}|File \"[^\"\n]*\", line \d+,? in [\w<>.]+)\s*$")
_TYPE = re.compile(r"^[A-Za-z_][\w.]{0,60}$")


def ready(text):
    """True when text is long enough to send and not over the board's limit."""
    n = len(str(text or "").strip())
    return TEXT_MIN <= n <= TEXT_MAX


def log_lines(diag):
    """buglog.diagnostics() text -> the lines it carries in the shape of an entry header, a code place or an error
    type, newest first, at most LOG_LINES. Headings, fences and anything else are left out."""
    out = []
    for ln in str(diag or "").splitlines():
        ln = ln.rstrip()
        if len(ln) > LOG_LINE_MAX or not ln.strip():
            continue
        if _HEAD.match(ln) or _FRAME.match(ln) or _TYPE.match(ln.strip()):
            out.append(ln)
        if len(out) >= LOG_LINES:
            break
    return out


def body(kind, text, cid, version, os_name, logs=None):
    """The request body. logs: a list of log lines, only for a bug report whose Add my logs tick is on."""
    b = {"kind": kind, "text": str(text or "").strip(), "cid": cid, "v": str(version), "os": str(os_name or "")}
    if kind == "bug" and logs is not None:
        b["logs"] = list(logs)
    return b


def reply(kind, data):
    """The board's answer -> (code, post link). code is None unless it is this kind's letter and a number; the
    link is "" unless it is a Discord post address."""
    if not isinstance(data, dict):
        return None, ""
    m = _CODE.match(str(data.get("code") or ""))
    if not m or m.group(1) != KINDS.get(kind):
        return None, ""
    url = str(data.get("url") or "")
    return m.group(0), url if _POST.match(url) else ""
