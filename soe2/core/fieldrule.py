"""One rule for every input field (owner, 9 Dec 2026): a field is a URL field or a no-links field. This module says
whether typed text reads as a link, so a no-links field can refuse it. No tkinter: soe2/ui/fieldmark.py calls it, and
board/src/fieldrule.js is the board's copy. Both run the cases in board/test/link_cases.json.

Caught: a scheme such as http:// or https://, javascript: and the like, www., an IP address with a port or a path,
and a bare site name. A bare site name counts when its ending is a known site ending, such as name.com, name.gg or
sub.site.tw. An ending that is also a short English word, such as .it or .me, counts only with a path or a port, or
for a few well-known short hosts such as youtu.be. File endings the app uses, such as .txt, .json and .md, never count.

Not caught: numbers like 1.5 or 12.5k, item text like 1.2% or +10% to Fire, times like 3:45, versions like 3.4.1."""
import re

MESSAGE = "Links aren't allowed here."

# Endings that make a bare name a site: name.com, name.gg, sub.site.tw.
SITE_TLDS = frozenset((
    "com net org info biz xyz top site online store shop club live app dev io ai gg tv cc ws fm ly gl co ninja "
    "community link click win vip pro tech blog news space fun icu cyou rest bond lol wiki games gold money cash sale "
    "deals market trade edu gov stream media social chat email page website web host cloud world today life work "
    "monster buzz tk ml ga cf gq cx su la st nu "
    "uk de fr ru jp kr cn br au ca nl pl se fi dk ch cz hu ro gr pt tr ua kz ph th vn sg hk tw nz za mx ar cl pe ve "
    "ie il ae sa ir pk bd ng ke eg ma lt lv ee sk si hr bg eu es").split())
# Endings that are also short English words: "map.It drops" is a missed space, not a link. They count with a path
# or a port, or for a host in KNOWN_SHORT.
WORDLIKE_TLDS = frozenset("it be me to at no am do is in us so my as by id".split())
KNOWN_SHORT = frozenset(("youtu.be", "t.me", "wa.me"))
# File endings the app and players use. Some are also country endings, such as .md and .py; they never count.
FILE_ENDINGS = frozenset("md py sh rs ps txt json ini log bat exe csv png jpg gif tar zip dat cfg ico".split())
ALL_TLDS = SITE_TLDS | WORDLIKE_TLDS

_SCHEME = re.compile(r"(?i)(?<![a-z0-9+.\-])[a-z][a-z0-9+.\-]*://\S"
                     r"|\b(?:javascript|vbscript|mailto):\S|\bdata:[a-z]+/[a-z]")
_WWW = re.compile(r"(?i)(?<![\w.\-])www\.[a-z0-9\-]")
_IP = re.compile(r"(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?=:\d|/)")
_HOST = re.compile(r"(?i)(?<![\w.\-])((?:[a-z0-9\-]+\.)+)([a-z]{2,24})(?![\w\-])")


def _host_is_site(labels, tld, after):
    """labels: the host before its ending, as 'name.' or 'sub.site.'; after: the text that follows the ending."""
    tld = tld.lower()
    if tld in FILE_ENDINGS or not re.search(r"[a-z]", labels, re.I):
        return False
    tail = after[:1]
    with_path = tail in "/?#" and tail != "" or (tail == ":" and after[1:2].isdigit())
    if with_path:
        return tld in ALL_TLDS
    if tld in SITE_TLDS:
        return True
    return (labels + tld).lower() in KNOWN_SHORT


def looks_like_link(text):
    """True when text holds anything that reads as a link."""
    text = "" if text is None else str(text)
    if not text or "." not in text and ":" not in text:
        return False
    if _SCHEME.search(text) or _WWW.search(text) or _IP.search(text):
        return True
    for m in _HOST.finditer(text):
        if _host_is_site(m.group(1), m.group(2), text[m.end():m.end() + 2]):
            return True
    return False


def no_links_reason(text):
    """The short message for a no-links field, or None when the text has no link."""
    return MESSAGE if looks_like_link(text) else None
