import json
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Mozilla/5.0"}


def find_image(url):
    r = requests.get(url, headers=HEADERS, timeout=10)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    for attrs in (
        {"property": "og:image"},
        {"name": "twitter:image"},
        {"property": "og:image:url"},
    ):
        tag = soup.find("meta", attrs=attrs)
        if tag and tag.get("content"):
            return urljoin(url, tag["content"].strip())
    return None


entries = json.load(open("data/feed.json", encoding="utf-8"))[:15]
hits = 0
for e in entries:
    try:
        img = find_image(e["url"])
    except Exception as err:
        img = None
        print(f"ERROR  {e['url'][:60]}  ({type(err).__name__})")
        continue
    hits += bool(img)
    print(("OK     " if img else "NONE   ") + (e.get("content_type") or "?").ljust(18) + e["url"][:60])
    if img:
        print("       " + img[:100])
print(f"\n{hits} of {len(entries)} have an image")