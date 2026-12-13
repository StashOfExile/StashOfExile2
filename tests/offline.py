"""Test helper: the app runs as on a PC with no internet.

A test that starts the whole app calls on() before it builds the App. Every request through the requests library then
fails immediately with requests.ConnectionError, the way a PC with no connection fails, so the app's own fail-soft
paths run: the saved or built-in league list, no poe.ninja prices, no pictures, no board. Nothing leaves the PC.

tests/nonet/nonet.py still refuses any other real connection, so a new network path outside the requests library
fails the run instead of hiding here. Data a test needs comes from tests/fixtures, never from the network."""
import os
from unittest import mock

import requests

WHY = "offline in tests"
_ON = []


def _no_request(self, method, url, *args, **kwargs):
    raise requests.ConnectionError(f"{WHY}: {method} {str(url).split('?', 1)[0]}")


def on():
    """No request leaves this test process from now on. Safe to call more than once."""
    os.environ.setdefault("SOE2_NO_BOARD", "1")
    os.environ.setdefault("SOE2_NO_DATASYNC", "1")
    if not _ON:
        p = mock.patch.object(requests.Session, "request", _no_request)
        p.start()
        _ON.append(p)
