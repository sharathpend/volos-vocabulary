#!/usr/bin/env python3
"""Pack the private answer list into the WORDLIST secret for the Cloudflare Worker.

Reads data/answers.csv (word + hint), shuffles it once, and writes
data/secret_wordlist.txt (git-ignored): gzipped JSON, base64-encoded, because
Cloudflare caps a secret at about 5 KB. Upload it with:

    cd worker && npx wrangler secret put WORDLIST < ../data/secret_wordlist.txt

The shuffle is baked into the secret, so the daily order stays fixed until you
regenerate it. Puzzle #1 is on --start (UTC); after the last word the list wraps.
"""

import argparse
import base64
import csv
import datetime
import gzip
import json
import random
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
LIMIT = 5000  # bytes; Cloudflare rejects secrets over ~5.1 KB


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
    secret = base64.b64encode(gzip.compress(payload.encode(), 9, mtime=0)).decode()
    if len(secret) > LIMIT:
        raise SystemExit(f"Secret is {len(secret)} bytes, over Cloudflare's ~5 KB limit")
    (DATA / "secret_wordlist.txt").write_text(secret)
    print(f"{len(words)} words, puzzle #1 on {args.start} -> data/secret_wordlist.txt "
          f"({len(secret)} bytes)")
    print("Upload with: cd worker && npx wrangler secret put WORDLIST < ../data/secret_wordlist.txt")


if __name__ == "__main__":
    main()
