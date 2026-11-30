#!/usr/bin/env python3
"""Build site/guesses.txt: the 5-7 letter words the game accepts as guesses.

Built ONLY from public sources, never from the private answer list:
  - English words in /usr/share/dict/words, plus plurals and past tenses
  - every word in every bg3.wiki article title
  - every name in bg3.wiki's Credits/Cast page

So anyone can rebuild this exact file, and comparing it against the wiki
reveals nothing about which words are answers. The game also accepts the day's
answer even if it isn't listed here (see isAllowed in site/game.js).
"""

import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_names import api_get, normalize, title_tokens, voice_actors  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LENGTHS = {5, 6, 7}
DICT = Path("/usr/share/dict/words")


def inflections(w):
    """The dictionary has base forms only; add plurals and past tenses so that
    guesses like SPEARS or BURNED aren't rejected. A few made-up forms slip in,
    which only makes the game more forgiving."""
    forms = {w}
    if w.endswith(("s", "x", "z", "ch", "sh")):
        forms.add(w + "es")
    elif w.endswith("y") and len(w) > 1 and w[-2] not in "aeiou":
        forms |= {w[:-1] + "ies", w[:-1] + "ied"}
    else:
        forms.add(w + "s")
    forms.add(w + "d" if w.endswith("e") else w + "ed")
    return forms


def wiki_titles():
    params = {"action": "query", "list": "allpages", "apnamespace": 0, "aplimit": 500}
    titles = []
    while True:
        data = api_get(params)
        titles += [p["title"] for p in data["query"]["allpages"]]
        if "continue" not in data:
            return titles
        params.update(data["continue"])
        time.sleep(0.3)


def name_words(name):
    words = set()
    for part in name.split():
        if "-" in part:
            words.add(normalize(part))  # Half-Orc -> HALFORC
    for tok in title_tokens(name):
        words.add(normalize(tok))
        words.add(normalize(re.sub(r"['’]s?$", "", tok)))  # Gale's -> GALE
    return words


def main():
    words = set()
    for line in DICT.open():
        w = line.strip()
        if w.isalpha() and w.isascii() and w.islower():  # skip proper nouns
            words |= {f.upper() for f in inflections(w)}
    english = len(words)

    titles = wiki_titles()
    for t in titles:
        words |= name_words(t)
    for actor in voice_actors():
        words |= name_words(actor)

    words = sorted(w for w in words if len(w) in LENGTHS)
    (ROOT / "site" / "guesses.txt").write_text("\n".join(words) + "\n")
    print(f"{len(titles)} wiki titles, {english} English forms -> "
          f"{len(words)} allowed guesses in site/guesses.txt")


if __name__ == "__main__":
    main()
