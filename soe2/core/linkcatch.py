"""Link Catcher, a BETA helper: web links players post in chat, caught from the game's log and listed in the app.
No tkinter: the window in soe2/helpers/linkcatch_win.py, the box on the Overlay in soe2/helpers/linkcatch_box.py and
the log reader in soe2/gamelog.py call it.

Reads only new lines of Client.txt, the same tail the other helpers follow. A link is never opened here: the window
or the box opens one only when the player clicks it. Owner, 21 Dec 2026: no safety marks or checks, players decide for
themselves; each row shows the whole link so they can see where it goes.
Kept in memory for this run only, never saved or sent; no player name is kept, only the chat channel.

Off by default. Players who had the app before this build get one prompt; new installs see it in Setup."""
import re
import time

from . import links as LK
from .tlds import TLDS

KEY = "linkcatch"                    # Overlay › Helpers row, features.HELPER_SWITCHES
SETTING = "link_catcher"             # settings.json
DEFAULTS = {"on": False}
MAX = 50                             # links kept in the list; the oldest goes first

# ---- Words for OK: every string this feature shows, in one place, so the owner's words drop in here
WORDS = {
    "name": "Link Catcher",
    "blurb": "Shows chat links on the Overlay.",
    "status_on": "On - watching chat for links",
    "status_last": "On - {n} links caught, last at {t}",
    "ask": "Try Link Catcher? A beta helper that lists web links from game chat.",
    "ask_on": "Turn on",
    "ask_later": "Not now",
    "ask_never": "Never ask again",
    "win_title": "Link Catcher",
    "win_intro": "Web links from game chat. A link opens only when you click Open.",
    "empty": "No links caught since the app started.",
    "open": "Open",
    "open_tip": "Opens the picked link in your browser.",
    "col_time": "Time", "col_channel": "Channel", "col_site": "Site",
    "opened": "Opened in your browser.",
}
BOX_MAX = 5                           # rows in the box over the game, newest first; older ones drop
KNOWN_FIELDS = ("source", "news", "trade")       # links.py fields whose sites count as known


# Chat in Client.txt: a channel mark, an optional <guild> tag, the name, ": ", the message. Local chat has no mark.
#   #Name: text   global      $Name: text   trade      &Name: text   guild      %Name: text   party
#   @From Name: text  /  @To Name: text   whisper
CHAT = re.compile(r"^(?P<mark>[#$&%]|@From |@To )?(?:<[^>]*> )?(?P<who>[^\s:\[\]<>{}][^:\[\]<>{}]{0,59}?): "
                  r"(?P<msg>.*)$")
CHANNELS = {"#": "Global", "$": "Trade", "&": "Guild", "%": "Party", "@From ": "Whisper", "@To ": "Whisper",
            None: "Local"}
# A link: a scheme and anything after it, or a site name, with or without www., and an optional path. Not inside a
# word, an email address or another link.
URL = re.compile(r"(?i)(?<![\w@.\-/])(?:https?://[^\s<>\"'`]+"
                 r"|(?P<host>(?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9\-]{0,62})"
                 r"(?P<path>[/?#][^\s<>\"'`]*)?)")
_TRAIL = ".,;:!?)]}>"

# The typo filter: "I'm going.to the store" is two words and a missed space, not a link. A bare site name with no
# scheme, no www., no path and one dot is left out when the part before the dot is an everyday English word and the
# top level domain is one too. A known site is always caught. Everything else with a real top level domain is caught.
# The two word lists are data, not text players read: raw strings keep the UI text check off them.
WORD_TLDS = frozenset(
    r"to in is it me at be do so us no my am as by "
    r"now new here how help live life fun game games shop buy run top win one best cool free like love play show "
    r"today world work works fail fan fans fast fit fly gold green red blue black pink guide link chat click deal "
    r"deals money cash sale save team trade trading rip wtf lol men mom dad dog cat car day date eat fish fire hot "
    r"ice joy kids land map market mint open pay pet pics place press read rest rich rocks room safe sky spot star "
    r"store study style sucks talk tips tools town toys trust vote watch web website wine yoga you zone zero final "
    r"film box book boo bar bet bid bike build buzz call camp care case cheap city club coach diet dish drive earth "
    r"family farm food fox fund gift gifts glass golf group hair health holiday horse host house jobs kitchen loan "
    r"luxe media meet meme menu mobile movie music news next ninja office online page parts party phone photo photos "
    r"pizza plus poker post prime pro promo pub radio rent repair report review run school search secure select sex "
    r"sexy shoes shopping site skin smart smile social song space sport stream studio support surf tax taxi tech "
    r"tennis tickets tours video vision voting wedding wow".split())
COMMON_WORDS = frozenset(
    r"a about after again all also always am an and any anyone are around as ask at away back bad be because been "
    r"before being best better big bit both boss but buy by call came can cant come could day did didnt do does "
    r"doesnt dont done down each easy else even ever every fast few find fine first for free friend from fun game "
    r"get getting gg give go going gone good got great guys had has have he hello help her here hey hi him his how "
    r"i if im in into is it its just keep know last later let lets like little lol long look lot love made make man "
    r"many map maybe me mean more most much must my need never new next nice no not nothing now of off oh ok okay "
    r"old on once one only or other our out over people play please plz pls put real really right run said same "
    r"say see sell she should show so some something soon sorry start still stop store sure take tell than thank "
    r"thanks that the their them then there these they thing think this those thx time to today too try two ty u "
    r"up us use very wait want was way we well went were what when where which who why will win with work would "
    r"wow yeah yes yet you your page site web website link item items trade gear build drop loot run stuff".split())


def cfg(settings=None):
    from ..config import SETTINGS
    S = SETTINGS if settings is None else settings
    c = S.get(SETTING)
    if not isinstance(c, dict):
        c = S[SETTING] = {}
    for k, v in DEFAULTS.items():
        c.setdefault(k, v)
    return c


def active(settings=None):
    return bool(cfg(settings).get("on"))


# ---------------------------------------------------------------- reading a chat line
def chat_message(text, level="INFO"):
    """A log line's text -> (channel, message) for a chat line, else None. The name is dropped here."""
    t = text or ""
    if not t or t[0] in ": [\"*":
        return None
    m = CHAT.match(t)
    if not m:
        return None
    mark = m.group("mark")
    if mark is None and level != "INFO":
        return None
    return CHANNELS[mark], m.group("msg")


def find(msg):
    """Every web link in a chat message, in order: [(as written, the link to open)]. A site name needs a real top
    level domain from IANA's list; a scheme link is always kept."""
    out = []
    for m in URL.finditer(msg or ""):
        raw = m.group(0).rstrip(_TRAIL)
        if m.group("host") is None:
            if len(raw) >= 8:
                out.append((raw, raw))
            continue
        host = m.group("host").lower()
        if not _real_site(host, len(raw) > len(host)):
            continue
        out.append((raw, "https://" + raw))
    return out


def _real_site(host, has_path):
    """A bare site name -> True when it is a link: a real top level domain, and not two everyday words with a dot."""
    labels = host.split(".")
    if labels[-1] not in TLDS:
        return False
    if has_path or labels[0] == "www" or len(labels) > 2:
        return True
    if _known("https://" + host):
        return True
    first = labels[0]
    if not any(c.isalpha() for c in first):
        return False                                   # 2.it, 10.to: a number and a word
    return not (first in COMMON_WORDS and labels[-1] in WORD_TLDS)


def _known(url):
    return any(LK.ok(url, f) for f in KNOWN_FIELDS)


def chat_links(text, level="INFO"):
    """gamelog.parse: a chat line with links -> {"channel": ..., "links": [(raw, url), ...]}, else None."""
    if "." not in (text or ""):
        return None
    c = chat_message(text, level)
    if c is None:
        return None
    found = find(c[1])
    return {"channel": c[0], "links": found} if found else None


# ---------------------------------------------------------------- a row
def site_of(url):
    """The site name of a link, lowercased, without a user name or trailing dot."""
    rest = str(url or "").split("://", 1)[-1]
    net = re.split(r"[/?#]", rest, maxsplit=1)[0]
    return net.rsplit("@", 1)[-1].lower().rstrip(".")


def box_rows(rows, most=BOX_MAX):
    """The rows the box over the game shows: the newest first, at most `most`."""
    return list(reversed(rows[-most:])) if most > 0 else []


# ---------------------------------------------------------------- the list, this run only
class Caught:
    """The links caught this run, newest last. One row per link: the same link again moves up and counts."""

    def __init__(self, most=MAX):
        self.most = most
        self.rows = []
        self.seq = 0

    def add(self, raw, url, channel, ts=None):
        """-> (the row, True when it is a new row)."""
        ts = time.time() if ts is None else ts
        for r in self.rows:
            if r["url"] == url:
                r.update(ts=ts, channel=channel, count=r["count"] + 1)
                self.rows.remove(r)
                self.rows.append(r)
                return r, False
        self.seq += 1
        r = {"id": f"l{self.seq}", "raw": raw, "url": url, "site": site_of(url), "channel": channel, "ts": ts,
             "count": 1}
        self.rows.append(r)
        while len(self.rows) > self.most:
            self.rows.pop(0)
        return r, True

    def add_event(self, data, ts=None):
        """A chat_link event's data -> [rows added or moved up]."""
        return [self.add(raw, url, data.get("channel") or "", ts)[0] for raw, url in data.get("links") or []]

    def get(self, rid):
        return next((r for r in self.rows if r["id"] == rid), None)


# ---------------------------------------------------------------- the one prompt for players who had the app before
def migrate(S):
    """Once, on update: a player who had the app before gets the prompt; a new install has no seen version yet and
    sees Link Catcher in Setup instead."""
    if S.get("seen_version"):
        cfg(S)["ask"] = True


def ask_due(settings=None):
    from ..config import SETTINGS
    S = SETTINGS if settings is None else settings
    c = cfg(S)
    return bool(c.get("ask")) and not c.get("asked") and not c.get("on") and not S.get("beta_ask_never")


def ask_answer(how, settings=None):
    """'on': Turn on. 'later': Not now, not asked about Link Catcher again. 'never': Never ask again, no beta
    feature prompt again. Closing the prompt with no answer asks again at the next start."""
    from ..config import SETTINGS
    S = SETTINGS if settings is None else settings
    c = cfg(S)
    c["asked"] = True
    if how == "on":
        c["on"] = True
    elif how == "never":
        S["beta_ask_never"] = True
    return c
