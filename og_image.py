"""Finds a link-preview image (Open Graph) for each published item.
Stores only the image URL. Never blocks publishing."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Mozilla/5.0"}
TIMEOUT = 8
WORKERS = 5
# Generic site images that say nothing about the article
GENERIC = ("arxiv.org/static/",)

def find_image(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for attrs in (
            {"property": "og:image"},
            {"name": "twitter:image"},
            {"property": "og:image:url"},
        ):
            tag = soup.find("meta", attrs=attrs)
            if tag and tag.get("content"):
                img = urljoin(url, tag["content"].strip())
                low = img.lower()
                if (img.startswith("http")
                        and not any(g in img for g in GENERIC)
                        and not any(w in low for w in ("favicon", "logo", "apple-touch"))):
                    return img
    except Exception:
        pass
    return None
def add_images(items):
    def work(item):
        item["image"] = find_image(item.get("url") or item.get("link") or "")

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        list(pool.map(work, items))
    found = sum(1 for i in items if i.get("image"))
    print(f"[✓] Images: {found} of {len(items)} items have a preview image.")
    return items