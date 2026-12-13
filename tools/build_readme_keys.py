"""README's Keyboard shortcuts table, made from the app's own key list (n20261209g owner).

The rows are TrackerPage.all_hotkeys, the list Settings › Keybinds shows, read on a stand-in with nothing set; each key
is its default from tracker_page.DEFAULT_HOTKEYS. Keys with no default are left out, as are Regex keys and chat
commands, which you make yourself. tools/check_readme_keys.py fails when README.md's table differs.

Run: python tools/build_readme_keys.py   (writes the table into README.md between its two markers)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
README = os.path.join(ROOT, "README.md")
START, END = "<!-- keys:start -->", "<!-- keys:end -->"


class _Nothing:
    """Stands in for the app: no overlay, no Regex keys, no chat commands, no key set."""
    overlay = None

    @staticmethod
    def tracker_cfg():
        return {}

    @staticmethod
    def look_key():
        return ""


def rows():
    """[(key, action, group)] in the app's own order."""
    from soe2 import tracker_page as T
    from soe2.config import SETTINGS
    saved = dict(SETTINGS)
    try:
        SETTINGS.clear()                                    # this PC's own keys never reach the README
        listed = T.TrackerPage.all_hotkeys(_Nothing())
    finally:
        SETTINGS.clear()
        SETTINGS.update(saved)
    out = []
    for what, key, group, kid in listed:
        key = T.DEFAULT_HOTKEYS.get(kid, "") if kid else key
        if key:
            out.append((key, what, group))
    return out


def block():
    """The table, markers included."""
    lines = [START, "| Key | Action | Group |", "|---|---|---|"]
    lines += [f"| {k} | {what} | {group} |" for k, what, group in rows()]
    return "\n".join(lines + [END])


def current(text):
    """README's table as it stands, markers included, or None when the markers are missing."""
    a, b = text.find(START), text.find(END)
    if a < 0 or b < a:
        return None
    return text[a:b + len(END)]


def main():
    with open(README, encoding="utf-8") as f:
        text = f.read()
    have = current(text)
    if have is None:
        print(f"README.md has no {START} ... {END} markers")
        return 1
    new = text.replace(have, block())
    if new != text:
        with open(README, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        print("README.md: Keyboard shortcuts updated")
    else:
        print("README.md: Keyboard shortcuts already match")
    return 0


if __name__ == "__main__":
    sys.exit(main())
