#!/usr/bin/env python3
"""Fetch Baldur's Gate 3 page titles from bg3.wiki and turn them into candidate words.

Uses only the Python standard library. Pulls category members through the
MediaWiki API, then writes:

  data/raw_titles.json  - {category: {page title: page length}}
  data/voice_actors.json - {actor name: [character page titles]} from Credits/Cast
  data/words.csv        - one row per unique word (see columns below)

"page_size" is the byte length of the biggest wiki page the word came from,
used as a rough fame score (Astarion ~47 KB, a one-line NPC ~2 KB).
"single_title" means the whole wiki title was one word (e.g. "Astarion"),
as opposed to a token split out of a longer title (e.g. "Fire" from "Fire Bolt").
"""

import csv
import json
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

API = "https://bg3.wiki/w/api.php"
USER_AGENT = "volos-vocabulary-wordlist/0.1 (word game prototype)"

CATEGORIES = [
    "Characters",
    "Companions",
    "Creatures",
    "Locations",
    "Areas",
    "Spells",
    "Gods",
    "Races",
    "Factions",
    "Quests",
    # items
    "Weapons",
    "Equipment",
    "Legendary items",
    "Very rare items",
    "Rare items",
    "Uncommon items",
    "Story items",
    "Common items",
    "Potions",
    "Elixirs",
    "Scrolls",
    "Food",
    "Drinks",
    "Alchemical ingredients",
    "Mushrooms",
]

STOPWORDS = {
    "a", "an", "and", "the", "of", "to", "in", "on", "at", "for", "with",
    "from", "by", "or", "is", "it", "its", "as", "into", "upon", "de",
}

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def api_get(params):
    params = {**params, "format": "json"}
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def category_titles(category):
    """Return {title: page length in bytes} for articles in a category."""
    titles = {}
    params = {
        "action": "query",
        "generator": "categorymembers",
        "gcmtitle": f"Category:{category}",
        "gcmnamespace": 0,  # articles only
        "gcmlimit": 500,
        "prop": "info",
    }
    while True:
        data = api_get(params)
        for page in data.get("query", {}).get("pages", {}).values():
            titles[page["title"]] = page.get("length", 0)
        if "continue" not in data:
            return titles
        params.update(data["continue"])
        time.sleep(0.5)


def voice_actors():
    """Parse the Credits/Cast page into {actor: [linked character titles]}."""
    data = api_get({"action": "parse", "page": "Credits/Cast", "prop": "wikitext"})
    text = data["parse"]["wikitext"]["*"]
    actors = {}
    for line in text.splitlines():
        m = re.match(r"\*\s*\{\{Credits/Insert\|([^|}]+)[^}]*\}\}:?(.*)", line)
        if not m:
            continue
        name = m.group(1).strip()
        roles = [r.split("|")[0].strip() for r in re.findall(r"\[\[([^\]]+)\]\]", m.group(2))]
        actors.setdefault(name, []).extend(roles)
    return actors


def normalize(token):
    """Strip accents and punctuation, uppercase. Ch'r'ai -> CHRAI."""
    token = unicodedata.normalize("NFKD", token)
    token = "".join(c for c in token if not unicodedata.combining(c))
    return re.sub(r"[^A-Za-z]", "", token).upper()


def title_tokens(title):
    title = re.sub(r"\s*\(.*?\)\s*", " ", title)  # drop "(character)" etc.
    return [t for t in re.split(r"[\s\-/:,]+", title) if t]


def main():
    DATA.mkdir(exist_ok=True)
    raw = {}
    for cat in CATEGORIES:
        raw[cat] = category_titles(cat)
        print(f"{cat:20s} {len(raw[cat]):5d} titles")
        time.sleep(0.5)
    (DATA / "raw_titles.json").write_text(json.dumps(raw, indent=2, ensure_ascii=False))

    actors = voice_actors()
    print(f"{'Voice actors':20s} {len(actors):5d} names")
    (DATA / "voice_actors.json").write_text(json.dumps(actors, indent=2, ensure_ascii=False))

    words = defaultdict(lambda: {"single": False, "cats": set(), "size": 0, "title": ""})
    for cat, titles in raw.items():
        for title, size in titles.items():
            tokens = title_tokens(title)
            if not tokens:
                continue
            single = len(tokens) == 1
            for tok in tokens:
                w = normalize(tok)
                if len(w) < 3 or w.lower() in STOPWORDS:
                    continue
                words[w]["cats"].add(cat)
                words[w]["single"] |= single
                if size > words[w]["size"]:
                    words[w]["size"], words[w]["title"] = size, title

    with open(DATA / "words.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["word", "length", "single_title", "page_size", "best_title", "categories"])
        for w in sorted(words, key=lambda w: (len(w), w)):
            info = words[w]
            writer.writerow([w, len(w), int(info["single"]), info["size"], info["title"],
                             ";".join(sorted(info["cats"]))])
    print(f"\n{len(words)} unique words -> {DATA / 'words.csv'}")


if __name__ == "__main__":
    main()
