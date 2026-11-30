# volos-vocabulary
Validate your virtuosity in Volo’s vastly vexing vocabulary

A daily Wordle-style puzzle built from *Baldur's Gate 3*: characters, gods,
places, creatures, spells, items, voice actors and the studio. Words are 5, 6
or 7 letters, you get 6 guesses, and there's an optional one- or two-word hint.

## How the answers stay hidden

The repo is public but the answer list is not in it.

- `data/` (the scrape, curated answers, hints, include/exclude lists) is
  git-ignored and stays on the maintainer's machine.
- The shuffled answer list lives in the `WORDLIST` GitHub Actions secret.
- Every day at 00:00 UTC, `.github/workflows/daily.yml` runs
  `scripts/publish_today.py`, which writes `site/today.json` with **only
  today's** word and hint (lightly encoded), and deploys `site/` to GitHub
  Pages. `today.json` is never committed.
- `site/guesses.txt` (accepted guesses) is built only from public sources: an
  English dictionary and bg3.wiki titles. The game also accepts the day's
  answer, so the guess list never needs the private words.

Anyone can still read today's answer from their browser's dev tools, same as
any browser-based Wordle, but nobody can see future answers.

## Maintainer workflow

```bash
python3 scripts/fetch_names.py      # scrape bg3.wiki -> data/raw_titles.json, words.csv
python3 scripts/build_answers.py    # curate -> data/answers.csv (uses include/exclude/hints)
python3 scripts/build_guesses.py    # public guess list -> site/guesses.txt
python3 scripts/make_secret.py --start 2026-12-01   # -> data/secret_wordlist.txt
gh secret set WORDLIST < data/secret_wordlist.txt
```

One-time setup: in the repo's **Settings → Pages**, set the source to
**GitHub Actions**.

Preview locally:

```bash
python3 scripts/publish_today.py    # uses data/secret_wordlist.txt
python3 -m http.server 8000 --directory site
```

Note: GitHub pauses scheduled workflows in public repos after 60 days with no
repository activity. If the puzzle stops updating, re-enable the workflow in
the Actions tab (or push any commit).

*Fan-made; not affiliated with Larian Studios or Wizards of the Coast.*
