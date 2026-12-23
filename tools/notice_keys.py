"""Make the two key pairs for app notices, once, on the owner's PC.

    py tools/notice_keys.py --keys FOLDER [--public-out FILE] [--patch soe2/core/notices.py] [--test-notice FOLDER]

FOLDER gets main.key and backup.key, one 32-byte Ed25519 seed each as hex, readable by this Windows user alone. A key
that is there already is kept, never written over. Only the two public keys are printed. FOLDER must be outside this
checkout, so a key can't be committed.
  --public-out   also writes the two public keys to this file
  --patch        puts them in notices.py's MAIN_KEY and BACKUP_KEY, when those are empty or the same
  --test-notice  writes a signed test notice there, the app's data folder, that ends in 7 days
Signing a real notice is tools/sign_notice.py; the public keys here come from its own reader."""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from sign_notice import read_seed  # noqa: E402

NAMES = ("main.key", "backup.key")
TEST_TEXT = "Test notice: notices work in this build. Close it with the ×."


def lock_down(path):
    """This user only. A miss is said, never fatal: the folder is the user's own already."""
    try:
        if sys.platform == "win32":
            who = os.environ.get("USERNAME", "")
            r = subprocess.run(["icacls", path, "/inheritance:r", "/grant:r", f"{who}:F"], capture_output=True, check=False)
            return r.returncode == 0
        os.chmod(path, 0o600)
        return True
    except OSError:
        return False


def make(folder):
    """-> [the main seed, the backup seed], made when missing."""
    from nacl.signing import SigningKey
    folder = os.path.abspath(folder)
    if (os.path.normcase(folder) + os.sep).startswith(os.path.normcase(ROOT) + os.sep):
        raise SystemExit("Not made: pick a folder outside this checkout.")
    os.makedirs(folder, exist_ok=True)
    seeds = []
    for name in NAMES:
        path = os.path.join(folder, name)
        try:
            with open(path, "x", encoding="ascii", newline="\n") as f:       # "x": a key is never written over
                f.write(SigningKey.generate().encode().hex() + "\n")
            if not lock_down(path):
                print(f"{name}: could not limit it to this user.")
        except FileExistsError:
            pass
        seeds.append(read_seed(path))
    if seeds[0] == seeds[1]:
        raise SystemExit("Stopped: main.key and backup.key are the same key.")
    return seeds


def patch(path, publics):
    """The public keys into notices.py. A different key there already stops it: a rotation is done by hand."""
    with open(path, encoding="utf-8") as f:
        src = f.read()
    for name, key in zip(("MAIN_KEY", "BACKUP_KEY"), publics):
        m = re.search(rf'^{name} = "([0-9a-f]*)"$', src, re.M)
        if not m:
            raise SystemExit(f"Stopped: {name} is not in {os.path.basename(path)}.")
        if m.group(1) not in ("", key):
            raise SystemExit(f"Stopped: {name} is another key already.")
        src = src[:m.start()] + f'{name} = "{key}"' + src[m.end():]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(src)


def test_notice(folder, seed, today=None):
    from nacl.signing import SigningKey
    from soe2.core import notices as N
    today = today or datetime.date.today()
    n = {"id": "test-" + today.isoformat(), "posted": today.isoformat(), "text": TEST_TEXT, "link": N.DISCORD_INVITE,
         "expires": (today + datetime.timedelta(days=7)).isoformat()}
    blob = json.dumps({"notices": [n]}, ensure_ascii=False, indent=1).encode("utf-8")
    N.parse(blob, "0.0.0", today)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, N.SIG), "w", encoding="ascii", newline="\n") as f:
        f.write(SigningKey(seed).sign(blob).signature.hex() + "\n")
    with open(os.path.join(folder, N.NAME), "wb") as f:
        f.write(blob)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Make the key pairs for app notices, once.")
    ap.add_argument("--keys", required=True, help="a folder outside this checkout for the private keys")
    ap.add_argument("--public-out", help="also write the public keys to this file")
    ap.add_argument("--patch", help="the notices.py to put the public keys in")
    ap.add_argument("--test-notice", help="the app data folder for a signed test notice")
    a = ap.parse_args(argv)
    from nacl.signing import SigningKey
    seeds = make(a.keys)
    publics = [SigningKey(s).verify_key.encode().hex() for s in seeds]
    text = f"MAIN_KEY {publics[0]}\nBACKUP_KEY {publics[1]}\n"
    print("Public keys for app notices:\n" + text, end="")
    if a.public_out:
        with open(a.public_out, "w", encoding="ascii", newline="\n") as f:
            f.write(text)
    if a.patch:
        patch(a.patch, publics)
    if a.test_notice:
        test_notice(a.test_notice, seeds[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
