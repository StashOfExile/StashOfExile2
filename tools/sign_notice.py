"""Sign the app notices file on the owner's PC.

    python tools/sign_notice.py --key PATH_TO_PRIVATE_KEY [--file data/notices.json]
    python tools/sign_notice.py --key PATH_TO_PRIVATE_KEY --public

The private key file holds the 32-byte Ed25519 seed, as 64 hex characters or as 32 raw bytes. It stays where it is:
this tool reads it, signs, and never copies, stores or prints it. --public prints only the public key, for
soe2/core/notices.py.

Before it signs, the file must pass the same checks the app runs, so a file the app would refuse is never signed.
The signature goes to <file>.sig as hex; commit both files."""
import argparse
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def read_seed(path):
    with open(path, "rb") as f:
        raw = f.read(200)
    text = raw.strip()
    if len(text) == 64:
        try:
            return bytes.fromhex(text.decode("ascii"))
        except (ValueError, UnicodeDecodeError):
            pass
    if len(raw) == 32:
        return raw
    raise SystemExit("The key file is not a 32-byte Ed25519 seed.")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Sign data/notices.json with the owner's private key.")
    ap.add_argument("--key", required=True, help="path to the private key file")
    ap.add_argument("--file", default=os.path.join(ROOT, "data", "notices.json"), help="the notices file to sign")
    ap.add_argument("--public", action="store_true", help="print the public key and stop")
    a = ap.parse_args(argv)
    from nacl.signing import SigningKey
    key = SigningKey(read_seed(a.key))
    public = key.verify_key.encode().hex()
    if a.public:
        print(public)
        return 0
    from soe2.core import notices as N
    with open(a.file, "rb") as f:
        blob = f.read()
    try:
        N.parse(blob, "0.0.0", datetime.date.today())
        for n in json.loads(blob.decode("utf-8")).get("notices") or []:
            N.clean_notice(n, "0.0.0", datetime.date.min)    # every notice, so none is left out quietly
    except N.NoticeError as e:
        raise SystemExit(f"Not signed: the app would refuse this file: {e}.")
    sig = key.sign(blob).signature.hex()
    if not N.verify(blob, sig, (public,)):
        raise SystemExit("Not signed: the signature did not check out.")
    with open(a.file + ".sig", "w", encoding="ascii", newline="\n") as f:
        f.write(sig + "\n")
    print(f"Signed {os.path.basename(a.file)}. Wrote {os.path.basename(a.file)}.sig.")
    if public not in N.PUBLIC_KEYS:
        print("Warning: this key is not one of the two public keys in soe2/core/notices.py, so the app refuses it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
