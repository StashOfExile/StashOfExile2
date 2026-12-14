"""Save logs, owner 14 Dec 2026: one text file of the app's logs for a player to attach to a bug report on Discord.

Every log is cleaned before it is written: your user name and home folder, your character names, anything shaped
like an account name, other players' names, and the words of every chat line and whisper are taken out. Class,
level, area and the app's own lines stay, because they are what finds a bug.

  clean(text, names) -> the text with names, chat and whispers taken out
  build(data_dir, names, version, now, per_log) -> (the file's text, the logs it holds)
  file_name(now)     -> the file's name

No tkinter here: the Report a Bug form saves the text this module builds."""
import os
import re

# the logs, as paths in the data folder, in the order the file shows them
LOGS = ("app_log.txt", "crash_report.txt", "hang_report.txt", "slow_report.txt", "error_log.txt", "verify_log.txt",
        "currency_log.txt", "market_log.txt", "remnant/remnant_log.txt",
        "ritual/favours_log.txt")
# log file names the code writes that are not in the file, with why
NOT_LOGS = ("tab_reader_log.txt",     # removed: a migration deletes it
            "update_log.txt",         # written beside the app, not in the data folder, by the updater only
            "window_place_log.txt")   # A67: your monitors' layout and positions; PRIVACY.md names only the screen class
PER_LOG = 200_000                     # characters kept from the end of each log

WHISPER = "<whisper removed>"
CHAT = "<chat removed>"
PLAYER = "<player>"
CUT = "… earlier lines left out"
NONE = "No logs yet."

# the game's log lines carry this before what was said: "... [INFO Client 21412] "
_CLIENT = re.compile(r"^(.*?\[[A-Z]+ Client \d+\] )(.*)$")
# a whisper anywhere in a line: "@From <GUILD> Name: text", "@To Name: text"
_WHISPER = re.compile(r"@(From|To) (?:<[^>\n]{0,40}> )?[^:\n]{1,60}:[^\n]*")
# a chat line after the game's prefix: global #, trade $, party %, guild &, or local with no mark
_CHAT = re.compile(r"^([#$%&]?)(?:<[^>\n]{0,40}> )?\w{2,40}: ")
# another player in a game line: ": Name has joined the area.", ": Name (Invoker) is now level 24"
_OTHER = re.compile(r"^: \w{2,40}(?= has | \([^)\n]{1,40}\) is now level )")


def _line(line):
    m = _CLIENT.match(line)
    if not m:
        return line
    head, rest = m.groups()
    if rest.startswith(": "):
        return head + _OTHER.sub(": " + PLAYER, rest)
    c = _CHAT.match(rest)
    if c:
        return f"{head}{c.group(1)}{PLAYER}: {CHAT}"
    return line


def clean(text, names=None):
    """names: {character name: placeholder}; None reads the names this PC has seen."""
    if not text:
        return text or ""
    from ..privacy import scrub_names
    s = _WHISPER.sub(lambda m: f"@{m.group(1)} {PLAYER}: {WHISPER}", str(text))
    s = "\n".join(_line(x) for x in s.split("\n"))
    return scrub_names(s, names)


def _tail(path, per_log):
    """The end of a log, from the start of a line, or None when it can't be read."""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - per_log * 4))
            raw = f.read().decode("utf-8", errors="replace")
    except OSError:
        return None
    if len(raw) <= per_log and size <= per_log * 4:
        return raw
    raw = raw[-per_log:]
    cut = raw.find("\n")
    return CUT + "\n" + (raw[cut + 1:] if cut >= 0 else raw)


def head(version, now):
    return f"StashOfExile2 {version} logs, saved {now}. Character and account names, chat and whispers are taken out.\n"


def build(data_dir, names=None, version="", now="", per_log=PER_LOG):
    parts, used = [head(version, now)], []
    for rel in LOGS:
        path = os.path.join(data_dir, *rel.split("/"))
        if not os.path.isfile(path):
            continue
        text = _tail(path, per_log)
        if text is None:
            continue
        used.append(rel)
        parts.append(f"\n===== {rel} =====\n{clean(text, names).rstrip()}\n")
    if not used:
        parts.append("\n" + NONE + "\n")
    return "".join(parts), used


def file_name(now):
    return f"StashOfExile2 logs {str(now)[:10]}.txt"
