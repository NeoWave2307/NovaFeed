import json
from datetime import datetime, timezone, timedelta
from ranking import parse_date, make_id, MAX_AGE_DAYS

now = datetime.now(timezone.utc)
cutoff = now - timedelta(days=MAX_AGE_DAYS)

def is_stale(value):
    dt = parse_date(value)
    return dt is not None and dt < cutoff

# Feed
feed = json.load(open("data/feed.json", encoding="utf-8"))
kept = [e for e in feed if not is_stale(e.get("published_at") or e.get("updated_at"))]
print(f"feed: {len(feed)} -> {len(kept)}")
json.dump(kept, open("data/feed.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)

# Queue (stale items are marked as seen, so the RSS feeds can't bring them back)
seen = json.load(open("data/seen.json", encoding="utf-8"))
pending = json.load(open("data/pending.json", encoding="utf-8"))
fresh = []
for r in pending:
    if is_stale(r.get("published")):
        seen[make_id(r.get("link") or "")] = now.isoformat()
    else:
        fresh.append(r)
print(f"pending: {len(pending)} -> {len(fresh)}")
json.dump(fresh, open("data/pending.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
json.dump(seen, open("data/seen.json", "w", encoding="utf-8"), indent=2)