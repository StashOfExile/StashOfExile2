"""Fails while board/src/usage_names.json, the names the board takes for Usage Statistics, is out of date with the
app's page and tool names. Fix: python tools/build_usage_names.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_usage_names as B   # noqa: E402


def main():
    try:
        with open(B.OUT, encoding="utf-8") as f:
            have = f.read()
    except OSError:
        have = ""
    if have != B.text():
        print("check_usage_names: board/src/usage_names.json is out of date. Run python tools/build_usage_names.py")
        return 1
    print("check_usage_names: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
