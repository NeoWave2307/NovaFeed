"""Posts new high-ranked items to a Discord channel via webhook. Never blocks publishing."""
import json
import os

import requests

FEED_FILE = os.path.join("data", "feed.json")
ALERTED_FILE = os.path.join("data", "alerted.json")
MIN_RANK = 40      # tune with the command below
MAX_PER_RUN = 5


def _webhook_url():
    url = os.environ.get("DISCORD_WEBHOOK_URL")
    if url:
        return url.strip()
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    try:
        with open(env_path, encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if line.startswith("DISCORD_WEBHOOK_URL"):
                    return line.partition("=")[2].strip().strip('"').strip("'")
    except OSError:
        pass
    return None


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _clean_title(title):
    title = (title or "").strip()
    if title.startswith("GitHub - "):
        title = title[len("GitHub - "):]
    return title[:200]


def send_alerts():
    feed = _load(FEED_FILE, [])
    if not feed:
        return
    all_ids = [e["id"] for e in feed if e.get("id")]

    # First run: mark everything already in the feed as seen, send nothing.
    if not os.path.exists(ALERTED_FILE):
        _save(ALERTED_FILE, all_ids)
        print("[✓] Alerts: first run, existing entries marked as seen. Nothing sent.")
        return

    url = _webhook_url()
    if not url:
        print("[-] Alerts: no DISCORD_WEBHOOK_URL found. Skipping.")
        return

    alerted = set(_load(ALERTED_FILE, []))
    fresh = [
        e for e in feed
        if e.get("id") not in alerted
        and e.get("rank_score", 0) >= MIN_RANK
        and e.get("summary_source") in ("groq", "local")
    ]
    fresh.sort(key=lambda e: e["rank_score"], reverse=True)
    fresh = fresh[:MAX_PER_RUN]

    if fresh:
        embeds = []
        for e in fresh:
            embed = {
                "title": _clean_title(e.get("title")),
                "url": e["url"],
                "description": (e.get("summary") or "")[:300],
                "footer": {"text": e.get("site") or ""},
            }
            if e.get("image"):
                embed["image"] = {"url": e["image"]}
            embeds.append(embed)
        r = requests.post(url, json={"content": "New on the feed", "embeds": embeds}, timeout=15)
        if r.status_code not in (200, 204):
            print(f"[-] Alerts: Discord returned {r.status_code}. Will retry next run.")
            return
        print(f"[✓] Alerts: sent {len(fresh)} item(s) to Discord.")
    else:
        print("[✓] Alerts: nothing new above the threshold.")

    _save(ALERTED_FILE, all_ids)    
