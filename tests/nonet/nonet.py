"""No-network guard for the test run and the checks that open the app.

tests/run_each.py puts this folder first on PYTHONPATH, so Python loads sitecustomize.py, which installs this guard,
at start in every test process and in every Python child process a test starts. tools/check_ux.py installs it too.
The app itself never loads it.

Tests never reach the network. A real connection from a test is refused here with NoNetInTests, and the refusal is
written to the file named by SOE2_NET_LOG, so the runner fails the module even when app code catches the error to
fail soft. Allowed: Unix sockets and loopback addresses, except the ports of any proxy named in the environment,
because a proxy on loopback forwards to the real network.
"""
import os
import socket
import sys
import threading

_LOCAL_NAMES = {"localhost", "localhost.localdomain", "ip6-localhost", "ip6-loopback", ""}
_CURRENT = {"test": ""}
_STATE = {"on": False, "quiet": False}
_LOCK = threading.Lock()


class NoNetInTests(OSError):
    """A test tried to reach the network."""


def _proxy_ports():
    ports = set()
    for key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        val = os.environ.get(key) or ""
        tail = val.rsplit(":", 1)[-1].strip("/")
        if tail.isdigit():
            ports.add(int(tail))
    return ports


_PROXY_PORTS = _proxy_ports()


def _is_loopback(host):
    host = (host or "").strip("[]").lower()
    if host in _LOCAL_NAMES:
        return True
    return host.startswith("127.") or host in ("::1", "0:0:0:0:0:0:0:1", "0.0.0.0", "::")


def _test_name():
    """The running test: the TestCase on the stack, else the last test started in this process, else the module."""
    f = sys._getframe(1)
    while f is not None:
        obj = f.f_locals.get("self")
        tid = getattr(obj, "id", None)
        if tid is not None and type(obj).__module__ != "unittest.case" and hasattr(obj, "_testMethodName"):
            try:
                return tid()
            except Exception as e:                   # an odd object with an id method; fall back below
                sys.stderr.write(f"nonet: test name {type(e).__name__}\n")
        f = f.f_back
    return _CURRENT["test"] or os.environ.get("SOE2_TEST_MODULE", "") or "unknown test"


def _url_on_stack():
    """The address a request library was asked for: through a proxy the socket only sees the proxy's port."""
    f = sys._getframe(2)
    while f is not None:
        for key in ("url", "fullurl", "request", "req"):
            val = f.f_locals.get(key)
            val = getattr(val, "url", None) or getattr(val, "full_url", None) or val
            if isinstance(val, str) and val.startswith(("http://", "https://")):
                return val.split("?", 1)[0]
        f = f.f_back
    return ""


def _refuse(what):
    name = _test_name()
    url = _url_on_stack()
    if url and url not in what:
        what = f"{what} for {url}"
    msg = f"tests never reach the network: {name} tried {what}"
    path = os.environ.get("SOE2_NET_LOG")
    if path:
        with _LOCK:
            try:
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(msg + "\n")
            except OSError as e:
                sys.stderr.write(f"nonet: log write {type(e).__name__}\n")
    if not _STATE["quiet"]:
        sys.stderr.write("NONET " + msg + "\n")
        if os.environ.get("SOE2_NET_TRACE"):            # SOE2_NET_TRACE=1: where the request came from
            import traceback
            traceback.print_stack(sys._getframe(1), limit=25)
    raise NoNetInTests(msg)


def _addr_text(address):
    if isinstance(address, tuple) and len(address) >= 2:
        return address[0], address[1]
    return None, None


_real_connect = socket.socket.connect
_real_connect_ex = socket.socket.connect_ex
_real_getaddrinfo = socket.getaddrinfo


def _check_sock(sock, address):
    if sock.family not in (socket.AF_INET, socket.AF_INET6):
        return
    host, port = _addr_text(address)
    if not _is_loopback(str(host)) or port in _PROXY_PORTS:
        _refuse(f"a connection to {host}:{port}")


def _connect(self, address):
    _check_sock(self, address)
    return _real_connect(self, address)


def _connect_ex(self, address):
    _check_sock(self, address)
    return _real_connect_ex(self, address)


def _getaddrinfo(host, *args, **kwargs):
    text = host.decode("ascii", "replace") if isinstance(host, bytes) else str(host or "")
    if host is not None and not _is_loopback(text):
        _refuse(f"a name lookup for {text}")
    return _real_getaddrinfo(host, *args, **kwargs)


def _guard_urllib():
    """Name the address in the refusal: through a proxy the socket only sees the proxy's port."""
    import urllib.parse
    import urllib.request
    real_open = urllib.request.OpenerDirector.open

    def open_(self, fullurl, *args, **kwargs):
        url = fullurl if isinstance(fullurl, str) else getattr(fullurl, "full_url", str(fullurl))
        parts = urllib.parse.urlsplit(url)
        if parts.scheme in ("http", "https", "ftp") and not _is_loopback(parts.hostname or ""):
            _refuse(f"a request to {parts.scheme}://{parts.hostname}{parts.path}")
        return real_open(self, fullurl, *args, **kwargs)

    urllib.request.OpenerDirector.open = open_


def install(quiet=False):
    """Refuse every real connection and name lookup in this process from now on. quiet: no line on stderr."""
    _STATE["quiet"] = quiet
    if _STATE["on"]:
        return
    _STATE["on"] = True
    socket.socket.connect = _connect
    socket.socket.connect_ex = _connect_ex
    socket.getaddrinfo = _getaddrinfo
    _guard_urllib()
    try:
        import unittest.case as uc
    except ImportError:
        return
    real_run = uc.TestCase.run

    def run(self, result=None):
        _CURRENT["test"] = self.id()
        return real_run(self, result)

    uc.TestCase.run = run

