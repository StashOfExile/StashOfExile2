"""Which links a Farming Strategy's Source may hold. The rules live in links.py, field "source", and the list in
linkallow.py; this module keeps the names older code and tests use. No tkinter."""
from . import links as _LK
from .linkallow import FIELDS as _FIELDS

DOMAINS = tuple(_FIELDS["source"]["domains"])

MESSAGE = _LK.SITE_MESSAGES["source"]


def links(text):
    """Every http or https link in a line of text, in order."""
    return _LK.find(text)


def host_ok(host):
    """True when a lowercased host is a listed domain or a subdomain of one."""
    return _LK.ok(f"https://{host or ''}/", "source")


def link_ok(url):
    """True when one link may be a strat's source."""
    return _LK.ok(url, "source")


def source_ok(text):
    """True when a Source line has no link, or every link-like part in it is an allowed https link."""
    return _LK.text_ok(text, "source")
