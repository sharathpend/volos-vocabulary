#!/usr/bin/env python3
"""Write site/today.json holding only today's word and hint, lightly encoded.

Runs in the daily GitHub Action with the WORDLIST secret in the environment.
Locally it falls back to data/secret_wordlist.txt (made by make_secret.py).

The encoding (XOR with a fixed key, then base64) only stops the answer from
being readable at a glance; game.js reverses it with the same key.
"""

import argparse
import base64
import datetime
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY = b"volos-vocabulary"  # must match KEY in site/game.js


def encode(obj):
    raw = json.dumps(obj, ensure_ascii=False).encode()
    mixed = bytes(b ^ KEY[i % len(KEY)] for i, b in enumerate(raw))
    return base64.b64encode(mixed).decode()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--date", help="UTC date to publish (default: today)")
    args = parser.parse_args()

    secret = os.environ.get("WORDLIST")
    if not secret:
        local = ROOT / "data" / "secret_wordlist.txt"
        if not local.exists():
            raise SystemExit("No WORDLIST secret and no data/secret_wordlist.txt")
        secret = local.read_text()
    data = json.loads(base64.b64decode(secret.strip()))

    start = datetime.date.fromisoformat(data["start"])
    today = (datetime.date.fromisoformat(args.date) if args.date
             else datetime.datetime.now(datetime.timezone.utc).date())
    day = max((today - start).days, 0)  # before launch, keep showing puzzle #1
    word, hint = data["words"][day % len(data["words"])]

    out = {"n": day + 1, "date": today.isoformat(), "d": encode({"w": word, "h": hint})}
    (ROOT / "site" / "today.json").write_text(json.dumps(out))
    print(f"Published puzzle #{day + 1} for {today} ({len(word)} letters)")


if __name__ == "__main__":
    main()
