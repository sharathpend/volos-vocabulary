#!/usr/bin/env python3
"""Pack the private answer list into one string for the WORDLIST GitHub secret.

Reads data/answers.csv (word + hint), shuffles it once, and writes
data/secret_wordlist.txt. That file is git-ignored; upload it with:

    gh secret set WORDLIST < data/secret_wordlist.txt

The shuffle is baked into the secret, so the daily order stays fixed until you
regenerate it. Day 1 is START_DATE (UTC); after the last word the list wraps.
"""

import argparse
import base64
import csv
import datetime
import json
import random
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def main():
    tomorrow = datetime.datetime.now(datetime.timezone.utc).date() + datetime.timedelta(days=1)
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--start", default=tomorrow.isoformat(),
                        help="UTC date of puzzle #1 (default: tomorrow)")
    args = parser.parse_args()
    datetime.date.fromisoformat(args.start)  # validate

    with open(DATA / "answers.csv", newline="") as f:
        words = [[row["word"], row["hint"]] for row in csv.DictReader(f)]
    missing = [w for w, h in words if not h]
    if missing:
        raise SystemExit(f"Answers without a hint: {', '.join(missing)}")

    random.SystemRandom().shuffle(words)
    payload = json.dumps({"start": args.start, "words": words}, ensure_ascii=False)
    secret = base64.b64encode(payload.encode()).decode()
    (DATA / "secret_wordlist.txt").write_text(secret)
    print(f"{len(words)} words, puzzle #1 on {args.start} -> data/secret_wordlist.txt "
          f"({len(secret)} bytes)")
    print("Upload with: gh secret set WORDLIST < data/secret_wordlist.txt")


if __name__ == "__main__":
    main()
