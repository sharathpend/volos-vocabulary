# volos-vocabulary
Validate your virtuosity in Volo’s vastly vexing vocabulary

**Play:** https://volos-vocabulary.elfsong.workers.dev

A daily Wordle-style puzzle built from *Baldur's Gate 3*: characters, gods,
places, creatures, spells, items, voice actors and the studio. Words are 5, 6
or 7 letters, you get 6 guesses, and there's an optional one- or two-word hint.
After you finish, you can see how everyone else did that day.

## How it runs

The whole site is one Cloudflare Worker (`worker/`):

- **Static files** in `site/` (the game and the accepted-guess list).
- **`/today.json`** is computed on each request from the `WORDLIST` Worker
  secret: only today's word and hint, lightly encoded. It switches at 00:00 UTC.
- **`/result` and `/stats`** record each player's finished game in a D1
  database (once per browser per puzzle, rate-limited per IP, IPs stored only as
  salted hashes) and return the day's guess distribution.

## How the answers stay hidden

The repo is public but the answer list is not in it.

- `data/` (the scrape, curated answers, hints, include/exclude lists) is
  git-ignored and stays on the maintainer's machine.
- The shuffled answer list lives only in the Worker's `WORDLIST` secret, and
  only today's entry ever leaves the Worker.
- `site/guesses.txt` is built only from public sources (an English dictionary
  and bg3.wiki titles). The game also accepts the day's answer, so the guess
  list never needs the private words.

Anyone can still read today's answer from their browser's dev tools, same as
any browser-based Wordle, but nobody can see future answers.

## Maintainer workflow

```bash
python3 scripts/fetch_names.py      # scrape bg3.wiki -> data/raw_titles.json, words.csv
python3 scripts/build_answers.py    # curate -> data/answers.csv (uses include/exclude/hints)
python3 scripts/build_guesses.py    # public guess list -> site/guesses.txt
python3 scripts/make_secret.py --start 2026-12-01   # -> data/secret_wordlist.txt
cd worker
npx wrangler secret put WORDLIST < ../data/secret_wordlist.txt
npx wrangler deploy
```

Re-running `make_secret.py` reshuffles the order; keep the same `--start` so
puzzle numbers continue.

Preview locally with a **fake** word list so you don't spoil real puzzles:
put `WORDLIST=<fake gzip+base64 list>` and `IP_SALT=<anything>` in
`worker/.dev.vars` (git-ignored), then:

```bash
cd worker
npx wrangler d1 execute volos-vocabulary-stats --local --file schema.sql
npx wrangler dev
```

*Fan-made; not affiliated with Larian Studios or Wizards of the Coast.*
