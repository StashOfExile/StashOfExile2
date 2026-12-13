"""One link checker for the whole app. No tkinter: pages and data code call it, and board/src/links.js runs the same
rules on the board.

check(url, field) returns OK or a short reason. A link passes when it is https, has no user name, IP address, port or
non-ASCII host, fits the field's length cap, and its site is on the field's allow list in linkallow.py. The link
safety scan in linkscan.py comes after this check, never in its place."""
import re

from .linkallow import FIELDS

OK = "ok"
R_BAD = "Not a link"
R_HTTPS = "Use https://"
R_USER = "No user name in a link"
R_IP = "No IP address"
R_PORT = "No port number"
R_HOST = "Plain letters only in the site name"
R_LONG = "Link too long"
R_SITE = "Site not allowed here"
MAX_LEN = 8000

# Anything in free text that reads as a link: a scheme, a www. host, or a bare host followed by a path.
_LINKLIKE = re.compile(r"(?i)(?:\b[a-z][a-z0-9+.\-]*://\S*|\b(?:javascript|data|vbscript|file):\S+|\bwww\.\S+"
                       r"|\b[a-z0-9\-]+(?:\.[a-z0-9\-]+)*\.[a-z]{2,}/\S*)")
_URL = re.compile(r"https?://\S+")
_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?$")
_PATHS = {}


def _split(url):
    """'https://host/path?q#f' -> (netloc, path). The caller has checked the scheme."""
    rest = url[8:]
    cut = min([i for i in (rest.find(c) for c in "/?#") if i >= 0] or [len(rest)])
    net, tail = rest[:cut], rest[cut:]
    path = re.split(r"[?#]", tail, maxsplit=1)[0]
    return net, path


def host_of(url):
    """The lowercased host of an https link, without a trailing dot, or "" when the link is not one."""
    url = str(url or "")
    if not url.lower().startswith("https://"):
        return ""
    net = _split(url)[0].lower()
    return net[:-1] if net.endswith(".") else net


def _is_ip(host):
    last = host.rsplit(".", 1)[-1]
    return last.isdigit() or last.startswith("0x")


def _site_ok(host, path, rule):
    if rule.get("any"):
        return True
    if any(host == d or host.endswith("." + d) for d in rule.get("domains") or ()):
        return True
    hosts = rule.get("hosts") or {}
    if host not in hosts:
        return False
    pat = hosts[host]
    if not pat:
        return True
    rx = _PATHS.get(pat) or _PATHS.setdefault(pat, re.compile(pat, re.I))
    return bool(rx.search(path or "/"))


def check(url, field):
    """OK, or a short reason why this link can't go in this field."""
    if not isinstance(url, str) or not url:
        return R_BAD
    if not url.lower().startswith("https://"):
        return R_HTTPS
    if any(c.isspace() or c == "\\" or ord(c) < 32 for c in url):
        return R_BAD
    rule = FIELDS.get(field)
    if rule is None:
        return R_SITE
    if len(url) > min(MAX_LEN, int(rule.get("max") or MAX_LEN)):
        return R_LONG
    net, path = _split(url)
    if "@" in net:
        return R_USER
    if net.startswith("["):
        return R_IP
    if ":" in net:
        return R_PORT
    host = net.lower()
    host = host[:-1] if host.endswith(".") else host
    if not host:
        return R_BAD
    if not host.isascii() or "%" in host:
        return R_HOST
    if _is_ip(host):
        return R_IP
    labels = host.split(".")
    if len(labels) < 2 or not all(_LABEL.match(x) for x in labels) or any(x.startswith("xn--") for x in labels):
        return R_HOST
    if not url.isascii():
        return R_BAD
    return OK if _site_ok(host, path, rule) else R_SITE


def ok(url, field):
    return check(url, field) == OK


def find(text):
    """Every http or https link in a line of text, in order."""
    return _URL.findall(text or "")


def check_line(text, field):
    """OK when a line of text has no link, or every link-like part in it passes check for this field; else the first
    failing part's reason."""
    for m in _LINKLIKE.finditer(text or ""):
        why = check(m.group(0).rstrip(".,;)"), field)
        if why != OK:
            return why
    return OK


def text_ok(text, field):
    return check_line(text, field) == OK


# Fields whose box holds a line of text with links in it, such as a link and the author's name
LINE_FIELDS = ("source",)


# A field's own words for a site that is not on its list
SITE_MESSAGES = {"source": "Only links from known Path of Exile sites or YouTube."}


def check_box(value, field):
    """What a URL box in soe2/ui/fieldmark.py asks: OK or a short reason."""
    value = str(value or "").strip()
    why = check_line(value, field) if field in LINE_FIELDS else check(value, field)
    return SITE_MESSAGES.get(field, why) if why == R_SITE else why
