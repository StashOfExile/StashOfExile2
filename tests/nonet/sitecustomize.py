"""Loaded at start by every Python process of the test run: tests/run_each.py puts this folder first on PYTHONPATH.
It installs the no-network guard in tests/nonet/nonet.py."""
import nonet

nonet.install()
