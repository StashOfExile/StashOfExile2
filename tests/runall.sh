#!/bin/sh
# The app's unit tests, each test file in a process of its own (tests/run_each.py: why). tools/smoke_pages.py --checks
# runs this.
cd "$(dirname "$0")/.." && PYTHONDONTWRITEBYTECODE=1 SOE2_NO_BOARD=1 exec "${PYTHON:-python3.12}" tests/run_each.py "$@"
