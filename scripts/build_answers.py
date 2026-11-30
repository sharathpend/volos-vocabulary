#!/usr/bin/env python3
"""Build a candidate answer list of recognisable BG3 words from data/raw_titles.json.

Run scripts/fetch_names.py first. Writes data/answers.csv with one row per word.

Rules
- Characters must have a wiki page of at least PEOPLE_MIN_BYTES; page size is
  our fame proxy (companions ~30-47 KB, one-line NPCs ~2 KB).
- Every other group has no size cutoff; their page sizes don't track fame
  (spell/item pages are short templates, Waterdeep's page is 563 bytes).
- From a one-word title we take the word as-is (GRYMFORGE).
  From people titles we take every name part.
  From other multi-word titles we take only non-English words, so a made-up
  item name is kept but "Leather Armour" gives nothing.
- Voice actors (from Credits/Cast) count if they voiced a character whose page
  is at least ACTOR_ROLE_MIN_BYTES, i.e. a companion or major villain/NPC.
- data/exclude.txt removes words by hand and data/include.csv adds words the
  wiki scrape missed (studio, narrator, lore). Exclusions win over inclusions.
  Both live in the private data/ folder so the repo never names an answer.
- Only words with a length in ANSWER_LENGTHS are written out.
- data/hints.csv holds a hand-written hint per answer; missing ones are reported.
- Quests, Common items and Areas are skipped: quest titles are sentences,
  common items are mostly notes and junk, and areas are surface effects.
"""

import csv
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DICT = Path("/usr/share/dict/words")

PEOPLE_MIN_BYTES = 5000
ACTOR_ROLE_MIN_BYTES = 15000
ANSWER_LENGTHS = {5, 6, 7}

GROUPS = {
    "People": ["Characters", "Companions"],
    "Gods": ["Gods"],
    "D&D lore": ["Creatures", "Spells", "Races"],
    "Places & factions": ["Locations", "Factions"],
    "Items": ["Weapons", "Equipment", "Legendary items", "Very rare items", "Rare items",
              "Uncommon items", "Story items", "Potions", "Elixirs", "Scrolls",
              "Alchemical ingredients", "Mushrooms"],
    # Food & Drinks are left out: PIZZA and TURNIP don't feel like BG3 answers.
}
MIN_BYTES = {"People": PEOPLE_MIN_BYTES}

ENGLISH = {w.strip().lower() for w in DICT.open()} if DICT.exists() else set()


def is_english(word):
    """Loose dictionary check that tolerates plurals, -ed/-ing and British -our."""
    w = word.lower().replace("our", "or")
    forms = {w, w[:-1], w[:-2]}
    if w.endswith("ed"):
        forms |= {w[:-2], w[:-1]}
    if w.endswith("ing"):
        forms |= {w[:-3], w[:-3] + "e"}
    if w.endswith("ies"):
        forms.add(w[:-3] + "y")
    return bool(forms & ENGLISH)


def normalize(token):
    token = re.sub(r"['’]s$", "", token)  # Nere's -> Nere
    token = unicodedata.normalize("NFKD", token)
    token = "".join(c for c in token if not unicodedata.combining(c))
    return re.sub(r"[^A-Za-z]", "", token).upper()


def title_tokens(title):
    title = re.sub(r"\s*\(.*?\)\s*", " ", title)
    return [t for t in re.split(r"[\s\-/:,]+", title) if t]


def main():
    raw = json.loads((DATA / "raw_titles.json").read_text())
    best = {}  # word -> (page size, title, group)
    for group, cats in GROUPS.items():
        for cat in cats:
            for title, size in raw.get(cat, {}).items():
                if size < MIN_BYTES.get(group, 0):
                    continue
                tokens = title_tokens(title)
                for tok in tokens:
                    w = normalize(tok)
                    if len(w) < 3:
                        continue
                    if len(tokens) == 1 or group in ("People", "Gods") or not is_english(w):
                        if w not in best or size > best[w][0]:
                            best[w] = (size, title, group)

    def add(word, size, title, group):
        if len(word) >= 3 and (word not in best or size > best[word][0]):
            best[word] = (size, title, group)

    # Voice actors: notable if they voiced a notable character.
    char_size = {**raw.get("Characters", {}), **raw.get("Companions", {})}
    actors = json.loads((DATA / "voice_actors.json").read_text())
    for actor, roles in actors.items():
        role_sizes = [(char_size[r], r) for r in roles if r in char_size]
        top = max(role_sizes, default=(0, ""))
        if top[0] >= ACTOR_ROLE_MIN_BYTES:
            for tok in title_tokens(actor):
                w = normalize(tok)
                if w not in best:  # don't relabel a word that is already a character name
                    add(w, top[0], f"{actor} ({top[1]})", "Voice actors")

    exclude = set()
    for line in (DATA / "exclude.txt").read_text().splitlines():
        word = line.split("#")[0].strip().upper()
        if word:
            exclude.add(word)
    with open(DATA / "include.csv", newline="") as f:
        for row in csv.DictReader(f):
            best[row["word"].upper()] = (0, row["note"], row["group"])

    best = {w: v for w, v in best.items() if w not in exclude}  # exclusions win

    best = {w: v for w, v in best.items() if len(w) in ANSWER_LENGTHS}

    with open(DATA / "hints.csv", newline="") as f:
        hints = {row["word"].upper(): row["hint"] for row in csv.DictReader(f)}
    missing = sorted(w for w in best if w not in hints)
    if missing:
        print(f"WARNING: no hint for {len(missing)} words: {', '.join(missing)}")

    with open(DATA / "answers.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["word", "length", "group", "hint", "source_title", "page_size"])
        for w in sorted(best, key=lambda w: (len(w), w)):
            size, title, group = best[w]
            writer.writerow([w, len(w), group, hints.get(w, ""), title, size])
    print(f"{len(best)} candidate answers -> {DATA / 'answers.csv'}")


if __name__ == "__main__":
    main()
