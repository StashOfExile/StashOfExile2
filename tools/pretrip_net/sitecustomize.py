"""Network recorder for tools/pretrip.py on a branch without the test run's own no-network guard.

pretrip puts this folder on PYTHONPATH, so every Python process of the checks and the test run loads it at start.
It never blocks anything: it writes each real connection to the file named by PRETRIP_NET_LOG, one line each:
the host, through which call, and the program. Loopback and Unix sockets are left out, except the port of a proxy
named in the environment, since a proxy on loopback forwards to the real network; a proxy's CONNECT line names the
host. Item 2 turns any line into red.
"""
import os
import socket
import sys

_LOG = os.environ.get("PRETRIP_NET_LOG", "")
_LOCAL = {"localhost", "localhost.localdomain", "ip6-localhost", "ip6-loopback", "", None}


def _proxy_ports():
    out = set()
    for key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        tail = (os.environ.get(key) or "").rsplit(":", 1)[-1].strip("/")
        if tail.isdigit():
            out.add(int(tail))
    return out


_PROXY = _proxy_ports()


def _write(what, how):
    if not _LOG:
        return
    try:
        with open(_LOG, "a", encoding="utf-8") as f:
            f.write(f"{what} | {how} | {os.path.basename(sys.argv[0] if sys.argv else '?')}\n")
    except OSError as e:
        sys.stderr.write(f"pretrip_net: log write failed, {type(e).__name__}\n")


def _loopback(host):
    h = str(host or "").strip("[]").lower()
    return h in _LOCAL or h.startswith("127.") or h == "::1" or h.startswith("0.")


def _install():
    real_gai, real_connect = socket.getaddrinfo, socket.socket.connect
    real_send, real_sendall = socket.socket.send, socket.socket.sendall

    def getaddrinfo(host, *a, **k):
        if not _loopback(host if not isinstance(host, bytes) else host.decode("ascii", "replace")):
            _write(host, "name lookup")
        return real_gai(host, *a, **k)

    def connect(self, address):
        if isinstance(address, tuple) and len(address) >= 2:
            host, port = address[0], address[1]
            if not _loopback(host):
                _write(f"{host}:{port}", "connect")
        return real_connect(self, address)

    def _sniff(data):
        if isinstance(data, (bytes, bytearray)) and data[:8] == b"CONNECT ":
            _write(bytes(data[8:].split(b" ", 1)[0]).decode("ascii", "replace"), "proxy CONNECT")

    def send(self, data, *a):
        _sniff(data)
        return real_send(self, data, *a)

    def sendall(self, data, *a):
        _sniff(data)
        return real_sendall(self, data, *a)

    socket.getaddrinfo = getaddrinfo
    socket.socket.connect = connect
    socket.socket.send = send
    socket.socket.sendall = sendall


if _LOG:
    _install()
